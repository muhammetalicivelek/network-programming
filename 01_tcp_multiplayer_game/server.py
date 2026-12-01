# server.py
import socket
import threading
import datetime
import json
from game_logic import generate_secret_number, evaluate_guess, calculate_score
from protocol import (
    send_packet, create_packet,
    MSG_JOIN, MSG_START, MSG_END, MSG_GUESS, MSG_LOBBY_UPDATE,
    MSG_GAME_START, MSG_FEEDBACK, MSG_BROADCAST, MSG_ROUND_END, MSG_GAME_OVER
)

HOST = "0.0.0.0"
PORT = 5555

def log(tag: str, msg: str):
    time_str = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"[{time_str}] [{tag}] {msg}")

class GameServer:
    def __init__(self):
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.clients = {}  # sock: {"name": str, ...}
        self.host_sock = None
        self.game_started = False
        self.round_num = 0
        self.secret_number = ""
        self.lock = threading.Lock()

    def start(self):
        self.server_socket.bind((HOST, PORT))
        self.server_socket.listen()
        log("SİSTEM", f"Sunucu {HOST}:{PORT} üzerinde başlatıldı. Bağlantılar bekleniyor...")

        while True:
            client_sock, addr = self.server_socket.accept()
            threading.Thread(target=self.handle_client, args=(client_sock, addr), daemon=True).start()

    def broadcast_packet(self, packet: dict, exclude_sock=None):
        with self.lock:
            target_socks = [s for s in self.clients.keys() if s != exclude_sock]
        for sock in target_socks:
            try:
                send_packet(sock, packet)
            except Exception:
                pass

    def send_lobby_update(self):
        with self.lock:
            player_names = [p["name"] for p in self.clients.values()]
            host_name = self.clients[self.host_sock]["name"] if (self.host_sock and self.host_sock in self.clients) else ""
            client_items = list(self.clients.items())

        for sock, _ in client_items:
            packet = create_packet(
                MSG_LOBBY_UPDATE,
                players=player_names,
                host_name=host_name,
                is_host=(sock == self.host_sock)
            )
            try:
                send_packet(sock, packet)
            except Exception:
                pass

    def check_round_over(self):
        round_end_packet = None
        with self.lock:
            if not self.game_started:
                return

            all_done = all(p["finished"] for p in self.clients.values())
            if all_done and len(self.clients) > 0:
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
                        "total_score": p["total_score"]
                    })
                
                scoreboard.sort(key=lambda x: (-x["total_score"], -x["round_score"], x["attempts"]))
                self.game_started = False
                round_end_packet = create_packet(
                    MSG_ROUND_END,
                    scoreboard=scoreboard,
                    secret=self.secret_number,
                    round_num=self.round_num
                )

        if round_end_packet:
            self.broadcast_packet(round_end_packet)

    def start_new_round(self):
        with self.lock:
            self.round_num += 1
            self.secret_number = generate_secret_number()
            self.game_started = True
            for p in self.clients.values():
                p["attempts"] = 0
                p["found"] = False
                p["finished"] = False
                p["round_score"] = 0

            log("OYUN", f"--- {self.round_num}. TUR BAŞLADI --- Gizli Sayı: [{self.secret_number}]")
            game_start_packet = create_packet(MSG_GAME_START, round_num=self.round_num)

        self.broadcast_packet(game_start_packet)

    def handle_client(self, client_sock: socket.socket, addr):
        log("BAĞLANTI", f"Yeni bağlantı: {addr}")
        buffer = ""
        try:
            while True:
                data = client_sock.recv(2048)
                if not data:
                    break
                buffer += data.decode("utf-8", errors="ignore")
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    line = line.strip()
                    if not line:
                        continue
                    self.process_message(client_sock, addr, line)
        except Exception:
            pass
        finally:
            self.disconnect_client(client_sock, addr)

    def process_message(self, client_sock: socket.socket, addr, raw_line: str):
        log("GELEN MESAJ", f"{addr} -> {raw_line}")
        try:
            packet = json.loads(raw_line)
        except Exception:
            return

        msg_type = packet.get("type")

        if msg_type == MSG_JOIN:
            name = packet.get("name", f"Player_{addr[1]}")
            with self.lock:
                if self.host_sock is None:
                    self.host_sock = client_sock
                self.clients[client_sock] = {
                    "name": name,
                    "attempts": 0,
                    "found": False,
                    "finished": False,
                    "round_score": 0,
                    "total_score": 0
                }
            log("LOBİ", f"'{name}' oyuna katıldı.")
            self.send_lobby_update()

        elif msg_type == MSG_START:
            # Sadece host başlatabilir; tur devam etmiyorken başlar
            if client_sock == self.host_sock and not self.game_started:
                self.start_new_round()

        elif msg_type == MSG_END:
            if client_sock == self.host_sock:
                log("SİSTEM", f"Host oyunu sonlandırdı. Toplam {self.round_num} tur oynandı.")
                with self.lock:
                    scoreboard = [
                        {
                            "player": p["name"],
                            "found": p["found"],
                            "attempts": p["attempts"],
                            "round_score": p["round_score"],
                            "total_score": p["total_score"]
                        }
                        for p in self.clients.values()
                    ]
                    scoreboard.sort(key=lambda x: -x["total_score"])
                    self.game_started = False
                self.broadcast_packet(create_packet(
                    MSG_GAME_OVER,
                    scoreboard=scoreboard,
                    round_num=self.round_num
                ))

        elif msg_type == MSG_GUESS:
            with self.lock:
                if not self.game_started:
                    return
                player_data = self.clients.get(client_sock)
                if not player_data or player_data["finished"]:
                    return

                guess = packet.get("guess", "")
                player_data["attempts"] += 1
                att_count = player_data["attempts"]
                secret = self.secret_number

            plus, minus = evaluate_guess(secret, guess)
            found = (plus == 4)
            eliminated = (att_count >= 10 and not found)

            with self.lock:
                if found:
                    player_data["found"] = True
                    player_data["finished"] = True
                    log("KAZANAN", f"'{player_data['name']}' sayıyı {att_count}. tahminde buldu!")
                elif eliminated:
                    player_data["finished"] = True
                    log("ELENDİ", f"'{player_data['name']}' 10 hakkı doldurdu ve elendi.")

            send_packet(client_sock, create_packet(
                MSG_FEEDBACK,
                guess=guess,
                plus=plus,
                minus=minus,
                attempt=att_count,
                found=found,
                eliminated=eliminated
            ))

            self.broadcast_packet(
                create_packet(
                    MSG_BROADCAST,
                    player=player_data["name"],
                    attempt=att_count,
                    plus=plus,
                    minus=minus,
                    found=found,
                    eliminated=eliminated
                ),
                exclude_sock=client_sock
            )

            self.check_round_over()

    def disconnect_client(self, client_sock: socket.socket, addr):
        with self.lock:
            player = self.clients.pop(client_sock, None)
            if player:
                log("AYRILDI", f"'{player['name']}' ({addr}) ayrıldı.")
            if client_sock == self.host_sock:
                self.host_sock = next(iter(self.clients)) if self.clients else None
                if self.host_sock:
                    log("HOST DEĞİŞTİ", f"Yeni Host: {self.clients[self.host_sock]['name']}")

        try:
            client_sock.close()
        except Exception:
            pass

        if not self.game_started:
            self.send_lobby_update()
        else:
            self.check_round_over()

if __name__ == "__main__":
    server = GameServer()
    server.start()