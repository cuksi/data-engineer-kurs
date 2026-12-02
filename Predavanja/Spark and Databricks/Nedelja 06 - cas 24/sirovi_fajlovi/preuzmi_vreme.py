# -*- coding: utf-8 -*-
"""
Preuzima satne vremenske podatke za januar 2024 sa Open-Meteo arhive (bez ključa)
za gradove BrzaKorpe i čuva ih u vreme_januar_2024.csv (i sirove odgovore u vreme_json/).

Podaci se traže u UTC-u (timezone=GMT) i u lokalno vreme (Europe/Belgrade) pretvaraju u
pandas-u. Open-Meteo za ceo odgovor primenjuje jedan pomak, onaj koji važi na dan zahteva:
januar povučen leti dobio bi UTC+2 umesto UTC+1. Pretvaranje u pandas-u koristi tačan pomak
za svaki datum, pa rezultat ne zavisi od toga kada se skript pokrene. Lokalni januar počinje
31. decembra u 23 časa po UTC-u, zato se traži i taj dan, a posle pretvaranja zadržava se samo januar.

Isti postupak koristi GATE 2 (ETL), pa rezultat polaznika može da se uporedi sa ovim fajlom.
Pokreće se jednom; generisi.py posle toga radi bez interneta.

Pokretanje: python preuzmi_vreme.py
"""
import json
from pathlib import Path

import pandas as pd
import requests

URL = "https://archive-api.open-meteo.com/v1/archive"
GRADOVI = {
    "Beograd": (44.8125, 20.4612),
    "Novi Sad": (45.2671, 19.8335),
    "Niš": (43.3209, 21.8958),
    "Kragujevac": (44.0128, 20.9114),
    "Subotica": (46.1003, 19.6658),
}
PARAMETRI = {
    "start_date": "2023-12-31",
    "end_date": "2024-01-31",
    "hourly": "temperature_2m,precipitation,rain,snowfall",
    "timezone": "GMT",
}


def main():
    folder = Path(__file__).parent
    (folder / "vreme_json").mkdir(exist_ok=True)
    delovi = []
    for grad, (lat, lon) in GRADOVI.items():
        odgovor = requests.get(URL, params={**PARAMETRI, "latitude": lat, "longitude": lon}, timeout=60)
        odgovor.raise_for_status()
        podaci = odgovor.json()
        if podaci.get("utc_offset_seconds") != 0:
            raise SystemExit(f"{grad}: očekivano vreme u UTC-u, dobijen pomak {podaci.get('utc_offset_seconds')}")
        with open(folder / "vreme_json" / f"{grad}.json", "w", encoding="utf-8") as f:
            json.dump(podaci, f, ensure_ascii=False, indent=1)
        h = podaci["hourly"]
        lokalno = (pd.to_datetime(h["time"]).tz_localize("UTC")
                   .tz_convert("Europe/Belgrade").tz_localize(None))
        deo = pd.DataFrame({
            "grad": grad,
            "vreme": lokalno,
            "temperatura_2m": h["temperature_2m"],
            "padavine_mm": h["precipitation"],
            "kisa_mm": h["rain"],
            "sneg_cm": h["snowfall"],
        })
        deo = deo[(deo["vreme"] >= "2024-01-01") & (deo["vreme"] < "2024-02-01")]
        delovi.append(deo)
    vreme = pd.concat(delovi, ignore_index=True)
    if len(vreme) != len(GRADOVI) * 31 * 24 or vreme.duplicated(["grad", "vreme"]).any():
        raise SystemExit(f"Očekivano {len(GRADOVI) * 31 * 24} različitih sati, dobijeno {len(vreme)}")
    vreme.to_csv(folder / "vreme_januar_2024.csv", index=False, encoding="utf-8", lineterminator="\n",
                 date_format="%Y-%m-%d %H:%M")
    print(vreme.groupby("grad")[["padavine_mm", "sneg_cm"]].sum().round(1))


if __name__ == "__main__":
    main()
