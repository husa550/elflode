# Elen just nu

En fristående webbsida som visar hur elen flödar i och runt Sverige just nu: elpriser per elområde, import och export mot grannländerna, vad Sverige producerar, koldioxid per elområde och spotpriset idag och imorgon.

All data kommer från den öppna **ENTSO-E Transparency Platform**. Du kör allt själv, på din egen dator, server eller Raspberry Pi, med din egen gratis ENTSO-E-token. Inget konto hos någon annan, ingen molntjänst och ingen spårning.

![Skärmbild av Elen just nu](docs/skarmbild.jpg)

*English summary: A self-hosted Swedish dashboard showing live electricity prices, cross-border flows, production mix and CO2 intensity for Sweden's four bidding zones, built on the free ENTSO-E Transparency Platform API. You need your own free ENTSO-E API token and Python 3.8+. No other dependencies.*

---

## Innehåll

- [Vad sidan visar](#vad-sidan-visar)
- [Hur det fungerar](#hur-det-fungerar)
- [Det här behöver du](#det-här-behöver-du)
- [Steg 1: Skaffa en ENTSO-E-token](#steg-1-skaffa-en-entso-e-token)
- [Steg 2: Ladda ner elflode](#steg-2-ladda-ner-elflode)
- [Steg 3: Spara din token](#steg-3-spara-din-token)
- [Steg 4: Hämta data första gången](#steg-4-hämta-data-första-gången)
- [Steg 5: Visa sidan](#steg-5-visa-sidan)
- [Steg 6: Uppdatera automatiskt](#steg-6-uppdatera-automatiskt)
- [Köra på en riktig webbserver](#köra-på-en-riktig-webbserver)
- [Felsökning](#felsökning)
- [Datakällor och tack](#datakällor-och-tack)
- [Integritet](#integritet)
- [Licens](#licens)

---

## Vad sidan visar

| Ruta | Innehåll |
|---|---|
| Sverige mot utlandet | Om Sverige importerar eller exporterar el just nu, och hur mycket |
| Elpris SE3 nu | Aktuellt spotpris i öre/kWh |
| Produktion / förbrukning | Hur mycket Sverige producerar jämfört med vad vi gör av med |
| Fossilfritt | Andel fossilfri och förnybar el, samt koldioxid per kWh |
| Flödet just nu | Karta med animerade flöden mellan elområden och grannländer. Områdets färg visar elpriset (grönt billigt, rött dyrt) |
| Per land | Import och export mot Norge, Finland, Danmark, Tyskland, Polen och Litauen |
| Vad Sverige producerar | Fördelning på vattenkraft, kärnkraft, vind, sol och övrigt |
| Koldioxid per elområde | Gram CO₂ per kWh, beräknat ur kraftslagsmixen |
| Elpris idag och imorgon | Timstaplar för SE1–SE4, billigaste 3 timmarna, lägsta och högsta pris framåt |
| Priser i grannskapet | Spotpris i närliggande elområden, sorterat |
| Senaste 24 timmarna | Sveriges nettoflöde mot utlandet över dygnet |

Sidan laddar om datan var 5:e minut av sig själv, så den passar bra på en vägg-TV, surfplatta eller som flik i webbläsaren.

---

## Hur det fungerar

```
  ENTSO-E (API)                    din dator / server
 ┌──────────────┐   var 15:e   ┌──────────────────────┐   var 5:e   ┌──────────────┐
 │ priser       │   minut      │  elflode-fetch.py    │   minut     │  index.html  │
 │ produktion   │ ───────────► │  skriver             │ ──────────► │  i webb-     │
 │ flöden       │   (token)    │  elflode-data.json   │  (ingen     │  läsaren     │
 └──────────────┘              └──────────────────────┘   token)    └──────────────┘
```

Projektet består av två delar:

- **`elflode-fetch.py`** hämtar priser, produktion och fysiska flöden från ENTSO-E och sparar allt i filen `elflode-data.json`. Det är bara det här skriptet som använder din token.
- **`index.html`** läser `elflode-data.json` och ritar sidan. Den innehåller ingen token och pratar aldrig med ENTSO-E direkt.

Det betyder att din token stannar på din egen dator och aldrig syns för den som tittar på sidan.

---

## Det här behöver du

- **Python 3.8 eller nyare.** Inga extra paket behövs, skriptet använder bara Pythons standardbibliotek.
  - Linux och Raspberry Pi OS: finns oftast redan installerat.
  - macOS: finns oftast redan. Annars `brew install python` eller ladda ner från [python.org](https://www.python.org/downloads/).
  - Windows: ladda ner från [python.org](https://www.python.org/downloads/). Kryssa i **"Add python.exe to PATH"** under installationen.
- **En gratis ENTSO-E-token** (se steg 1).
- **En webbläsare** för att titta på sidan.

Testa att Python fungerar genom att öppna en terminal (på Windows: Kommandotolken eller PowerShell) och skriva:

```bash
python3 --version
```

På Windows heter kommandot ofta `python` eller `py` i stället för `python3`. Använd det namn som fungerar hos dig i alla kommandon nedan.

---

## Steg 1: Skaffa en ENTSO-E-token

ENTSO-E är samarbetsorganisationen för Europas stamnätsoperatörer. Deras data är gratis, men du behöver en egen nyckel (token) för att hämta den via API:t. Det tar normalt några dagar att få tillgång.

1. Gå till [transparency.entsoe.eu](https://transparency.entsoe.eu/) och registrera ett konto. Bekräfta kontot via länken i mejlet du får.
2. Skicka ett mejl till **transparency@entsoe.eu** med:
   - Ämnesrad: `Restful API access`
   - I texten: den e-postadress du registrerade kontot med
3. Vänta på bekräftelse. ENTSO-E skriver att det tar upp till 3 arbetsdagar.
4. Logga in på Transparency Platform, gå till **My Account Settings** och klicka på **Generate a new token**.
5. Kopiera token. Den ser ut ungefär som `a1b2c3d4-e5f6-...`.

Officiell beskrivning: [How to get security token](https://transparencyplatform.zendesk.com/hc/en-us/articles/12845911031188-How-to-get-security-token)

> **Dela aldrig din token.** Lägg den inte i HTML-filen, inte i git och inte på en publik webbplats.

---

## Steg 2: Ladda ner elflode

**Med git:**

```bash
git clone https://github.com/husa550/elflode.git
cd elflode
```

**Utan git:** Klicka på den gröna knappen **Code** högst upp på GitHub-sidan och välj **Download ZIP**. Packa upp mappen där du vill ha den, till exempel `~/elflode` på Linux/macOS eller `C:\elflode` på Windows.

Mappen ska innehålla bland annat:

```
elflode/
├── index.html
├── elflode-fetch.py
├── README.md
└── exempel/systemd/
```

---

## Steg 3: Spara din token

Skriptet letar efter token på två ställen, i den här ordningen:

1. Miljövariabeln `ENTSOE_TOKEN`
2. Filen `~/.config/elflode/entsoe-token`

Det enklaste och säkraste är filen, eftersom den ligger utanför elflode-mappen och därför aldrig följer med om du delar mappen eller laddar upp den någonstans.

**Linux, macOS och Raspberry Pi:**

```bash
mkdir -p ~/.config/elflode
nano ~/.config/elflode/entsoe-token
```

Klistra in din token, spara med `Ctrl+O`, tryck Enter och avsluta med `Ctrl+X`. Lås sedan filen så att bara du kan läsa den:

```bash
chmod 600 ~/.config/elflode/entsoe-token
```

**Windows (PowerShell):**

```powershell
New-Item -ItemType Directory -Force "$HOME\.config\elflode" | Out-Null
Set-Content -NoNewline "$HOME\.config\elflode\entsoe-token" "DIN-TOKEN-HÄR"
```

Byt `DIN-TOKEN-HÄR` mot din riktiga token.

**Alternativ: miljövariabel** (bra i till exempel Docker):

```bash
export ENTSOE_TOKEN="din-token-här"
```

---

## Steg 4: Hämta data första gången

Stå i elflode-mappen och kör:

```bash
python3 elflode-fetch.py
```

Det tar oftast 10–30 sekunder. När det är klart skrivs något i stil med:

```
elflode-fetch v2: 63 nycklar -> /home/du/elflode/elflode-data.json
```

Nu finns filen `elflode-data.json` bredvid `index.html`.

Vill du spara datafilen någon annanstans, till exempel direkt i en webbservers mapp, anger du sökvägen som argument:

```bash
python3 elflode-fetch.py /var/www/html/elflode-data.json
```

Datafilen måste alltid ligga **i samma mapp som `index.html`**.

---

## Steg 5: Visa sidan

Sidan måste visas via en webbserver. Om du dubbelklickar på `index.html` så att den öppnas som `file://...` blockerar webbläsaren inläsningen av datafilen och sidan blir tom.

Python har en enkel webbserver inbyggd. Stå i elflode-mappen och kör:

```bash
python3 -m http.server 8090
```

Öppna sedan **http://localhost:8090/** i webbläsaren.

Vill du titta från en annan enhet i hemmet (mobil, surfplatta, TV) använder du datorns IP-adress i stället för `localhost`, till exempel `http://192.168.1.50:8090/`. Datorns IP-adress hittar du med `hostname -I` (Linux), i Systeminställningar → Nätverk (macOS) eller med `ipconfig` (Windows).

> Den inbyggda servern är tänkt för hemmanätverket. Öppna inte porten mot internet.

---

## Steg 6: Uppdatera automatiskt

Sidan läser om datafilen var 5:e minut, men filen måste uppdateras av skriptet. ENTSO-E publicerar ny data ungefär var 15:e minut, så det är lagom att köra skriptet lika ofta. Kör det inte oftare än så, det ger ingen färskare data och belastar bara API:t i onödan.

Välj **ett** av sätten nedan.

### Alternativ A: Enklast, låt skriptet gå i en loop

Fungerar på alla system. Skriptet hämtar data, väntar 15 minuter och hämtar igen, så länge terminalfönstret är öppet:

```bash
python3 elflode-fetch.py --loop
```

Bra för att testa, men det stannar när du stänger fönstret eller startar om datorn. För en dator som står på hela tiden är B, C eller D bättre.

### Alternativ B: Linux och Raspberry Pi med systemd (rekommenderas)

I mappen `exempel/systemd/` finns färdiga filer. De utgår från att elflode ligger i `~/elflode`. Ligger den någon annanstans ändrar du raden `ExecStart` i `elflode-fetch.service`.

```bash
mkdir -p ~/.config/systemd/user
cp exempel/systemd/elflode-fetch.service exempel/systemd/elflode-fetch.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now elflode-fetch.timer
```

Se till att tjänsten körs även när du inte är inloggad:

```bash
sudo loginctl enable-linger $USER
```

Kontrollera att timern är igång och när den kör nästa gång:

```bash
systemctl --user list-timers | grep elflode
```

Läs loggen om något strular:

```bash
journalctl --user -u elflode-fetch.service -n 30
```

### Alternativ C: Linux eller macOS med cron

Öppna cron-tabellen:

```bash
crontab -e
```

Lägg till den här raden (byt sökvägen till din elflode-mapp):

```
2-59/15 * * * * /usr/bin/python3 /home/du/elflode/elflode-fetch.py >> /tmp/elflode.log 2>&1
```

Den kör skriptet 2, 17, 32 och 47 minuter efter varje heltimme. Kontrollera var din Python ligger med `which python3`.

Tänk på att cron inte läser in miljövariabler från ditt skal, så använd **token-filen** från steg 3 och inte `ENTSOE_TOKEN`.

### Alternativ D: Windows med Schemaläggaren

1. Öppna **Schemaläggaren** (Task Scheduler) via Start-menyn.
2. Välj **Skapa enkel aktivitet**, ge den namnet "elflode" och välj **Dagligen**.
3. Under **Åtgärd**, välj **Starta ett program**:
   - Program: `python` (eller hela sökvägen, t.ex. `C:\Users\du\AppData\Local\Programs\Python\Python313\python.exe`)
   - Argument: `elflode-fetch.py`
   - Starta i: `C:\elflode`
4. Slutför. Högerklicka sedan på aktiviteten → **Egenskaper** → fliken **Utlösare** → **Redigera** och kryssa i **Upprepa aktiviteten var: 15 minuter** under en varaktighet av **Obegränsat**.

Webbservern (`python -m http.server 8090`) behöver också vara igång. Den kan du starta på samma sätt, med utlösaren **Vid start**.

---

## Köra på en riktig webbserver

Har du redan nginx, Apache, Caddy eller liknande räcker det att:

1. kopiera `index.html` till en mapp som webbservern visar, och
2. låta skriptet skriva datafilen till samma mapp:

```bash
python3 elflode-fetch.py /var/www/elflode/elflode-data.json
```

Använd i så fall samma sökväg i systemd- eller cron-raden. Kopiera **inte** `elflode-fetch.py` eller token-filen till webbmappen.

---

## Felsökning

**"Ingen ENTSO-E-token hittades"**
Skriptet hittar varken miljövariabeln eller token-filen. Kontrollera att filen heter exakt `entsoe-token` (utan `.txt` på slutet) och ligger i `~/.config/elflode/`. På Windows döljer Utforskaren ibland filändelser, så filen kan heta `entsoe-token.txt` utan att det syns.

**Sidan visar "Kunde inte hämta eldata: elflode-data.json svarade 404"**
Datafilen finns inte där sidan letar. Kör `python3 elflode-fetch.py` och kontrollera att `elflode-data.json` hamnar i samma mapp som `index.html`.

**Sidan är tom eller visar bara "Hämtar data…"**
Du har troligen öppnat filen direkt (`file://...`). Starta webbservern enligt steg 5 och gå till `http://localhost:8090/`.

**`HTTP Error 401` eller `403` när skriptet körs**
ENTSO-E godtar inte din token. Antingen har du inte fått API-tillgång än (steg 1, punkt 2–3) eller så är token felkopierad. Kontrollera att det inte följde med mellanslag eller radbrytningar.

**Skriptet skriver `fel ('flode', ...)` men blir klart ändå**
ENTSO-E saknar ibland data för en enskild gräns eller timme. Skriptet hoppar över det som saknas och sidan visar det som finns. Det rättar oftast till sig vid nästa körning.

**Siffrorna ser några timmar gamla ut**
Rubriken visar tiden för den senaste kompletta produktionsdatan. ENTSO-E kan ligga efter med upp till någon timme, särskilt för produktionsdata. Status-raden längst ner visar när datafilen senast hämtades.

**Åland har inget pris**
ENTSO-E publicerar inget eget spotpris för Åland, så området visas grått.

---

## Datakällor och tack

- **[ENTSO-E Transparency Platform](https://transparency.entsoe.eu/)** – spotpriser (dagen-före, ursprungligen från Nord Pool), produktion per kraftslag och fysiska flöden mellan elområden.
- **[Frankfurter](https://frankfurter.dev/)** – växelkursen EUR→SEK från Europeiska centralbanken, för att räkna om priser till öre/kWh. Hämtas direkt av webbläsaren. Går den inte att nå används 11 kr per euro.
- **[Electricity Maps](https://github.com/electricitymaps/electricitymaps-contrib)** – elområdenas gränser på kartan är förenklade från deras öppna projekt. Datafilens format följer också deras API v3.
- **Typsnitt:** Barlow och Barlow Semi Condensed via Google Fonts.

### Om beräkningarna

- **Koldioxid** räknas fram ur produktionsmixen med livscykelfaktorer på IPCC-nivå (g CO₂ per kWh). Import räknas inte med. ENTSO-E:s kategori "Other" räknas som biobränsle, eftersom den i Sverige mest är kraftvärme på biobränsle och avfall.
- **Förbrukning** uppskattas som produktion plus import minus export.
- **Elpriser** visas utan moms, nätavgift och elskatt.

Siffrorna är till för att ge en bild av läget, inte för att användas som underlag för handel eller fakturering.

---

## Integritet

- Ingen spårning, ingen statistik och inga cookies.
- Din ENTSO-E-token stannar på din egen dator.
- Webbläsaren hämtar typsnitt från Google Fonts och växelkursen från Frankfurter. Vill du undvika externa anrop helt kan du ta bort de tre raderna med `fonts.googleapis.com` / `fonts.gstatic.com` i början av `index.html`. Då används webbläsarens standardtypsnitt i stället.

---

## Licens

MIT – se [LICENSE](LICENSE). Du får använda, ändra och dela koden fritt.
