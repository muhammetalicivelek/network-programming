# client.py
import socket
import threading
import sys
import json
import time
from game_logic import validate_guess
from protocol import (
    send_packet, create_packet,
    MSG_JOIN, MSG_START, MSG_END, MSG_GUESS, MSG_LOBBY_UPDATE,
    MSG_GAME_START, MSG_FEEDBACK, MSG_BROADCAST, MSG_ROUND_END, MSG_GAME_OVER
)
from ui import render_header, render_lobby, render_game_screen, render_scoreboard, GREEN, RED, YELLOW, RESET, BOLD, GRAY

class GameClient:
    def __init__(self, name: str, host: str, port: int):
        self.name = name
        self.host = host
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.state = "LOBBY"
        self.is_host = False
        self.round_num = 1
        self.my_round_finished = False
        self.attempts = 0
        self.max_attempts = 10
        self.my_history = []
        self.rivals_history = []
        self.lock = threading.Lock()
        self.running = True

    def start(self):
        try:
            self.sock.settimeout(4.0)
            self.sock.connect((self.host, self.port))
            self.sock.settimeout(None)
        except Exception as e:
            print(f"\n{RED}[HATA] Sunucuya bağlanamadı ({self.host}:{self.port})! Hata: {e}{RESET}")
            time.sleep(2)
            return

        send_packet(self.sock, create_packet(MSG_JOIN, name=self.name))
        
        listener_thread = threading.Thread(target=self.listen_server, daemon=True)
        listener_thread.start()

        while self.running and self.state != "GAME_OVER":
            try:
                line = sys.stdin.readline()
                if not line:
                    break
                cmd = line.strip()
            except Exception:
                break

            with self.lock:
                current_state = self.state
                is_host = self.is_host
                finished = self.my_round_finished

            if not cmd:
                continue

            # Lobideyken veya yeni tur beklemesindeyken 'cikis' yazarak ayrılma seçeneği
            if cmd.lower() in ("cikis", "çıkış", "exit"):
                print(f"\n{YELLOW}Oyundan ayrılıyorsunuz...{RESET}")
                self.running = False
                try:
                    self.sock.close()
                except Exception:
                    pass
                sys.exit(0)

            if current_state in ("LOBBY", "STARTING"):
                if is_host and cmd.lower() == "baslat":
                    send_packet(self.sock, create_packet(MSG_START))

            elif current_state == "PLAYING":
                if finished:
                    continue

                valid, err_msg = validate_guess(cmd)
                if not valid:
                    print(f" {RED}[HATA] {err_msg}{RESET}")
                    time.sleep(1.0)
                    with self.lock:
                        if self.state == "PLAYING" and not self.my_round_finished:
                            render_game_screen(self.name, self.round_num, self.max_attempts - self.attempts,
                                               self.my_history, self.rivals_history, show_prompt=True)
                    continue

                send_packet(self.sock, create_packet(MSG_GUESS, guess=cmd))

            elif current_state == "ROUND_END":
                if is_host:
                    if cmd.lower() == "baslat":
                        send_packet(self.sock, create_packet(MSG_START))
                    elif cmd.lower() == "bitir":
                        send_packet(self.sock, create_packet(MSG_END))

    def listen_server(self):
        buffer = ""
        while self.running:
            try:
                data = self.sock.recv(2048)
                if not data:
                    self.running = False
                    break
                buffer += data.decode("utf-8", errors="ignore")
                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        packet = json.loads(line)
                        self.handle_message(packet)
                    except Exception:
                        pass
            except Exception:
                self.running = False
                break

    def handle_message(self, packet: dict):
        msg_type = packet.get("type")

        if msg_type == MSG_LOBBY_UPDATE:
            with self.lock:
                self.is_host = packet.get("is_host", False)
                self.state = "LOBBY"
                render_lobby(packet["players"], packet["host_name"], self.is_host)

        elif msg_type == MSG_GAME_START:
            with self.lock:
                self.round_num = packet.get("round_num", 1)
                self.attempts = 0
                self.my_round_finished = False
                self.my_history.clear()
                self.rivals_history.clear()
                self.state = "PLAYING"
                render_game_screen(self.name, self.round_num, self.max_attempts,
                                    self.my_history, self.rivals_history, show_prompt=True)

        elif msg_type == MSG_FEEDBACK:
            with self.lock:
                self.attempts = packet["attempt"]
                self.my_history.append({
                    "attempt": packet["attempt"],
                    "guess": packet["guess"],
                    "plus": packet["plus"],
                    "minus": packet["minus"]
                })

                rem = self.max_attempts - self.attempts
                if packet.get("found"):
                    self.my_round_finished = True
                    render_game_screen(self.name, self.round_num, rem, self.my_history, self.rivals_history,
                                        show_prompt=False,
                                        status_msg=f"{GREEN}{BOLD}TEBRİKLER! Sayıyı buldunuz! Diğer oyuncular bekleniyor...{RESET}")
                elif packet.get("eliminated"):
                    self.my_round_finished = True
                    render_game_screen(self.name, self.round_num, rem, self.my_history, self.rivals_history,
                                        show_prompt=False,
                                        status_msg=f"{RED}{BOLD}10 hakkınız doldu, elendiniz! Diğer oyuncular bekleniyor...{RESET}")
                else:
                    render_game_screen(self.name, self.round_num, rem, self.my_history, self.rivals_history,
                                        show_prompt=True)

        elif msg_type == MSG_BROADCAST:
            with self.lock:
                self.rivals_history.append({
                    "player": packet["player"],
                    "attempt": packet["attempt"],
                    "plus": packet["plus"],
                    "minus": packet["minus"]
                })
                rem = self.max_attempts - self.attempts

                if not self.my_round_finished:
                    render_game_screen(self.name, self.round_num, rem, self.my_history, self.rivals_history,
                                        show_prompt=True)
                else:
                    render_game_screen(self.name, self.round_num, rem, self.my_history, self.rivals_history,
                                        show_prompt=False,
                                        status_msg=f"{YELLOW}Sizin tur bitti. Diğer oyuncuların tahminleri bekleniyor...{RESET}")

        elif msg_type == MSG_ROUND_END:
            with self.lock:
                self.state = "ROUND_END"
                render_scoreboard(packet["scoreboard"], packet["secret"], packet["round_num"], is_final=False)
                if self.is_host:
                    print(f"\n {YELLOW}[HOST KONTROLÜ]{RESET} Yeni tur için '{GREEN}baslat{RESET}', oyunu bitirmek için '{RED}bitir{RESET}' yazın:")
                    print(f" Komutunuz: ", end="", flush=True)
                else:
                    print(f" {GRAY}Oda yöneticisinin (Host) yeni turu başlatması veya oyunu bitirmesi bekleniyor... (Çıkmak için '{RED}cikis{RESET}{GRAY}' yazabilirsiniz){RESET}")
                    print(f" Komutunuz: ", end="", flush=True)

        elif msg_type == MSG_GAME_OVER:
            with self.lock:
                self.state = "GAME_OVER"
                render_scoreboard(packet["scoreboard"], "", packet["round_num"], is_final=True)
                print(f" {BOLD}Oyun sona erdi! Çıkmak için Enter'a basın...{RESET}")

def main():
    render_header()
    name = input(" Lütfen Kullanıcı Adı Girin: ").strip()
    if not name:
        name = "Oyuncu"

    ip = input(" Sunucu IP [Varsayılan: 127.0.0.1]: ").strip() or "127.0.0.1"
    port_str = input(" Sunucu Port [Varsayılan: 5555]: ").strip() or "5555"

    client = GameClient(name, ip, int(port_str))
    client.start()
    input("\nÇıkmak için Enter'a basın...")
    sys.exit(0)

if __name__ == "__main__":
    main()