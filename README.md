<p align="center"><img src="app/static/oncue-logo.svg" width="160" alt="OnCue logo"></p>

# OnCue

**Vær på beatet – hver gang.**

OnCue laver et foto eller en PDF af din nodestemme om til noder, du kan afspille: med metronom, indtælling, overspring af pauser, stiknoder, swing-fornemmelse (lang-kort ottendedele, hvor der står Swing) og ventilgreb. Den er lavet til musikere i harmoni- og byorkestre, der øver deres egen stemme hjemme.

KOCH Engineering, Henrik J. Koch, Denmark – https://www.linkedin.com/in/henrikjkoch/

## Indhold
- **Appen (PWA)** – afspiller, bibliotek, import og rettefunktion. Åbnes i Safari på iPhone/iPad eller Chrome på Android og kan lægges på hjemmeskærmen.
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
   - `ADMIN_CODE` = din egen admin-kode (bruges til at dele sange med andre)
9. Tryk **Deploy the stack**.
10. Under **Containers** skal `oncue` stå som **running**.

### Sådan kommer opdateringer
1. En ændring pushes til `main`.
2. GitHub Actions bygger et nyt image (ca. 15–30 minutter) og skriver det nye image-tag ind i `docker-compose.yml`.
3. Portainer opdager ændringen inden for 5 minutter, henter det nye image og genstarter containeren.

**Installer med det samme (valgfrit):** tilføj på stakken i Portainer (Stacks → oncue → Editor → Environment variables) `PORTAINER_URL` (fx `https://10.0.0.20:9443`) og `PORTAINER_TOKEN` (en adgangsnøgle fra Portainer → dit brugernavn → My account → Access tokens). Så beder OnCue selv Portainer om at hente og genstarte stakken, så snart en ny version er bygget – også når nogen trykker F5 – og bjælken øverst får **Installer nu**. Stakkens miljøvariabler sendes uændret med, nøglen forlader aldrig serveren, og tjekket hvert 5. minut bliver ved som reserve. `PORTAINER_STACK` sættes kun, hvis stakken ikke hedder `oncue`.

Øverst på siderne vises en smal bjælke, mens en ny version bygges (blå) og når den er klar til at blive installeret (orange) – den kan skjules med ×. Ved siden af versionen vises også serverens status (🖥 CPU-temperatur, CPU, RAM og disk på Raspberry Pi'en – hold musen over for detaljer; advarsler vises med rødt). Nederst i appen kan man følge det: en orange prik **ny ændring … bygges – ikke installeret endnu**, mens GitHub bygger; en rød prik **ny version …**, når den er bygget, men ikke hentet endnu; og **✓ nyeste**, når serveren kører den seneste.

Sangene på telefonerne bliver ikke berørt af opdateringer.

---

## Cloudflare Tunnel – https://oncue.kocheng.dk
OnCue bruger den Cloudflare-tunnel (cloudflared), der allerede kører på Pi'en. Der skal kun tilføjes et nyt public hostname:
1. Åbn `https://one.dash.cloudflare.com` → **Networks** → **Tunnels**.
2. Tryk på din eksisterende tunnel → **Edit** → fanen **Public Hostname** → **+ Add a public hostname**.
3. **Subdomain**: `oncue` · **Domain**: `kocheng.dk` · **Path**: (tom)
4. **Service Type**: `HTTP` · **URL**: `<Pi-IP>:8090` (samme form som dine andre containere; kører cloudflared i samme Docker-netværk som OnCue, kan `oncue:8000` bruges i stedet)
5. **Save hostname**. Åbn `https://oncue.kocheng.dk`.

Med HTTPS virker appen også offline og kan bruges hjemmefra af hele orkestret.

## Brug
1. Åbn Safari på iPhone/iPad eller Chrome på Android: `https://oncue.kocheng.dk` (eller på hjemmenettet `http://<Pi-IP>:8090`) → tryk **▶ Åbn OnCue**
2. Læg den på hjemmeskærmen:
   - iPhone/iPad (Safari): **Del** → **Føj til hjemmeskærm** → **Tilføj**
   - Android (Chrome): **⋮** øverst til højre → **Føj til startskærm** (eller **Installer app**) → **Installer**
3. **📥 Importér** → **Tag foto**, **Fotos** eller **PDF / filer** (også Box/iCloud via Filer), eller indsæt et delingslink fra Box, Dropbox, Google Drive eller OneDrive. På PC kan du også trække filer ind eller indsætte et skærmbillede med Ctrl+V. Sorter siderne med ◀ ▶ → udfyld titel og stemme → skriv orkesterkoden → **Genkend noder**. En side tager ca. ½–3 minutter på en Pi 5.
4. **✏️ Ret** → tryk på en takt for at rette pauselængde, taktart, optakt, eller indsætte/slette takter. Takter, hvor længden ikke passer, bliver listet øverst.
5. Færdige MusicXML-filer: **📥 Importér** → **Åbn MusicXML-fil i stedet**.
6. **Mit instrument og min stemme**: ⚙️ → **Mit instrument** og **Min stemme** (f.eks. Trompet, 3.). Biblioteket viser dit instrument først, dine stemmer får ★, og nye sange får instrument, stemme og stemning automatisk. **Vis kun mit instrument** skjuler resten.

### Biblioteket
Sangene er grupperet efter instrument (Trompet, Altsax, Fløjte …), og under hvert instrument står titel og stemme (1., 2., 3. …). Instrument og stemme kan rettes under **ⓘ**.

### Orkestrets lager
Et fælles lager på serveren med noder sorteret efter instrument og stemme (f.eks. Trompet → 3. stemme).

**Musiker:**
1. ⚙️ → **Mit instrument** og **Min stemme** (f.eks. Trompet og 3.).
2. ⚙️ → **📚 Orkestrets lager** → skriv orkesterkoden → **🔄 Hent min stemme**.
3. Fremover hentes nye og opdaterede stemmer automatisk, når appen åbnes. Andre stemmer kan hentes enkeltvis under **Vis lageret**.

**Admin (læg noder i lageret):**
1. Læg sangen i dit eget bibliotek (foto/PDF eller MusicXML), og ret instrument og stemme under **ⓘ**.
2. ⚙️ → **📚 Orkestrets lager** → **Admin: læg sange i lageret** → skriv admin-koden → **Læg den åbne sang i lageret**.
3. Er sangen allerede i lageret, bliver den opdateret hos alle ved næste hentning. Med admin-koden udfyldt vises også **Fjern fra lageret** ved hver sang.

Lageret ligger i volumen `oncue-data` og overlever opdateringer. Noder er ophavsretligt beskyttede – læg kun stemmer i lageret, som orkestret har rettighederne til, og del kun orkesterkoden med orkestrets medlemmer.

### Dele et link til en takt
Tryk **🔗 Del**. Modtageren lander i sangen ved den takt, du står ved (eller har klikket på), med dit tempo og evt. loop – men med sit eget instrument og sin egen stemme. Send linket med **📋 Kopiér**, **✉️ E-mail**, **💬 SMS** eller **📤 Del…** (mobil). Vælg om modtageren er i jeres orkester (sange fra lageret: permanent link, kræver orkesterkoden) eller i et andet orkester (link med en midlertidig kode i 7 dage, uden orkesterkode). Er modtageren ny i OnCue, guider appen til en gratis profil. En admin kan også lægge sangen direkte i en brugers profil.

## Dele en sang (admin)
1. Åbn sangen → **ⓘ** → **Del sangen med en anden bruger (admin)**.
2. Skriv admin-koden, og tryk **Lav delingskode**.
3. Giv koden (f.eks. `K7Q2MX`) til modtageren.
4. Modtageren: **📥 Importér** → **Hent en delt sang** → skriv koden og orkesterkoden → **Hent sang**.

Koden virker i 7 dage.

## Noder fra Box (read-only)
OnCue læser kun filen og skriver aldrig noget tilbage til Box. OMR-serveren sletter sin kopi, når noderne er genkendt.

**📦 Orkestrets Box (anbefalet):** En admin åbner **📥 Importér** → **📦 Orkestrets Box** → **Admin: sæt orkestrets Box-link**, indsætter linket og admin-koden og trykker **Gem link** (gemmes i `/data/box.json` på serveren). Alternativt sæt `BOX_LINK` i Portainer til det delte link til orkestrets Box-mappe (delt med *People with the link* / *Can view and download*). Så får importen knappen **📦 Orkestrets Box**, hvor man kan søge og bladre i mapperne og vælge en PDF – siderne med ens egen stemme vælges bagefter i sidevælgeren. Linket må aldrig stå i git, da repoet er offentligt.

**Første gang på iPhone/iPad:**
1. Installér appen **Box** fra App Store, og log ind.
2. Åbn appen **Filer** → fanen **Gennemse** → **⋯** (øverst til højre) → **Rediger**.
3. Slå **Box** til, og tryk **OK**.

**Hent en PDF ind i OnCue:**
1. Åbn OnCue: `http://<Pi-IP>:8090`
2. Tryk **📥 Importér** → **PDF / filer**.
   - Eller: i Box, tryk **Del** → **Kopiér link** (delt med "Alle med linket"), og indsæt linket i feltet **🔗 Delingslink** i OnCue → **Hent**.
3. Vælg **Box** under **Placeringer**, og find PDF'en med din stemme.
4. Udfyld titel og stemme, skriv orkesterkoden, og tryk **Genkend noder**.

## Flere admins
Under **👤 Profil → 🛠️ Admin: brugere** kan admin klikke på en bruger og sætte flueben i **🛠️ Admin**. Så kan den bruger bruge alle admin-funktioner med sin egen personlige kode – uden at kende admin-koden fra Portainer.

## Miljøvariabler
| Variabel | Standard | Betydning |
|---|---|---|
| `ACCESS_CODE` | (tom = ingen kode) | Orkesterkode til OMR-serveren |
| `ONCUE_PORT` | 8090 | Port på Pi'en |
| `ADMIN_CODE` | (tom = deling slået fra) | Admin-kode til at lave delingskoder |
| `BOX_LINK` | (tom = slået fra) | Delt Box-mappe med orkestrets noder, f.eks. `https://app.box.com/s/…` – giver knappen **📦 Orkestrets Box** i importen. Sæt den kun i Portainer, aldrig i git |
| `SHARE_TTL` | 604800 | Sekunder en delingskode virker (7 dage) |
| `MAX_PAGES` | 12 | Højst sider pr. upload |
| `MAX_SIDE` | 3600 | Større fotos bliver skaleret ned (px) |
| `HOMR_TIMEOUT` | 1500 | Sekunder pr. side før opgivelse |
| `JOB_TTL` | 3600 | Sekunder før et ikke-hentet job bliver slettet |

## Godt at vide
- homr bruger op til ca. 2 GB RAM, mens den genkender en side (grænse 3 GB i compose-filen).
- Uden HTTPS virker alt undtagen offline-cache. Skal andre bruge appen hjemmefra, så sæt den bag HTTPS (f.eks. Cloudflare Tunnel eller Nginx Proxy Manager).
- Noder er ophavsretligt beskyttede. Læg kun stemmer i orkestrets lager, som orkestret har rettighederne til, og del kun orkesterkoden med medlemmerne.

## Tredjepart
- [homr](https://github.com/liebharc/homr) – optisk nodegenkendelse (AGPL-3.0)
- [OpenSheetMusicDisplay](https://opensheetmusicdisplay.org/) – nodevisning (BSD-3-Clause)
- Instrumentlyde (trompet, fløjte, klarinet, altsax, tenorsax, horn, basun) fra MusyngKite General MIDI-soundfont via [midi-js-soundfonts](https://github.com/gleitz/midi-js-soundfonts) (CC BY-SA 3.0, omkodet)
- FastAPI (MIT), Uvicorn (BSD-3-Clause), python-multipart (Apache-2.0), pypdfium2 (Apache-2.0/BSD-3-Clause), Pillow (MIT-CMU)
