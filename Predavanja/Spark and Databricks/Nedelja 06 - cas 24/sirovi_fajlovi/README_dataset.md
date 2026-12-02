# Podaci o dostavama BrzaKorpe (januar 2024)

Sintetički skup podataka za kurs Data Engineer. Opisuje dostave e-commerce firme BrzaKorpa u pet gradova Srbije, sa iznosima u dinarima. Skup je namerno "prljav": sadrži greške koje se kroz kurs čiste u slojevima bronze, silver i gold. Pravi ga skript `generisi.py` sa fiksnim početnim brojem (seed), pa svako pokretanje daje iste podatke.

## Fajlovi

| Fajl | Sadržaj |
|---|---|
| `dostave.csv`, `dostave.parquet` | sve dostave: 100.400 redova, od toga 400 duplikata |
| `dnevno/dostave_2024-01-DD.csv` | isti podaci podeljeni po danima, kako ih kurirske službe šalju |
| `zone_dostave.csv` | šifarnik zona, prva verzija (51 zona) |
| `zone_dostave_v2.csv` | druga verzija šifarnika, dodata zona 52 (Ledine) |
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
| `package_count` prazno | 2.000 | 2,0% |
| `package_count` = 0 | 1.000 | 1,0% |
| `delivery_distance` = 0 | 600 | 0,6% |
| `delivery_distance` apsurdno velika (stotine km) | 400 | 0,4% |
| `delivery_fee` negativna | 800 | 0,8% |
| `dropoff_datetime` pre `pickup_datetime` | 500 | 0,5% |
| isti `delivery_id` (tačna kopija reda) | 400 | |

Posle čišćenja po pravilima kursa ostaje 96.700 dostava.

## Dnevni fajlovi

Fajl za jedan dan sadrži dostave preuzete tog dana, osim 1.000 kasnih večernjih dostava koje stižu tek u fajlu sledećeg dana. Svi dnevni fajlovi zajedno daju ceo skup. Duplikati su u istom fajlu kao original.

## Kako se pravi

```
python preuzmi_vreme.py            # jednom: vremenski podaci sa Open-Meteo arhive
python generisi.py --izlaz .       # skup podataka, dnevni fajlovi, šifarnici, činjenice
```

Skript posle pravljenja proverava broj grešaka, obrasce (špicevi, razlike kurirskih službi, uticaj snega) i da dnevni fajlovi zajedno daju ceo skup; ako bilo šta ne odgovara, prekida se sa greškom.
