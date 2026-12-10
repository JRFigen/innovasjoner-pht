"""Bygger nettsiden «Innovasjon i Prehospital klinikk».

Leser innhold.json, sjekker at innholdet er gyldig, og skriver en ferdig
nettside til mappen public/. Krever bare Python 3.9 eller nyere.

Bruk:
    python bygg.py            bygg siden
    python bygg.py --sjekk    bare sjekk innholdet, ikke bygg
"""
import datetime
import html
import json
import shutil
import sys
from pathlib import Path

ROT = Path(__file__).parent
IKONER = {"hjerte", "mikrofon", "ratt", "video", "kart", "skjema", "ct", "ambulanse", "drone"}
MND = ["januar", "februar", "mars", "april", "mai", "juni", "juli",
       "august", "september", "oktober", "november", "desember"]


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
    for a in data.get("avsluttet", []):
        try:
            datetime.date.fromisoformat(a.get("dato", ""))
        except ValueError:
            feil.append(f"{a.get('kode', '?')}: avsluttet-datoen må skrives ÅÅÅÅ-MM-DD")
    return feil


def bygg(data):
    steg = data["steg"]
    synlige = [p for p in data["prosjekter"] if p["synlighet"] == "åpen"]

    # Rutekartet
    rute = []
    for i, s in enumerate(steg):
        her = [p for p in synlige if p["steg"] == i]
        antall = len(her) + (data.get("ideer", 0) if i == 0 else 0)
        if her:
            koder = "".join(f'<a href="#p-{e(p["kode"])}">{e(p["kode"])}</a>' for p in her)
        elif i == 0 and data.get("ideer"):
            koder = '<a href="#ideer">Se ideer</a>'
        else:
            koder = "<em>Ingen ennå</em>"
        rute.append(
            f'<li class="st{" drift" if i == len(steg) - 1 else ""}"><div class="prikk"></div>'
            f'<div class="sth"><b>{antall}</b><h2>{e(s["navn"])}</h2></div><p>{e(s["tekst"])}</p>'
            f'<div class="koder">{koder}</div></li>')

    # Filterknapper: bare tjenester som faktisk har prosjekter
    brukt = ["Alle"] + [t for t in data["tjenester"] if any(t in p["tjenester"] for p in synlige)]
    filter_html = "".join(
        f'<button type="button" data-t="{e(t)}" aria-pressed="{"true" if t == "Alle" else "false"}">{e(t)}</button>'
        for t in brukt)

    # Prosjektkort, lengst kommet først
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
                    f'<span class="kode" style="position:absolute;right:16px;top:16px">{e(p["kode"])}</span></div>')
        else:
            ikon = f'<svg aria-hidden="true"><use href="#i-{e(p["ikon"])}"/></svg>' if p.get("ikon") else ""
            topp = f'<div class="kbilde">{ikon}<span class="kode">{e(p["kode"])}</span></div>'
        kort.append(
            f'<article class="kort" id="p-{e(p["kode"])}" data-tj="{e("|".join(p["tjenester"]))}">{topp}'
            f'<div class="ktopp"><h3>{e(p["navn"])}</h3>'
            f'<div class="tj">{e(" · ".join(p["tjenester"]))}</div></div>'
            f'<p class="kf">{e(p["kort"])}</p><div class="spor" aria-hidden="true">{spor}</div>'
            f'<p class="fase"><b>{e(steg[p["steg"]]["navn"])}</b> · {e(p["fase"])}</p>'
            f'<div class="kfot"><div class="rad"><span>Neste steg</span><span>{neste}</span></div>'
            f'<div class="rad"><span>Siste nytt</span><span>{nytt}</span></div>'
            f'<div class="rad"><span>Kontakt</span><span>{e(p["kontakt"])}</span></div></div></article>')

    # Siste nytt fra prosjektene og avsluttede saker, nyeste først
    hendelser = [(p["nytt"]["dato"], p["kode"], p["nytt"]["tekst"]) for p in synlige if p.get("nytt")]
    hendelser += [(a["dato"], a["kode"], a["tekst"]) for a in data.get("avsluttet", [])]
    hendelser.sort(reverse=True)
    nytt_html = "".join(
        f'<li><span class="d">{e(dato(d))}</span><span class="t"><a href="#p-{e(k)}">{e(k)}</a>{e(t)}</span></li>'
        for d, k, t in hendelser)

    avsluttet = "".join(
        f'<li id="p-{e(a["kode"])}"><b>{e(a["navn"])}</b><small>{e(dato(a["dato"]))}</small>{e(a["tekst"])}</li>'
        for a in data.get("avsluttet", [])) or "<li>Ingen saker er avsluttet ennå.</li>"

    side = (ROT / "mal.html").read_text(encoding="utf-8")
    bytt = {
        "{{RUTE}}": "".join(rute),
        "{{FILTER}}": filter_html,
        "{{KORT}}": "".join(kort),
        "{{NYTT}}": nytt_html,
        "{{ANTIDE}}": e(data.get("ideer", 0)),
        "{{AVSLUTTET}}": avsluttet,
        "{{KONTAKT}}": e(data["kontakt"]),
        "{{EPOST}}": e(data["epost"]),
        "{{OPPDATERT}}": e(dato(data["oppdatert"], alltid_aar=True)),
    }
    for nokkel, verdi in bytt.items():
        side = side.replace(nokkel, verdi)
    return side


def main():
    data = json.loads((ROT / "innhold.json").read_text(encoding="utf-8"))
    feil = sjekk(data)
    if feil:
        print("Innholdet har feil, siden er ikke bygget:")
        for f in feil:
            print("  -", f)
        sys.exit(1)
    if "--sjekk" in sys.argv:
        print("Innholdet er gyldig.")
        return
    ut = ROT / "public"
    ut.mkdir(exist_ok=True)
    (ut / "index.html").write_text(bygg(data), encoding="utf-8")
    if (ROT / "bilder").is_dir():
        shutil.copytree(ROT / "bilder", ut / "bilder", dirs_exist_ok=True)
    print(f"Bygget {ut / 'index.html'}")


if __name__ == "__main__":
    main()
