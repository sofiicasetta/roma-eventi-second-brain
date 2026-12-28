# Registro delle Operazioni (`log.md`)

- **2026-12-05 — Setup iniziale & primo bollettino:**
  - Creato schema operativo in `AGENTS.md` e struttura `raw/` + `wiki/`.
  - Popolate `wiki/preferenze.md`, `wiki/fonti.md` e 5 pagine di locali per zona (`trastevere`, `san-lorenzo-nomentano`, `pigneto-mandrione`, `ostiense-garbatella`, `portonaccio-centocelle`).
  - Generato il primo bollettino di prova in `wiki/eventi/prossimi.md` per il weekend 5–6 dicembre 2026.

- **2026-12-09 — Aggiornamento bollettino & Lint (9–17 dicembre 2026):**
  - Rimossi gli eventi passati del 5–6 dicembre 2026 da `wiki/eventi/prossimi.md`.
  - Aggiornato `wiki/eventi/prossimi.md` dalle fonti web pubbliche (`Zero.eu`, `DICE`, `Resident Advisor`, `Eventbrite`, siti diretti di locali, `Auditorium` e `Casa del Jazz`) per il periodo 9–17 dicembre 2026 (con anticipazioni 18–20 dicembre).
- **2026-12-09 — Aggiornamento preferenze:**
  - Aggiunto **poetry slam** nella sezione *Spettacolo & cultura* di `wiki/preferenze.md`.

- **2026-12-11 — Aggiornamento programmato bollettino & Lint (11–20 dicembre 2026):**
  - Rimossi gli eventi passati del 9–10 dicembre 2026 da `wiki/eventi/prossimi.md`.
  - Aggiornato `wiki/eventi/prossimi.md` dalle fonti web pubbliche (`Zero.eu`, `DICE`, `Resident Advisor`, `Eventbrite`, siti diretti dei locali) includendo il prossimo weekend 18–20 dicembre e il *Poetry Slam by Versi Scomodi* del 20 dicembre (Gmail non collegato).
- **2026-12-11 — Collegamento GitHub & auto-sync:**
  - Inizializzato repository Git collegato a `https://github.com/sofiicasetta/roma-eventi-second-brain.git`.
  - Configurato hook `Stop` in `.agents/hooks.json` (`.agents/scripts/github-sync.sh`) e `.gitignore`.

- **2026-12-19 — Aggiornamento programmato bollettino & Lint (19–26 dicembre 2026):**
  - Rimossi gli eventi passati (11–18 dicembre 2026) da `wiki/eventi/prossimi.md`.
  - Aggiornato `wiki/eventi/prossimi.md` dalle fonti web pubbliche (`Zero.eu`, `Resident Advisor`, `Eventbrite`, `Xceed`, `Auditorium`, `Casa del Jazz`, siti diretti) per sabato 19 dicembre e la settimana natalizia fino al 26 dicembre 2026 (Gmail non collegato).

- **2026-12-09 — Aggiornamento fonti:**
  - Aggiunto **Live Moment** (`https://livemoment.it`) alle fonti monitorate in `wiki/fonti.md`.

- **2026-12-24 — Schede individuali per locale & sistema `#tag`:**
  - Create 35 schede individuali in `wiki/locali/schede/` e collegate alle 5 pagine di zona.
  - Semplificati i `#tag` a 6 generi di serata (`#jam`, `#standup`, `#jazz`, `#elettronica`, `#indie`, `#cultura`), puliti i link incrociati tra zone e configurato `.obsidian/graph.json` per avere cluster ordinati e colorati per genere.
  - Aggiornati `wiki/index.md` e `AGENTS.md` per mantenere questa struttura nei futuri aggiornamenti.

- **2026-12-24 — Integrazione Telegram (Notifiche, Canali & Bot interattivo):**
  - Creati `.agents/scripts/telegram_common.py`, `.agents/scripts/telegram-notify.py` e `.agents/scripts/telegram-bot.py` (con configurazione esterna al repo in `~/.gemini/config/roma-telegram.env`).
  - Aggiornato `telegram-bot.py` con supporto chat AI e lettura foto/flyer tramite Gemini REST API (`GEMINI_API_KEY`) e aggiunto `.agents/scripts/com.sofiacasetta.roma-telegram-bot.plist` per l'avvio automatico in background su macOS.
  - Aggiornato `.agents/scripts/github-sync.sh` per inviare automaticamente su Telegram il bollettino quando `wiki/eventi/prossimi.md` viene modificato.
  - Aggiunta sezione canali Telegram pubblici (`t.me/s/...`) in `wiki/fonti.md` e aggiornato `AGENTS.md`.

- **2026-12-28 — Sync newsletter Gmail via IMAP:**
  - Creato `.agents/scripts/fetch-newsletters.py` e integrato in `telegram-bot.py` (sync automatico ogni 4 ore + comando `/mail`) per salvare le newsletter della Gmail dedicata direttamente in `raw/`.
- **2026-12-28 — Scraper web (Scrapy + Puppeteer):**
  - Creati `.agents/scrapers/scrapy_events.py`, `puppeteer_events.mjs` e `run_scrapers.sh` per estrarre in `raw/web_scrapy.md` e `raw/web_puppeteer.md` i calendari pubblici di locali e portali.
- **2026-12-28 — App Web locale & regola ricerca notturna:**
  - Estratto `.agents/scripts/brain_ai.py` condiviso tra bot Telegram e app web.
  - Creata app locale in `.agents/app/` (`server.py`, `index.html`, `com.sofiacasetta.roma-app.plist`) su `http://127.0.0.1:8765` con Bollettino, Locali filtrabili/modificabili, Chat AI + Flyer e Sync.
  - Aggiunta in `AGENTS.md` la regola #5 per la scoperta notturna di nuovi locali e siti utili.
- **2026-12-28 — Aggiornamento bollettino (28 dic – 4 gen 2027), Discovery & nuova pianificazione:**
  - Rimossi gli eventi passati (19–26 dicembre 2026) da `wiki/eventi/prossimi.md` e integrati i nuovi dati da `raw/web_puppeteer.md`, `raw/web_scrapy.md` e fonti web pubbliche per Capodanno e inizio gennaio 2027 (plugin Gmail non ancora autenticato).
  - Aggiunte 3 nuove schede in `wiki/locali/schede/` (`rhizome`, `frisson`, `nuovo-cinema-aquila`), collegate a `wiki/locali/pigneto-mandrione.md` e `wiki/index.md`, e aggiunto `cinemaaquila.it` in `wiki/fonti.md`.
  - Attivata pianificazione ricorrente mar/gio/sab alle 03:00 (`Europe/Rome`) in sostituzione del precedente job del giovedì alle 10:00.
