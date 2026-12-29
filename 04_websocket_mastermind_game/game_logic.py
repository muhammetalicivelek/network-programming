# -*- coding: utf-8 -*-
"""
game_logic.py — Sayı Tahmin / Mastermind (Bulls & Cows) Oyun Kuralları
İlk ödevdeki (01_tcp_multiplayer_game) oyun mantığı birebir korunmuştur.
"""

import random


def generate_secret_number() -> str:
    """
    Rakamları birbirinden farklı, ilk rakamı 0 olmayan
    4 basamaklı rastgele bir gizli sayı üretir.
    """
    first_digit = str(random.randint(1, 9))
    remaining_digits = list("0123456789")
    remaining_digits.remove(first_digit)

    other_digits = random.sample(remaining_digits, 3)
    return first_digit + "".join(other_digits)


def validate_guess(guess: str) -> tuple[bool, str]:
    """
    Girilen tahminin Mastermind / Sayı Tahmin kurallarına uygunluğunu denetler.
    """
    if not guess.isdigit():
        return False, "Tahmin yalnızca rakamlardan oluşmalıdır!"
    if len(guess) != 4:
        return False, "Tahmin tam olarak 4 basamaklı olmalıdır!"
    if guess[0] == "0":
        return False, "Sayı 0 ile başlayamaz!"
    if len(set(guess)) != 4:
        return False, "Tahmindeki tüm rakamlar birbirinden farklı olmalıdır!"
    return True, ""


def evaluate_guess(secret: str, guess: str) -> tuple[int, int]:
    """
    Gizli sayı ile tahmini karşılaştırır ve (+, -) değerlerini döndürür:
      + (Artı) : Rakam doğru ve DOĞRU basamakta
      - (Eksi) : Rakam doğru ama YANLIŞ basamakta
    """
    plus = 0
    minus = 0
    for i in range(4):
        if guess[i] == secret[i]:
            plus += 1
        elif guess[i] in secret:
            minus += 1
    return plus, minus


def calculate_score(attempt_count: int, found: bool) -> int:
    """
    Puanlama: (11 - tahmin_sayısı) * 100
    1. tahminde bilen 1000 puan, 10. tahminde bilen 100 puan alır.
    10 tahminde bulamayan 0 puan alır.
    """
    if not found:
        return 0
    return max(0, (11 - attempt_count) * 100)
