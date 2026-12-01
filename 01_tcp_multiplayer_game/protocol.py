# protocol.py
import json
import socket

# Mesaj Tipleri
MSG_JOIN = "JOIN"
MSG_START = "START"
MSG_END = "END"               # Oyunu tamamen sonlandırma
MSG_GUESS = "GUESS"
MSG_LOBBY_UPDATE = "LOBBY_UPDATE"
MSG_GAME_START = "GAME_START"
MSG_FEEDBACK = "FEEDBACK"
MSG_BROADCAST = "BROADCAST"
MSG_ROUND_END = "ROUND_END"   # Tur sonu tablosu
MSG_GAME_OVER = "GAME_OVER"   # Nihai şampiyonluk tablosu
MSG_ERROR = "ERROR"

def send_packet(sock: socket.socket, data: dict):
    payload = (json.dumps(data) + "\n").encode("utf-8")
    sock.sendall(payload)

def create_packet(msg_type: str, **kwargs) -> dict:
    packet = {"type": msg_type}
    packet.update(kwargs)
    return packet