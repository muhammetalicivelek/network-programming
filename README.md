# Ağ Programlama Projeleri (TCP Çok Oyunculu Oyun & İteratif DNS Çözümleyici)

Bilgisayar ağları ve soket programlama kapsamında Python ile geliştirilmiş iki istemci-sunucu ve protokol uygulaması.

## Projeler

### 1. [`01_tcp_multiplayer_game/`](./01_tcp_multiplayer_game) — Çok Oyunculu TCP Sayı Tahmin Oyunu (Bulls & Cows)
- Çok iş parçacıklı (`threading`) TCP sunucu ve eşzamanlı oyuncu lobisi yönetimi (`Host` başlatma yetkisi, bağlı oyuncu listesi)
- Satır tabanlı özel JSON uygulama katmanı mesaj protokolü (`JOIN`, `START`, `GUESS`, `FEEDBACK`, `BROADCAST`, `ROUND_END`, `GAME_OVER`)
- Hem oyuncunun kendi tahmin geçmişini hem de rakiplerin kalan hak ve anlık durumlarını çift sütunda gösteren renkli terminal arayüzü (`ui.py`)

```bash
cd 01_tcp_multiplayer_game
python3 server.py   # Sunucu (Varsayılan port: 5555)
python3 client.py   # İstemci
```

### 2. [`02_iterative_dns_resolver/`](./02_iterative_dns_resolver) — Önbellekli İteratif DNS Çözümleyici
- İşletim sisteminin hazır çözümleyicisini kullanmadan doğrudan Kök (Root) DNS sunucusundan (`198.41.0.4`) başlayarak TLD ve Yetkili (Authoritative) isim sunucularına adım adım UDP sorgusu yapan çözümleyici
- `CNAME` takibi, yerel `hosts` kontrolü ve `TTL` süreli bellek önbelleği (cache)

```bash
cd 02_iterative_dns_resolver
pip install dnspython
python3 resolver.py
```
