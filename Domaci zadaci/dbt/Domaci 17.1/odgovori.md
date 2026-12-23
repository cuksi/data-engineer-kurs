## Vezba 4 deo A

2)
datum_key	redova	dostava
2024-01-01	2	1143
2024-01-02	2	2111
2024-01-03	2	3146

4)
datum_key	redova	dostava
2024-01-01	2	1143
2024-01-02	2	2138
2024-01-03	2	3146

5)
u_incremental		u_fact_dostave
6427			6427

---------------------------------------------------------------------

## Vezba 4 deo B

2) VIEW

---------------------------------------------------------------------

## Vezba 4 pitanja na kraju

1) refined_dostave i refined_kurirske_sluzbe su pokrenute prve i u isto vreme, posle toga fact_dostave i na kraju fact_dnevne_dostave_po_sluzbi. Pokrenuto je tim redom zbog zvisnosti zadnjeg modela od ovih pre njega.

2) Drugaciji je broj dostava za za drugi dan.

3) stavljamo >= da bi proverili i zadnji dan za slucaj da su neki podaci stigli kasnije tog dana (posle citanja). unique_key sprecava duplikate i ponovno azuriranje postojecih redova.

4) Zato sto smo unutar modela definisali da bude VIEW sa komandom: {{ config(materialized='view') }}

Dodatna pitanja:
- Napisano na tri mesta i moramo da promenimo na tri mesta.
- Ovo dopisujemo: sum(CASE WHEN f.payment_type = '4' THEN 1 ELSE 0 END) AS placanje_4,
- Na jednom mestu.