#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Proje 3: E-Posta İstemcisi (SMTP + POP3 + SQLite + IMAP)
========================================================
- Adım 1 (SMTP - Port 587 TLS): Alıcı listesine metin ve çoklu dosya eki (PDF, PNG, TXT) gönderir.
- Adım 2 (POP3 - Port 995 SSL): Sunucudaki e-postaları (gövde ve ekleriyle) indirip ilişkisel SQLite veritabanına kaydeder.
- Adım 3 (IMAP - Port 993 SSL): E-posta gövdesini indirmeden (RFC822.HEADER) toplam sayı ve üstveri (metadata) sorgular.
"""

import os
import ssl
import email
import poplib
import imaplib
import smtplib
import sqlite3
import mimetypes
from email import encoders
from email.header import decode_header
from email.mime.base import MIMEBase
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# ==============================================================================
# SABİTLER VE DOSYA YOLLARI
# ==============================================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")
DB_PATH = os.path.join(BASE_DIR, "inbox.db")
SAMPLE_DIR = os.path.join(BASE_DIR, "sample_attachments")
DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloaded_attachments")

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587   # STARTTLS (TLS) portu

POP3_SERVER = "pop.gmail.com"
POP3_PORT = 995   # POP3S (SSL/TLS) portu

IMAP_SERVER = "imap.gmail.com"
IMAP_PORT = 993   # IMAPS (SSL/TLS) portu


# ==============================================================================
# YARDIMCI FONKSİYONLAR (.env Okuma ve MIME Başlık Çözümleme)
# ==============================================================================

def load_credentials():
    """
    Gmail adresini ve 16 haneli Uygulama Şifresini .env dosyasından okur.
    (.env dosyası .gitignore içinde olduğu için GitHub'a şifre sızmasını önler.)
    """
    creds = {}
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    creds[key.strip()] = val.strip()

    email_addr = creds.get("EMAIL_ADDRESS") or input("Gmail Adresiniz: ").strip()
    app_pass = creds.get("EMAIL_PASSWORD") or input("Gmail Uygulama Şifreniz: ").strip()
    return email_addr, app_pass


def decode_mime_text(raw_value):
    """
    MIME formatında kodlanmış (örn. =?utf-8?b?...?=) Türkçe konu, gönderen
    ve dosya adı başlıklarını okunabilir UTF-8 metnine çözümler.
    """
    if not raw_value:
        return ""
    decoded_parts = []
    for part, enc in decode_header(raw_value):
        if isinstance(part, bytes):
            charset = enc if enc else "utf-8"
            try:
                decoded_parts.append(part.decode(charset, errors="replace"))
            except LookupError:
                decoded_parts.append(part.decode("utf-8", errors="replace"))
        else:
            decoded_parts.append(str(part))
    return "".join(decoded_parts).strip()


# ==============================================================================
# VERİTABANI KATMANI (İLİŞKİSEL SQLite: emails + attachments TABLOLARI)
# ==============================================================================

def init_db():
    """
    Yerel SQLite veritabanını (inbox.db) ve ilişkisel tabloları oluşturur:
    1) emails      : İndirilen e-postaların başlık, gönderen, tarih ve gövde bilgileri.
    2) attachments : E-postalara ait eklerin bilgileri (email_id Foreign Key ile bağlı).
    """
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS emails (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message_id TEXT UNIQUE,
                sender TEXT,
                subject TEXT,
                date TEXT,
                body TEXT
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS attachments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email_id INTEGER,
                filename TEXT,
                content_type TEXT,
                size_bytes INTEGER,
                saved_path TEXT,
                FOREIGN KEY (email_id) REFERENCES emails (id) ON DELETE CASCADE
            )
        """)
        conn.commit()


def save_email_to_db(message_id, sender, subject, date_str, body, attachment_list):
    """
    POP3 ile indirilen bir e-postayı ve eklerini SQLite veritabanına kaydeder.
    Aynı message_id daha önce kaydedilmişse mükerrer kayıt oluşturmaz.
    """
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM emails WHERE message_id = ?", (message_id,))
        if cursor.fetchone():
            return False  # Zaten veritabanında mevcut

        cursor.execute("""
            INSERT INTO emails (message_id, sender, subject, date, body)
            VALUES (?, ?, ?, ?, ?)
        """, (message_id, sender, subject, date_str, body))
        email_db_id = cursor.lastrowid

        for att in attachment_list:
            cursor.execute("""
                INSERT INTO attachments (email_id, filename, content_type, size_bytes, saved_path)
                VALUES (?, ?, ?, ?, ?)
            """, (email_db_id, att["filename"], att["content_type"], att["size_bytes"], att["saved_path"]))

        conn.commit()
        return True


def view_local_inbox():
    """
    SQLite veritabanında (inbox.db) saklanan yerel e-postaları ve eklerini görüntüler.
    """
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT e.id, e.sender, e.subject, e.date, COUNT(a.id) as ek_sayisi
            FROM emails e
            LEFT JOIN attachments a ON e.id = a.email_id
            GROUP BY e.id
            ORDER BY e.id DESC
        """)
        rows = cursor.fetchall()

        print("\n" + "=" * 75)
        print("  YEREL GELEN KUTUSU (SQLite Veritabanı: inbox.db)")
        print("=" * 75)
        if not rows:
            print("Veritabanında henüz kayıtlı e-posta yok. Önce [2] POP3 ile indirin.")
            return

        for row_id, sender, subject, date_str, ek_sayisi in rows:
            ek_bilgi = f" [{ek_sayisi} Ek]" if ek_sayisi > 0 else ""
            print(f"[{row_id}] Gönderen : {sender}")
            print(f"    Konu     : {subject}{ek_bilgi}")
            print(f"    Tarih    : {date_str}")
            print("-" * 75)

        secim = input("\nDetayını (gövde ve eklerini) görmek istediğiniz e-posta ID (Çıkış için Enter): ").strip()
        if not secim.isdigit():
            return

        cursor.execute("SELECT sender, subject, date, body FROM emails WHERE id = ?", (int(secim),))
        mail_row = cursor.fetchone()
        if not mail_row:
            print("[!] Geçersiz ID.")
            return

        cursor.execute("SELECT filename, content_type, size_bytes, saved_path FROM attachments WHERE email_id = ?", (int(secim),))
        att_rows = cursor.fetchall()

        print("\n" + "=" * 75)
        print(f"GÖNDEREN : {mail_row[0]}")
        print(f"KONU     : {mail_row[1]}")
        print(f"TARİH    : {mail_row[2]}")
        print("-" * 75)
        print("GÖVDE METNİ:\n" + (mail_row[3] or "(Metin gövdesi yok)"))
        print("-" * 75)
        if att_rows:
            print("EKLİ DOSYALAR (attachments tablosundan):")
            for fname, ctype, sz, spath in att_rows:
                print(f"  -> {fname} ({ctype}, {sz} bayt) | Kayıt Yeri: {spath}")
        else:
            print("EKLİ DOSYA: Yok")
        print("=" * 75)


# ==============================================================================
# ADIM 1: SMTP İLE E-POSTA VE DOSYA EKİ GÖNDERİMİ (Port 587 - STARTTLS)
# ==============================================================================

def send_email_smtp(email_addr, app_pass, recipients, subject, body_text, attachment_paths):
    """
    SMTP protokolü (Port 587 + STARTTLS) ve MIME standardı (Base64) kullanarak
    alıcı listesine metin ve dosya ekleri (PDF, PNG, TXT vb.) içeren e-posta gönderir.
    """
    # 1. Çok parçalı (Multipart) MIME zarfını oluştur
    message = MIMEMultipart()
    message["From"] = email_addr
    message["To"] = ", ".join(recipients)
    message["Subject"] = subject

    # 2. UTF-8 düz metin gövdesini ekle
    message.attach(MIMEText(body_text, "plain", "utf-8"))

    # 3. Seçilen dosyaları ikili (rb) modda oku ve Base64 ile kodlayıp ekle
    for file_path in attachment_paths:
        if not os.path.exists(file_path):
            print(f"[!] Uyarı: '{file_path}' bulunamadı, atlanıyor.")
            continue

        filename = os.path.basename(file_path)
        mime_type, _ = mimetypes.guess_type(file_path)
        if mime_type:
            maintype, subtype = mime_type.split("/", 1)
        else:
            maintype, subtype = "application", "octet-stream"

        with open(file_path, "rb") as f:
            part = MIMEBase(maintype, subtype)
            part.set_payload(f.read())

        encoders.encode_base64(part)
        part.add_header("Content-Disposition", f'attachment; filename="{filename}"')
        message.attach(part)

    # 4. SMTP sunucusuna bağlan, TLS şifrelemesini başlat, giriş yap ve gönder
    context = ssl.create_default_context()
    print(f"\n[*] SMTP Sunucusuna bağlanılıyor ({SMTP_SERVER}:{SMTP_PORT})...")
    with smtplib.SMTP(SMTP_SERVER, SMTP_PORT, timeout=15) as server:
        server.starttls(context=context)
        server.login(email_addr, app_pass)
        server.sendmail(email_addr, recipients, message.as_string())

    print(f"[+] E-posta başarıyla gönderildi! Alıcılar: {', '.join(recipients)}")
    if attachment_paths:
        ek_isimleri = [os.path.basename(p) for p in attachment_paths if os.path.exists(p)]
        print(f"[+] Gönderilen Ekler ({len(ek_isimleri)} adet): {', '.join(ek_isimleri)}")


# ==============================================================================
# ADIM 2: POP3 İLE E-POSTA İNDİRME VE SQLite VERİTABANINA KAYDETME (Port 995)
# ==============================================================================

def extract_body_and_attachments(msg):
    """
    İndirilen MIME e-posta nesnesinin içinden düz metin gövdesini (body)
    ve varsa dosya eklerini (attachments) ayrıştırır.
    """
    body_text = ""
    attachments = []

    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            disposition = str(part.get_content_disposition() or "")
            raw_filename = part.get_filename()

            # Dosya eki (Attachment) ise diske kaydet ve bilgilerini listeye ekle
            if disposition == "attachment" or raw_filename:
                filename = decode_mime_text(raw_filename) or "isimsiz_ek.bin"
                payload = part.get_payload(decode=True) or b""
                save_path = os.path.join(DOWNLOAD_DIR, filename)

                with open(save_path, "wb") as f:
                    f.write(payload)

                attachments.append({
                    "filename": filename,
                    "content_type": content_type,
                    "size_bytes": len(payload),
                    "saved_path": save_path,
                })
            # E-postanın metin gövdesi ise oku
            elif content_type == "text/plain" and not body_text:
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    body_text = payload.decode(charset, errors="replace")
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            body_text = payload.decode(charset, errors="replace")

    return body_text.strip(), attachments


def fetch_emails_pop3(email_addr, app_pass, limit=5):
    """
    POP3 protokolü (Port 995 SSL) ile sunucudaki son 'limit' adet e-postayı
    tam içeriğiyle (gövde + ekler) indirir ve yerel SQLite veritabanına kaydeder.
    """
    print(f"\n[*] POP3 Sunucusuna bağlanılıyor ({POP3_SERVER}:{POP3_PORT})...")
    mail_server = poplib.POP3_SSL(POP3_SERVER, POP3_PORT, timeout=15)

    try:
        # Not: Gmail POP3'te son 30 günün en güncel iletilerine erişmek için 'recent:' modu kullanılır
        pop_user = f"recent:{email_addr}" if "gmail.com" in POP3_SERVER else email_addr
        mail_server.user(pop_user)
        mail_server.pass_(app_pass)

        num_messages, total_size = mail_server.stat()
        print(f"[+] POP3 Giriş Başarılı! Kutuda erişilebilir {num_messages} ileti var ({total_size} bayt).")

        if num_messages == 0:
            return

        start_index = max(1, num_messages - limit + 1)
        new_count = 0

        # En yeni e-postadan geriye doğru 'limit' kadar iletiyi RETR ile indir
        for i in range(num_messages, start_index - 1, -1):
            response, lines, octets = mail_server.retr(i)
            raw_email = b"\r\n".join(lines)
            msg = email.message_from_bytes(raw_email)

            msg_id = (msg.get("Message-ID") or f"pop3-{i}-{octets}").strip()
            sender = decode_mime_text(msg.get("From"))
            subject = decode_mime_text(msg.get("Subject")) or "(Konu Yok)"
            date_str = msg.get("Date") or ""

            body_text, att_list = extract_body_and_attachments(msg)
            eklendi_mi = save_email_to_db(msg_id, sender, subject, date_str, body_text, att_list)

            durum = "YENİ KAYDEDİLDİ" if eklendi_mi else "ZATEN VERİTABANINDA VAR"
            if eklendi_mi:
                new_count += 1
            print(f"  -> [{durum}] {subject[:45]} | Gönderen: {sender[:30]} | Ek: {len(att_list)}")

        print(f"\n[+] POP3 Senkronizasyonu Tamamlandı: {new_count} yeni e-posta SQLite'a (inbox.db) eklendi.")
    finally:
        mail_server.quit()


# ==============================================================================
# ADIM 3: IMAP İLE METADATA VE DURUM SORGULAMA (Port 993 - Gövde İndirmeden!)
# ==============================================================================

def check_metadata_imap(email_addr, app_pass, limit=5):
    """
    IMAP protokolü (Port 993 SSL) üzerinden sunucudaki toplam e-posta sayısını
    ve son 'limit' e-postanın yalnızca üstveri (metadata: Konu, Gönderen, Tarih)
    bilgilerini (RFC822.HEADER) kullanarak çeker; tam gövde ve ekler İNDİRİLMEZ!
    """
    print(f"\n[*] IMAP Sunucusuna bağlanılıyor ({IMAP_SERVER}:{IMAP_PORT})...")
    mail = imaplib.IMAP4_SSL(IMAP_SERVER, IMAP_PORT, timeout=15)

    try:
        mail.login(email_addr, app_pass)

        # INBOX klasörünü salt-okunur (readonly=True) seçerek toplam e-posta sayısını al
        status, count_data = mail.select("INBOX", readonly=True)
        total_emails = int(count_data[0].decode())

        print("=" * 75)
        print(f"  IMAP SUNUCU DURUMU — INBOX Toplam E-Posta Sayısı: {total_emails}")
        print(f"  (Not: RFC822.HEADER ile yalnızca üstveri çekilir, gövde indirilmez)")
        print("=" * 75)

        if total_emails == 0:
            return

        status, data = mail.uid("search", None, "ALL")
        if status != "OK" or not data[0]:
            print("[!] E-posta listesi alınamadı.")
            return

        all_uids = data[0].split()
        latest_uids = all_uids[-limit:][::-1]  # En son gelen 'limit' adet UID

        for idx, uid in enumerate(latest_uids, start=1):
            # KRİTİK NOKTA: Tam e-postayı (RFC822) DEĞİL, yalnızca başlıkları (RFC822.HEADER) çekiyoruz!
            status, header_data = mail.uid("fetch", uid, "(RFC822.HEADER)")
            if status != "OK" or not header_data or not isinstance(header_data[0], tuple):
                continue

            raw_headers = header_data[0][1]
            msg_headers = email.message_from_bytes(raw_headers)

            sender = decode_mime_text(msg_headers.get("From"))
            subject = decode_mime_text(msg_headers.get("Subject")) or "(Konu Yok)"
            date_str = msg_headers.get("Date") or ""

            print(f"[{idx}] UID: {uid.decode()} | Tarih: {date_str}")
            print(f"    Gönderen : {sender}")
            print(f"    Konu     : {subject}")
            print("-" * 75)
    finally:
        mail.logout()


# ==============================================================================
# ETKİLEŞİMLİ KONSOL MENÜSÜ
# ==============================================================================

def interactive_send_menu(email_addr, app_pass):
    """Kullanıcıdan alıcı listesi, konu, metin ve hazır ek seçimi alarak SMTP gönderimi yapar."""
    print("\n--- [ADIM 1] SMTP İLE E-POSTA GÖNDERİMİ ---")
    alici_girdi = input(f"Alıcı E-Posta(lar)ı (Virgülle ayırın, kendinize test için Enter -> {email_addr}): ").strip()
    if not alici_girdi:
        recipients = [email_addr]
    else:
        recipients = [r.strip() for r in alici_girdi.split(",") if r.strip()]

    subject = input("Konu [Varsayılan: Proje 3 SMTP + POP3 + IMAP Testi]: ").strip()
    if not subject:
        subject = "Proje 3 SMTP + POP3 + IMAP Testi"

    body = input("Mesaj Gövdesi [Varsayılan: Merhaba, bu e-posta Proje 3 kapsamında ekli olarak gönderilmiştir.]: ").strip()
    if not body:
        body = "Merhaba,\nBu e-posta Proje 3 kapsamında Python smtplib ve MIME kullanılarak dosya ekleriyle gönderilmiştir."

    # Hazır örnek dosyaları (PDF, PNG, TXT) listele
    sample_files = sorted(os.listdir(SAMPLE_DIR)) if os.path.exists(SAMPLE_DIR) else []
    selected_paths = []

    if sample_files:
        print("\nHazır Deneme Dosya Ekleri (sample_attachments/):")
        for idx, fname in enumerate(sample_files, start=1):
            print(f"  [{idx}] {fname}")
        print("  [A] Tüm Hazır Dosyaları Ekle (PDF + PNG + TXT)")
        print("  [0] Dosya Eki Yok")

        secim = input("Eklemek istediğiniz dosya numarası (örn: 1,3 veya A) [Varsayılan: A]: ").strip() or "A"
        if secim.upper() == "A":
            selected_paths = [os.path.join(SAMPLE_DIR, f) for f in sample_files]
        elif secim != "0":
            for parca in secim.split(","):
                parca = parca.strip()
                if parca.isdigit() and 1 <= int(parca) <= len(sample_files):
                    selected_paths.append(os.path.join(SAMPLE_DIR, sample_files[int(parca) - 1]))

    send_email_smtp(email_addr, app_pass, recipients, subject, body, selected_paths)


def main():
    init_db()
    email_addr, app_pass = load_credentials()

    while True:
        print("\n" + "=" * 65)
        print("  PROJE 3: E-POSTA İSTEMCİSİ (SMTP + POP3 + SQLite + IMAP)")
        print(f"  Aktif Hesap: {email_addr}")
        print("=" * 65)
        print("  [1] SMTP ile E-Posta Gönder (Metin + PDF / PNG / TXT Ekli)")
        print("  [2] POP3 ile E-Postaları İndir ve SQLite'a Kaydet (inbox.db)")
        print("  [3] IMAP ile Toplam Sayı ve Metadata Sorgula (Gövde İndirmeden)")
        print("  [4] Yerel Gelen Kutusunu Görüntüle (SQLite Veritabanından Oku)")
        print("  [0] Çıkış")
        print("=" * 65)

        choice = input("Seçiminiz: ").strip()

        try:
            if choice == "1":
                interactive_send_menu(email_addr, app_pass)
            elif choice == "2":
                adet = input("POP3 ile son kaç e-posta indirilsin? [Varsayılan: 5]: ").strip()
                limit = int(adet) if adet.isdigit() and int(adet) > 0 else 5
                fetch_emails_pop3(email_addr, app_pass, limit=limit)
            elif choice == "3":
                adet = input("IMAP ile son kaç e-postanın üstverisi (metadata) gösterilsin? [Varsayılan: 5]: ").strip()
                limit = int(adet) if adet.isdigit() and int(adet) > 0 else 5
                check_metadata_imap(email_addr, app_pass, limit=limit)
            elif choice == "4":
                view_local_inbox()
            elif choice in ("0", "q", "Q"):
                print("Program sonlandırıldı.")
                break
            else:
                print("[!] Geçersiz seçim, lütfen 0-4 arasında bir değer girin.")
        except Exception as e:
            print(f"\n[HATA] İşlem sırasında bir sorun oluştu: {e}")


if __name__ == "__main__":
    main()
