# Second Brain — Eventi & Locali a Roma (Schema Operativo)

Questo workspace è un **LLM Wiki** (ispirato al pattern di Andrej Karpathy) dedicato a raccogliere, filtrare e organizzare eventi, concerti, jam session, stand-up comedy, cinema e serate nei locali e spazi culturali di Roma.

## Struttura delle cartelle

- `raw/`: materiale grezzo *append-only* (screenshot di flyer, testi di email/newsletter salvati, note veloci). L'agente **non modifica** i file originali in `raw/`, ma li legge per aggiornare `wiki/`.
- `wiki/`: conoscenza strutturata e interconnessa in Markdown (compatibile con Obsidian e `[[wiki-links]]`).
  - `wiki/preferenze.md`: gusti musicali, zone preferite, tipologia di serate e filtri politici/culturali dell'utente.
  - `wiki/fonti.md`: portali web pubblici, biglietterie e newsletter Gmail da consultare.
  - `wiki/locali/`: pagine indice per quadrante/zona e schede individuali in `wiki/locali/schede/` (ciascuna con `#tag` per tipo, genere e zona, più note personali dell'utente).
  - `wiki/eventi/prossimi.md`: bollettino aggiornato delle serate ed eventi consigliati.
  - `wiki/templates/locale-template.md`: template standard con proprietà Obsidian (`zona`, `arci`, `visitato`, `voto`) per nuovi locali.
  - `wiki/index.md`: catalogo aggiornato di tutte le pagine presenti in `wiki/`.
  - `wiki/log.md`: registro cronologico delle operazioni effettuate sul wiki.

## Operazioni principali dell'agente

1. **Aggiorna bollettino (Routine quotidiana / pre-weekend):**
   - Leggi `wiki/preferenze.md` e `wiki/fonti.md`.
   - Controlla eventuali nuove email/newsletter se il plugin Gmail è collegato, più le fonti web pubbliche configurate (Zero.eu, DICE, Resident Advisor, Eventbrite, siti dei locali/circoli e canali Telegram pubblici `t.me/s/...` elencati in `wiki/fonti.md`).
   - Controlla anche eventuali nuovi appunti o flyer salvati in `raw/` (inclusi quelli inviati tramite il bot Telegram) e integrali.
   - Scarta eventi fuori target (es. locali non in linea con `wiki/preferenze.md`) ed evidenzia priorità per vicinanza a **Trastevere** e per aree ad alta densità (**San Lorenzo, Piazza Bologna/Nomentano, Pigneto, Ostiense/Garbatella, Centocelle/Portonaccio**).
   - Aggiorna `wiki/eventi/prossimi.md` e aggiungi una riga sintetica in `wiki/log.md`.

2. **Ingest (Nuovi input da `raw/` o dalla chat):**
   - Quando l'utente fornisce un nuovo flyer, link, nota o esperienza post-serata (*"sono stata al locale X, bell'atmosfera ma coda lunga"*):
     - Salva eventuali materiali grezzi in `raw/` (se utile).
     - Aggiorna la scheda individuale del locale in `wiki/locali/schede/` (o creane una nuova collegata alla pagina di zona corrispondente), usando al massimo 1–2 `#tag` principali tra i 6 generi di serata (`#jam`, `#standup`, `#jazz`, `#elettronica`, `#indie`, `#cultura`) per mantenere ordinato il grafo di Obsidian.
     - Aggiorna `wiki/index.md` e `wiki/log.md`.

3. **Query:**
   - Rispondi a domande come *"cosa c'è stasera vicino Trastevere?"*, *"dove trovo una jam session infrasettimanale?"* o *"quali posti richiedono tessera ARCI?"* consultando prima `wiki/index.md` e le pagine di `wiki/`.

4. **Lint & Economia token (Manutenzione periodica):**
   - Rimuovi o archivia eventi passati da `wiki/eventi/prossimi.md`.
   - Sposta in `raw/archivio/` le vecchie newsletter/note già integrate più vecchie di 7 giorni (lascia in `raw/` solo `web_scrapy.md`, `web_puppeteer.md` e gli input recenti non ancora processati).
   - Leggi solo i file necessari (`wiki/preferenze.md`, `wiki/eventi/prossimi.md`, `wiki/index.md` e i nuovi file in `raw/`) evitando di rileggere tutte le 35 schede se non serve.
   - Verifica link rotti (`[[...]]`), pagine orfane o informazioni duplicate/superate in `wiki/locali/`.
   - Registra la pulizia in `wiki/log.md`.

5. **Scoperta notturna di nuovi locali e siti utili (Discovery):**
   - Quando esegui l'aggiornamento notturno o periodico, dedica una breve ricerca mirata a scovare **nuovi locali, circoli ARCI, spazi culturali, rassegne, jam/stand-up o nuovi siti/newsletter/canali Telegram pubblici su Roma** in linea con `wiki/preferenze.md` (giovani, cultura progressista/indipendente/underground, niente ambienti di destra o puramente commerciali).
   - Se trovi nuovi posti o fonti affidabili e verificati:
     - Aggiungi i nuovi siti/canali a `wiki/fonti.md` (e, se serve, negli scraper `.agents/scrapers/`).
     - Crea la nuova scheda individuale in `wiki/locali/schede/` usando `wiki/templates/locale-template.md` (con proprietà YAML `zona`, `arci`, `visitato`, `voto` e 1–2 `#tag` tra `#jam`, `#standup`, `#jazz`, `#elettronica`, `#indie`, `#cultura`), collegala alla relativa pagina di zona e riesegui `/usr/bin/python3 .agents/scripts/build_canvas_map.py` per espandere `wiki/Mappa di Roma.canvas`.
     - Segnala le nuove scoperte in `wiki/log.md` (e opzionalmente in fondo a `wiki/eventi/prossimi.md`).
