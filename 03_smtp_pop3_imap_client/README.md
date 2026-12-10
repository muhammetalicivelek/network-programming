# E-Posta İstemcisi (SMTP + POP3 + SQLite + IMAP)

Bilgisayar Ağ Programlama **Proje 3** kapsamında geliştirilmiş; **SMTP** ile çoklu dosya ekli e-posta gönderen, **POP3** ile gelen iletileri ve eklerini indirip ilişkisel **SQLite (`inbox.db`)** veritabanında saklayan ve **IMAP** üzerinden gövdeyi indirmeden (`RFC822.HEADER`) sunucu durumu ile üstveri (**metadata**) sorgulayan konsol uygulaması.

## Özellikler

1. **Adım 1 — SMTP ile E-Posta Gönderimi (`Port 587 / STARTTLS`):**
   - Bir veya birden fazla alıcıya metin içeriği ve farklı türlerde dosya ekleri (`PDF`, `PNG`, `TXT`) gönderir (`MIME` + `Base64`).
2. **Adım 2 — POP3 ile E-Posta İndirme ve SQLite Depolama (`Port 995 / SSL`):**
   - Sunucudaki iletileri tam içeriğiyle (`RETR`) çeker; gönderen, konu, tarih, gövde ve ek dosya bilgilerini `emails` ve `attachments` ilişkisel SQLite tablolarına kaydeder.
3. **Adım 3 — IMAP ile Üstveri (Metadata) Sorgulama (`Port 993 / SSL`):**
   - `RFC822.HEADER` ile e-posta gövdesini ve eklerini tekrar indirmeden sunucudaki toplam ileti sayısını, konu, gönderen ve tarih bilgilerini listeler.

## Kurulum ve Çalıştırma

1. `.env.example` dosyasını `.env` olarak kopyalayıp Gmail adresinizi ve 16 haneli **Gmail Uygulama Şifrenizi** girin:
   ```bash
   cp .env.example .env
   ```
2. Uygulamayı başlatın (yalnızca Python standart kütüphaneleri kullanılmıştır):
   ```bash
   python3 email_client.py
   ```
