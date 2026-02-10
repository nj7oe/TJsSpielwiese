# TJsSpielwiese

Kleines Python-Tooling zum Ausprobieren.

## Umsatzanalyse aus CSV

Das Skript `umsatzanalyse.py` analysiert Umsatzdaten auf folgendes Muster:

1. Ein Kunde (KDNR) kauft in einer `Artikelgruppe` drei Kalenderwochen stabil.
2. In der darauffolgenden Woche fällt der Umsatz signifikant.

### Erwartete CSV-Spalten

Pflichtspalten:
- `Artikelgruppe`
- `Umsatz`
- `KDNR`
- `Fakturadatum`

Optional:
- `ETVertNr` (wird als Kundenname im Textausgabesatz genutzt)

### Aufruf

```bash
python3 umsatzanalyse.py /pfad/zu/daten.csv
```

Optional nur für einen Kunden:

```bash
python3 umsatzanalyse.py /pfad/zu/daten.csv --kdnr 12345
```

Schwellwerte anpassen:

```bash
python3 umsatzanalyse.py daten.csv --stable-tolerance 0.1 --drop-threshold 0.3
```

- `--stable-tolerance`: maximale relative Abweichung der ersten 3 Wochen (Default 10%)
- `--drop-threshold`: minimaler Rückgang in Woche 4 zum Schnitt der ersten 3 Wochen (Default 30%)
