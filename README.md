# Japan Orbit — Monitor pubblico V61

**Questo repository pubblico contiene solo il monitor delle uscite e dati editoriali già resi pubblici dagli editori.** Il tracker HTML completo, la cronologia degli acquisti, i backup e le note personali non si trovano qui.

## Feed JSON e sincronizzazione

Indirizzo stabile per il tracker:

`https://raw.githubusercontent.com/pppeps/japan-orbit-feed/main/catalog.json`

Il workflow `.github/workflows/update-feed.yml` controlla ogni **4 ore** (UTC 00:23, 04:23, 08:23, 12:23, 16:23, 20:23, con possibili ritardi GitHub). Il pulsante **Sincronizza catalogo** nel tracker recupera il JSON già pubblicato: **non** avvia da solo GitHub Actions. Per una verifica immediata: **Actions → Japan Orbit - Feed editoriale pubblico → Run workflow**.

## Copertura effettiva

| Testata | Metodo | Limiti |
| --- | --- | --- |
| Weekly Shonen Jump | Lettura numero e data espliciti dal sito ufficiale | I numeri non riconosciuti restano stimati |
| Jump SQ | Lettura numero mensile e data espliciti | Il layout dell'editore può cambiare |
| Saikyo Jump | Ricerca dell'annuncio con data | Non tutti i banner hanno testo interpretabile |
| V Jump | Legge `newinfo` e `nextinfo` se contengono numero e giorno di uscita | Non interpreta date di giochi o prodotti esterni come uscite della rivista |
| Jump GIGA | Edizione stagionale, data e possibili riferimenti agli allegati | Solo la pagina dell'edizione visibile, non un calendario completo |
| One Piece Magazine | Avviso ufficiale ONE PIECE.com per **Vol.21, edizione con carta** | **Edizione nota**: le successive vanno aggiunte al monitor quando vengono annunciate |
| JoJo Magazine | Pagina ufficiale JoJo Portal dell'edizione **2026 SPRING** | **Edizione nota**, non scoperta automatica di nuove edizioni; dato attualmente storico |

Le **copertine candidate** sono esclusivamente collegamenti a immagini trovate sulla pagina ufficiale con una descrizione coerente. **Non sono una verifica visiva e non cambiano l'immagine o il badge del tracker.** Gli eventuali allegati sono informazioni parziali estratte dai testi dell'editore; controllare varianti cartacee, digitali e abbinamenti prima dell'acquisto.

## Dati e verifiche

- `catalog.json`: `releases` con numero, data, fonte e metadati editoriali; `events` (ultimi eventi rilevati dal monitor), `sources` (risultati per testata).
- `last-run.json`: orario del controllo, nuove uscite, date modificate, bonus aggiornati, errori.
- `scripts/build_catalog.py`: parser conservativi, solo libreria standard Python.
- `tests/`: fixture e test per parser, sicurezza URL e mantenimento dello storico.

Eventi e aggiornamenti si basano sui cambiamenti del **feed**, non sull'interpretazione della disponibilità fisica sul mercato. La qualità dipende dai formati attuali dei siti editoriali. Una fonte non leggibile non trasforma una data stimata in confermata.

## Test

`python -m unittest discover -s tests -v`

Il monitor è una realizzazione indipendente, non un servizio ufficiale Shueisha. Il costo previsto è zero entro i limiti di GitHub Free.
