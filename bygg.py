"""Bygger nettstedet «Innovasjon i Prehospital klinikk».

Leser innhold.json, sjekker at innholdet er gyldig, og skriver ferdige
sider til mappen public/. Krever bare Python 3.9 eller nyere.

Bruk:
    python bygg.py            bygg sidene
    python bygg.py --sjekk    bare sjekk innholdet, ikke bygg
"""
import datetime
import html
import json
import shutil
import sys
import urllib.parse
from pathlib import Path

ROT = Path(__file__).parent
MALER = ROT / "maler"
IKONER = {"hjerte", "mikrofon", "ratt", "video", "kart", "skjema", "ct", "ambulanse", "drone"}
MND = ["januar", "februar", "mars", "april", "mai", "juni", "juli",
       "august", "september", "oktober", "november", "desember"]

# Sidene i menyen: filnavn, mal, menytekst, tittel, beskrivelse
SIDER = [
    ("index.html", "forside.html", "Prosjekter", "Innovasjon i Prehospital klinikk",
     "Oversikt over innovasjoner og prosjekter i Prehospital klinikk: hvor hvert prosjekt står på veien fra idé til drift."),
    ("nytt.html", "nytt.html", "Siste nytt", "Siste nytt · Innovasjon i Prehospital klinikk",
     "Det siste som har skjedd i innovasjonsprosjektene i Prehospital klinikk."),
    ("ideer.html", "ideer.html", "Ideer", "Ideer og forslag · Innovasjon i Prehospital klinikk",
     "Slik blir ideer og forslag tatt imot i Prehospital klinikk, og slik sender du inn din egen."),
    ("stepup.html", "stepup.html", "Hva er Step Up?", "Hva er Step Up? · Innovasjon i Prehospital klinikk",
     "Step Up er metoden Prehospital klinikk bruker for å utrede ideer før det besluttes noe."),
    ("kontakt.html", "kontakt.html", "Kontakt", "Kontakt · Innovasjon i Prehospital klinikk",
     "Kontakt fagsjef innovasjon i Prehospital klinikk."),
]

NEDTELLING_SKRIPT = """<script>
{
const idag=new Date();idag.setHours(0,0,0,0);
document.querySelectorAll('[data-dato]').forEach(el=>{const [y,m,d]=el.dataset.dato.split('-').map(Number);
const n=Math.round((new Date(y,m-1,d)-idag)/86400000);
if(n<0){el.closest('li').remove();return}
el.textContent=n===0?'i dag':n===1?'i morgen':'om '+n+' dager';});
}
</script>"""

FILTER_SKRIPT = """<script>
{
const f=document.getElementById('filter');
if(f){const knapper=f.querySelectorAll('button');const kort=document.querySelectorAll('.kort');
f.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;const t=b.dataset.t;
knapper.forEach(k=>k.setAttribute('aria-pressed',String(k===b)));
kort.forEach(k=>{k.hidden=!(t==='Alle'||k.dataset.tj.split('|').includes(t))});});}
}
</script>"""


def e(tekst):
    """Escaper tekst slik at den aldri tolkes som HTML."""
    return html.escape(str(tekst if tekst is not None else ""), quote=True)


def dato(iso, alltid_aar=False):
    if not iso:
        return ""
    d = datetime.date.fromisoformat(iso)
    aar = "" if (d.year == datetime.date.today().year and not alltid_aar) else f" {d.year}"
    return f"{d.day}. {MND[d.month - 1]}{aar}"


def sjekk(data):
    """Returnerer en liste med feil. Tom liste betyr at innholdet er gyldig."""
    feil = []
    for felt in ("oppdatert", "navn", "rolle", "kontakt", "epost", "tjenester", "steg", "prosjekter"):
        if felt not in data:
            feil.append(f"mangler feltet «{felt}» øverst i filen")
    antall_steg = len(data.get("steg", []))
    koder = set()
    for p in data.get("prosjekter", []):
        k = p.get("kode", "?")
        for felt in ("kode", "navn", "kort", "tjenester", "steg", "fase", "neste", "kontakt", "synlighet"):
            if felt not in p:
                feil.append(f"{k}: mangler feltet «{felt}»")
        if k in koder:
            feil.append(f"{k}: koden er brukt to ganger")
        koder.add(k)
        if {k, p.get("portefolje")} & set(data.get("utelatt", [])):
            feil.append(f"{k}: står i «utelatt», men har likevel et prosjektkort")
        if not isinstance(p.get("steg"), int) or not 0 <= p.get("steg", -1) < antall_steg:
            feil.append(f"{k}: «steg» må være et tall fra 0 til {antall_steg - 1}")
        if p.get("synlighet") not in ("åpen", "skjult"):
            feil.append(f"{k}: «synlighet» må være «åpen» eller «skjult»")
        if p.get("ikon") and p["ikon"] not in IKONER:
            feil.append(f"{k}: ukjent ikon «{p['ikon']}». Bruk et av: {', '.join(sorted(IKONER))}")
        if p.get("bilde") and not (ROT / p["bilde"]).is_file():
            feil.append(f"{k}: finner ikke bildet «{p['bilde']}»")
        if p.get("bilde") and not p.get("bildetekst"):
            feil.append(f"{k}: bildet trenger en kort beskrivelse i «bildetekst»")
        for t in p.get("tjenester", []):
            if t not in data.get("tjenester", []):
                feil.append(f"{k}: ukjent tjeneste «{t}»")
        datoer = [p.get("neste", {}).get("dato")] + ([p["nytt"].get("dato")] if p.get("nytt") else [])
        for d in datoer:
            if d:
                try:
                    datetime.date.fromisoformat(d)
                except ValueError:
                    feil.append(f"{k}: datoen «{d}» må skrives ÅÅÅÅ-MM-DD")
    for nokkel in ("toppbilde", "tallbilde"):
        x = data.get(nokkel)
        if x and not (ROT / x.get("bilde", "")).is_file():
            feil.append(f"{nokkel}: finner ikke bildet «{x.get('bilde')}»")
        if x and not x.get("tekst"):
            feil.append(f"{nokkel}: bildet trenger en kort beskrivelse i «tekst»")
    for a in data.get("avsluttet", []):
        try:
            datetime.date.fromisoformat(a.get("dato", ""))
        except ValueError:
            feil.append(f"{a.get('kode', '?')}: avsluttet-datoen må skrives ÅÅÅÅ-MM-DD")
    return feil


def ikon(navn, klasse=""):
    if not navn:
        return ""
    return f'<svg class="{klasse}" viewBox="0 0 96 96" aria-hidden="true"><use href="#i-{e(navn)}"/></svg>'


def hendelser(data, synlige):
    h = [(p["nytt"]["dato"], p) for p in synlige if p.get("nytt")]
    h.sort(key=lambda x: x[0], reverse=True)
    return h


def forside(data, synlige):
    steg = data["steg"]
    rute = []
    for i, s in enumerate(steg):
        her = [p for p in synlige if p["steg"] == i]
        antall = len(her) + (data.get("ideer", 0) if i == 0 else 0)
        if her:
            koder = "".join(f'<a href="#p-{e(p["kode"])}">{e(p["kode"])}</a>' for p in her)
        elif i == 0 and data.get("ideer"):
            koder = '<a href="ideer.html">Se ideer</a>'
        else:
            koder = "<em>Ingen ennå</em>"
        if s["navn"] == "Step Up":
            koder += '<a href="stepup.html" class="hva">Hva er Step Up?</a>'
        rute.append(
            f'<li class="st{" drift" if i == len(steg) - 1 else ""}"><div class="prikk"></div>'
            f'<div class="sth"><b>{antall}</b><h2>{e(s["navn"])}</h2></div><p>{e(s["tekst"])}</p>'
            f'<div class="koder">{koder}</div></li>')

    brukt = ["Alle"] + [t for t in data["tjenester"] if any(t in p["tjenester"] for p in synlige)]
    filter_html = "".join(
        f'<button type="button" data-t="{e(t)}" aria-pressed="{"true" if t == "Alle" else "false"}">{e(t)}</button>'
        for t in brukt)

    kort = []
    for p in sorted(synlige, key=lambda p: -p["steg"]):
        spor = "".join(
            f'<i class="{"pa" if i < p["steg"] else "na" if i == p["steg"] else ""}{" drift" if i == len(steg) - 1 else ""}"></i>'
            for i in range(len(steg)))
        n = p["neste"]
        neste = e(n["hva"]) + (f' · <span class="dato">{e(dato(n["dato"]))}</span>' if n.get("dato")
                               else ' · <span class="tom">dato ikke satt</span>')
        nytt = (f'<span class="dato">{e(dato(p["nytt"]["dato"]))}</span>: {e(p["nytt"]["tekst"])}' if p.get("nytt")
                else '<span class="tom">Ingenting nytt ennå</span>')
        if p.get("bilde"):
            topp = (f'<div class="kbilde foto"><img src="{e(p["bilde"])}" alt="{e(p["bildetekst"])}" loading="lazy">'
                    f'<span class="kode">{e(p["kode"])}</span></div>')
        else:
            topp = f'<div class="kbilde">{ikon(p.get("ikon"))}<span class="kode">{e(p["kode"])}</span></div>'
        kort.append(
            f'<article class="kort" id="p-{e(p["kode"])}" data-tj="{e("|".join(p["tjenester"]))}">{topp}'
            f'<div class="ktopp"><h3>{e(p["navn"])}</h3>'
            f'<div class="tj">{e(" · ".join(p["tjenester"]))}</div></div>'
            f'<p class="kf">{e(p["kort"])}</p><div class="spor" aria-hidden="true">{spor}</div>'
            f'<p class="fase"><b>{e(steg[p["steg"]]["navn"])}</b> · {e(p["fase"])}</p>'
            f'<div class="kfot"><div class="rad"><span>Neste steg</span><span>{neste}</span></div>'
            f'<div class="rad"><span>Siste nytt</span><span>{nytt}</span></div>'
            f'<div class="rad"><span>Kontakt</span><span>{e(p["kontakt"])}</span></div></div></article>')

    k = kommende(synlige)
    neste_txt = (f'<p class="neste"><b>Neste:</b> {e(dato(k[0]["neste"]["dato"]))} · {e(k[0]["kode"])}: {e(k[0]["neste"]["hva"])}</p>'
                 if k else "")
    h = hendelser(data, synlige)
    siste = (f'<p><b>{e(dato(h[0][0]))}</b> · {e(h[0][1]["kode"])}: {e(h[0][1]["nytt"]["tekst"])}</p>'
             if h else "<p>Ingenting nytt ennå.</p>")
    snarveier = f'''<style>
.snar{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}}
@media (max-width:900px){{.snar{{grid-template-columns:1fr}}}}
.snar a{{position:relative;display:flex;flex-direction:column;gap:6px;text-decoration:none;border-radius:16px;padding:22px 22px 22px 112px;min-height:150px;transition:transform .15s}}
.snar a:hover{{transform:translateY(-2px)}}
.snar svg{{position:absolute;left:20px;top:22px;width:76px;height:76px}}
.snar h2{{font-size:22px}}
.snar p{{margin:0;font-size:15px}}
.snar .gaa{{margin-top:auto;font-weight:600;font-size:14px}}
.snar .neste{{border-top:1px solid var(--line);padding-top:6px}}
.s1{{background:var(--lys)}}.s2{{background:var(--gulf)}}.s3{{background:var(--sagef)}}
</style>
<section class="band" style="padding-top:0"><div class="inner snar">
  <a class="s1" href="nytt.html">{ikon("avis")}<h2>Siste nytt</h2>{siste}{neste_txt}<span class="gaa">Hva kommer, og alt som har skjedd →</span></a>
  <a class="s2" href="ideer.html">{ikon("pare")}<h2>{e(data.get("ideer", 0))} ideer vurderes</h2><p>Se hvordan en idé blir tatt imot, og send inn din egen.</p><span class="gaa">Til ideene →</span></a>
  <a class="s3" href="stepup.html">{ikon("trapp")}<h2>Hva er Step Up?</h2><p>Metoden vi bruker for å utrede en idé før det besluttes noe.</p><span class="gaa">Les om Step Up →</span></a>
</div></section>'''
    toppbilde = ""
    if data.get("toppbilde"):
        toppbilde = (f'<style>.hero{{background:linear-gradient(90deg,rgba(6,36,102,.94) 0%,rgba(6,36,102,.78) 40%,rgba(6,36,102,.35) 100%),'
                     f'linear-gradient(180deg,rgba(6,36,102,.2) 0%,rgba(6,36,102,0) 40%,rgba(6,36,102,.85) 100%),'
                     f'url({e(data["toppbilde"]["bilde"])}) center 30%/cover}}</style>')
    tallband = ""
    if data.get("tallbilde"):
        i_gang = sum(1 for p in synlige if p["steg"] == 2)
        tall = [(i_gang, "prosjekter er i gang", "#prosjekter"),
                (data.get("ideer", 0), "ideer vurderes nå", "ideer.html"),
                (len(kommende(synlige)), "milepæler kommer snart", "nytt.html")]
        celler = "".join(f'<a href="{l}"><b>{n}</b><span>{e(t)}</span></a>' for n, t, l in tall)
        tallband = f'''<style>
.tallband{{position:relative;color:#fff;background:linear-gradient(rgba(4,18,52,.74),rgba(4,18,52,.74)),url({e(data["tallbilde"]["bilde"])}) center 60%/cover;padding-block:clamp(40px,6vw,80px);padding-inline:max(5vw,16px)}}
.tallband .inner{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}}
.tallband a{{text-decoration:none;display:flex;flex-direction:column;gap:6px;padding:18px 20px;border-left:4px solid var(--kor)}}
.tallband a:hover b{{color:#F4D35E}}
.tallband b{{font-family:Archivo,sans-serif;font-size:clamp(48px,6vw,72px);line-height:1}}
.tallband span{{font-size:17px;color:#DCE6F7}}
@media (max-width:700px){{.tallband .inner{{gap:8px}}.tallband a{{padding:8px 10px;border-left-width:3px}}.tallband b{{font-size:40px}}.tallband span{{font-size:14px}}}}
</style>
<section class="tallband" aria-label="Nøkkeltall"><div class="inner">{celler}</div></section>'''
    return {"{{TOPPBILDE}}": toppbilde, "{{TALLBAND}}": tallband, "{{RUTE}}": "".join(rute), "{{FILTER}}": filter_html, "{{KORT}}": "".join(kort),
            "{{SNARVEIER}}": snarveier}


def kommende(synlige):
    idag = datetime.date.today().isoformat()
    k = [p for p in synlige if p["neste"].get("dato") and p["neste"]["dato"] >= idag]
    return sorted(k, key=lambda p: p["neste"]["dato"])


def nedtelling(iso):
    dager = (datetime.date.fromisoformat(iso) - datetime.date.today()).days
    return "i dag" if dager == 0 else "i morgen" if dager == 1 else f"om {dager} dager"


def meld_ide(data):
    emne = "Idé til innovasjon i Prehospital klinikk"
    tekst = ("Hva er problemet, og hvem merker det?\n\n\n"
             "Hvor ofte skjer det?\n\n\n"
             "Hva skjer hvis vi ikke gjør noe?\n\n\n"
             "Har du et forslag til løsning? (ikke nødvendig)\n\n\n"
             "Hvilken tjeneste eller stasjon gjelder det?\n\n\n"
             "Ikke skriv navn på pasienter eller detaljer fra konkrete oppdrag.")
    return (f'mailto:{data["epost"]}?subject={urllib.parse.quote(emne)}'
            f'&body={urllib.parse.quote(tekst)}')


def nyttside(data, synlige):
    k = kommende(synlige)
    kommer = "".join(
        f'<li class="kkort">{ikon(p.get("ikon"))}<span class="nedtelling" data-dato="{e(p["neste"]["dato"])}">'
        f'{e(nedtelling(p["neste"]["dato"]))}</span><span class="kd">{e(dato(p["neste"]["dato"]))}</span>'
        f'<h3>{e(p["neste"]["hva"])}</h3><p>{e(p["kode"])} · {e(p["navn"])}</p>'
        f'<a href="index.html#p-{e(p["kode"])}">Se prosjektet</a></li>'
        for p in k) or '<li>Ingen datoer er satt for de neste stegene ennå.</li>'
    h = hendelser(data, synlige)
    if not h:
        liste = '<li class="hend"><div></div><div class="hkort"><div></div><p>Ingenting nytt ennå.</p></div></li>'
    else:
        liste = "".join(
            f'<li class="hend"><div class="dag"><b>{datetime.date.fromisoformat(d).day}</b>'
            f'<span>{MND[datetime.date.fromisoformat(d).month - 1][:3]} {datetime.date.fromisoformat(d).year}</span></div>'
            f'<div class="hkort">{ikon(p.get("ikon"))}<div><span class="kodebit">{e(p["kode"])}</span>'
            f'<h2>{e(p["navn"])}</h2><p>{e(p["nytt"]["tekst"])}</p>'
            f'<a class="mer" href="index.html#p-{e(p["kode"])}">Se prosjektet</a></div></div></li>'
            for d, p in h)
    avsl = data.get("avsluttet", [])
    avsl_html = ""
    if avsl:
        avsl_html = ('<section class="avslband band"><div class="inner"><h2>Avsluttede saker</h2><ul>'
                     + "".join(f'<li><b>{e(a["navn"])}</b><small>{e(dato(a["dato"]))}</small>{e(a["tekst"])}</li>'
                               for a in avsl)
                     + "</ul></div></section>")
    return {"{{HENDELSER}}": liste, "{{AVSLUTTET_SEKSJON}}": avsl_html, "{{KOMMER}}": kommer}


# Hvor ambulansen står i landskapsstripen på hver underside, så den «kjører» gjennom nettstedet
STRIPE = {"nytt.html": ("nytthode", 18), "ideer.html": ("idehode", 40),
          "stepup.html": ("stephode", 62), "kontakt.html": ("konthode", 82)}


def landstripe(fil):
    if fil not in STRIPE:
        return ""
    klasse, pos = STRIPE[fil]
    return (f'<div class="stripe {klasse}" aria-hidden="true">'
            '<svg class="land" viewBox="0 0 1200 100" preserveAspectRatio="none">'
            '<path d="M0 60 L140 25 L260 55 L400 15 L520 50 L660 22 L800 52 L940 18 L1060 48 L1200 30 V100 H0Z" fill="var(--h1)"/>'
            '<path d="M0 78 C160 55 300 62 460 72 C620 82 760 58 920 66 C1040 72 1120 64 1200 68 V100 H0Z" fill="var(--h2)"/>'
            '<path d="M0 92 C200 84 400 88 600 92 C800 96 1000 86 1200 90 V100 H0Z" fill="var(--h3)"/></svg>'
            f'<svg class="bil" style="left:calc({pos}% - 52px)" viewBox="0 0 140 72"><use href="#i-bil"/></svg>'
            '<div class="vei"></div></div>')


def bygg_side(data, fil, mal, tittel, beskrivelse, bytt):
    aktiv = ' aria-current="page"'
    meny = "".join(
        f'<a href="{f}"{aktiv if f == fil else ""}>{e(navn)}</a>' for f, _, navn, _, _ in SIDER)
    side = (MALER / "ramme.html").read_text(encoding="utf-8")
    side = side.replace("{{INNHOLD}}", (MALER / mal).read_text(encoding="utf-8"))
    felles = {
        "{{TITTEL}}": e(tittel), "{{BESKRIVELSE}}": e(beskrivelse), "{{MENY}}": meny,
        "{{SKRIPT}}": {"index.html": FILTER_SKRIPT, "nytt.html": NEDTELLING_SKRIPT}.get(fil, ""),
        "{{MELD_IDE}}": e(meld_ide(data)),
        "{{LANDSTRIPE}}": landstripe(fil),
        "{{ANTIDE}}": e(data.get("ideer", 0)), "{{KONTAKT}}": e(data["kontakt"]),
        "{{KONTAKT_KORT}}": e(f'{data["rolle"].split(",")[0].lower()} {data["navn"]}'),
        "{{NAVN}}": e(data["navn"]), "{{ROLLE}}": e(data["rolle"]), "{{EPOST}}": e(data["epost"]),
        "{{OPPDATERT}}": e(dato(data["oppdatert"], alltid_aar=True)),
    }
    for nokkel, verdi in {**bytt, **felles}.items():
        side = side.replace(nokkel, verdi)
    if "{{" in side:
        start = side.index("{{")
        raise SystemExit(f"{fil}: ukjent plassholder {side[start:start + 30]}")
    return side


def main():
    data = json.loads((ROT / "innhold.json").read_text(encoding="utf-8"))
    feil = sjekk(data)
    if feil:
        print("Innholdet har feil, sidene er ikke bygget:")
        for f in feil:
            print("  -", f)
        sys.exit(1)
    if "--sjekk" in sys.argv:
        print("Innholdet er gyldig.")
        return
    synlige = [p for p in data["prosjekter"] if p["synlighet"] == "åpen"]
    ekstra = {"index.html": forside(data, synlige), "nytt.html": nyttside(data, synlige)}
    ut = ROT / "public"
    ut.mkdir(exist_ok=True)
    for fil, mal, _, tittel, beskrivelse in SIDER:
        (ut / fil).write_text(bygg_side(data, fil, mal, tittel, beskrivelse, ekstra.get(fil, {})), encoding="utf-8")
    if (ROT / "bilder").is_dir():
        shutil.copytree(ROT / "bilder", ut / "bilder", dirs_exist_ok=True)
    print(f"Bygget {len(SIDER)} sider i {ut}")


if __name__ == "__main__":
    main()
