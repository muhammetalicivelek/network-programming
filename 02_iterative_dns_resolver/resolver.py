#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Proje 2: DNS Resolver (İteratif Alan Adı Çözümleyici)
=====================================================
Kullanılan Kütüphaneler:
- dns.message, dns.query, dns.rdatatype, dns.rcode (dnspython alt seviye modülleri)
- time, os, platform (Önbellek TTL hesabı ve yerel hosts dosyası kontrolü için)
"""

import os
import time
import platform
import dns.message
import dns.query
import dns.rdatatype
import dns.rcode
import dns.exception

# Sabit Kök (Root) DNS Sunucusu IP Adresi (A.ROOT-SERVERS.NET)
ROOT_SERVER_IP = "198.41.0.4"

# Bonus (+10 Puan): Bellek Önbelleği (Cache)
# Format: { "mail.google.com": {"ip": "142.250.187.14", "expire_time": 1731450000.0} }
cache = {}


# ==============================================================================
# ADIM 0: YEREL ÖNBELLEK (CACHE & TTL) VE HOSTS DOSYASI KONTROLÜ
# ==============================================================================

def check_cache(domain):
    """
    Sorgulanan alan adını önce bellek önbelleğinde (TTL süresi dolmamış kayıtlar
    arasında) arar. Süresi dolmuşsa kaydı siler.
    """
    if domain in cache:
        kayit = cache[domain]
        kalan_sure = int(kayit["expire_time"] - time.time())
        if kalan_sure > 0:
            return kayit["ip"], kalan_sure
        else:
            del cache[domain]  # TTL süresi dolmuşsa bellekten sil
    return None, 0


def check_hosts(domain):
    """
    Sistemin yerel hosts dosyasını (/etc/hosts veya C:\\Windows\\System32\\drivers\\etc\\hosts)
    tarar. Eşleşme varsa IP adresini döndürür.
    """
    if platform.system() == "Windows":
        hosts_yolu = r"C:\Windows\System32\drivers\etc\hosts"
    else:
        hosts_yolu = "/etc/hosts"

    if not os.path.exists(hosts_yolu):
        return None

    try:
        with open(hosts_yolu, "r", encoding="utf-8", errors="ignore") as dosya:
            for satir in dosya:
                # Yorum satırlarını (#) temizle
                satir = satir.split("#")[0].strip()
                if not satir:
                    continue

                parcalar = satir.split()
                if len(parcalar) >= 2:
                    ip_adresi = parcalar[0]
                    alan_adlari = [ad.lower() for ad in parcalar[1:]]
                    if domain in alan_adlari:
                        return ip_adresi
    except Exception:
        pass

    return None


# ==============================================================================
# PAKET ÇEKMECELERİNDEN (ANSWER / ADDITIONAL / AUTHORITY) IP ÇIKARMA YARDIMCISI
# ==============================================================================

def get_next_server_ip(response):
    """
    Root veya TLD sunucusundan dönen yanıt paketinin:
    1) Önce 'Additional' (Ek Bilgi) bölümündeki hazır A (IPv4) kayıtlarına bakar.
    2) Eğer Additional bölümü boşsa, 'Authority' bölümündeki NS (İsim Sunucusu)
       adını alıp onun IP adresini çözer.
    """
    # 1. Additional (Ek Kayıtlar) çekmecesinden IPv4 (A) adresini al
    for rrset in response.additional:
        if rrset.rdtype == dns.rdatatype.A:
            return rrset[0].address

    # 2. Additional boşsa Authority çekmecesindeki NS (Sunucu İsmi) kaydını bul ve çöz
    for rrset in response.authority:
        if rrset.rdtype == dns.rdatatype.NS:
            ns_domain = rrset[0].target.to_text().strip(".")
            return resolve_domain(ns_domain, verbose=False)

    return None


# ==============================================================================
# ADIM 1, 2 VE 3: İTERATİF DNS ÇÖZÜMLEME FONKSİYONU (ROOT -> TLD -> YETKİLİ)
# ==============================================================================

def resolve_domain(domain, verbose=True):
    """
    Verilen alan adını sırasıyla:
    Adım 0 (Cache & hosts) -> Adım 1 (Root) -> Adım 2 (TLD) -> Adım 3 (Yetkili)
    adımlarını izleyerek iteratif olarak çözümler.
    """
    domain = domain.strip().lower().strip(".")

    if verbose:
        print(f"\nSorgulanan Domain: {domain}")

    # --- ADIM 0: Önbellek (Cache) ve Yerel hosts Dosyası Kontrolü ---
    cached_ip, kalan_ttl = check_cache(domain)
    if cached_ip:
        if verbose:
            print(f"[0] Önbellekten (Cache) Bulundu! (Kalan TTL: {kalan_ttl} sn)")
            print("-" * 50)
            print(f"SONUÇ: {domain} -> {cached_ip}")
        return cached_ip

    hosts_ip = check_hosts(domain)
    if hosts_ip:
        if verbose:
            print("[0] Yerel hosts Dosyasından Bulundu!")
            print("-" * 50)
            print(f"SONUÇ: {domain} -> {hosts_ip}")
        return hosts_ip

    # --- ADIM 1, 2 ve 3: Dış Ağ İteratif Sorgulama ---
    current_ip = ROOT_SERVER_IP
    adim = 1

    while adim <= 10:
        # Konsola hangi sunucuya bağlandığımızı bas
        if verbose:
            if adim == 1:
                print(f"[1] Root Sunucuya Bağlanılıyor ({current_ip})...")
            elif adim == 2:
                print(f"[2] TLD Sunucusuna Bağlanılıyor ({current_ip})...")
            else:
                print(f"[{adim}] Yetkili Sunucuya Bağlanılıyor ({current_ip})...")

        # DNS Sorgu Paketini Oluştur (A Kaydı) ve UDP ile Gönder
        try:
            query = dns.message.make_query(domain, dns.rdatatype.A)
            response = dns.query.udp(query, current_ip, timeout=3.0)
        except dns.exception.Timeout:
            if verbose:
                print(f"[HATA] Zaman aşımı (Timeout): {current_ip} sunucusuna ulaşılamadı!")
                print("       İpucu: Bağlı olduğunuz ağ (örn. Eduroam / kampüs ağı) dış DNS sunucularına")
                print("       UDP 53 çıkışını engelliyor olabilir. Telefon hotspot'u veya ev internetiyle deneyin.")
            return None
        except Exception as e:
            if verbose:
                print(f"[HATA] Sunucu bağlantı hatası ({current_ip}): {e}")
            return None

        # Hata Kodu Kontrolü: Alan adı yoksa (NXDOMAIN)
        if response.rcode() == dns.rcode.NXDOMAIN:
            if verbose:
                print(f"[HATA] Alan adı bulunamadı (NXDOMAIN): '{domain}' mevcut değil.")
            return None

        # 1. KONTROL: ANSWER (Yanıt) Çekmecesi Dolu mu? (Adım 3 - Nihai Sonuç)
        if response.answer:
            for rrset in response.answer:
                # Doğrudan A Kaydı (IPv4) bulunduysa:
                if rrset.rdtype == dns.rdatatype.A:
                    final_ip = rrset[0].address
                    ttl_suresi = rrset.ttl

                    # Sonucu ve TTL süresini önbelleğe (Cache) kaydet (+10 Puan Bonus)
                    cache[domain] = {
                        "ip": final_ip,
                        "expire_time": time.time() + ttl_suresi
                    }

                    if verbose:
                        print("-> A Kaydı Bulundu!")
                        print("-" * 50)
                        print(f"SONUÇ: {domain} -> {final_ip}")
                    return final_ip

                # Eğer CNAME (Takma Ad / Yönlendirme) kaydı döndüyse hedefi çöz:
                if rrset.rdtype == dns.rdatatype.CNAME:
                    cname_hedef = rrset[0].target.to_text().strip(".")
                    final_ip = resolve_domain(cname_hedef, verbose=False)
                    if final_ip:
                        cache[domain] = {
                            "ip": final_ip,
                            "expire_time": time.time() + rrset.ttl
                        }
                        if verbose:
                            print("-> A Kaydı Bulundu!")
                            print("-" * 50)
                            print(f"SONUÇ: {domain} -> {final_ip}")
                        return final_ip

        # 2. KONTROL: Answer Boşsa, Bir Sonraki Sunucunun (TLD veya Yetkili NS) IP'sini Al
        next_ip = get_next_server_ip(response)
        if not next_ip:
            if verbose:
                print("[HATA] Yönlendirilecek alt DNS sunucusu bulunamadı.")
            return None

        if verbose:
            if adim == 1:
                print(f"-> TLD Yanıtı Alındı (TLD IP: {next_ip})")
            else:
                print(f"-> Yetkili Sunucu Yanıtı Alındı (NS IP: {next_ip})")

        current_ip = next_ip
        adim += 1

    return None


# ==============================================================================
# ANA PROGRAM (KULLANICI GİRİŞ DÖNGÜSÜ)
# ==============================================================================

if __name__ == "__main__":
    print("=" * 55)
    print("  DNS RESOLVER (İteratif Alan Adı Çözümleyici)")
    print("  Çıkmak için 'q' yazabilirsiniz.")
    print("=" * 55)

    while True:
        alan_adi = input("\nSorgulanacak Alan Adını Girin (Örn: mail.google.com): ").strip()
        if not alan_adi:
            continue
        if alan_adi.lower() == "q":
            print("Program sonlandırıldı.")
            break

        resolve_domain(alan_adi)
