/**
 * client.js — Tarayıcı Tabanlı WebSocket Mastermind (Sayı Tahmin) İstemcisi
 * =========================================================================
 * İlk ödevdeki Python client.py dosyasının JavaScript WebSocket karşılığıdır.
 * HTTP sunucusundan (Port 8000) yüklenir ve WebSocket sunucusuna (Port 8765)
 * kalıcı çift yönlü bağlantı açarak JSON paketleriyle haberleşir.
 */

const WS_PORT = 8765;
let ws = null;
let myName = "";
let isHost = false;
let maxAttempts = 10;
let myRoundFinished = false;
let rivalsState = {}; // { "Ahmet": { attempts: 0, found: false, eliminated: false } }

function renderRivalsStatusBar() {
  const bar = document.getElementById("rivals-status-bar");
  bar.innerHTML = "";
  const names = Object.keys(rivalsState);
  if (names.length === 0) {
    bar.innerHTML = '<span class="muted" style="margin:0;font-size:0.85rem;">Başka rakip yok</span>';
    return;
  }
  names.forEach((rName) => {
    const st = rivalsState[rName];
    const chip = document.createElement("div");
    let label = `Hak: ${maxAttempts - st.attempts}/${maxAttempts}`;
    chip.className = "rival-chip";
    if (st.found) {
      chip.classList.add("rival-chip-win");
      label = `BULDU (${st.attempts}.)`;
    } else if (st.eliminated) {
      chip.classList.add("rival-chip-elim");
      label = "ELENDİ";
    }
    chip.innerHTML = `<strong>${rName}</strong><span>${label}</span>`;
    bar.appendChild(chip);
  });
}

// Ekran (Section) Referansları
const screens = {
  login: document.getElementById("screen-login"),
  lobby: document.getElementById("screen-lobby"),
  game: document.getElementById("screen-game"),
  scoreboard: document.getElementById("screen-scoreboard"),
};

const connBadge = document.getElementById("conn-badge");

function showScreen(screenKey) {
  Object.values(screens).forEach((el) => el.classList.add("hidden"));
  screens[screenKey].classList.remove("hidden");
}

function sendPacket(type, payload = {}) {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ type, ...payload }));
  }
}

/**
 * İstemci tarafında 4 basamaklı tahmin doğrulaması (game_logic.py ile aynı kurallar)
 */
function validateGuessClient(guess) {
  if (!/^\d+$/.test(guess)) {
    return "Tahmin yalnızca rakamlardan oluşmalıdır!";
  }
  if (guess.length !== 4) {
    return "Tahmin tam olarak 4 basamaklı olmalıdır!";
  }
  if (guess[0] === "0") {
    return "Sayı 0 ile başlayamaz!";
  }
  if (new Set(guess).size !== 4) {
    return "Tahmindeki tüm rakamlar birbirinden farklı olmalıdır!";
  }
  return "";
}

function updateAttemptsHUD(usedAttempts) {
  const rem = Math.max(0, maxAttempts - usedAttempts);
  let ballsHtml = "";
  for (let i = 0; i < rem; i++) {
    ballsHtml += '<span class="ball-active">●</span>';
  }
  for (let i = 0; i < maxAttempts - rem; i++) {
    ballsHtml += '<span class="ball-used">○</span>';
  }
  document.getElementById("hud-balls").innerHTML = ballsHtml;
  document.getElementById("hud-attempts").textContent = `(${rem}/${maxAttempts})`;
}

// ============================================================================
// WEBSOCKET BAĞLANTISI VE PAKET İŞLEYİCİSİ
// ============================================================================

function connectAndJoin(playerName) {
  const host = window.location.hostname || "localhost";
  const wsUrl = `ws://${host}:${WS_PORT}`;

  ws = new WebSocket(wsUrl);

  ws.onopen = () => {
    connBadge.textContent = `WebSocket Bağlı (${wsUrl})`;
    connBadge.className = "badge badge-online";
    document.getElementById("login-error").classList.add("hidden");

    // Bağlantı açılır açılmaz JOIN paketini gönder
    sendPacket("JOIN", { name: playerName });
  };

  ws.onmessage = (event) => {
    try {
      const packet = JSON.parse(event.data);
      handleServerPacket(packet);
    } catch (err) {
      console.error("Paket çözümleme hatası:", err);
    }
  };

  ws.onerror = () => {
    const errEl = document.getElementById("login-error");
    errEl.textContent = "WebSocket sunucusuna bağlanılamadı! Terminalde server.py çalışıyor mu?";
    errEl.classList.remove("hidden");
  };

  ws.onclose = () => {
    connBadge.textContent = "Bağlantı Kesildi";
    connBadge.className = "badge badge-offline";
  };
}

function handleServerPacket(packet) {
  switch (packet.type) {
    // 1. LOBİ GÜNCELLEMESİ
    case "LOBBY_UPDATE": {
      isHost = packet.is_host;
      if (packet.assigned_name) {
        myName = packet.assigned_name;
      }
      showScreen("lobby");

      document.getElementById("player-count-badge").textContent = `${packet.players.length} Oyuncu`;
      const listEl = document.getElementById("lobby-player-list");
      listEl.innerHTML = "";

      packet.players.forEach((pName, idx) => {
        const li = document.createElement("li");
        const leftSpan = document.createElement("span");
        leftSpan.textContent = `${idx + 1}. ${pName}`;
        li.appendChild(leftSpan);

        if (pName === packet.host_name) {
          const badge = document.createElement("span");
          badge.className = "host-badge";
          badge.textContent = "HOST";
          li.appendChild(badge);
        }
        listEl.appendChild(li);
      });

      if (isHost) {
        document.getElementById("lobby-host-controls").classList.remove("hidden");
        document.getElementById("lobby-guest-wait").classList.add("hidden");
      } else {
        document.getElementById("lobby-host-controls").classList.add("hidden");
        document.getElementById("lobby-guest-wait").classList.remove("hidden");
        document.getElementById("lobby-wait-text").textContent =
          `Oda yöneticisinin (${packet.host_name}) oyunu başlatması bekleniyor...`;
      }
      break;
    }

    // 2. YENİ TUR BAŞLANGICI
    case "GAME_START": {
      if (packet.player_name) {
        myName = packet.player_name;
      }
      myRoundFinished = false;
      rivalsState = {};
      if (Array.isArray(packet.players)) {
        packet.players.forEach((pName) => {
          if (pName !== myName) {
            rivalsState[pName] = { attempts: 0, found: false, eliminated: false };
          }
        });
      }
      renderRivalsStatusBar();
      showScreen("game");

      document.getElementById("hud-player").textContent = myName;
      document.getElementById("hud-round").textContent = packet.round_num;
      updateAttemptsHUD(0);

      document.getElementById("my-history-list").innerHTML = "";
      document.getElementById("rivals-history-list").innerHTML = "";
      document.getElementById("game-error").classList.add("hidden");
      document.getElementById("game-status-banner").classList.add("hidden");

      const guessInput = document.getElementById("guess-input");
      guessInput.value = "";
      guessInput.disabled = false;
      document.getElementById("btn-submit-guess").disabled = false;
      guessInput.focus();
      break;
    }

    // 3. KENDİ TAHMİNİMİZİN SONUCU (+ VE -)
    case "FEEDBACK": {
      updateAttemptsHUD(packet.attempt);
      document.getElementById("game-error").classList.add("hidden");

      const myList = document.getElementById("my-history-list");
      const row = document.createElement("div");
      row.className = "history-item";
      row.innerHTML = `
        <span>#${packet.attempt} &nbsp; <span class="guess-number">${packet.guess}</span></span>
        <span class="pills">
          <span class="pill-plus">+${packet.plus}</span>
          <span class="pill-minus">-${packet.minus}</span>
        </span>
      `;
      myList.prepend(row);

      const banner = document.getElementById("game-status-banner");
      if (packet.found) {
        myRoundFinished = true;
        banner.textContent = `TEBRİKLER! Gizli sayıyı ${packet.attempt}. tahminde buldunuz! Diğer oyuncular bekleniyor...`;
        banner.className = "status-banner status-win";
        banner.classList.remove("hidden");
        document.getElementById("guess-input").disabled = true;
        document.getElementById("btn-submit-guess").disabled = true;
      } else if (packet.eliminated) {
        myRoundFinished = true;
        banner.textContent = "10 tahmin hakkınız doldu, bu turda elendiniz! Diğer oyuncular bekleniyor...";
        banner.className = "status-banner status-lose";
        banner.classList.remove("hidden");
        document.getElementById("guess-input").disabled = true;
        document.getElementById("btn-submit-guess").disabled = true;
      }
      break;
    }

    // 4. RAKİPLERİN ANLIK TAHMİN BİLDİRİMLERİ (GİZLİ TAHMİN GÖRÜNMEZ, SADECE + VE -)
    case "BROADCAST": {
      rivalsState[packet.player] = {
        attempts: packet.attempt,
        found: packet.found,
        eliminated: packet.eliminated,
      };
      renderRivalsStatusBar();

      const rivalList = document.getElementById("rivals-history-list");
      const row = document.createElement("div");
      row.className = "history-item";

      let extraTag = "";
      if (packet.found) {
        extraTag = " (BULDU!)";
      } else if (packet.eliminated) {
        extraTag = " (ELENDİ)";
      }

      row.innerHTML = `
        <span><strong>[${packet.player}]</strong> ${packet.attempt}. tahmin${extraTag}</span>
        <span class="pills">
          <span class="pill-plus">+${packet.plus}</span>
          <span class="pill-minus">-${packet.minus}</span>
        </span>
      `;
      rivalList.prepend(row);
      break;
    }

    // 5. TUR SONU SKOR TABLOSU
    case "ROUND_END": {
      isHost = packet.is_host;
      renderScoreboardView(packet.scoreboard, packet.round_num, packet.secret, false, packet.host_name);
      break;
    }

    // 6. OYUN SONU (NİHAİ ŞAMPİYONLUK TABLOSU)
    case "GAME_OVER": {
      renderScoreboardView(packet.scoreboard, packet.round_num, "", true, "");
      break;
    }

    // 7. SUNUCU HATA BİLDİRİMİ
    case "ERROR": {
      const errEl = document.getElementById("game-error");
      errEl.textContent = packet.message;
      errEl.classList.remove("hidden");
      break;
    }
  }
}

function renderScoreboardView(scoreboard, roundNum, secretNumber, isFinal, hostName) {
  showScreen("scoreboard");

  const titleEl = document.getElementById("scoreboard-title");
  titleEl.textContent = isFinal
    ? `NİHAİ ŞAMPİYONLUK SKOR TABLOSU (Toplam ${roundNum} Tur)`
    : `${roundNum}. Tur Sonu Skor Tablosu`;

  const secretBox = document.getElementById("secret-reveal-box");
  if (secretNumber) {
    document.getElementById("secret-number-text").textContent = secretNumber;
    secretBox.classList.remove("hidden");
  } else {
    secretBox.classList.add("hidden");
  }

  const champBanner = document.getElementById("champion-banner");
  if (isFinal && scoreboard.length > 0) {
    const maxScore = scoreboard[0].total_score;
    const winners = scoreboard.filter((e) => e.total_score === maxScore).map((e) => e.player);
    if (winners.length === 1) {
      champBanner.textContent = `🏆 ŞAMPİYON: ${winners[0]} (${maxScore} PUAN) 🏆`;
    } else {
      champBanner.textContent = `🤝 OYUN BERABERE BİTTİ! (${winners.join(", ")} — ${maxScore} PUAN) 🤝`;
    }
    champBanner.classList.remove("hidden");
  } else {
    champBanner.classList.add("hidden");
  }

  const tbody = document.getElementById("scoreboard-body");
  tbody.innerHTML = "";
  scoreboard.forEach((entry, idx) => {
    const tr = document.createElement("tr");
    const statusClass = entry.found ? "status-found" : "status-elim";
    const statusLabel = entry.found ? "BULDU" : (isFinal ? "BULAMADI" : "ELENDİ");
    tr.innerHTML = `
      <td>${idx + 1}</td>
      <td><strong>${entry.player}</strong></td>
      <td class="${statusClass}">${statusLabel}</td>
      <td>${entry.attempts}</td>
      <td>+${entry.round_score}</td>
      <td><strong>${entry.total_score}</strong></td>
    `;
    tbody.appendChild(tr);
  });

  const hostCtrl = document.getElementById("round-host-controls");
  const guestWait = document.getElementById("round-guest-wait");
  const gameOverCtrl = document.getElementById("gameover-controls");

  if (isFinal) {
    hostCtrl.classList.add("hidden");
    guestWait.classList.add("hidden");
    gameOverCtrl.classList.remove("hidden");
  } else {
    gameOverCtrl.classList.add("hidden");
    if (isHost) {
      hostCtrl.classList.remove("hidden");
      guestWait.classList.add("hidden");
    } else {
      hostCtrl.classList.add("hidden");
      guestWait.classList.remove("hidden");
      document.getElementById("round-wait-text").textContent =
        `Oda yöneticisinin (${hostName || "Host"}) yeni turu başlatması veya oyunu bitirmesi bekleniyor...`;
    }
  }
}

// ============================================================================
// BUTON VE FORM OLAY DİNLEYİCİLERİ (EVENT LISTENERS)
// ============================================================================

document.getElementById("login-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const nameVal = document.getElementById("username-input").value.trim();
  if (!nameVal) return;
  myName = nameVal;
  connectAndJoin(myName);
});

document.getElementById("btn-start-game").addEventListener("click", () => {
  sendPacket("START");
});

document.getElementById("btn-next-round").addEventListener("click", () => {
  sendPacket("START");
});

document.getElementById("btn-end-game").addEventListener("click", () => {
  sendPacket("END");
});

document.getElementById("guess-form").addEventListener("submit", (e) => {
  e.preventDefault();
  if (myRoundFinished) return;

  const inputEl = document.getElementById("guess-input");
  const guess = inputEl.value.trim();
  const err = validateGuessClient(guess);

  const errEl = document.getElementById("game-error");
  if (err) {
    errEl.textContent = err;
    errEl.classList.remove("hidden");
    return;
  }

  errEl.classList.add("hidden");
  sendPacket("GUESS", { guess });
  inputEl.value = "";
  inputEl.focus();
});

function leaveSession() {
  if (ws) {
    ws.close();
    ws = null;
  }
  showScreen("login");
}

document.getElementById("btn-leave-lobby").addEventListener("click", leaveSession);
document.getElementById("btn-leave-guest").addEventListener("click", leaveSession);
document.getElementById("btn-restart-session").addEventListener("click", leaveSession);
