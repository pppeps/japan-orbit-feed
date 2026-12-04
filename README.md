# Japan Orbit — Feed pubblico delle uscite

Questo repository contiene **soltanto informazioni editoriali pubbliche** e il programma che le raccoglie dai siti degli editori. Il progetto completo Japan Orbit, i dati di acquisto e le note personali **non** sono pubblicati qui.

## Feed JSON

**Indirizzo pubblico per il tracker:**

`https://raw.githubusercontent.com/pppeps/japan-orbit-feed/main/catalog.json`

Il feed rispetta lo schema `japan-orbit-feed-v1` ed elenca soltanto i fascicoli con numero e data esplicitamente riconoscibili dalle fonti editoriali. Una previsione ricorrente non costituisce conferma.

## Aggiornamenti

Il workflow GitHub Actions `.github/workflows/update-feed.yml` controlla le fonti **ogni 4 ore** (00:23, 04:23, 08:23, 12:23, 16:23 e 20:23 UTC). GitHub può ritardare le esecuzioni. Il feed viene mantenuto anche quando una singola fonte non risponde e non viene contrassegnato come aggiornato se nessuna fonte restituisce dati verificabili.

- Weekly Shonen Jump: riconoscimento di date esplicite.
- Jump SQ: riconoscimento di date esplicite.
- Saikyo Jump: riconoscimento di date esplicite quando il sito espone il formato supportato.
- V Jump: in monitoraggio; nessuna conferma automatica senza un dato esplicito riconosciuto.
- Pubblicazioni speciali: monitoraggio, senza date inventate.

La sezione **Actions** mostra l'esito delle esecuzioni. `last-run.json` contiene il report sintetico; `catalog.json` contiene il feed da importare.

## Collegamento a Japan Orbit V60

Nel tracker apri **Collega feed**, inserisci l'URL pubblico qui sopra e premi **Salva e sincronizza**. L'indirizzo viene ricordato nel browser; il tracker prova a risincronizzarsi all'apertura e consente di usare **Aggiorna ora**.

I dati personali sono salvati localmente dal tracker, non in questo repository. Se passi a un altro browser/dispositivo o dominio, usa prima il **Backup JSON**. Non pubblicare mai qui backup, note, quantità acquistate, dati clienti o il file HTML completo.

## Sicurezza e limiti

- Il feed è **pubblico**: date, numeri e URL editoriali possono essere letti da chiunque.
- Nessun token o segreto deve essere inserito nel feed o nel codice client.
- I dati provengono da fonti pubbliche degli editori; **non è un servizio ufficiale Shueisha**.
- La disponibilità delle fonti può cambiare e i parser possono richiedere manutenzione.
- Non è previsto un server o un servizio di hosting a pagamento. L'uso rimane soggetto alle condizioni e ai limiti del piano GitHub Free.

## Test

```bash
python -m unittest discover -s tests -v
```

La raccolta usa solo la libreria standard di Python.
