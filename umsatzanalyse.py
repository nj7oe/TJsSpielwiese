#!/usr/bin/env python3
"""Analyse von Umsatzmustern in CSV-Daten.

Signal 1 (aktuell implementiert):
- Ein Kunde kauft drei aufeinanderfolgende Kalenderwochen relativ stabil
  in einer Artikelgruppe.
- In der darauffolgenden Woche fällt der Umsatz signifikant.
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Iterable, List, Optional, Tuple


WeekKey = Tuple[int, int]  # (ISO-Jahr, ISO-KW)
GroupKey = Tuple[str, str, str]  # (KDNR, Kundenname, Artikelgruppe)


@dataclass
class SignalFund:
    kdnr: str
    kundenname: str
    artikelgruppe: str
    basis_wochen: List[WeekKey]
    basis_umsaetze: List[float]
    rueckgang_woche: WeekKey
    rueckgang_umsatz: float
    durchschnitt_basis: float
    rueckgang_relativ: float

    def text(self) -> str:
        basis_zeitraum = ", ".join(f"KW {kw}/{jahr}" for jahr, kw in self.basis_wochen)
        basis_summe = sum(self.basis_umsaetze)
        jahr, kw = self.rueckgang_woche
        return (
            f"Kunde {self.kundenname} (KDNR {self.kdnr}) hat im Zeitraum "
            f"{basis_zeitraum} einen Umsatz von {basis_summe:,.2f} EUR in der "
            f"Artikelgruppe '{self.artikelgruppe}' erzielt. "
            f"In KW {kw}/{jahr} lag der Umsatz nur noch bei {self.rueckgang_umsatz:,.2f} EUR "
            f"({self.rueckgang_relativ * 100:.1f}% Rückgang gegenüber dem 3-Wochen-Durchschnitt)."
        )


def parse_date(date_text: str) -> datetime:
    date_text = date_text.strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(date_text, fmt)
        except ValueError:
            continue
    raise ValueError(f"Unbekanntes Datumsformat: {date_text!r}")


def load_weekly_revenue(csv_path: str) -> Dict[GroupKey, Dict[WeekKey, float]]:
    """Liest CSV und aggregiert Umsatz je Kunde/Artikelgruppe/KW."""
    weekly_data: Dict[GroupKey, Dict[WeekKey, float]] = defaultdict(lambda: defaultdict(float))

    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = {"Artikelgruppe", "Umsatz", "KDNR", "Fakturadatum"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Fehlende Pflichtspalten: {', '.join(sorted(missing))}")

        has_name = "ETVertNr" in (reader.fieldnames or [])

        for row in reader:
            kdnr = row.get("KDNR", "").strip()
            artikelgruppe = row.get("Artikelgruppe", "").strip()
            kundenname = row.get("ETVertNr", "").strip() if has_name else "Unbekannt"

            if not kdnr or not artikelgruppe:
                continue

            umsatz_text = (row.get("Umsatz") or "").replace(".", "").replace(",", ".").strip()
            if not umsatz_text:
                continue
            try:
                umsatz = float(umsatz_text)
            except ValueError:
                continue

            datum_text = row.get("Fakturadatum", "")
            try:
                datum = parse_date(datum_text)
            except ValueError:
                continue

            iso = datum.isocalendar()
            week: WeekKey = (iso.year, iso.week)
            key: GroupKey = (kdnr, kundenname or "Unbekannt", artikelgruppe)
            weekly_data[key][week] += umsatz

    return weekly_data


def weeks_are_consecutive(weeks: List[WeekKey]) -> bool:
    dates = [datetime.fromisocalendar(year, week, 1) for year, week in weeks]
    dates.sort()
    return all((dates[i + 1] - dates[i]).days == 7 for i in range(len(dates) - 1))


def find_signal_stable_then_drop(
    weekly_data: Dict[GroupKey, Dict[WeekKey, float]],
    stable_tolerance: float,
    drop_threshold: float,
    target_kdnr: Optional[str] = None,
) -> List[SignalFund]:
    """Sucht das Muster: 3 stabile Wochen + 1 Woche deutlicher Rückgang."""
    funds: List[SignalFund] = []

    for (kdnr, kundenname, artikelgruppe), week_map in weekly_data.items():
        if target_kdnr and kdnr != target_kdnr:
            continue

        sorted_weeks = sorted(week_map.keys(), key=lambda w: datetime.fromisocalendar(w[0], w[1], 1))
        if len(sorted_weeks) < 4:
            continue

        for i in range(len(sorted_weeks) - 3):
            block = sorted_weeks[i : i + 4]
            if not weeks_are_consecutive(block):
                continue

            basis_wochen = block[:3]
            drop_woche = block[3]
            basis_umsaetze = [week_map[w] for w in basis_wochen]
            drop_umsatz = week_map[drop_woche]

            avg_basis = sum(basis_umsaetze) / 3
            if avg_basis <= 0:
                continue

            max_dev = max(abs(v - avg_basis) / avg_basis for v in basis_umsaetze)
            if max_dev > stable_tolerance:
                continue

            relative_drop = (avg_basis - drop_umsatz) / avg_basis
            if relative_drop < drop_threshold:
                continue

            funds.append(
                SignalFund(
                    kdnr=kdnr,
                    kundenname=kundenname,
                    artikelgruppe=artikelgruppe,
                    basis_wochen=basis_wochen,
                    basis_umsaetze=basis_umsaetze,
                    rueckgang_woche=drop_woche,
                    rueckgang_umsatz=drop_umsatz,
                    durchschnitt_basis=avg_basis,
                    rueckgang_relativ=relative_drop,
                )
            )

    return funds


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Erkennt Umsatzmuster in CSV-Daten")
    parser.add_argument("csv_datei", help="Pfad zur CSV-Datei")
    parser.add_argument("--kdnr", help="Optional: nur eine Kundennummer analysieren")
    parser.add_argument(
        "--stable-tolerance",
        type=float,
        default=0.10,
        help="Maximale relative Abweichung für die 3 stabilen Wochen (Standard: 0.10 = 10%%)",
    )
    parser.add_argument(
        "--drop-threshold",
        type=float,
        default=0.30,
        help="Mindestrückgang in Woche 4 relativ zum 3-Wochen-Schnitt (Standard: 0.30 = 30%%)",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    weekly_data = load_weekly_revenue(args.csv_datei)

    funds = find_signal_stable_then_drop(
        weekly_data=weekly_data,
        stable_tolerance=args.stable_tolerance,
        drop_threshold=args.drop_threshold,
        target_kdnr=args.kdnr,
    )

    if not funds:
        print("Kein passendes Muster gefunden.")
        return

    for fund in funds:
        print(fund.text())


if __name__ == "__main__":
    main()
