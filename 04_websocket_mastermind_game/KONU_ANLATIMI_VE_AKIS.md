# ÇOK OYUNCULU MASTERMIND (SAYI TAHMİN OYUNU): HTTP VE WEBSOCKET MİMARİSİ REHBERİ

Bu doküman, ilk ödevde ham TCP soketleri ile geliştirdiğimiz çok oyunculu Mastermind (Bulls & Cows / Sayı Tahmin) oyununun **HTTP Sunucusu + WebSocket Sunucusu + Web Tarayıcı (HTML/CSS/JavaScript) İstemcisi** mimarisine nasıl dönüştürüldüğünü, protokollerin çalışma mantığını ve 1 Sunucu - 3 İstemci arasındaki veri akışını adım adım açıklamaktadır.

---

## 1. BÖLÜM: NEDEN HEM HTTP HEM WEBSOCKET KULLANDIK?

Web tabanlı gerçek zamanlı çok oyunculu bir oyunda iki farklı ağ ihtiyacımız vardır: **1) Oyunun web sayfasını tarayıcıya yüklemek**, **2) Oyun başladıktan sonra oyuncularla anlık mesajlaşmak**. Bu iki iş için iki ayrı protokol görev paylaşımı yapar:

### A) HTTP Protokolünün Görevi ve Sınırı (Port 8000)
* **Çalışma Mantığı:** HTTP (*HyperText Transfer Protocol*), klasik **İstek - Yanıt (Request - Response)** mantığıyla çalışır. Tarayıcı sunucudan bir dosya ister (`HTTP GET`), sunucu dosyayı gönderir (`200 OK`) ve iletişim o anda biter.
* **Neden Tek Başına Oyun İçin Yetmez?** HTTP'de **istemci bir istek göndermeden sunucu kendiliğinden istemciye veri gönderemez!** Örneğin 3 kişilik oyunda Ahmet bir tahmin yaptığında veya Host oyunu başlattığında, diğer iki oyuncu hiçbir tuşa basmasa bile sunucunun onların ekranına anında bildirim göndermesi gerekir. Klasik HTTP bunu doğrudan yapamaz.
* **Projemizdeki Rolü:** `server.py` içindeki HTTP sunucumuz (**Port 8000**), sadece oyuncu tarayıcıya `http://localhost:8000` (veya `http://<sunucu_ip>:8000`) yazdığı ilk anda `web/` klasöründeki `index.html`, `style.css` ve `client.js` dosyalarını tarayıcıya teslim eder. Sayfa yüklendikten sonra HTTP sunucusunun görevi tamamlanır.

### B) WebSocket Protokolünün Görevi (Port 8765)
* **Çalışma Mantığı:** WebSocket (`ws://`), istemci (tarayıcı) ile sunucu arasında tek bir TCP bağlantısı üzerinden kurulan, **oyun bitene kadar hiç kapanmayan ve tam çift yönlü (Full-Duplex)** veri akışı sağlayan bir uygulama katmanı protokolüdür.
* **Projemizdeki Rolü:** Tarayıcıya yüklenen `client.js` dosyası, `server.py` içindeki WebSocket sunucumuza (**Port 8765**) bağlanır. Bu hat açıldıktan sonra hem oyuncular istedikleri an tahmin gönderebilir (`ws.send`), hem de sunucu istediği an tüm oyuncuların ekranına canlı durum paketleri itebilir (`await ws.send`).

---

## 2. BÖLÜM: TARAYICI — İSTEMCİ — SUNUCU ARASINDAKİ ADIM ADIM AĞ AKIŞI

1 Sunucu (`server.py`) ve 3 İstemci (3 farklı tarayıcı) ile oyun oynanırken arka planda gerçekleşen iletişim 4 aşamadan oluşur:

```text
TARAYICI (JavaScript Client)                          PYTHON SUNUCU (server.py)
----------------------------                          -------------------------
[AŞAMA 1: Sayfa Yükleme - HTTP Port 8000]
1. Tarayıcıya http://<sunucu_ip>:8000 yazılır
   -------- HTTP GET / (index.html, style.css, client.js) -------> [ThreadingHTTPServer :8000]
   <------- HTTP/1.1 200 OK (Web arayüzü dosyaları) --------------

[AŞAMA 2: WebSocket El Sıkışması - Port 8765]
2. Oyuncu adını girip "Lobiye Katıl" butonuna basar (new WebSocket)
   -------- HTTP GET / (Upgrade: websocket, Connection: Upgrade) -> [WebSocket Server :8765]
   <------- HTTP/1.1 101 Switching Protocols ---------------------- (Kalıcı Çift Yönlü Hat Açıldı!)

[AŞAMA 3: Canlı Oyun İletişimi - Açık WebSocket Tünelinden JSON Paketleri]
3. Lobi ve Tur Başlangıcı:
   ======== {"type": "JOIN", "name": "Oyuncu1"} ==================>
   <======= {"type": "LOBBY_UPDATE", "is_host": true, ...} ======== (3 oyuncuya da gider)
   ======== {"type": "START"} (Sadece Host gönderebilir) =========>
   <======= {"type": "GAME_START", "round_num": 1, ...} =========== (3 oyuncuya aynı anda gider)

4. Tahmin ve Rakiplere Canlı Yayın:
   ======== {"type": "GUESS", "guess": "4829"} ===================> (Oyuncu1 tahmin yapar)
   <======= {"type": "FEEDBACK", "guess": "4829", "plus": 2, ...} = (Sadece Oyuncu1'e gider)
   <======= {"type": "BROADCAST", "player": "Oyuncu1", "plus": 2} = (Sadece Oyuncu2 ve Oyuncu3'e gider!)
```

### Aşama 1: HTTP ile Web Arayüzünün İndirilmesi
Oyuncu tarayıcısını açıp sunucunun adresine girdiğinde tarayıcı `Port 8000`'e `HTTP GET` istekleri atar. Python'daki `ThreadingHTTPServer`, 3 oyuncu aynı anda girse bile birbirini bekletmeden `index.html` (ekran iskeleti), `style.css` (görsel tasarım) ve `client.js` (istemci mantığı) dosyalarını tarayıcılara indirir.

### Aşama 2: WebSocket Bağlantısının Kurulması (HTTP Upgrade El Sıkışması)
Tarayıcılar güvenlik nedeniyle işletim sistemindeki gibi ham TCP soketi açamazlar; WebSocket kullanırlar. Oyuncu adını yazıp **"Lobiye Katıl"** dediğinde `client.js` içindeki `new WebSocket("ws://<sunucu_ip>:8765")` satırı çalışır:
1. **HTTP Upgrade İsteği:** WebSocket bağlantısı önce standart bir **HTTP `GET`** isteği olarak başlar! Tarayıcı başlığa `Connection: Upgrade` ve `Upgrade: websocket` ekleyerek *"Mevcut HTTP bağlantımızı WebSocket protokolüne yükseltelim"* der.
2. **`101 Switching Protocols` Yanıtı:** Python WebSocket sunucumuz bu isteği kabul eder ve `HTTP/1.1 101 Switching Protocols` yanıtını döndürür. Bu andan itibaren HTTP kuralları biter; aynı TCP hattı açık kalarak tam çift yönlü WebSocket kanalına dönüşür.

### Aşama 3: 1 Sunucu ve 3 İstemci Arasındaki JSON Paket Akışı
Bağlantı açıldıktan sonra istemciler ve sunucu JSON formatındaki mesajlarla haberleşir:

1. **`JOIN` ve `LOBBY_UPDATE` (Lobi ve Host Seçimi):**
   * Tarayıcı bağlanır bağlanmaz `ws.onopen` içinde `{"type": "JOIN", "name": "..."}` paketini gönderir.
   * Sunucu lobiye **ilk katılan oyuncuyu otomatik olarak `Host` (Oda Yöneticisi)** seçer (`self.host_ws`).
   * Her yeni oyuncu katıldığında tüm bağlı tarayıcılara `LOBBY_UPDATE` paketi gönderilir. Host olan oyuncunun ekranında **"Oyunu Başlat"** butonu aktif olurken, diğer 2 oyuncunun ekranında *"Oda yöneticisinin oyunu başlatması bekleniyor..."* mesajı gösterilir.
2. **`START` ve `GAME_START` (Turun Başlatılması):**
   * Host **"Oyunu Başlat"** butonuna bastığında sunucuya `{"type": "START"}` gider.
   * Sunucu gönderenin gerçekten Host olup olmadığını (`ws == self.host_ws`) kontrol eder, 4 basamaklı (rakamları birbirinden farklı, 0 ile başlamayan) gizli sayıyı üretir ve 3 oyuncuya birden `GAME_START` paketini yayınlar.
3. **`GUESS`, `FEEDBACK` ve `BROADCAST` (Tahmin ve Rakip Bildirimi):**
   * Herhangi bir oyuncu 4 basamaklı tahmin gönderdiğinde (`GUESS`), sunucu gizli sayıyla karşılaştırıp **`+`** (rakam ve yeri doğru) ile **`-`** (rakam doğru ama yeri yanlış) değerlerini hesaplar.
   * **Tahmini yapan oyuncuya `FEEDBACK` paketi** gönderilir (kendi tahmin ettiği sayı ve aldığı `+`/`-` sol sütuna eklenir).
   * **Diğer 2 rakibe ise `BROADCAST` paketi** gönderilir. Güvenlik gereği `BROADCAST` paketinin içinde rakibin hangi sayıyı yazdığı **bulunmaz**; sadece kaçıncı hakkını kullandığı ve kaç `+`/`-` aldığı yer alır. Böylece rakipler sağ sütunda birbirlerinin anlık ilerleyişini kopya çekemeden canlı takip eder.
4. **`ROUND_END` ve `GAME_OVER` (Puanlama ve Şampiyonluk):**
   * Oyuncuların **üçü de** sayıyı bulduğunda veya 10 tahmin hakkını doldurduğunda tur biter.
   * Puanlama `(11 - tahmin_sayısı) * 100` formülüyle hesaplanır (1. tahminde bilen 1000 puan, 10. tahminde bilen 100 puan, bulamayan 0 puan).
   * Sunucu gizli sayıyı ve sıralı puan tablosunu `ROUND_END` paketiyle 3 ekrana birden gönderir. Host isterse **"Yeni Tur Başlat"** (`START`) ile turlara devam eder, isterse **"Oyunu Bitir"** (`END`) ile `GAME_OVER` paketini tetikleyip genel şampiyonu ilan eder.

### Aşama 4: Bağlantı Kopması ve Otomatik Host Devri
Oyunculardan biri tarayıcı sekmesini kapatırsa WebSocket kapanış sinyali üretir ve sunucudaki `disconnect_client` fonksiyonu çalışır. Oyuncu listeden silinir; eğer ayrılan kişi **Host** ise oda kilitlenmesin diye Host yetkisi içeride kalan sıradaki oyuncuya otomatik olarak devredilir.

---

## 3. BÖLÜM: İLK ÖDEV (HAM TCP SOKET) İLE YENİ ÖDEV (HTTP + WEBSOCKET) KARŞILAŞTIRMASI

Savunmada *"İlk yaptığınız TCP soketli oyundan teknik olarak neler değişti, neler aynı kaldı?"* sorusunun tam karşılığı aşağıdaki tablodur:

| Özellik | İlk Ödev (`01_tcp_multiplayer_game`) | Yeni Ödev (`04_websocket_mastermind_game`) |
| :--- | :--- | :--- |
| **Oyun Kuralları ve Puanlama** | `game_logic.py` (4 basamak, `+`/`-`, 10 hak) | **Birebir aynı** `game_logic.py` korundu. |
| **Uygulama Mesaj Tipleri** | JSON (`JOIN`, `START`, `GUESS`, `FEEDBACK`, `BROADCAST`, `ROUND_END`, `END`, `GAME_OVER`) | **Birebir aynı** JSON mesaj tipleri korundu. |
| **İstemci (Client) Ortamı** | Terminalde çalışan Python `client.py` ve `ui.py` | Tarayıcıda çalışan HTML/CSS ve JavaScript (`client.js`) |
| **Neden WebSocket Gerekti?** | Python terminal istemcisi doğrudan işletim sistemi TCP soketi açabiliyordu. | Web tarayıcıları güvenlik nedeniyle ham TCP soketi açamaz; sadece HTTP ve WebSocket kullanabilir. |
| **Mesaj Bölme (Framing)** | TCP kesintisiz bayt akışı (stream) olduğu için paketler yapışmasın diye sonuna `\n` ekleyip `buffer` ile bölüyorduk. | WebSocket mesaj/çerçeve (frame) tabanlıdır; her `ws.send()` paketi karşıya tek parça mesaj olarak ulaşır (`buffer` gerekmez). |
| **Sunucu Eşzamanlılığı** | Her oyuncu için ayrı bir `threading.Thread` ve `threading.Lock()` kullanılıyordu. | Python `asyncio` (`async` / `await`) yapısı ile tek iş parçacığında asenkron olarak tüm oyuncular yönetilir. |

---

## 4. BÖLÜM: KOD DOSYALARININ GÖREVLERİ

Proje klasörümüz (`04_websocket_mastermind_game/`) 4 temel parçadan oluşur:

1. **`game_logic.py`:** Ağdan bağımsız saf oyun kurallarını içerir (`generate_secret_number`, `validate_guess`, `evaluate_guess`, `calculate_score`).
2. **`server.py`:** Terminalde çalıştırılan Python sunucusudur.
   * `start_http_server()`: Arka plan thread'inde `ThreadingHTTPServer` (`Port 8000`) başlatarak `web/` klasörünü tarayıcılara sunar.
   * `MastermindWebSocketServer`: `websockets.serve` (`Port 8765`) üzerinde çalışan ana oyun sınıfıdır. Bağlı istemcileri `self.clients` sözlüğünde tutar, mesajları işler ve `broadcast_packet` ile tüm oyunculara yayın yapar.
3. **`web/index.html` ve `web/style.css`:** Tarayıcıdaki 4 ekranı (Giriş, Lobi, Çift Sütunlu Oyun Ekranı ve Skor Tablosu) barındıran kullanıcı arayüzüdür.
4. **`web/client.js`:** Tarayıcı tarafındaki ağ ve arayüz kontrolcüsüdür. `window.location.hostname` üzerinden sunucu IP'sini otomatik algılar, `new WebSocket(...)` ile bağlanır, gelen JSON paketlerine göre ekranı anlık günceller.

---

## 5. BÖLÜM: 1 SUNUCU VE 3 İSTEMCİ İLE ÇALIŞTIRMA KILAVUZU

### 1. Sunucu Bilgisayarda Yapılacaklar:
```bash
pip install websockets
cd 04_websocket_mastermind_game
python3 server.py
```
*(Not: Sunucu Linux bir bilgisayarda çalışıyorsa ve diğer oyuncular farklı bilgisayarlardan/telefonlardan bağlanacaksa güvenlik duvarından portlara izin vermek için bir defaya mahsus `sudo ufw allow 8000/tcp && sudo ufw allow 8765/tcp` komutu çalıştırılır).*

### 2. İstemci (Oyuncu) Cihazlarda Yapılacaklar:
* **Tek Bilgisayarda Test:** Tarayıcıda 3 ayrı sekme açılıp üçünde de `http://localhost:8000` adresine girilir.
* **Farklı Bilgisayar veya Telefonlarla Test (Aynı Wi-Fi / Hotspot Ağında):** Sunucu terminalinde yazan yerel ağ adresine (örneğin `http://192.168.43.10:8000`) 3 farklı cihazın tarayıcısından girilir. İlk katılan oyuncu **Host** olur ve 3 oyuncu da lobide göründüğünde oyunu başlatır.
