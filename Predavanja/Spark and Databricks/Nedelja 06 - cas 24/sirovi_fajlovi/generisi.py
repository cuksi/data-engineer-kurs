# -*- coding: utf-8 -*-
"""
Skup podataka BrzaKorpa za kurs Data Engineer (januar 2024).

Pravi:
  dostave.csv, dostave.parquet      sve dostave (sa namernim greškama)
  dnevno/dostave_2024-01-DD.csv     isti podaci podeljeni po danu isporuke fajla
  zone_dostave.csv                  šifarnik zona, prva verzija (jedna zona namerno nedostaje)
  zone_dostave_v2.csv               šifarnik zona, druga verzija (dodata nova zona)
  kurirske_sluzbe.csv / .json       šifarnik kurirskih službi sa obećanim vremenom dostave
  kurirske_sluzbe_v2.csv            druga verzija (promenjeno obećano vreme jedne službe)
  dostave_uzorak.csv                mali uzorak za prve Python vežbe
  cinjenice.json                    brojevi koje tekst kursa koristi (preko oznaka)

Vremenski podaci (satni, po gradu) se čitaju iz vreme_januar_2024.csv, koji pravi
preuzmi_vreme.py sa Open-Meteo arhive. Opcija --test-vreme koristi privremeno,
izmišljeno vreme samo za proveru skripta; tada se sve piše u folder zadat sa --izlaz.

Pokretanje (treba pandas i pyarrow):
  python generisi.py --izlaz <folder> [--test-vreme] [--parquet-utc]
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 2024
POCETAK = pd.Timestamp("2024-01-01")
BROJ_DANA = 31
BROJ_DOSTAVA = 100_000          # jedinstvene dostave
BROJ_DUPLIKATA = 400
UDEO_ZAKASNELIH = 0.01           # stižu tek u fajlu sledećeg dana

# Greške iz README-a, u broju redova (1 red = tačno jedna greška)
GRESKE = {
    "paketi_null": 2000,         # ~2% package_count prazno
    "paketi_nula": 1000,         # ~1% package_count = 0
    "distanca_nula": 600,        # ~0,6% delivery_distance = 0
    "distanca_apsurdna": 400,    # ~0,4% apsurdno velika distanca
    "naknada_negativna": 800,    # ~0,8% negativna delivery_fee
    "dropoff_pre_pickup": 500,   # ~0,5% dropoff pre pickup-a
}

KOLONE = ["delivery_id", "courier_id", "pickup_datetime", "dropoff_datetime",
          "package_count", "delivery_distance", "pickup_location_id",
          "dropoff_location_id", "payment_type", "delivery_fee", "handling_fee",
          "extra_fee", "order_value"]

# Gradovi: udeo u broju dostava, koordinate za vremenske podatke, udeo načina plaćanja
GRADOVI = {
    "Beograd":    dict(udeo=0.55, lat=44.8125, lon=20.4612, placanje=[0.62, 0.28, 0.10]),
    "Novi Sad":   dict(udeo=0.20, lat=45.2671, lon=19.8335, placanje=[0.58, 0.31, 0.11]),
    "Niš":        dict(udeo=0.11, lat=43.3209, lon=21.8958, placanje=[0.45, 0.45, 0.10]),
    "Kragujevac": dict(udeo=0.08, lat=44.0128, lon=20.9114, placanje=[0.48, 0.42, 0.10]),
    "Subotica":   dict(udeo=0.06, lat=46.1003, lon=19.6658, placanje=[0.50, 0.40, 0.10]),
}

# Zone: (location_id, grad, naziv, x_km, y_km, vrsta); vrsta: naselje, magacin, aerodrom
ZONE = [
    (1, "Beograd", "Stari grad", 0.0, 0.0, "naselje"),
    (2, "Beograd", "Dorćol", 0.5, 1.2, "naselje"),
    (3, "Beograd", "Vračar", 1.0, -1.5, "naselje"),
    (4, "Beograd", "Savski venac", -0.8, -1.8, "naselje"),
    (5, "Beograd", "Dedinje", -0.5, -4.0, "naselje"),
    (6, "Beograd", "Palilula", 2.2, 0.5, "naselje"),
    (7, "Beograd", "Karaburma", 3.5, 1.5, "naselje"),
    (8, "Beograd", "Zvezdara", 3.5, -2.0, "naselje"),
    (9, "Beograd", "Mirijevo", 5.5, -1.5, "naselje"),
    (10, "Beograd", "Voždovac", 1.5, -4.5, "magacin"),
    (11, "Beograd", "Banjica", 0.5, -6.0, "naselje"),
    (12, "Beograd", "Čukarica", -3.0, -4.0, "naselje"),
    (13, "Beograd", "Banovo brdo", -2.5, -3.0, "naselje"),
    (14, "Beograd", "Rakovica", -1.5, -8.0, "naselje"),
    (15, "Beograd", "Novi Beograd", -3.5, 0.5, "magacin"),
    (16, "Beograd", "Bežanijska kosa", -6.5, -0.5, "naselje"),
    (17, "Beograd", "Zemun", -4.0, 3.0, "magacin"),
    (18, "Beograd", "Batajnica", -10.0, 10.0, "naselje"),
    (19, "Beograd", "Aerodrom Nikola Tesla", -14.0, -2.0, "aerodrom"),
    (20, "Novi Sad", "Liman", 0.0, -1.5, "naselje"),
    (21, "Novi Sad", "Grbavica", -0.8, -0.5, "naselje"),
    (22, "Novi Sad", "Detelinara", -2.0, 1.2, "magacin"),
    (23, "Novi Sad", "Novo naselje", -4.0, 0.5, "naselje"),
    (24, "Novi Sad", "Podbara", 0.8, 0.8, "naselje"),
    (25, "Novi Sad", "Salajka", 0.2, 1.8, "naselje"),
    (26, "Novi Sad", "Telep", -3.0, -1.8, "naselje"),
    (27, "Novi Sad", "Adice", -5.0, -2.5, "naselje"),
    (28, "Novi Sad", "Petrovaradin", 2.0, -1.5, "naselje"),
    (29, "Novi Sad", "Sremska Kamenica", 0.5, -4.0, "naselje"),
    (30, "Novi Sad", "Klisa", 0.0, 3.5, "magacin"),
    (31, "Novi Sad", "Veternik", -8.0, 0.0, "naselje"),
    (32, "Niš", "Medijana", 0.0, 0.0, "naselje"),
    (33, "Niš", "Pantelej", 1.5, 1.0, "naselje"),
    (34, "Niš", "Crveni krst", -1.0, 1.5, "magacin"),
    (35, "Niš", "Niška Banja", 9.0, -3.0, "naselje"),
    (36, "Niš", "Duvanište", 1.2, -1.2, "naselje"),
    (37, "Niš", "Bubanj", -1.0, -1.8, "naselje"),
    (38, "Niš", "Ledena stena", 1.0, -3.0, "naselje"),
    (39, "Niš", "Durlan", 2.8, 0.5, "naselje"),
    (40, "Niš", "Aerodrom Konstantin Veliki", -4.5, 1.0, "aerodrom"),
    (41, "Kragujevac", "Stanovo", 1.5, 2.0, "magacin"),
    (42, "Kragujevac", "Bresnica", -1.0, -1.5, "naselje"),
    (43, "Kragujevac", "Pivara", 0.5, -0.5, "naselje"),
    (44, "Kragujevac", "Bagremar", -0.5, 0.8, "naselje"),
    (45, "Kragujevac", "Erdoglija", 1.8, -1.5, "naselje"),
    (46, "Kragujevac", "Šumarice", -2.5, -2.0, "naselje"),
    (47, "Subotica", "Palić", 7.0, 1.5, "naselje"),
    (48, "Subotica", "Prozivka", 1.0, -1.5, "naselje"),
    (49, "Subotica", "Novi grad", -1.0, 1.0, "magacin"),
    (50, "Subotica", "Kertvaroš", 0.8, 1.2, "naselje"),
    (51, "Subotica", "Aleksandrovo", 1.5, -2.5, "naselje"),
]
# Nova zona: BrzaKorpa počinje da dostavlja na Ledine 20. januara. Nema je u prvoj
# verziji šifarnika, pa LEFT JOIN pokazuje dostave bez regiona.
NOVA_ZONA = (52, "Beograd", "Ledine", -8.0, -3.0, "naselje")
NOVA_ZONA_OD = pd.Timestamp("2024-01-20")
NOVA_ZONA_UDEO = 0.03            # udeo beogradskih dostava na Ledine od 20. januara

# Kurirske službe: obećano vreme dostave u minutima (prva i druga verzija šifarnika)
KURIRI = [
    dict(courier_id=1, naziv="Strela", obecano_vreme_min=45),
    dict(courier_id=2, naziv="Kompas", obecano_vreme_min=45),
]
KURIRI_V2_PROMENA = dict(courier_id=2, obecano_vreme_min=50)   # nov ugovor od 15. januara (za dbt snapshot)
KURIR_1_UDEO = 0.58
KURIR_2_SPORIJI = 1.18           # služba 2 je u proseku sporija

# Praznici i odnos prometa po danu u nedelji (ponedeljak = 0)
PRAZNICI = {pd.Timestamp("2024-01-01"): 0.35, pd.Timestamp("2024-01-02"): 0.70,
            pd.Timestamp("2024-01-07"): 0.50}
DAN_U_NEDELJI = [1.00, 1.00, 1.02, 1.05, 1.15, 0.95, 0.80]
RAST_KROZ_MESEC = 0.10           # firma raste: kraj meseca oko 10% više dostava nego početak

# Raspodela po satu (relativne težine)
SATI_RADNI = [0.2, 0.1, 0.05, 0.05, 0.05, 0.1, 0.4, 1.2, 2.2, 3.0, 3.8, 5.0,
              6.2, 6.0, 4.8, 4.4, 5.0, 6.4, 7.4, 7.8, 6.6, 4.8, 2.6, 1.0]
SATI_VIKEND = [0.3, 0.15, 0.05, 0.05, 0.05, 0.05, 0.2, 0.6, 1.2, 2.0, 3.2, 4.6,
               6.0, 6.2, 5.4, 5.0, 5.4, 6.8, 8.2, 8.6, 7.4, 5.4, 3.0, 1.3]

BESPLATNA_DOSTAVA_OD = 10_000.0  # dinara
NOCNA_DOPLATA = 120.0            # dinara, preuzimanje od 22 do 6 časova
OSNOVNA_CENA = 179.0             # dinara, tarifa dostave
CENA_PO_KM = 22.0                # dinara po kilometru
DODATAK_PO_PAKETU = 25.0         # dinara za svaki paket posle prvog
DODATAK_AERODROM = 150.0         # dinara za dostavu do aerodroma
PRAZNICNA_DOPLATA = 150.0        # dinara
PROVIZIJA_KARTICE = 0.012        # udeo vrednosti porudžbine


def zone_tabela():
    z = pd.DataFrame(ZONE, columns=["location_id", "region", "zone", "x", "y", "vrsta"])
    return z


def ucitaj_vreme(put, test):
    """Satni vremenski podaci po gradu: grad, vreme (sat), temperatura, padavine, sneg."""
    if not test:
        v = pd.read_csv(put, parse_dates=["vreme"])
        return v
    # Privremeno, izmišljeno vreme: samo za proveru skripta, nikad kao konačan podatak.
    rng = np.random.default_rng(7)
    redovi = []
    sati = pd.date_range(POCETAK, periods=BROJ_DANA * 24, freq="h")
    for grad in GRADOVI:
        for t in sati:
            d = t.day
            sneg = 0.0
            kisa = 0.0
            if 9 <= d <= 14 and rng.random() < 0.35:
                sneg = round(float(rng.uniform(0.1, 1.5)), 2)
            elif d in (4, 8, 16, 17, 18, 23, 26) and rng.random() < 0.4:
                kisa = round(float(rng.uniform(0.2, 2.5)), 2)
            temp = 3.0 - (6.0 if 9 <= d <= 14 else 0.0) + float(rng.normal(0, 2))
            redovi.append((grad, t, round(temp, 1), round(kisa + sneg * 0.7, 2), kisa, sneg))
    return pd.DataFrame(redovi, columns=["grad", "vreme", "temperatura_2m", "padavine_mm",
                                         "kisa_mm", "sneg_cm"])


def broj_dostava_po_danu(rng):
    dani = pd.date_range(POCETAK, periods=BROJ_DANA, freq="D")
    tezine = []
    for i, d in enumerate(dani):
        w = DAN_U_NEDELJI[d.dayofweek] * (1 + RAST_KROZ_MESEC * i / (BROJ_DANA - 1))
        w *= PRAZNICI.get(d, 1.0)
        tezine.append(w)
    tezine = np.array(tezine) / sum(tezine)
    broj = rng.multinomial(BROJ_DOSTAVA, tezine)
    return dani, broj


def generisi(rng, vreme):
    zone = zone_tabela()
    magacini = zone[zone.vrsta == "magacin"]
    dani, broj_po_danu = broj_dostava_po_danu(rng)

    # 1) Datum i vreme preuzimanja
    datumi = np.repeat(dani.values, broj_po_danu)
    vikend = pd.DatetimeIndex(datumi).dayofweek >= 5
    praznik = pd.DatetimeIndex(datumi).isin(list(PRAZNICI))
    p_radni = np.array(SATI_RADNI) / sum(SATI_RADNI)
    p_vikend = np.array(SATI_VIKEND) / sum(SATI_VIKEND)
    sat = np.where(vikend | praznik,
                   rng.choice(24, size=len(datumi), p=p_vikend),
                   rng.choice(24, size=len(datumi), p=p_radni))
    sekunde = rng.integers(0, 3600, size=len(datumi))
    pickup = pd.to_datetime(datumi) + pd.to_timedelta(sat, unit="h") + pd.to_timedelta(sekunde, unit="s")
    n = len(pickup)

    # 2) Grad, zona kupca, magacin
    gradovi = list(GRADOVI)
    grad = rng.choice(gradovi, size=n, p=[GRADOVI[g]["udeo"] for g in gradovi])
    dropoff_zona = np.zeros(n, dtype=int)
    pickup_zona = np.zeros(n, dtype=int)
    for g in gradovi:
        idx = np.where(grad == g)[0]
        zg = zone[(zone.region == g)]
        # težine zona kupca: aerodromi retki, ostale različite ali stabilne
        tez = np.where(zg.vrsta.values == "aerodrom", 0.3, 1.0) * rng.uniform(0.6, 1.6, size=len(zg))
        tez = tez / tez.sum()
        dropoff_zona[idx] = rng.choice(zg.location_id.values, size=len(idx), p=tez)
    # nova zona od 20. januara (samo Beograd)
    nova = (grad == "Beograd") & (pickup >= NOVA_ZONA_OD) & (rng.random(n) < NOVA_ZONA_UDEO)
    dropoff_zona[nova] = NOVA_ZONA[0]

    sve_zone = pd.concat([zone, pd.DataFrame([NOVA_ZONA], columns=zone.columns)], ignore_index=True)
    xy = sve_zone.set_index("location_id")[["x", "y"]]
    dx = xy.loc[dropoff_zona, "x"].values
    dy = xy.loc[dropoff_zona, "y"].values
    for g in gradovi:
        idx = np.where(grad == g)[0]
        mg = magacini[magacini.region == g]
        # udaljenost od svakog magacina u gradu; najbliži u 80% slučajeva
        d = np.sqrt((dx[idx, None] - mg.x.values[None, :]) ** 2 + (dy[idx, None] - mg.y.values[None, :]) ** 2)
        najblizi = mg.location_id.values[d.argmin(axis=1)]
        slucajni = rng.choice(mg.location_id.values, size=len(idx))
        pickup_zona[idx] = np.where(rng.random(len(idx)) < 0.8, najblizi, slucajni)
    px = xy.loc[pickup_zona, "x"].values
    py = xy.loc[pickup_zona, "y"].values
    distanca = np.sqrt((dx - px) ** 2 + (dy - py) ** 2) * 1.35 + rng.uniform(0.3, 2.0, size=n)
    distanca = np.round(np.maximum(distanca + rng.normal(0, 0.3, size=n), 0.4), 2)

    # 3) Kurirska služba, paketi, plaćanje, vrednost porudžbine
    kurir = np.where(rng.random(n) < KURIR_1_UDEO, 1, 2)
    paketi = np.minimum(1 + rng.poisson(0.7, size=n), 8)
    placanje = np.zeros(n, dtype=int)
    for g in gradovi:
        idx = np.where(grad == g)[0]
        placanje[idx] = rng.choice([1, 2, 3], size=len(idx), p=GRADOVI[g]["placanje"])
    vrednost = np.round(np.clip(rng.lognormal(np.log(3500), 0.8, size=n), 250, 150_000), 2)

    # 4) Trajanje: priprema + vožnja; špic, noć, vikend, služba, vreme, aerodrom
    vrsta = sve_zone.set_index("location_id").loc[dropoff_zona, "vrsta"].values
    sat_niz = pd.DatetimeIndex(pickup).hour
    brzina = np.full(n, 24.0)
    spic = ~(vikend | praznik) & (((sat_niz >= 7) & (sat_niz <= 9)) | ((sat_niz >= 16) & (sat_niz <= 19)))
    brzina[spic] = 16.0
    brzina[(sat_niz >= 22) | (sat_niz <= 5)] = 32.0
    brzina[(vikend | praznik) & ~((sat_niz >= 22) | (sat_niz <= 5))] = 26.0
    priprema = rng.uniform(4, 9, size=n) + np.where(vrsta == "aerodrom", 8.0, 0.0)
    minuta = priprema + distanca / brzina * 60
    minuta *= np.where(kurir == 2, KURIR_2_SPORIJI, 1.0)

    v = vreme.copy()
    v["kljuc"] = v["grad"] + "|" + v["vreme"].dt.strftime("%Y-%m-%d %H")
    v = v.set_index("kljuc")
    kljuc = pd.Series(grad).str.cat(pd.DatetimeIndex(pickup).strftime("%Y-%m-%d %H"), sep="|")
    sneg = v["sneg_cm"].reindex(kljuc).fillna(0).values
    kisa = v["kisa_mm"].reindex(kljuc).fillna(0).values
    # Kategorije su iste kao u upitima kursa: sneg ako je u tom satu palo snega (sneg_cm > 0),
    # inače kiša ako je pala kiša (kisa_mm > 0), inače suvo. Jak sneg (preko 1 cm) usporava još više.
    faktor_vremena = np.ones(n)
    faktor_vremena[kisa > 0] = 1.15
    faktor_vremena[sneg > 0] = 1.45
    faktor_vremena[sneg > 1.0] = 1.70
    minuta *= faktor_vremena
    minuta *= rng.lognormal(0, 0.15, size=n)
    trajanje_s = np.round(minuta * 60).astype(int)
    dropoff = pd.DatetimeIndex(pickup) + pd.to_timedelta(trajanje_s, unit="s")

    # 5) Novac (dinari)
    naknada = (OSNOVNA_CENA + CENA_PO_KM * distanca + DODATAK_PO_PAKETU * (paketi - 1)
               + np.where(vrsta == "aerodrom", DODATAK_AERODROM, 0))
    naknada = np.where(vrednost >= BESPLATNA_DOSTAVA_OD, 0.0, np.round(naknada, 2))
    obrada_kartice = np.where(placanje == 1, np.round(vrednost * PROVIZIJA_KARTICE, 2), 0.0)
    noc = (sat_niz >= 22) | (sat_niz <= 5)
    doplata = np.where(noc, NOCNA_DOPLATA, 0.0) + np.where(praznik, PRAZNICNA_DOPLATA, 0.0)

    df = pd.DataFrame({
        "courier_id": kurir,
        "pickup_datetime": pd.DatetimeIndex(pickup),
        "dropoff_datetime": dropoff,
        "package_count": pd.array(paketi, dtype="Int64"),
        "delivery_distance": distanca,
        "pickup_location_id": pickup_zona,
        "dropoff_location_id": dropoff_zona,
        "payment_type": placanje,
        "delivery_fee": naknada,
        "handling_fee": obrada_kartice,
        "extra_fee": doplata,
        "order_value": vrednost,
        # pomoćne kolone, ne idu u izlaz
        "_grad": grad,
        "_faktor_vremena": faktor_vremena,
        "_minuta": trajanje_s / 60,
    })
    # delivery_id: jedinstven, bez veze sa redosledom
    df.insert(0, "delivery_id", rng.permutation(np.arange(1, n + 1)))
    return df, sve_zone


def ubaci_greske(rng, df):
    """Svaki loš red ima tačno jednu grešku. Nova zona i zakasneli redovi ostaju čisti."""
    n = len(df)
    oznaka = np.array([""] * n, dtype=object)
    kandidati = np.where(df["dropoff_location_id"].values != NOVA_ZONA[0])[0]
    rng.shuffle(kandidati)
    pocetak = 0
    for vrsta, broj in GRESKE.items():
        idx = kandidati[pocetak:pocetak + broj]
        pocetak += broj
        oznaka[idx] = vrsta
        if vrsta == "paketi_null":
            df.loc[idx, "package_count"] = pd.NA
        elif vrsta == "paketi_nula":
            df.loc[idx, "package_count"] = 0
        elif vrsta == "distanca_nula":
            df.loc[idx, "delivery_distance"] = 0.0
        elif vrsta == "distanca_apsurdna":
            df.loc[idx, "delivery_distance"] = np.round(rng.uniform(300, 900, size=broj), 1)
        elif vrsta == "naknada_negativna":
            pozitivne = df.loc[idx, "delivery_fee"].values
            zamena = np.where(pozitivne > 0, pozitivne, 250.0)
            df.loc[idx, "delivery_fee"] = -np.abs(zamena)
        elif vrsta == "dropoff_pre_pickup":
            trajanje = df.loc[idx, "dropoff_datetime"] - df.loc[idx, "pickup_datetime"]
            df.loc[idx, "dropoff_datetime"] = df.loc[idx, "pickup_datetime"] - trajanje
    df["_greska"] = oznaka
    return df


def dnevni_fajl(rng, df):
    """Datum dnevnog fajla: dan preuzimanja; ~1% čistih kasnih večernjih dostava stiže sledećeg dana."""
    dan = df["pickup_datetime"].dt.normalize()
    cist = (df["_greska"] == "") & (df["dropoff_location_id"] != NOVA_ZONA[0])
    kasno = df["pickup_datetime"].dt.hour >= 21
    nije_poslednji = dan < POCETAK + pd.Timedelta(days=BROJ_DANA - 1)
    kandidati = np.where(cist & kasno & nije_poslednji)[0]
    broj = int(round(UDEO_ZAKASNELIH * BROJ_DOSTAVA))
    izabrani = rng.choice(kandidati, size=broj, replace=False)
    zakasnio = np.zeros(len(df), dtype=bool)
    zakasnio[izabrani] = True
    df["_zakasnio"] = zakasnio
    df["_dan_fajla"] = dan + pd.to_timedelta(zakasnio.astype(int), unit="D")
    return df


def dodaj_duplikate(rng, df):
    """400 tačnih kopija čistih redova, u istom dnevnom fajlu kao original."""
    cist = np.where((df["_greska"] == "") & (~df["_zakasnio"]) &
                    (df["dropoff_location_id"] != NOVA_ZONA[0]))[0]
    izabrani = rng.choice(cist, size=BROJ_DUPLIKATA, replace=False)
    kopije = df.iloc[izabrani].copy()
    kopije["_duplikat"] = True
    df["_duplikat"] = False
    sve = pd.concat([df, kopije], ignore_index=True)
    # redosled unutar dnevnog fajla nije hronološki (kao pravi izvoz iz sistema)
    sve["_red"] = rng.random(len(sve))
    sve = sve.sort_values(["_dan_fajla", "_red"]).reset_index(drop=True)
    return sve


def proveri(df, zone_v1):
    """Provere koje moraju da prođu; vraća rečnik brojeva za cinjenice.json."""
    greske = []

    def mora(uslov, poruka):
        if not uslov:
            greske.append(poruka)

    jed = df[~df["_duplikat"]]
    mora(len(df) == BROJ_DOSTAVA + BROJ_DUPLIKATA, "ukupan broj redova")
    mora(jed["delivery_id"].is_unique and len(jed) == BROJ_DOSTAVA, "jedinstveni delivery_id")
    mora(df.duplicated(subset=KOLONE).sum() == BROJ_DUPLIKATA, "tačni duplikati")
    for vrsta, broj in GRESKE.items():
        mora((jed["_greska"] == vrsta).sum() == broj, f"broj grešaka {vrsta}")
    mora(jed["package_count"].isna().sum() == GRESKE["paketi_null"], "NULL package_count")
    mora((jed["package_count"] == 0).sum() == GRESKE["paketi_nula"], "package_count = 0")
    mora((jed["delivery_distance"] == 0).sum() == GRESKE["distanca_nula"], "distanca 0")
    mora((jed["delivery_distance"] > 100).sum() == GRESKE["distanca_apsurdna"], "apsurdna distanca > 100")
    mora((jed["delivery_distance"] > 200).sum() == GRESKE["distanca_apsurdna"], "apsurdna distanca > 200")
    mora((jed["delivery_fee"] < 0).sum() == GRESKE["naknada_negativna"], "negativna naknada")
    mora((jed["dropoff_datetime"] < jed["pickup_datetime"]).sum() == GRESKE["dropoff_pre_pickup"], "dropoff pre pickup")
    mora((jed["dropoff_datetime"] == jed["pickup_datetime"]).sum() == 0, "dropoff jednak pickup")
    validne = jed[(jed["delivery_distance"] > 0) & (jed["delivery_distance"] <= 100)]["delivery_distance"]
    mora(validne.max() < 60, f"najveća stvarna distanca {validne.max()}")
    mora(jed.loc[jed["_greska"] == "distanca_apsurdna", "delivery_distance"].min() > 250, "apsurdne distance odvojene")
    mora(jed["pickup_datetime"].min() >= POCETAK, "početak perioda")
    mora(jed["pickup_datetime"].max() < POCETAK + pd.Timedelta(days=BROJ_DANA), "kraj perioda")
    nova = jed[jed["dropoff_location_id"] == NOVA_ZONA[0]]
    mora(len(nova) > 0 and nova["pickup_datetime"].min() >= NOVA_ZONA_OD, "nova zona tek od 20. januara")
    mora(NOVA_ZONA[0] not in set(zone_v1["location_id"]), "nova zona nije u prvoj verziji šifarnika")
    mora(set(jed["pickup_location_id"]) <= set(zone_v1.loc[zone_v1["vrsta"] == "magacin", "location_id"]),
         "preuzimanje samo iz magacina")
    mora((jed.loc[jed["payment_type"] != 1, "handling_fee"] == 0).all(), "handling_fee samo kod kartice")

    # Obrasci koje priča traži (nad čistim redovima)
    c = jed[jed["_greska"] == ""].copy()
    c["min"] = (c["dropoff_datetime"] - c["pickup_datetime"]).dt.total_seconds() / 60
    po_satu = c.groupby(c["pickup_datetime"].dt.hour).size()
    mora(po_satu.loc[18:20].mean() > 1.8 * po_satu.loc[8:9].mean(), "večernji špic")
    mora(po_satu.loc[2:4].mean() < 0.05 * po_satu.max(), "noć je mirna")
    k = c.groupby("courier_id")["min"].mean()
    mora(k[2] > 1.10 * k[1], "služba 2 sporija")
    obecano = {x["courier_id"]: x["obecano_vreme_min"] for x in KURIRI}
    kasni = {kid: (c.loc[c["courier_id"] == kid, "min"] > obecano[kid]).mean() for kid in obecano}
    mora(kasni[2] > 1.5 * kasni[1], "služba 2 češće kasni")
    sneg = c[c["_faktor_vremena"] >= 1.45]["min"].mean()
    suvo = c[c["_faktor_vremena"] == 1.0]["min"].mean()
    mora(sneg > 1.25 * suvo, "sneg produžava dostave")
    aerodrom_ids = [z[0] for z in ZONE if z[5] == "aerodrom"]
    mora(c[c["dropoff_location_id"].isin(aerodrom_ids)]["delivery_distance"].mean() >
         1.5 * c["delivery_distance"].mean(), "aerodromi su dalje")
    po_danu = c.groupby(c["pickup_datetime"].dt.normalize()).size()
    mora(po_danu.idxmin() == pd.Timestamp("2024-01-01"), "1. januar je najmirniji dan")

    if greske:
        raise SystemExit("Provere nisu prošle:\n  " + "\n  ".join(greske))
    return c, po_satu, po_danu


def silver(df):
    """Pravila čišćenja iz rečnika podataka (ista kao u SQL, pandas, PySpark i dbt primerima)."""
    s = df.drop_duplicates(subset=["delivery_id"]).copy()
    s["package_count"] = s["package_count"].fillna(1)
    s = s[(s["package_count"] > 0) & (s["delivery_fee"] >= 0) & (s["delivery_distance"] > 0) &
          (s["delivery_distance"] <= 100) & (s["dropoff_datetime"] > s["pickup_datetime"])]
    return s


def sha256(put):
    h = hashlib.sha256()
    with open(put, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def zapisi(izlaz, df, sve_zone, parquet_utc):
    izlaz.mkdir(parents=True, exist_ok=True)
    (izlaz / "dnevno").mkdir(exist_ok=True)
    out = df[KOLONE].copy()
    csv_opcije = dict(index=False, date_format="%Y-%m-%d %H:%M:%S", float_format="%.2f",
                      na_rep="", encoding="utf-8", lineterminator="\n")
    out.to_csv(izlaz / "dostave.csv", **csv_opcije)
    pq = out.copy()
    for kol in ("pickup_datetime", "dropoff_datetime"):
        pq[kol] = pq[kol].astype("datetime64[us]")
        if parquet_utc:
            pq[kol] = pq[kol].dt.tz_localize("UTC")
    pq.to_parquet(izlaz / "dostave.parquet", index=False, coerce_timestamps="us")
    for dan, deo in df.groupby("_dan_fajla"):
        deo[KOLONE].to_csv(izlaz / "dnevno" / f"dostave_{dan:%Y-%m-%d}.csv", **csv_opcije)

    z1 = sve_zone[sve_zone["location_id"] != NOVA_ZONA[0]][["location_id", "region", "zone"]]
    z2 = sve_zone[["location_id", "region", "zone"]]
    z1.to_csv(izlaz / "zone_dostave.csv", index=False, encoding="utf-8", lineterminator="\n")
    z2.to_csv(izlaz / "zone_dostave_v2.csv", index=False, encoding="utf-8", lineterminator="\n")

    k1 = pd.DataFrame(KURIRI)
    k2 = k1.copy()
    k2.loc[k2["courier_id"] == KURIRI_V2_PROMENA["courier_id"], "obecano_vreme_min"] = \
        KURIRI_V2_PROMENA["obecano_vreme_min"]
    k1.to_csv(izlaz / "kurirske_sluzbe.csv", index=False, encoding="utf-8", lineterminator="\n")
    k2.to_csv(izlaz / "kurirske_sluzbe_v2.csv", index=False, encoding="utf-8", lineterminator="\n")
    with open(izlaz / "kurirske_sluzbe.json", "w", encoding="utf-8") as f:
        json.dump(KURIRI, f, ensure_ascii=False, indent=2)

    # mali uzorak za prve Python vežbe: 20 redova, među njima po jedan loš red svake vrste
    uzorak_idx = []
    for vrsta in GRESKE:
        uzorak_idx.append(df.index[df["_greska"] == vrsta][0])
    ciste = df.index[(df["_greska"] == "") & (~df["_duplikat"])]
    uzorak_idx += list(ciste[: 20 - len(uzorak_idx)])
    uzorak = df.loc[sorted(uzorak_idx), KOLONE].sort_values("pickup_datetime")
    uzorak.to_csv(izlaz / "dostave_uzorak.csv", **csv_opcije)


def zapisi_vreme(izlaz, vreme):
    """Vremenski podaci i kao Parquet, istog oblika kao rezultat GATE 2 (za polaznike bez sopstvenog fajla).
    Vreme se upisuje u mikrosekundama, jer Databricks ne čita Parquet sa nanosekundama."""
    kolone = ["grad", "vreme", "temperatura_2m", "padavine_mm", "kisa_mm", "sneg_cm"]
    vreme[kolone].to_parquet(izlaz / "vreme_januar_2024.parquet", index=False, coerce_timestamps="us")


def zaokruzi(x, decimala=1):
    """Kao ROUND u Spark SQL-u: pola naviše, nad decimalnim zapisom broja."""
    from decimal import ROUND_HALF_UP, Decimal
    return float(Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-decimala), rounding=ROUND_HALF_UP))


def trajanje_min(d):
    """Pravilo 6 iz rečnika podataka: sekunde / 60, zaokruženo na jednu decimalu (pola naviše)."""
    sek = (d["dropoff_datetime"] - d["pickup_datetime"]).dt.total_seconds().round().astype("int64")
    if (sek <= 0).any():
        raise ValueError("trajanje se računa samo nad redovima gde je dropoff posle pickup-a")
    return ((sek * 10 + 30) // 60) / 10


def kategorija_vremena(d, vreme, zone):
    """Vreme u satu preuzimanja, u gradu magacina: sneg, kiša ili suvo (kao u upitima kursa)."""
    grad = d["pickup_location_id"].map(zone.set_index("location_id")["region"])
    v = vreme.copy()
    v["kljuc"] = v["grad"] + "|" + v["vreme"].dt.strftime("%Y-%m-%d %H")
    v = v.set_index("kljuc")
    kljuc = grad.str.cat(d["pickup_datetime"].dt.strftime("%Y-%m-%d %H"), sep="|")
    sneg = v["sneg_cm"].reindex(kljuc).fillna(0).values
    kisa = v["kisa_mm"].reindex(kljuc).fillna(0).values
    return pd.Series(np.where(sneg > 0, "sneg", np.where(kisa > 0, "kisa", "suvo")), index=d.index)


def dnevni_do(df, n, vreme, zone_v1):
    """Redovi iz dnevnih fajlova od 1. do n. januara: koliko ih ima u bronze sloju, koliko različitih
    dostava, koliko ostaje u silver sloju posle pravila čišćenja i koliko u proseku traju po vremenu."""
    deo = df[df["_dan_fajla"] <= POCETAK + pd.Timedelta(days=n - 1)][KOLONE]
    s = silver(deo).copy()
    s["trajanje_min"] = trajanje_min(s)
    s["vreme_kat"] = kategorija_vremena(s, vreme, zone_v1)
    return {"bronze_redova": int(len(deo)), "dostava": int(deo["delivery_id"].nunique()),
            "silver_redova": int(len(s)),
            "prosecno_trajanje_min_po_vremenu": {k: zaokruzi(v) for k, v in
                                                 s.groupby("vreme_kat")["trajanje_min"].mean().items()}}


def cinjenice(df, s, vreme, zone_v1):
    """Brojevi koje tekst kursa navodi. Svaki se računa kao upit iz kursa:
    "sirovo" nad tabelom dostave kakva je učitana (sa duplikatima i greškama),
    "silver" nad redovima posle pravila čišćenja (rečnik podataka), trajanje po pravilu 6."""
    jed = df[~df["_duplikat"]]
    sirovo = df[KOLONE]
    obecano = {x["courier_id"]: x["obecano_vreme_min"] for x in KURIRI}
    zona_grad = zone_v1.set_index("location_id")["region"]

    s = s.copy()
    s["trajanje_min"] = trajanje_min(s)
    s["grad"] = s["pickup_location_id"].map(zona_grad)
    s["kasni"] = s["trajanje_min"] > s["courier_id"].map(obecano)
    s["vreme_kat"] = kategorija_vremena(s, vreme, zone_v1)
    s_sat = s.groupby(s["pickup_datetime"].dt.hour).size()
    s_dan = s.groupby(s["pickup_datetime"].dt.date).size()
    r_sat = sirovo.groupby(sirovo["pickup_datetime"].dt.hour).size()
    r_dan = sirovo.groupby(sirovo["pickup_datetime"].dt.date).size()
    bez_regiona = ~sirovo["dropoff_location_id"].isin(zone_v1["location_id"])

    f = {
        "broj_redova": int(len(df)),
        "broj_dostava": int(len(jed)),
        "broj_duplikata": int(df["_duplikat"].sum()),
        "broj_zakasnelih_u_fajlu_sledeceg_dana": int(df["_zakasnio"].sum()),
        "period_od": str(jed["pickup_datetime"].min()),
        "period_do": str(jed["pickup_datetime"].max()),
        "greske": {k2: int(v) for k2, v in GRESKE.items()},
        "silver_broj_redova": int(len(s)),
        "silver_izbaceno_ukupno": int(len(df) - len(s)),
        "broj_zona_v1": int(len(zone_v1)),
        "nova_zona_id": NOVA_ZONA[0],
        "pravila": {
            "besplatna_dostava_od": int(BESPLATNA_DOSTAVA_OD),
            "osnovna_cena": int(OSNOVNA_CENA),
            "cena_po_km": int(CENA_PO_KM),
            "dodatak_po_paketu": int(DODATAK_PO_PAKETU),
            "dodatak_aerodrom": int(DODATAK_AERODROM),
            "nocna_doplata": int(NOCNA_DOPLATA),
            "praznicna_doplata": int(PRAZNICNA_DOPLATA),
            "provizija_kartice_procenat": PROVIZIJA_KARTICE * 100,
            "obecano_vreme_min": {int(x["courier_id"]): int(x["obecano_vreme_min"]) for x in KURIRI},
            "obecano_vreme_min_v2": {int(KURIRI_V2_PROMENA["courier_id"]): int(KURIRI_V2_PROMENA["obecano_vreme_min"])},
        },
        "sirovo": {
            "najprometniji_sat": int(r_sat.idxmax()),
            "dostava_u_najprometnijem_satu": int(r_sat.max()),
            "najprometniji_dan": str(r_dan.idxmax()),
            "dostava_najprometnijeg_dana": int(r_dan.max()),
            "najmirniji_dan": str(r_dan.idxmin()),
            "dostava_najmirnijeg_dana": int(r_dan.min()),
            # redova u dnevnom fajlu tog dana (prag alerta): deo večernjih dostava stiže u fajlu sledećeg dana
            "redova_u_fajlu_najmirnijeg_dana": int((df["_dan_fajla"] == pd.Timestamp(r_dan.idxmin())).sum()),
            "najveca_naknada": float(sirovo["delivery_fee"].max()),
            "dostave_bez_regiona": int(bez_regiona.sum()),
            "po_placanju": {int(k2): int(v) for k2, v in sirovo.groupby("payment_type").size().items()},
            "prazan_package_count": int(sirovo["package_count"].isna().sum()),
            "dostava_krace_od_km": int((sirovo["delivery_distance"] < 1).sum()),
            "prosecna_distanca": zaokruzi(sirovo["delivery_distance"].mean(), 2),
            "medijana_distance": zaokruzi(sirovo["delivery_distance"].median(), 2),
            "prosecna_distanca_ispravna": zaokruzi(sirovo.loc[(sirovo["delivery_distance"] > 0) &
                                                               (sirovo["delivery_distance"] <= 100),
                                                               "delivery_distance"].mean(), 2),
        },
        "silver": {
            "po_gradu": {g: int(v) for g, v in s.groupby("grad").size().items()},
            "najprometniji_sat": int(s_sat.idxmax()),
            "dostava_u_najprometnijem_satu": int(s_sat.max()),
            "najprometniji_dan": str(s_dan.idxmax()),
            "najmirniji_dan": str(s_dan.idxmin()),
            "prosecno_trajanje_min": zaokruzi(s["trajanje_min"].mean()),
            "prosecno_trajanje_min_po_sluzbi": {int(k2): zaokruzi(v) for k2, v in
                                                s.groupby("courier_id")["trajanje_min"].mean().items()},
            "procenat_kasnih_po_sluzbi": {int(k2): zaokruzi(100 * v) for k2, v in
                                          s.groupby("courier_id")["kasni"].mean().items()},
            "prosecno_trajanje_min_po_vremenu": {k2: zaokruzi(v) for k2, v in
                                                 s.groupby("vreme_kat")["trajanje_min"].mean().items()},
            "dostava_po_vremenu": {k2: int(v) for k2, v in s.groupby("vreme_kat").size().items()},
            "besplatnih_dostava": int((s["delivery_fee"] == 0).sum()),
            "najveca_stvarna_distanca_km": float(s["delivery_distance"].max()),
            "dostave_u_novu_zonu": int((s["dropoff_location_id"] == NOVA_ZONA[0]).sum()),
            "zbir_delivery_id": int(s["delivery_id"].sum()),
            "zbir_cena_dostave": zaokruzi(s["delivery_fee"].sum(), 2),
            "zbir_trajanje_min": zaokruzi(s["trajanje_min"].sum(), 1),
        },
        # dnevni fajlovi: stanje posle prve, druge i treće nedelje isporuka (lab-ovi i časovi 7. nedelje)
        # i posle 22. januara, koji isporučuje prvo pokretanje job-a (Lab job)
        "dnevni": {f"do_{n}": dnevni_do(df, n, vreme, zone_v1) for n in (7, 14, 21, 22)},
        # vremenski podaci (GATE 2 i spajanje sa dostavama): zbir padavina po gradu za januar.
        # Padavine imaju jednu decimalu, pa zbir ne zavisi od redosleda sabiranja ni od načina
        # zaokruživanja (za sneg, sa dve decimale, pandas i Spark bi dali različit broj).
        "vreme": {
            "broj_redova": int(len(vreme)),
            "padavine_mm": {g: zaokruzi(v) for g, v in vreme.groupby("grad")["padavine_mm"].sum().items()},
        },
    }
    return f


def broj(x):
    """Srpski zapis broja: tačka za hiljade, zapeta za decimale."""
    if isinstance(x, float) and not x.is_integer():
        return f"{x:,.1f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return f"{int(x):,}".replace(",", ".")


def readme(izlaz, f):
    g = f["greske"]
    n = f["broj_dostava"]

    def pct(k):
        return f"{100 * g[k] / n:.1f}".replace(".", ",")

    tekst = f"""# Podaci o dostavama BrzaKorpe (januar 2024)

Sintetički skup podataka za kurs Data Engineer. Opisuje dostave e-commerce firme BrzaKorpa u pet gradova Srbije, sa iznosima u dinarima. Skup je namerno "prljav": sadrži greške koje se kroz kurs čiste u slojevima bronze, silver i gold. Pravi ga skript `generisi.py` sa fiksnim početnim brojem (seed), pa svako pokretanje daje iste podatke.

## Fajlovi

| Fajl | Sadržaj |
|---|---|
| `dostave.csv`, `dostave.parquet` | sve dostave: {broj(f['broj_redova'])} redova, od toga {broj(f['broj_duplikata'])} duplikata |
| `dnevno/dostave_2024-01-DD.csv` | isti podaci podeljeni po danima, kako ih kurirske službe šalju |
| `zone_dostave.csv` | šifarnik zona, prva verzija ({f['broj_zona_v1']} zona) |
| `zone_dostave_v2.csv` | druga verzija šifarnika, dodata zona {f['nova_zona_id']} (Ledine) |
| `kurirske_sluzbe.csv`, `kurirske_sluzbe.json` | kurirske službe i obećano vreme dostave |
| `kurirske_sluzbe_v2.csv` | druga verzija: od 15. januara Kompas obećava 50 minuta |
| `vreme_januar_2024.csv`, `vreme_januar_2024.parquet` | satni vremenski podaci za pet gradova (Open-Meteo arhiva), isti oblik kao rezultat GATE 2 |
| `dostave_uzorak.csv` | 20 redova, među njima po jedan red sa svakom vrstom greške |
| `cinjenice.json` | brojevi o skupu koje koristi tekst kursa |

## Kolone tabele dostava

| Kolona | Značenje |
|---|---|
| `delivery_id` | jedinstvena oznaka dostave |
| `courier_id` | kurirska služba: 1 Strela, 2 Kompas |
| `pickup_datetime` | vreme preuzimanja paketa iz magacina |
| `dropoff_datetime` | vreme predaje paketa kupcu |
| `package_count` | broj paketa u dostavi |
| `delivery_distance` | pređeni put u kilometrima |
| `pickup_location_id` | zona magacina |
| `dropoff_location_id` | zona kupca |
| `payment_type` | način plaćanja: 1 kartica, 2 pouzeće, 3 ostalo |
| `delivery_fee` | cena dostave u dinarima (0 za porudžbine od 10.000 dinara naviše) |
| `handling_fee` | naknada za obradu plaćanja karticom, u dinarima |
| `extra_fee` | doplata za noćnu dostavu i praznike, u dinarima |
| `order_value` | vrednost porudžbine u dinarima |

## Namerne greške

Svaki red sa greškom ima tačno jednu grešku.

| Greška | Redova | Udeo |
|---|---|---|
| `package_count` prazno | {broj(g['paketi_null'])} | {pct('paketi_null')}% |
| `package_count` = 0 | {broj(g['paketi_nula'])} | {pct('paketi_nula')}% |
| `delivery_distance` = 0 | {broj(g['distanca_nula'])} | {pct('distanca_nula')}% |
| `delivery_distance` apsurdno velika (stotine km) | {broj(g['distanca_apsurdna'])} | {pct('distanca_apsurdna')}% |
| `delivery_fee` negativna | {broj(g['naknada_negativna'])} | {pct('naknada_negativna')}% |
| `dropoff_datetime` pre `pickup_datetime` | {broj(g['dropoff_pre_pickup'])} | {pct('dropoff_pre_pickup')}% |
| isti `delivery_id` (tačna kopija reda) | {broj(f['broj_duplikata'])} | |

Posle čišćenja po pravilima kursa ostaje {broj(f['silver_broj_redova'])} dostava.

## Dnevni fajlovi

Fajl za jedan dan sadrži dostave preuzete tog dana, osim {broj(f['broj_zakasnelih_u_fajlu_sledeceg_dana'])} kasnih večernjih dostava koje stižu tek u fajlu sledećeg dana. Svi dnevni fajlovi zajedno daju ceo skup. Duplikati su u istom fajlu kao original.

## Kako se pravi

```
python preuzmi_vreme.py            # jednom: vremenski podaci sa Open-Meteo arhive
python generisi.py --izlaz .       # skup podataka, dnevni fajlovi, šifarnici, činjenice
```

Skript posle pravljenja proverava broj grešaka, obrasce (špicevi, razlike kurirskih službi, uticaj snega) i da dnevni fajlovi zajedno daju ceo skup; ako bilo šta ne odgovara, prekida se sa greškom.
"""
    (izlaz / "README_dataset.md").write_text(tekst, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--izlaz", required=True)
    ap.add_argument("--vreme", default=str(Path(__file__).with_name("vreme_januar_2024.csv")))
    ap.add_argument("--test-vreme", action="store_true")
    ap.add_argument("--parquet-utc", action="store_true")
    a = ap.parse_args()

    rng = np.random.default_rng(SEED)
    vreme = ucitaj_vreme(a.vreme, a.test_vreme)
    df, sve_zone = generisi(rng, vreme)
    df = ubaci_greske(rng, df)
    df = dnevni_fajl(rng, df)
    df = dodaj_duplikate(rng, df)
    zone_v1 = sve_zone[sve_zone["location_id"] != NOVA_ZONA[0]]
    c, po_satu, po_danu = proveri(df, zone_v1)
    s = silver(df[KOLONE])

    izlaz = Path(a.izlaz)
    zapisi(izlaz, df, sve_zone, a.parquet_utc)
    if not a.test_vreme:
        zapisi_vreme(izlaz, vreme)
    # dnevni fajlovi zajedno moraju da daju ceo skup
    dnevno = pd.concat([pd.read_csv(p) for p in sorted((izlaz / "dnevno").glob("*.csv"))])
    ceo = pd.read_csv(izlaz / "dostave.csv")
    if len(dnevno) != len(ceo) or set(dnevno["delivery_id"]) != set(ceo["delivery_id"]):
        raise SystemExit("Dnevni fajlovi ne daju ceo skup")

    f = cinjenice(df, s, vreme, zone_v1)
    # obrasci iz priče moraju da se vide i u upitima kursa (nad silver slojem)
    sv = f["silver"]
    uslovi = {
        "Kompas češće kasni od Strele": sv["procenat_kasnih_po_sluzbi"][2] > 1.5 * sv["procenat_kasnih_po_sluzbi"][1],
        "Kompas je sporiji": sv["prosecno_trajanje_min_po_sluzbi"][2] > sv["prosecno_trajanje_min_po_sluzbi"][1],
        "sneg produžava dostave više od kiše": (sv["prosecno_trajanje_min_po_vremenu"]["sneg"] >
                                              sv["prosecno_trajanje_min_po_vremenu"]["kisa"] >
                                              sv["prosecno_trajanje_min_po_vremenu"]["suvo"]),
        "1. januar je najmirniji dan": sv["najmirniji_dan"] == "2024-01-01" == f["sirovo"]["najmirniji_dan"],
        "večernji špic": 18 <= sv["najprometniji_sat"] <= 20,
        "nova zona ima dostave": sv["dostave_u_novu_zonu"] > 0,
    }
    pale = [k for k, v in uslovi.items() if not v]
    if pale:
        raise SystemExit("Obrasci u silver sloju ne odgovaraju priči: " + ", ".join(pale))
    f = {"test_vreme": a.test_vreme, **f}
    readme(izlaz, f)
    f["verzije"] = {"numpy": np.__version__, "pandas": pd.__version__}
    f["kontrolni_zbirovi"] = {p.name: sha256(p) for p in sorted(izlaz.glob("*.*"))
                              if p.name not in ("cinjenice.json", "README_dataset.md")}
    with open(izlaz / "cinjenice.json", "w", encoding="utf-8") as fh:
        json.dump(f, fh, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in f.items() if k != "kontrolni_zbirovi"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
