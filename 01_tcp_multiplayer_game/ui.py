# ui.py
import os
import re

if os.name == "nt":
    os.system("")

RESET = "\033[0m"
BOLD = "\033[1m"
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
MAGENTA = "\033[95m"
GRAY = "\033[90m"

def visible_len(text: str) -> int:
    return len(re.sub(r'\033\[[0-9;]*m', '', text))

def pad_visible(text: str, width: int) -> str:
    v_len = visible_len(text)
    return text + (" " * (width - v_len)) if v_len < width else text

def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")

def render_header():
    clear_screen()
    width = 72
    print(f"{CYAN}{'='*width}{RESET}")
    print(f"{BOLD}{MAGENTA}{'SAYI TAHMİN OYUNU (BULLS & COWS)':^{width}}{RESET}")
    print(f"{CYAN}{'='*width}{RESET}\n")

def render_lobby(players: list, host_name: str, is_host: bool):
    render_header()
    print(f"{BOLD}[ OYUN LOBİSİ ]{RESET}")
    print(f"Bağlı Oyuncular ({len(players)}):")
    for i, p in enumerate(players, 1):
        role = f" {YELLOW}(Host){RESET}" if p == host_name else ""
        print(f"  {i}. {p}{role}")
    print("-" * 72)
    if is_host:
        print(f"{GREEN}Oyunu başlatmak için '{BOLD}baslat{RESET}{GREEN}', çıkmak için '{RED}{BOLD}cikis{RESET}{GREEN}' yazıp Enter'a basın.{RESET}")
        print(f"\nKomut: ", end="", flush=True)
    else:
        print(f"{GRAY}Oda yöneticisinin ({host_name}) oyunu başlatması bekleniyor... (Çıkmak için '{RED}cikis{RESET}{GRAY}' yazabilirsiniz){RESET}")
        print(f"\nKomut: ", end="", flush=True)
    print("-" * 72)

def render_game_screen(player_name: str, round_num: int, remaining_attempts: int,
                        my_history: list, rivals_history: list,
                        show_prompt: bool = False, status_msg: str = ""):
    render_header()
    balls = f"{GREEN}{'● ' * remaining_attempts}{GRAY}{'○ ' * (10 - remaining_attempts)}{RESET}"
    print(f" Oyuncu: {BOLD}{player_name:<12}{RESET} | {YELLOW}Tur: {round_num}{RESET} | Hak: [{balls.strip()}] ({remaining_attempts}/10)")
    
    total_width = 72
    col1_width = 33
    col2_width = 35
    print(f"{CYAN}{'='*total_width}{RESET}")
    header_left = pad_visible(f" {BOLD}SENİN GEÇMİŞİN{RESET}", col1_width)
    header_right = pad_visible(f" {BOLD}RAKİPLERDEN BİLDİRİMLER{RESET}", col2_width)
    print(f"{header_left}|{header_right}")
    
    sep_left = " " + ("-" * (col1_width - 1))
    sep_right = " " + ("-" * (col2_width - 1))
    print(f"{sep_left}|{sep_right}")

    max_lines = max(len(my_history), len(rivals_history), 10)
    for i in range(max_lines):
        if i < len(my_history):
            item = my_history[i]
            res = f"{GREEN}{item['plus']}+{RESET} {RED}{item['minus']}-{RESET}"
            left_text = f"  {item['attempt']:>2}. {item['guess']}  ->  [ {res} ]"
        else:
            left_text = ""

        if i < len(rivals_history):
            r_item = rivals_history[i]
            r_res = f"{GREEN}{r_item['plus']}+{RESET} {RED}{r_item['minus']}-{RESET}"
            p_name = f"[{r_item['player']}]"
            right_text = f"  {p_name:<10} {r_item['attempt']:>2}.:  [ {r_res} ]"
        else:
            right_text = ""

        print(f"{pad_visible(left_text, col1_width)}|{pad_visible(right_text, col2_width)}")

    print(f"{CYAN}{'='*total_width}{RESET}")

    if status_msg:
        print(f"\n {status_msg}")

    if show_prompt:
        print(f"\n {BOLD}Tahmininizi girin (4 basamak): {RESET}", end="", flush=True)
    else:
        print()

def render_scoreboard(scoreboard: list, secret_number: str, round_num: int, is_final: bool = False):
    total_w = 72
    print(f"\n{YELLOW}{'='*total_w}{RESET}")
    title = f"NİHAİ ŞAMPİYONLUK SKOR TABLOSU (TOPLAM {round_num} TUR)" if is_final else f"TUR {round_num} SONU SKOR TABLOSU"
    print(f"{BOLD}{YELLOW}{title:^{total_w}}{RESET}")
    print(f"{YELLOW}{'='*total_w}{RESET}")
    
    if is_final:
        print(f" {'Sıra':<5} {'Oyuncu':<18} {'Son Durum':<12} {'Toplam Puan':<12}")
        print(f" {'-'*5} {'-'*18} {'-'*12} {'-'*12}")
        for idx, entry in enumerate(scoreboard, 1):
            status_color = GREEN if entry["found"] else RED
            status_str = f"{status_color}{'BULDU' if entry['found'] else 'BULAMADI'}{RESET}"
            t_score = str(entry.get('total_score', 0))
            print(f" {idx:<5} {entry['player']:<18} {pad_visible(status_str, 12)} {BOLD}{t_score:<12}{RESET}")
    else:
        print(f" {'Sıra':<5} {'Oyuncu':<14} {'Durum':<9} {'Tahmin':<8} {'Tur Puan':<10} {'Toplam Puan':<10}")
        print(f" {'-'*5} {'-'*14} {'-'*9} {'-'*8} {'-'*10} {'-'*10}")
        for idx, entry in enumerate(scoreboard, 1):
            status_color = GREEN if entry["found"] else RED
            status_str = f"{status_color}{'BULDU' if entry['found'] else 'ELENDİ'}{RESET}"
            r_score = f"+{entry.get('round_score', 0)}"
            t_score = str(entry.get('total_score', 0))
            print(f" {idx:<5} {entry['player']:<14} {pad_visible(status_str, 9)} {entry['attempts']:<8} {r_score:<10} {BOLD}{t_score:<10}{RESET}")
    
    print(f"{YELLOW}{'='*total_w}{RESET}")
    
    if secret_number:
        print(f" {round_num}. Turun Gizli Sayısı: {BOLD}{CYAN}{secret_number}{RESET}\n")

    if is_final and len(scoreboard) > 0:
        max_score = scoreboard[0]["total_score"]
        winners = [e["player"] for e in scoreboard if e["total_score"] == max_score]
        
        print()
        if len(winners) == 1:
            win_msg = f"🏆 KAZANAN / ŞAMPİYON: {winners[0]} ({max_score} PUAN) 🏆"
            print(f"{BOLD}{GREEN}{win_msg:^{total_w}}{RESET}")
        else:
            draw_names = ", ".join(winners)
            draw_msg = f"🤝 OYUN BERABERE BİTTİ! ({draw_names} - {max_score} PUAN) 🤝"
            print(f"{BOLD}{CYAN}{draw_msg:^{total_w}}{RESET}")
        print(f"{YELLOW}{'='*total_w}{RESET}\n")