# Ağ Programlama Projeleri

Bilgisayar ağları ve soket programlama kapsamında Python ile geliştirilmiş istemci-sunucu ve uygulama katmanı protokol projeleri.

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

### 3. [`03_smtp_pop3_imap_client/`](./03_smtp_pop3_imap_client) — E-Posta İstemcisi (SMTP + POP3 + SQLite + IMAP)
- **SMTP (`Port 587 / STARTTLS`):** Alıcı listesine metin içeriği ve farklı türlerde dosya ekleri (`PDF`, `PNG`, `TXT`) gönderimi (`MIME` + `Base64`)
- **POP3 (`Port 995 / SSL`) + SQLite (`inbox.db`):** Gelen iletilerin tam gövde ve ek bilgileriyle çekilerek ilişkisel `emails` ve `attachments` SQLite tablolarında yerel olarak saklanması
- **IMAP (`Port 993 / SSL`):** `RFC822.HEADER` ile gövde içeriğini tekrar indirmeden sunucudaki toplam ileti sayısı ve üstveri (metadata: konu, gönderen, tarih) sorgulaması

```bash
cd 03_smtp_pop3_imap_client
python3 email_client.py
```

### 4. [`04_websocket_mastermind_game/`](./04_websocket_mastermind_game) — Çok Oyunculu Mastermind (HTTP + WebSocket + Web Arayüzü)
- İlk projedeki (`01_tcp_multiplayer_game`) ham TCP soket oyununun **Python HTTP Sunucusu (`Port 8000`) + Python WebSocket Sunucusu (`Port 8765`) + Tarayıcı JavaScript İstemcisi** mimarisine dönüştürülmüş sürümü
- `HTTP GET` üzerinden sunulan karanlık temalı çift sütunlu web arayüzü (`index.html`, `style.css`, `client.js`) ve `WebSocket` (`ws://`) üzerinden gerçek zamanlı lobi, Host yönetimi, `+`/`-` geri bildirimi ve rakip `BROADCAST` yayını

```bash
cd 04_websocket_mastermind_game
pip install websockets
python3 server.py   # Tarayıcıdan http://localhost:8000 adresini açın
```
