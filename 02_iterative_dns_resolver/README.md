# İteratif DNS Çözümleyici (Iterative DNS Resolver)

Yerel işletim sistemi çözümleyicisine veya Google/Cloudflare gibi özyinelemeli (recursive) DNS sunucularına bağımlı kalmadan, doğrudan **Kök (Root) DNS Sunucusundan (`198.41.0.4` — `a.root-servers.net`)** başlayarak **TLD** ve **Yetkili (Authoritative) İsim Sunucularına** adım adım UDP sorguları gönderip alan adı çözümlemesi yapan Python aracı.

## Özellikler

- **Kökten Yetkiliye İteratif Sorgulama:** `Root -> TLD -> Authoritative NS` zincirini adım adım takip eder ve yönlendirme (`Additional` / `Authority` NS kayıtları ve glue IP çözümlemeleri) adımlarını raporlar.
- **CNAME Zinciri Takibi:** Takma ad (`CNAME`) kayıtlarını hedef `A` kaydına ulaşana kadar özyinelemeli olarak takip eder.
- **TTL Tabanlı Bellek Önbelleği (Cache) ve Yerel `hosts` Kontrolü:** Çözümlenen kayıtları kendi `TTL` süreleri boyunca bellekte tutarak tekrar eden sorguları ağa çıkmadan yanıtlar.

## Çalıştırma

```bash
pip install dnspython
python3 resolver.py
```
