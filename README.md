# OBS – Oplysninger til Borgere om Samfundet

Demo af en dansk platform for verificerede afsendere. Første version spejler offentlige myndigheder: stat, beredskab, forsvar, politi og kommuner.

Et lille Python-script, der hvert 15. minut henter RSS-feeds fra danske myndigheder (stat, beredskab, forsvar, politi og kommuner)
og poster nye elementer til en hostet Mastodon-server (Masto.host, `https://obs.masto.host`). Resultatet er ét samlet
feed. Der kører ingen server hos os selv – alt kører i GitHub Actions.

**Alle kontoer er uofficielle spejle** og er mærket som sådan (bio, bot-flag, profilfelt "Source").

## Indhold

| Fil | Formål |
|---|---|
| `mirror.py` | Henter feeds, finder nye elementer og poster dem |
| `feeds.yaml` | Liste over kilder |
| `state.json` | ID'er på elementer der allerede er set (opdateres og committes af workflowet) |
| `setup_accounts.py` | Sætter bio, bot-flag og "Source"-felt på kontoene (køres manuelt) |
| `.github/workflows/mirror.yml` | Kører `mirror.py` hvert 15. minut |
| `index.html` | Simpel landingsside |
| `MANUELT.md` | Tjekliste over det, der skal gøres i hånden |

## Kilder (november 2026)

Kun offentlige myndigheder: stat, beredskab, forsvar, politi og kommuner.

| Kilde | Feed |
|---|---|
| Udenrigsministeriet | `https://via.ritzau.dk/rss/releases/latest?publisherId=2012662` |
| Styrelsen for Samfundssikkerhed | `https://samsik.dk/feed/` |
| Forsvarsministeriet | `https://www.fmn.dk/da/servicemappe/rss-feed/` |
| Hjemmeværnet | `https://via.ritzau.dk/rss/releases/latest?publisherId=13561617` |
| Rigspolitiet | `https://via.ritzau.dk/rss/short-messages/latest?publisherId=90752` |
| Københavns Politi | `https://via.ritzau.dk/rss/short-messages/latest?publisherId=90685` |
| Rudersdal Kommune | `https://via.ritzau.dk/rss/releases/latest?publisherId=13561555` |

**Sprunget over:** Forsvaret, Beredskabsstyrelsen, Statsministeriet og Lyngby-Taarbæk Kommune har intet RSS/Atom-feed (hverken på egen side eller via Ritzau).
X kræver et betalt API og er uden for scope.

## Sådan virker det

- Hvert feed hentes med 20 sekunders timeout. Fejler ét feed, logges en advarsel, og de andre kører videre.
- Nye elementer findes ud fra GUID (eller link, hvis der ikke er en GUID).
- Højst 5 nye opslag pr. kilde pr. kørsel, ældste først. Resten tages ved næste kørsel.
- Et opslag er: titel + højst 200 tegn resumé + link, i alt højst 500 tegn. Den fulde artikeltekst kopieres aldrig.
- **Første gang en kilde ses** (også når du tilføjer en ny), markeres alle eksisterende elementer som set, og der postes intet. Så oversvømmes serveren ikke.
- Har en kilde sit eget token, postes fra kildens egen konto. Ellers postes fra standardkontoen med `[Kildenavn]` foran.
- `state.json` gemmes efter hvert opslag, og hvert opslag sendes med en `Idempotency-Key`, så et nedbrud ikke giver dobbeltposter.

## Lokal opsætning og test

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python mirror.py --dry-run
```

`--dry-run` printer, hvad der ville blive postet, og ændrer ikke `state.json`.
For en kilde, der ikke er i `state.json` endnu, vises et eksempel på formatet.

Rigtig kørsel lokalt (tokens kun i miljøvariabler – aldrig i filer i repoet):

```bash
export MASTODON_BASE_URL=https://obs.masto.host
export MASTODON_TOKEN_DEFAULT=...   # indsættes i din egen terminal
.venv/bin/python mirror.py
```

## Secrets og variabler i GitHub

Under *Settings → Secrets and variables → Actions*:

| Type | Navn | Indhold | Påkrævet |
|---|---|---|---|
| Variable | `MASTODON_BASE_URL` | Serverens adresse, fx `https://obs.masto.host` (uden `/` til sidst) | Ja |
| Secret | `MASTODON_TOKEN_DEFAULT` | Token til standardkontoen | Ja |
| Secret | `MASTODON_TOKEN_SAMSIK` | Token til SAMSIK-spejlkontoen | Nej |
| Secret | `MASTODON_TOKEN_UM` | Token til UM-spejlkontoen | Nej |
| Secret | `MASTODON_TOKEN_RUDERSDAL` | Token til Rudersdal-spejlkontoen | Nej |
| Secret | `MASTODON_TOKEN_FMN` | Token til FMN-spejlkontoen | Nej |
| Secret | `MASTODON_TOKEN_HJV` | Token til Hjemmeværnet-spejlkontoen | Nej |
| Secret | `MASTODON_TOKEN_RIGSPOLITI` | Token til Rigspolitiet-spejlkontoen | Nej |
| Secret | `MASTODON_TOKEN_KBHPOLITI` | Token til Kbh. Politi-spejlkontoen | Nej |

Mangler et af de valgfrie tokens, postes den kilde bare fra standardkontoen med præfiks.

Tokens oprettes på serveren under *Præferencer → Udvikling → Ny applikation* med scopes
`write:statuses` og `write:accounts` (det sidste kun til `setup_accounts.py`).

## Tilføj en kilde

1. Find kildens RSS-feed og test det: `.venv/bin/python -c "import feedparser; print(len(feedparser.parse('URL').entries))"` skal give mere end 0.
2. Tilføj den i `feeds.yaml`:
   ```yaml
     - name: Fyns Politi
       display_name: Fyns Politi (uoff. spejl)
       rss_url: https://via.ritzau.dk/rss/short-messages/latest?publisherId=90797
       domain: politi.dk
       mastodon_token_env: MASTODON_TOKEN_FYNSPOLITI   # valgfri
   ```
3. Kun hvis kilden skal have sin egen konto: opret kontoen og et token (se `MANUELT.md`), gem tokenet
   som secret, og tilføj en linje i `env:`-blokken i `.github/workflows/mirror.yml`:
   `MASTODON_TOKEN_FYNSPOLITI: ${{ secrets.MASTODON_TOKEN_FYNSPOLITI }}`.
   Kør derefter `setup_accounts.py`, så kontoen bliver mærket.
4. Kør `mirror.py --dry-run`, commit og push. Første kørsel markerer kun eksisterende elementer som set.

Tip: alle politikredse og mange ministerier og kommuner udgiver via Ritzau (via.ritzau.dk/nyhedsrum/<id>/…). Find `publisherId` på
<https://politi.dk/faa-politi-update-som-mobilapp-og-rss-feed>.

## Drift

- Kør manuelt: *Actions → mirror → Run workflow* (med valgfri dry-run).
- Opdatér kontoenes bio/felter efter ændringer i `feeds.yaml`: *Run workflow* med fluebenet "Opdatér kontoenes profil". Bruger de samme secrets, så du skal ikke køre noget lokalt.
- GitHub forsinker ofte planlagte kørsler med 5–15 minutter. Det er normalt.
- GitHub slår planlagte workflows fra i offentlige repos efter 60 dages inaktivitet i repoet. Hold øje med Actions-fanen.
