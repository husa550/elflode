#!/usr/bin/env python3
# elflode-fetch.py - hamtar elpriser, kraftslag och flodesdata fran ENTSO-E
# Transparency Platform och skriver elflode-data.json, som index.html laser.
# Datafilen har samma nyckelformat som Electricity Maps API v3.
#
# Anvandning:
#   python3 elflode-fetch.py                  # skriver elflode-data.json bredvid skriptet
#   python3 elflode-fetch.py /sokvag/fil.json # skriver till valfri fil
#   python3 elflode-fetch.py --loop           # kor om och om igen var 15:e minut
#
# ENTSO-E-token (din egen, gratis) lases i den har ordningen:
#   1. miljovariabeln ENTSOE_TOKEN
#   2. filen ~/.config/elflode/entsoe-token
# Lagg ALDRIG token i webbmappen eller i git.
# Kraver bara Python 3.8+ (inga extra paket).
import json, os, sys, time, concurrent.futures, urllib.error, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

VERSION = 2
TOKEN_FIL = os.path.expanduser("~/.config/elflode/entsoe-token")
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
LOOP = "--loop" in sys.argv[1:]
UT = os.path.abspath(ARGS[0]) if ARGS else os.path.join(os.path.dirname(os.path.abspath(__file__)), "elflode-data.json")
INTERVALL_MIN = 15
API = "https://web-api.tp.entsoe.eu/api"

EIC = {
    "SE-SE1": "10Y1001A1001A44P", "SE-SE2": "10Y1001A1001A45N",
    "SE-SE3": "10Y1001A1001A46L", "SE-SE4": "10Y1001A1001A47J",
    "NO-NO1": "10YNO-1--------2", "NO-NO2": "10YNO-2--------T", "NO-NO3": "10YNO-3--------J",
    "NO-NO4": "10YNO-4--------9", "NO-NO5": "10Y1001A1001A48H",
    "FI": "10YFI-1--------U", "DK-DK1": "10YDK-1--------W", "DK-DK2": "10YDK-2--------M",
    "DE": "10Y1001A1001A82H", "PL": "10YPL-AREA-----S", "LT": "10YLT-1001A0008Q",
    "EE": "10Y1001A1001A39I", "LV": "10YLV-1001A00074",
}
SE = ["SE-SE1", "SE-SE2", "SE-SE3", "SE-SE4"]
PRISZONER = list(EIC.keys())
GRANSER = {
    "SE-SE1": ["SE-SE2", "FI", "NO-NO4"],
    "SE-SE2": ["SE-SE1", "SE-SE3", "NO-NO3", "NO-NO4"],
    "SE-SE3": ["SE-SE2", "SE-SE4", "NO-NO1", "DK-DK1", "FI"],
    "SE-SE4": ["SE-SE3", "DK-DK2", "DE", "PL", "LT"],
}
# ENTSO-E produktionstyp -> Electricity Maps-nyckel
PSR = {
    "B01": "biomass", "B17": "biomass", "B02": "coal", "B05": "coal", "B03": "gas", "B04": "gas",
    "B06": "oil", "B07": "oil", "B08": "oil", "B09": "geothermal", "B10": "hydro discharge",
    "B11": "hydro", "B12": "hydro", "B13": "unknown", "B14": "nuclear", "B15": "unknown",
    "B16": "solar", "B18": "wind", "B19": "wind", "B20": "unknown", "B25": "battery discharge",
}
TYPER = ["nuclear", "geothermal", "biomass", "coal", "wind", "solar", "hydro", "gas", "oil",
         "unknown", "hydro discharge", "battery discharge"]
FOSSIL = {"coal", "gas", "oil"}
FORNYBART = {"wind", "solar", "hydro", "biomass", "geothermal"}
# Livscykelfaktorer g CO2eq/kWh (IPCC-niva). "unknown" = ENTSO-E "Other", i Sverige mest
# kraftvarme pa biobransle/avfall, darfor biomassafaktor i stallet for EM:s fossila 700.
CO2 = {"nuclear": 12, "geothermal": 38, "biomass": 230, "coal": 820, "wind": 11, "solar": 45,
       "hydro": 24, "gas": 490, "oil": 650, "unknown": 230, "hydro discharge": 24,
       "battery discharge": 0}


def ts(dt): return dt.strftime("%Y%m%d%H%M")
def iso(dt): return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def hamta(token, **p):
    p["securityToken"] = token
    url = API + "?" + urllib.parse.urlencode(p)
    for forsok in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 400:   # "No matching data found" kommer som 400
                return None
            if forsok == 2: raise
        except Exception:
            if forsok == 2: raise
        time.sleep(3)


def serier(xml):
    """Returnerar lista av (TimeSeries-element, {datetime: varde}). Hanterar curveType A03."""
    if not xml: return []
    rot = ET.fromstring(xml)
    ns = rot.tag.split("}")[0] + "}" if rot.tag.startswith("{") else ""
    ut = []
    for s in rot.iter(ns + "TimeSeries"):
        kurva = s.findtext(ns + "curveType") or "A01"
        varden = {}
        for per in s.iter(ns + "Period"):
            start = datetime.strptime(per.find(ns + "timeInterval").findtext(ns + "start"), "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)
            slut = datetime.strptime(per.find(ns + "timeInterval").findtext(ns + "end"), "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)
            res = per.findtext(ns + "resolution")
            steg = {"PT15M": 15, "PT30M": 30, "PT60M": 60}.get(res, 60)
            punkter = {}
            for pt in per.iter(ns + "Point"):
                pos = int(pt.findtext(ns + "position"))
                v = pt.findtext(ns + "price.amount") or pt.findtext(ns + "quantity")
                punkter[pos] = float(v)
            antal = int((slut - start).total_seconds() // 60 // steg)
            senaste = None
            for pos in range(1, antal + 1):
                if pos in punkter: senaste = punkter[pos]
                elif kurva != "A03": continue
                if senaste is None: continue
                varden[start + timedelta(minutes=steg * (pos - 1))] = senaste
        ut.append((s, varden, ns))
    return ut


def las_token():
    t = os.environ.get("ENTSOE_TOKEN", "").strip()
    if t: return t
    if os.path.exists(TOKEN_FIL):
        t = open(TOKEN_FIL).read().strip()
        if t: return t
    sys.exit("Ingen ENTSO-E-token hittades. Satt miljovariabeln ENTSOE_TOKEN eller lagg token i "
             + TOKEN_FIL + " (se README).")


def main():
    token = las_token()
    nu = datetime.now(timezone.utc)
    fran, till = nu - timedelta(hours=26), nu + timedelta(hours=38)
    D = {}

    # --- Priser (dagen-fore), EUR/MWh ---
    jobb = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for z in PRISZONER:
            jobb[("pris", z)] = ex.submit(hamta, token, documentType="A44", in_Domain=EIC[z], out_Domain=EIC[z],
                                          periodStart=ts(fran), periodEnd=ts(till))
        for z, grannar in GRANSER.items():
            for g in grannar:
                for a, b in ((z, g), (g, z)):
                    if ("flode", a, b) not in jobb:
                        jobb[("flode", a, b)] = ex.submit(hamta, token, documentType="A11", out_Domain=EIC[a], in_Domain=EIC[b],
                                                          periodStart=ts(fran), periodEnd=ts(nu + timedelta(hours=1)))
        for z in SE:
            jobb[("prod", z)] = ex.submit(hamta, token, documentType="A75", processType="A16", in_Domain=EIC[z],
                                          periodStart=ts(fran), periodEnd=ts(nu + timedelta(hours=1)))
    svar = {}
    for k, f in jobb.items():
        try: svar[k] = f.result()
        except Exception as e:
            print("fel", k, e, file=sys.stderr); svar[k] = None

    for z in PRISZONER:
        rader = {}
        for s, v, ns in serier(svar[("pris", z)]):
            rader.update(v)
        if not rader: continue
        # "latest" = aktuell kvart; historik/prognos som timmedel (sidan ritar en stapel per timme)
        nu_kv = [t for t in sorted(rader) if t <= nu]
        if nu_kv:
            D[f"price-day-ahead/latest?zone={z}"] = {"zone": z, "datetime": iso(nu_kv[-1]), "value": round(rader[nu_kv[-1]], 2),
                                                    "unit": "EUR/MWh", "isEstimated": False}
        tim = {}
        for t, v in rader.items():
            tim.setdefault(t.replace(minute=0), []).append(v)
        timmar = sorted(tim)
        rad = lambda t: {"zone": z, "datetime": iso(t), "value": round(sum(tim[t]) / len(tim[t]), 2), "unit": "EUR/MWh"}
        aktuell = nu.replace(minute=0, second=0, microsecond=0)
        D[f"price-day-ahead/history?zone={z}"] = {"zone": z, "history": [rad(t) for t in timmar if aktuell - timedelta(hours=24) <= t <= aktuell]}
        D[f"price-day-ahead/forecast?zone={z}"] = {"zone": z, "data": [rad(t) for t in timmar if t > aktuell]}

    # --- Fysiska floden per grans, MW ---
    flode = {}   # (fran, till) -> {datetime: MW}
    for z, grannar in GRANSER.items():
        for g in grannar:
            for a, b in ((z, g), (g, z)):
                if (a, b) in flode: continue
                rader = {}
                for s, v, ns in serier(svar[("flode", a, b)]):
                    for t, x in v.items(): rader[t] = rader.get(t, 0) + x
                flode[(a, b)] = rader

    # --- Produktion per kraftslag, MW ---
    for z in SE:
        prod = {}   # datetime -> {typ: MW}
        for s, v, ns in serier(svar[("prod", z)]):
            if s.find(ns + "outBiddingZone_Domain.mRID") is not None: continue   # forbrukning (pump), skippa
            typ = PSR.get(s.find(ns + "MktPSRType").findtext(ns + "psrType"), "unknown")
            for t, x in v.items():
                prod.setdefault(t, {})[typ] = prod.setdefault(t, {}).get(typ, 0) + x
        # sista tidpunkt med rimligt komplett data (minst 80 % av max antal typer)
        tider = sorted(prod)
        if not tider: continue
        maxtyper = max(len(prod[t]) for t in tider)
        tider = [t for t in tider if len(prod[t]) >= 0.8 * maxtyper]

        def breakdown(t):
            pb = {k: round(prod[t].get(k, 0)) if k in prod[t] else None for k in TYPER}
            tot = sum(v or 0 for v in pb.values())
            imp, exp = {}, {}
            for g in GRANSER[z]:
                tt = max([x for x in flode.get((g, z), {}) if x <= t] or [None], key=lambda x: x or datetime.min.replace(tzinfo=timezone.utc))
                ut_ = max([x for x in flode.get((z, g), {}) if x <= t] or [None], key=lambda x: x or datetime.min.replace(tzinfo=timezone.utc))
                inn = flode[(g, z)].get(tt, 0) if tt else 0
                ut2 = flode[(z, g)].get(ut_, 0) if ut_ else 0
                netto = inn - ut2
                imp[g] = round(max(netto, 0)); exp[g] = round(max(-netto, 0))
            fossil = sum(pb[k] or 0 for k in FOSSIL)
            fornyb = sum(pb[k] or 0 for k in FORNYBART)
            ci = round(sum((pb[k] or 0) * CO2[k] for k in TYPER) / tot) if tot else None
            return {
                "zone": z, "datetime": iso(t), "updatedAt": iso(nu), "isEstimated": False,
                "powerProductionBreakdown": pb, "powerConsumptionBreakdown": pb,
                "powerImportBreakdown": imp, "powerExportBreakdown": exp,
                "powerProductionTotal": round(tot), "powerConsumptionTotal": round(tot + sum(imp.values()) - sum(exp.values())),
                "powerImportTotal": sum(imp.values()), "powerExportTotal": sum(exp.values()),
                "fossilFreePercentage": round(100 - 100 * fossil / tot) if tot else None,
                "renewablePercentage": round(100 * fornyb / tot) if tot else None,
                "carbonIntensity": ci,
            }
        senast = breakdown(tider[-1])
        D[f"power-breakdown/latest?zone={z}"] = senast
        D[f"carbon-intensity/latest?zone={z}"] = {"zone": z, "carbonIntensity": senast["carbonIntensity"],
                                                   "datetime": senast["datetime"], "updatedAt": iso(nu), "isEstimated": False}
        hist = [breakdown(t) for t in tider if t >= nu - timedelta(hours=24)]
        # (sidan anvander bara flodeshistoriken, inte mix-/CO2-historik)
        D[f"electricity-flows/history?zone={z}"] = {"zone": z, "history": [
            {"datetime": h["datetime"], "import": h["powerImportBreakdown"], "export": h["powerExportBreakdown"]} for h in hist]}

    D["_meta"] = {"version": VERSION, "source": "ENTSO-E Transparency Platform", "updatedAt": iso(nu)}
    tmp = UT + ".tmp"
    with open(tmp, "w") as f: json.dump(D, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, UT)
    print(f"elflode-fetch v{VERSION}: {len(D)-1} nycklar -> {UT}")


if __name__ == "__main__":
    if not LOOP:
        main()
    else:
        while True:
            try: main()
            except SystemExit: raise
            except Exception as e: print("fel:", e, file=sys.stderr)
            time.sleep(INTERVALL_MIN * 60)
