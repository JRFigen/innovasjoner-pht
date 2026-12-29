# Innovasjon i Prehospital klinikk

Nettside med oversikt over innovasjoner og prosjekter. Siden bygges med Python fra én innholdsfil.

Adresse: https://jrfigen.github.io/innovasjoner-pht/

## Filene

- `innhold.json`: alt innholdet på siden. Det er bare denne filen som endres ved vanlige oppdateringer.
- `maler/`: utseendet. `ramme.html` har meny og bunntekst som er felles, og hver side har sin egen mal (forside, nytt, ideer, stepup, kontakt). Endres bare når designet skal endres.
- `bygg.py`: sjekker innholdet og lager de ferdige sidene i mappen `public/`.
- `.github/workflows/publiser.yml`: bygger og publiserer siden automatisk på GitHub Pages ved hver endring.

## Bygge siden på egen maskin

```
python bygg.py
```

Åpne deretter `public/index.html` i nettleseren. Med `python bygg.py --sjekk` sjekkes innholdet uten at siden bygges.

## Felt i innhold.json

Hvert prosjekt har:

| Felt | Innhold |
|---|---|
| kode | Kort navn som vises på kortet. Ingen forkortelser: helst ett ord som alle forstår, for eksempel Troponin |
| portefolje | Koden saken har i porteføljen, for eksempel TRP. Vises ikke på siden, men brukes til å koble kortet mot porteføljen |
| navn | Prosjektets navn |
| kort | 1–2 setninger: hva og hvorfor, i vanlig språk |
| tjenester | En eller flere av tjenestene i listen øverst i filen |
| steg | 0 = Idé, 1 = Step Up, 2 = Gjennomføring, 3 = Drift |
| fase | Hvor i steget prosjektet er |
| neste | `hva` som er neste steg, og `dato` (ÅÅÅÅ-MM-DD, eller tom) |
| nytt | Siste nytt med `dato` og `tekst`, eller `null` |
| kontakt | Hvem man kontakter |
| synlighet | `åpen` vises, `skjult` vises ikke |

`bygg.py` stopper og sier fra hvis et felt mangler eller en dato er skrevet feil, slik at en feil aldri blir publisert.

## Publisere på GitHub Pages første gang

1. Lag en gratis konto på github.com og et nytt, offentlig repository, for eksempel `innovasjon-pht`.
2. Last opp alle filene i denne mappen, med mappen `.github`.
3. Gå til Settings → Pages og velg «GitHub Actions» under Source.
4. Siden publiseres etter et par minutter på `https://<brukernavn>.github.io/innovasjon-pht/`.

Etter dette publiseres siden på nytt hver gang `innhold.json` endres.

`utelatt` er en liste med porteføljekoder fagsjef har bestemt at ikke skal vises på siden. De skal heller ikke foreslås på nytt.

## Bilder

Legg bildet i mappen `bilder/` og sett `bilde` (for eksempel `bilder/troponin.jpg`) og `bildetekst` (en kort beskrivelse av hva bildet viser) på prosjektet i `innhold.json`. Uten bilde vises tegningen som står i `ikon`. Ingen pasienter på bildene, og personer som kan kjennes igjen, må ha samtykket.

`toppbilde` er bildet bak toppen på forsiden, og `tallbilde` er bildet bak båndet med nøkkeltall. Begge har `bilde` og `tekst` (beskrivelse for skjermlesere). Tallene i båndet regnes ut av innholdet.
