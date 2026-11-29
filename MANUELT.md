# Det skal du gøre i hånden

## 1. Domæne
- [x] Serveren er `obs.masto.host` (kan ikke ændres senere). Husk at opsige `samsik.masto.host` i Masto.host-panelet.

## 2. Masto.host
- [ ] Opret en konto på masto.host og vælg den mindste plan. Tjek prisen på deres prisside (budget: max 250 kr/md).
- [ ] Følg deres guide til at pege domænet på serveren (DNS-record hos din domæneudbyder).
- [ ] Når serveren kører, så log ind som admin og:
  - [ ] Sæt registrering til *Kun via invitation* eller *Lukket* (Administration → Serverindstillinger → Registreringer).
  - [ ] Servertitel: "OBS – Oplysninger til Borgere om Samfundet (demo)". Beskrivelse: uofficiel demo, kontoene er automatiske spejle, ikke tilknyttet afsenderne. Brug ikke DR/TV 2's gamle OBS-grafik.

## 3. Kontoer
- [ ] Opret standardkontoen, fx `@kilder_spejl`.
- [ ] (Valgfrit) Opret én konto pr. kilde. Brugernavne skal tydeligt være spejle, fx `@dr_spejl`, `@tv2_spejl`, `@samsik_spejl`, `@kbhpoliti_spejl` – **aldrig** bare `@dr` eller `@politiet`.
- [ ] Brug **ikke** kildernes logoer som avatar eller banner. Brug en neutral avatar (fx initialer på grå baggrund).

## 4. Tokens
For hver konto: log ind som kontoen → *Præferencer → Udvikling → Ny applikation*:
- Navn: `obs-mirror`
- Scopes: kun `write:statuses` og `write:accounts` (fjern flueben i resten)
- Gem, og kopier **Adgangstoken**. Del det ikke i chat eller mail, og læg det aldrig i en fil i repoet.

## 5. GitHub-repo
- [ ] Opret et nyt repo (dit eget, ikke under Herd-Infrastructure).
- [ ] **Gør repoet offentligt.** Hvert 15. minut = ca. 2.900 kørsler/md. Private repos har kun 2.000 gratis Actions-minutter/md, og hver kørsel tæller mindst ét minut. Offentlige repos er gratis. Der ligger ingen hemmeligheder i repoet.
- [ ] Push koden.
- [ ] *Settings → Secrets and variables → Actions*:
  - Variable `MASTODON_BASE_URL` = `https://obs.masto.host`
  - Secret `MASTODON_TOKEN_DEFAULT`
  - Valgfrit: `MASTODON_TOKEN_SAMSIK`, `MASTODON_TOKEN_DR`, `MASTODON_TOKEN_TV2`, `MASTODON_TOKEN_KBHPOLITI`
- [ ] *Settings → Actions → General → Workflow permissions*: vælg **Read and write permissions** (så workflowet kan committe `state.json`).

## 6. Mærk kontoene
I din egen terminal (tokens indtastes af dig, ikke gemt i filer):
```bash
export MASTODON_BASE_URL=https://obs.masto.host
export MASTODON_TOKEN_DEFAULT=...
.venv/bin/python setup_accounts.py
```
Tjek bagefter i browseren, at hver konto har bio "Unofficial demo. Automatic mirror of …", bot-mærket og feltet "Source".

## 7. Første kørsel
- [ ] *Actions → mirror → Run workflow* (uden dry-run). Første kørsel poster intet, men committer en `state.json` med alle eksisterende elementer.
- [ ] Vent på næste kørsel (eller kør igen om lidt) – nu skal nye elementer dukke op på serveren.
- [ ] Tjek efter et par timer, at kørslerne kommer automatisk hvert ~15. minut.

## 8. Landingsside
- [x] Linket i `index.html` peger på `https://obs.masto.host/public/local`.
- [ ] Slå GitHub Pages til (*Settings → Pages → Deploy from branch → main / root*), eller læg filen et andet sted.

## 9. Overvej (ikke teknisk)
- [ ] DR og TV 2's vilkår for brug af RSS – typisk tilladt til personligt brug; en offentlig spejling bør du have deres ok til, før demoen vises bredt.
