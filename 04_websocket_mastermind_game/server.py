#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
server.py — HTTP + WebSocket Çok Oyunculu Mastermind (Sayı Tahmin) Sunucusu
===========================================================================
Bu sunucu terminalde çalışır ve iki protokolü birlikte yönetir:
1) HTTP Sunucusu (Port 8000 - http.server):
   Oyuncular tarayıcıdan http://localhost:8000 adresine girdiğinde
   web arayüzü dosyalarını (index.html, style.css, client.js) HTTP GET ile sunar.
2) WebSocket Sunucusu (Port 8765 - websockets):
   Tarayıcıdaki JavaScript istemcileriyle kalıcı, tam çift yönlü (full-duplex)
   bağlantı kurarak gerçek zamanlı oyun paketlerini (JSON) yönetir.
"""

import os
import json
import socket
import asyncio
import datetime
import threading
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

import websockets

from game_logic import (
    generate_secret_number,
    validate_guess,
    evaluate_guess,
    calculate_score,
)

# Sunucu Port Ayarları
HOST = "0.0.0.0"
HTTP_PORT = 8000
WS_PORT = 8765

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")

# Uygulama Katmanı JSON Mesaj Tipleri
MSG_JOIN = "JOIN"
MSG_START = "START"
MSG_END = "END"
MSG_GUESS = "GUESS"
MSG_LOBBY_UPDATE = "LOBBY_UPDATE"
MSG_GAME_START = "GAME_START"
MSG_FEEDBACK = "FEEDBACK"
MSG_BROADCAST = "BROADCAST"
MSG_ROUND_END = "ROUND_END"
MSG_GAME_OVER = "GAME_OVER"
MSG_ERROR = "ERROR"


def log(tag: str, msg: str):
    """Terminal ekranına saat damgalı sunucu logu yazar."""
    time_str = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"[{time_str}] [{tag}] {msg}", flush=True)


def get_local_ip() -> str:
    """
    Sadece sunucu açılırken ekrana bilgisayarın yerel Wi-Fi IP adresini yazdırmak için
    işletim sisteminin yönlendirme tablosunu sorgular (ağa gerçek paket göndermez).
    Not: Oyunun tüm HTTP (8000) ve WebSocket (8765) iletişimi %100 TCP üzerinden çalışır!
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


# ==============================================================================
# 1. BÖLÜM: HTTP SUNUCUSU (Web Sayfası Dosyalarını Tarayıcıya Sunar)
# ==============================================================================

class QuietHTTPHandler(SimpleHTTPRequestHandler):
    """web/ klasöründeki HTML, CSS ve JS dosyalarını sunan HTTP işleyicisi."""

    def log_message(self, format, *args):
        log("HTTP", f"{self.address_string()} -> {format % args}")


def start_http_server():
    """Arka plan thread'inde çok istemcili HTTP sunucusunu (Port 8000) çalıştırır."""
    handler = partial(QuietHTTPHandler, directory=WEB_DIR)
    # Not: ThreadingHTTPServer doğrudan socketserver.TCPServer sınıfından miras alır (SOCK_STREAM / TCP)
    httpd = ThreadingHTTPServer((HOST, HTTP_PORT), handler)
    log("HTTP SOKET", f"Port {HTTP_PORT} açıldı -> Alt Soket Tipi: {httpd.socket.type.name} (TCP)")
    httpd.serve_forever()


# ==============================================================================
# 2. BÖLÜM: WEBSOCKET OYUN SUNUCUSU (Gerçek Zamanlı Çok Oyunculu İletişim)
# ==============================================================================

class MastermindWebSocketServer:
    def __init__(self):
        # Bağlı istemciler: { websocket_nesnesi: {"name": str, "attempts": int, ...} }
        self.clients = {}
        self.host_ws = None
        self.game_started = False
        self.round_num = 0
        self.secret_number = ""

    async def send_packet(self, ws, msg_type: str, **kwargs):
        """Tek bir WebSocket istemcisine JSON paketi gönderir."""
        packet = {"type": msg_type, **kwargs}
        try:
            await ws.send(json.dumps(packet, ensure_ascii=False))
        except Exception:
            pass

    async def broadcast_packet(self, msg_type: str, exclude_ws=None, **kwargs):
        """Belirtilen istemci hariç bağlı tüm oyunculara JSON paketi yayınlar."""
        packet = {"type": msg_type, **kwargs}
        raw_json = json.dumps(packet, ensure_ascii=False)
        for client_ws in list(self.clients.keys()):
            if client_ws != exclude_ws:
                try:
                    await client_ws.send(raw_json)
                except Exception:
                    pass

    async def send_lobby_update(self):
        """Lobideki güncel oyuncu listesini ve kimin Host olduğunu herkese bildirir."""
        player_names = [p["name"] for p in self.clients.values()]
        host_name = self.clients[self.host_ws]["name"] if (self.host_ws in self.clients) else ""

        for client_ws, p_info in list(self.clients.items()):
            await self.send_packet(
                client_ws,
                MSG_LOBBY_UPDATE,
                players=player_names,
                host_name=host_name,
                is_host=(client_ws == self.host_ws),
                assigned_name=p_info["name"],
            )

    async def start_new_round(self):
        """Yeni tur başlatır, 4 basamaklı gizli sayıyı üretir ve tüm oyunculara bildirir."""
        self.round_num += 1
        self.secret_number = generate_secret_number()
        self.game_started = True
        player_names = [p["name"] for p in self.clients.values()]

        for p in self.clients.values():
            p["attempts"] = 0
            p["found"] = False
            p["finished"] = False
            p["round_score"] = 0

        log("OYUN", f"--- {self.round_num}. TUR BAŞLADI ({len(player_names)} Oyuncu) --- Gizli Sayı: [{self.secret_number}]")
        await self.broadcast_packet(MSG_GAME_START, round_num=self.round_num, players=player_names)

    async def check_round_over(self):
        """Tüm oyuncular sayıyı bulduysa veya 10 hakkını doldurduysa turu bitirir."""
        if not self.game_started or not self.clients:
            return

        all_done = all(p["finished"] for p in self.clients.values())
        if not all_done:
            return

        log("SİSTEM", f"{self.round_num}. Tur tamamlandı! Gizli sayı: {self.secret_number}")
        scoreboard = []
        for p in self.clients.values():
            r_score = calculate_score(p["attempts"], p["found"])
            p["round_score"] = r_score
            p["total_score"] += r_score
            scoreboard.append({
                "player": p["name"],
                "found": p["found"],
                "attempts": p["attempts"],
                "round_score": p["round_score"],
                "total_score": p["total_score"],
            })

        scoreboard.sort(key=lambda x: (-x["total_score"], -x["round_score"], x["attempts"]))
        self.game_started = False
        host_name = self.clients[self.host_ws]["name"] if (self.host_ws in self.clients) else ""

        for client_ws in list(self.clients.keys()):
            await self.send_packet(
                client_ws,
                MSG_ROUND_END,
                scoreboard=scoreboard,
                secret=self.secret_number,
                round_num=self.round_num,
                is_host=(client_ws == self.host_ws),
                host_name=host_name,
            )

    async def handle_client(self, ws):
        """Bağlanan her WebSocket istemcisinin mesaj döngüsünü asenkron yönetir."""
        addr = ws.remote_address
        # WebSocket nesnesinin altındaki gerçek işletim sistemi soketini al (SOCK_STREAM = TCP kanıtı)
        raw_sock = ws.transport.get_extra_info("socket")
        sock_type = raw_sock.type.name if raw_sock else "SOCK_STREAM"
        log("WS BAĞLANTI", f"Yeni tarayıcı bağlandı: {addr} | Alt Soket Tipi: {sock_type} (TCP)")

        try:
            # WebSocket mesaj tabanlıdır; TCP'deki gibi '\n' ile buffer bölmeye gerek yoktur!
            async for raw_message in ws:
                await self.process_message(ws, addr, raw_message)
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            await self.disconnect_client(ws, addr)

    async def process_message(self, ws, addr, raw_message: str):
        """Tarayıcıdan (JavaScript) gelen JSON paketini türüne göre işler."""
        log("WS MESAJ", f"{addr} -> {raw_message}")
        try:
            packet = json.loads(raw_message)
        except Exception:
            return

        msg_type = packet.get("type")

        # 1. Lobiye Katılma (JOIN)
        if msg_type == MSG_JOIN:
            raw_name = str(packet.get("name", "")).strip() or f"Oyuncu_{addr[1]}"
            # Aynı isimde oyuncu varsa sonuna numara ekle
            existing_names = {p["name"] for p in self.clients.values()}
            name = raw_name
            suffix = 2
            while name in existing_names:
                name = f"{raw_name}_{suffix}"
                suffix += 1

            if self.host_ws is None:
                self.host_ws = ws

            self.clients[ws] = {
                "name": name,
                "attempts": 0,
                "found": False,
                "finished": False,
                "round_score": 0,
                "total_score": 0,
            }
            log("LOBİ", f"'{name}' oyuna katıldı. (Toplam oyuncu: {len(self.clients)})")

            if self.game_started:
                # Oyun devam ederken katıldıysa doğrudan aktif tura dahil et
                await self.send_packet(ws, MSG_GAME_START, round_num=self.round_num, player_name=name)
            else:
                await self.send_lobby_update()

        # 2. Oyunu veya Yeni Turu Başlatma (START - Sadece Host)
        elif msg_type == MSG_START:
            if ws == self.host_ws and not self.game_started:
                await self.start_new_round()

        # 3. Oyunu Tamamen Sonlandırma ve Şampiyonu İlan Etme (END - Sadece Host)
        elif msg_type == MSG_END:
            if ws == self.host_ws:
                log("SİSTEM", f"Host oyunu sonlandırdı. Toplam {self.round_num} tur oynandı.")
                scoreboard = [
                    {
                        "player": p["name"],
                        "found": p["found"],
                        "attempts": p["attempts"],
                        "round_score": p["round_score"],
                        "total_score": p["total_score"],
                    }
                    for p in self.clients.values()
                ]
                scoreboard.sort(key=lambda x: -x["total_score"])
                self.game_started = False
                await self.broadcast_packet(
                    MSG_GAME_OVER,
                    scoreboard=scoreboard,
                    round_num=self.round_num,
                )

        # 4. Oyuncu Tahmini Değerlendirme (GUESS)
        elif msg_type == MSG_GUESS:
            if not self.game_started:
                return
            player_data = self.clients.get(ws)
            if not player_data or player_data["finished"]:
                return

            guess = str(packet.get("guess", "")).strip()
            valid, err_msg = validate_guess(guess)
            if not valid:
                await self.send_packet(ws, MSG_ERROR, message=err_msg)
                return

            player_data["attempts"] += 1
            att_count = player_data["attempts"]

            plus, minus = evaluate_guess(self.secret_number, guess)
            found = (plus == 4)
            eliminated = (att_count >= 10 and not found)

            if found:
                player_data["found"] = True
                player_data["finished"] = True
                log("KAZANAN", f"'{player_data['name']}' gizli sayıyı {att_count}. tahminde buldu!")
            elif eliminated:
                player_data["finished"] = True
                log("ELENDİ", f"'{player_data['name']}' 10 hakkını doldurdu ve elendi.")

            # Tahmini yapan oyuncuya kendi sonucunu (FEEDBACK) gönder
            await self.send_packet(
                ws,
                MSG_FEEDBACK,
                guess=guess,
                plus=plus,
                minus=minus,
                attempt=att_count,
                found=found,
                eliminated=eliminated,
            )

            # Diğer rakiplere (gizli tahmini göstermeden!) sadece + ve - durumunu yayınla (BROADCAST)
            await self.broadcast_packet(
                MSG_BROADCAST,
                exclude_ws=ws,
                player=player_data["name"],
                attempt=att_count,
                plus=plus,
                minus=minus,
                found=found,
                eliminated=eliminated,
            )

            await self.check_round_over()

    async def disconnect_client(self, ws, addr):
        """Tarayıcı sekmesi kapandığında oyuncuyu siler, gerekirse Host'u devreder."""
        player = self.clients.pop(ws, None)
        if player:
            log("AYRILDI", f"'{player['name']}' ({addr}) oyundan ayrıldı.")

        if ws == self.host_ws:
            self.host_ws = next(iter(self.clients)) if self.clients else None
            if self.host_ws:
                log("HOST DEĞİŞTİ", f"Yeni Oda Yöneticisi (Host): {self.clients[self.host_ws]['name']}")

        if not self.clients:
            self.game_started = False
            self.round_num = 0
        elif not self.game_started:
            await self.send_lobby_update()
        else:
            await self.check_round_over()


# ==============================================================================
# ANA BAŞLATICI (HTTP + WEBSOCKET SUNUCULARINI BİRLİKTE BAŞLATIR)
# ==============================================================================

async def main():
    # 1. HTTP Sunucusunu ayrı bir daemon thread içinde başlat
    http_thread = threading.Thread(target=start_http_server, daemon=True)
    http_thread.start()

    local_ip = get_local_ip()
    print("=" * 72)
    print("  ÇOK OYUNCULU MASTERMIND (SAYI TAHMİN) — HTTP & WEBSOCKET SUNUCUSU")
    print("=" * 72)
    print(f"  [HTTP Web Arayüzü - Bu Bilgisayar] : http://localhost:{HTTP_PORT}")
    print(f"  [HTTP Web Arayüzü - Yerel Ağ/WiFi] : http://{local_ip}:{HTTP_PORT}")
    print(f"  [WebSocket Oyun Sunucusu]          : ws://{local_ip}:{WS_PORT}")
    print("=" * 72)
    print("  Durdurmak için Ctrl+C tuşlarına basın.\n")

    # 2. WebSocket Sunucusunu başlat ve sonsuza kadar dinle
    game_server = MastermindWebSocketServer()
    async with websockets.serve(game_server.handle_client, HOST, WS_PORT):
        await asyncio.Future()  # Sonsuz bekleme


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[SİSTEM] Sunucu kapatıldı.")
