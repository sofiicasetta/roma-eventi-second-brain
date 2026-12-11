# Second Brain — Eventi & Locali a Roma (Schema Operativo)

Questo workspace è un **LLM Wiki** (ispirato al pattern di Andrej Karpathy) dedicato a raccogliere, filtrare e organizzare eventi, concerti, jam session, stand-up comedy, cinema e serate nei locali e spazi culturali di Roma.

## Struttura delle cartelle

- `raw/`: materiale grezzo *append-only* (screenshot di flyer, testi di email/newsletter salvati, note veloci). L'agente **non modifica** i file originali in `raw/`, ma li legge per aggiornare `wiki/`.
- `wiki/`: conoscenza strutturata e interconnessa in Markdown (compatibile con Obsidian e `[[wiki-links]]`).
  - `wiki/preferenze.md`: gusti musicali, zone preferite, tipologia di serate e filtri politici/culturali dell'utente.
  - `wiki/fonti.md`: portali web pubblici, biglietterie e newsletter Gmail da consultare.
  - `wiki/locali/`: schede dei locali e circoli divise per quadrante/zona (con note personali ed esperienze dell'utente).
  - `wiki/eventi/prossimi.md`: bollettino aggiornato delle serate ed eventi consigliati.
  - `wiki/index.md`: catalogo aggiornato di tutte le pagine presenti in `wiki/`.
  - `wiki/log.md`: registro cronologico delle operazioni effettuate sul wiki.

## Operazioni principali dell'agente

1. **Aggiorna bollettino (Routine quotidiana / pre-weekend):**
   - Leggi `wiki/preferenze.md` e `wiki/fonti.md`.
   - Controlla eventuali nuove email/newsletter se il plugin Gmail è collegato, più le fonti web pubbliche configurate (Zero.eu, DICE, Resident Advisor, Eventbrite, siti dei locali/circoli).
   - Scarta eventi fuori target (es. locali non in linea con `wiki/preferenze.md`) ed evidenzia priorità per vicinanza a **Trastevere** e per aree ad alta densità (**San Lorenzo, Piazza Bologna/Nomentano, Pigneto, Ostiense/Garbatella, Centocelle/Portonaccio**).
   - Aggiorna `wiki/eventi/prossimi.md` e aggiungi una riga sintetica in `wiki/log.md`.

2. **Ingest (Nuovi input da `raw/` o dalla chat):**
   - Quando l'utente fornisce un nuovo flyer, link, nota o esperienza post-serata (*"sono stata al locale X, bell'atmosfera ma coda lunga"*):
     - Salva eventuali materiali grezzi in `raw/` (se utile).
     - Aggiorna la scheda del locale corrispondente in `wiki/locali/` (o creane una dedicata se il locale diventa ricorrente).
     - Aggiorna `wiki/index.md` e `wiki/log.md`.

3. **Query:**
   - Rispondi a domande come *"cosa c'è stasera vicino Trastevere?"*, *"dove trovo una jam session infrasettimanale?"* o *"quali posti richiedono tessera ARCI?"* consultando prima `wiki/index.md` e le pagine di `wiki/`.

4. **Lint (Manutenzione periodica):**
   - Rimuovi o archivia eventi passati da `wiki/eventi/prossimi.md`.
   - Verifica link rotti (`[[...]]`), pagine orfane o informazioni duplicate/superate in `wiki/locali/`.
   - Registra la pulizia in `wiki/log.md`.
