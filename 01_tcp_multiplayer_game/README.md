# Çok Oyunculu Sayı Tahmin Oyunu (Bulls & Cows — TCP İstemci-Sunucu)

Ağ programlama dersi kapsamında Python `socket` ve `threading` modülleriyle geliştirilmiş çok oyunculu terminal ağ oyunu.

## Özellikler

- **Çok İş Parçacıklı Sunucu (`server.py`):** Birden fazla oyuncunun aynı anda lobiye katılmasını, oda yöneticisinin (`Host`) oyunu başlatmasını ve turlar arası puan durumunun senkronize edilmesini sağlar.
- **Özel JSON Mesaj Protokolü (`protocol.py`):** `JOIN`, `LOBBY_UPDATE`, `GAME_START`, `GUESS`, `FEEDBACK`, `BROADCAST`, `ROUND_END` ve `GAME_OVER` paket tipleriyle durum yönetimi yapar.
- **Çift Sütunlu Terminal Arayüzü (`ui.py`):** Sol sütunda oyuncunun kendi tahmin geçmişini (`+` doğru basamak, `-` yanlış basamak), sağ sütunda ise rakiplerin anlık deneme durumunu canlı olarak gösterir.

## Çalıştırma

```bash
# 1. Sunucuyu başlatın:
python3 server.py

# 2. Her oyuncu için ayrı terminalde istemciyi başlatın:
python3 client.py
```
