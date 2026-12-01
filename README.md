<p align="center"><img src="app/static/oncue-logo.svg" width="160" alt="OnCue logo"></p>

# OnCue

**Vær på beatet – hver gang.**

OnCue laver et foto eller en PDF af din nodestemme om til noder, du kan afspille: med metronom, indtælling, overspring af pauser, stiknoder, swing og ventilgreb. Den er lavet til musikere i harmoni- og byorkestre, der øver deres egen stemme hjemme.

KOCH Engineering, Henrik J. Koch, Denmark – https://www.linkedin.com/in/henrikjkoch/

## Indhold
- **Appen (PWA)** – afspiller, bibliotek, import og rettefunktion. Åbnes i Safari på iPhone/iPad og kan lægges på hjemmeskærmen.
- **OMR-server** – laver fotos/PDF'er om til MusicXML med [homr](https://github.com/liebharc/homr). Serveren gemmer ingen noder; sangene ligger kun på den enhed, der har importeret dem.

Imaget bygges automatisk af GitHub Actions til `linux/arm64` (Raspberry Pi 5) og `linux/amd64` og ligger på `ghcr.io/koch-engineering/oncue`.

---

## Installation i Portainer (med automatisk opdatering)

### Engangsopsætning på GitHub (første gang)
Efter det første build skal imaget gøres offentligt, så Portainer kan hente det uden login:
1. Åbn `https://github.com/orgs/KOCH-Engineering/packages` og tryk på pakken **oncue**.
2. **Package settings** (nederst i højre side) → **Danger Zone** → **Change visibility** → **Public** → skriv `oncue` → bekræft.
   (Er **Public** ikke muligt, så tillad offentlige pakker under `https://github.com/organizations/KOCH-Engineering/settings/packages`.)

### Opret stacken
1. Åbn Portainer: `https://<Pi-IP>:9443` → dit miljø (typisk **local**) → **Stacks** → **+ Add stack**
2. **Name**: `oncue`
3. **Build method**: **Repository**
4. **Repository URL**: `https://github.com/KOCH-Engineering/oncue`
5. **Repository reference**: `refs/heads/main`
6. **Compose path**: `docker-compose.yml`
7. Slå **GitOps updates** til:
   - **Mechanism**: **Polling**
   - **Fetch interval**: `5m`
   - Slå **Re-pull image** til
8. **Environment variables** → **+ Add an environment variable**:
   - `ACCESS_CODE` = jeres orkesterkode
   - `ONCUE_PORT` = `8090` (eller en anden ledig port)
   - `TUNNEL_TOKEN` = token fra Cloudflare (se afsnittet om Cloudflare Tunnel nedenfor)
   - `ADMIN_CODE` = din egen admin-kode (bruges til at dele sange med andre)
9. Tryk **Deploy the stack**.
10. Under **Containers** skal `oncue` stå som **running**.

### Sådan kommer opdateringer
1. En ændring pushes til `main`.
2. GitHub Actions bygger et nyt image (ca. 15–30 minutter) og skriver det nye image-tag ind i `docker-compose.yml`.
3. Portainer opdager ændringen inden for 5 minutter, henter det nye image og genstarter containeren.

Sangene på telefonerne bliver ikke berørt af opdateringer.

---

## Cloudflare Tunnel – https://oncue.kocheng.dk
Stacken indeholder en `cloudflared`-container (`oncue-tunnel`), der sender `https://oncue.kocheng.dk` ind til OnCue uden at åbne porte i routeren. Med HTTPS virker appen også offline og kan bruges hjemmefra af hele orkestret.

**Opret tunnelen (én gang):**
1. Åbn `https://one.dash.cloudflare.com` og log ind.
2. **Networks** → **Tunnels** → **+ Create a tunnel**.
3. Vælg **Cloudflared** → **Next**.
4. **Tunnel name**: `oncue` → **Save tunnel**.
5. Under **Choose your environment** vælg **Docker**. Kopiér den lange token efter `--token` i kommandoen (start med `eyJ…`). Kør ikke kommandoen – containeren ligger i stacken.
6. Tryk **Next**.
7. **Public hostname**:
   - **Subdomain**: `oncue`
   - **Domain**: `kocheng.dk`
   - **Path**: (tom)
   - **Service Type**: `HTTP`
   - **URL**: `oncue:8000`
8. Tryk **Save tunnel**.
9. Læg tokenen ind i Portainer som miljøvariablen `TUNNEL_TOKEN` (se ovenfor), og tryk **Update the stack**.
10. Når `oncue-tunnel` kører, står tunnelen som **Healthy** i Cloudflare, og `https://oncue.kocheng.dk` viser forsiden.

## Brug
1. Åbn Safari på iPhone/iPad: `https://oncue.kocheng.dk` (eller på hjemmenettet `http://<Pi-IP>:8090`) → tryk **▶ Åbn OnCue**
2. Læg den på hjemmeskærmen: **Del** → **Føj til hjemmeskærm** → **Tilføj**
3. **📷 Ny sang** → vælg fotos eller en PDF (også fra Box/iCloud via Filer) → udfyld titel og stemme → skriv orkesterkoden → **Genkend noder**. En side tager ca. ½–3 minutter på en Pi 5.
4. **✏️ Ret** → tryk på en takt for at rette pauselængde, taktart, optakt, eller indsætte/slette takter. Takter, hvor længden ikke passer, bliver listet øverst.
5. Færdige MusicXML-filer: **📷 Ny sang** → **Åbn MusicXML-fil i stedet**.
6. **Mit instrument og min stemme**: ⚙️ → **Mit instrument** og **Min stemme** (f.eks. Trompet, 3.). Biblioteket viser dit instrument først, dine stemmer får ★, og nye sange får instrument, stemme og stemning automatisk. **Vis kun mit instrument** skjuler resten.

### Biblioteket
Sangene er grupperet efter instrument (Trompet, Altsax, Fløjte …), og under hvert instrument står titel og stemme (1., 2., 3. …). Instrument og stemme kan rettes under **ⓘ**.

### Dele en sang (admin)
1. Åbn sangen → **ⓘ** → **Del sangen med en anden bruger (admin)**.
2. Skriv admin-koden, og tryk **Lav delingskode**.
3. Giv koden (f.eks. `K7Q2MX`) til modtageren.
4. Modtageren: **📷 Ny sang** → **Hent en delt sang** → skriv koden og orkesterkoden → **Hent sang**.

Koden virker i 7 dage.

## Noder fra Box (read-only)
OnCue læser kun filen og skriver aldrig noget tilbage til Box. OMR-serveren sletter sin kopi, når noderne er genkendt.

**Første gang på iPhone/iPad:**
1. Installér appen **Box** fra App Store, og log ind.
2. Åbn appen **Filer** → fanen **Gennemse** → **⋯** (øverst til højre) → **Rediger**.
3. Slå **Box** til, og tryk **OK**.

**Hent en PDF ind i OnCue:**
1. Åbn OnCue: `http://<Pi-IP>:8090`
2. Tryk **📷 Ny sang** → feltet **Fotos / PDF** → **Vælg fil** / **Gennemse**.
3. Vælg **Box** under **Placeringer**, og find PDF'en med din stemme.
4. Udfyld titel og stemme, skriv orkesterkoden, og tryk **Genkend noder**.

## Miljøvariabler
| Variabel | Standard | Betydning |
|---|---|---|
| `ACCESS_CODE` | (tom = ingen kode) | Orkesterkode til OMR-serveren |
| `ONCUE_PORT` | 8090 | Port på Pi'en |
| `ADMIN_CODE` | (tom = deling slået fra) | Admin-kode til at lave delingskoder |
| `TUNNEL_TOKEN` | – | Token til Cloudflare Tunnel |
| `SHARE_TTL` | 604800 | Sekunder en delingskode virker (7 dage) |
| `MAX_PAGES` | 12 | Højst sider pr. upload |
| `MAX_SIDE` | 3600 | Større fotos bliver skaleret ned (px) |
| `HOMR_TIMEOUT` | 1500 | Sekunder pr. side før opgivelse |
| `JOB_TTL` | 3600 | Sekunder før et ikke-hentet job bliver slettet |

## Godt at vide
- homr bruger op til ca. 2 GB RAM, mens den genkender en side (grænse 3 GB i compose-filen).
- Uden HTTPS virker alt undtagen offline-cache. Skal andre bruge appen hjemmefra, så sæt den bag HTTPS (f.eks. Cloudflare Tunnel eller Nginx Proxy Manager).
- Noder er ophavsretligt beskyttede. OnCue deler ikke noder mellem brugere – hver musiker importerer sine egne stemmer.

## Tredjepart
- [homr](https://github.com/liebharc/homr) – optisk nodegenkendelse
- [OpenSheetMusicDisplay](https://opensheetmusicdisplay.org/) – nodevisning
- Trompetlyde fra MusyngKite General MIDI-soundfont via [midi-js-soundfonts](https://github.com/gleitz/midi-js-soundfonts)
