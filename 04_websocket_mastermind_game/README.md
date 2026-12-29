# Çok Oyunculu Mastermind (Sayı Tahmin Oyunu) — HTTP & WebSocket Sürümü

İlk projede (`01_tcp_multiplayer_game`) ham TCP soketleri ve `threading` ile geliştirilen çok oyunculu Mastermind / Sayı Tahmin (Bulls & Cows) oyununun **HTTP Sunucusu + WebSocket Sunucusu + Tarayıcı (HTML/CSS/JavaScript) İstemcisi** mimarisine dönüştürülmüş sürümüdür.

## Mimari Yapı

- **HTTP Sunucusu (`server.py` — Port `8000`):** Oyuncular tarayıcıdan bağlandığında `web/` klasöründeki `index.html`, `style.css` ve `client.js` dosyalarını `HTTP GET` üzerinden sunar.
- **WebSocket Sunucusu (`server.py` — Port `8765`):** Tarayıcıda çalışan JavaScript istemcisiyle kalıcı, tam çift yönlü (`Full-Duplex`) bağlantı kurarak lobi, tahmin, `+`/`-` geri bildirimi, rakip canlı yayını (`BROADCAST`) ve skor tablosu JSON paketlerini gerçek zamanlı yönetir.
- **Web İstemcisi (`web/client.js`):** Tarayıcı yerleşik `WebSocket` API'sini kullanarak sunucuyla haberleşir; çift sütunlu canlı tahmin ekranı ve Host kontrol panelini sunar.

## Çalıştırma

1. Gerekli `websockets` paketini yükleyin ve sunucuyu terminalde başlatın:
   ```bash
   pip install websockets
   python3 server.py
   ```
2. Tarayıcıdan (birden fazla sekmede veya aynı ağdaki farklı cihazlardan) şu adrese girin:
   ```text
   http://localhost:8000
   ```
