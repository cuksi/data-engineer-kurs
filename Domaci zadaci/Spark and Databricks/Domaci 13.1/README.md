# Medallion Arhitektura plan  
## Slojevi Medallion Arhitekture detaljno objasnjeni
### Bronze sloj  
    - Svi fajlovi koje ucitavamo nalaze se u Catalog-u: workspace / Schema: source / Volumes: Folder: sirovi_fajlovi / Folder: dnevno. Ovde se nalaze .csv sirovi fajlovi od dostava, jedan fajl predstavlja dostave za taj jedan odredjeni dan (svaki fajl u nazivu ima datum).  
    - Od ovih fajlova iz Foldera: dnevno kreiramo tabelu dostave_bronze sa jos dve dodatne kolone:  
        1. izvorni_fajl - ovde ubacujemo ime fajla iz kojeg su dobijeni podaci u tabeli  
        2. ucitano_u - timestamp kada su podaci ucitani u tabelu  
    - Takodje koristimo jos dve gotove table (gde se nalaze infomracije o kurirskim sluzbama i zonama i regionima dostave). One se nalaze u Catalog-u: workspace / Schema: source i zovu se kurirske_sluzbe i zone_dostave  
### Silver sloj  
    - Kreiramo tabelu silver_dostave prema sledecim pravilima ciscenja podataka:  
        1. Bez duplikata (duplikati predstavljaju identicne redove, kopije redova)  
        2. Vrednosti unutar kolone delivery_fee ne smeju biti negativne  
        3. Voditi racuna da vreme predaje (unutar kolone dropoff_Datetime) nije pre preuzimanja (unutar kolone pickup_datetime) tj da paket nije prvo uzet od strane kupca a onda dostavljen od strane kurira  
    - Takodje unutar tabele silver_dostave treba dodati jos jednu kolonu trajanje_min, koji govori koliko je bilo potrebno vremena za dostavu u minutima  
### Gold sloj  
    - Koji dani ostvaruju najveci promet i kako se krece broj porudzbina vrednost proudzbina iz dana u dan.  
        1. Predlozena tabela za ovo je gold_dostave_po_danu koja sadrzi sledece:  
            1.1 Sadrzi sledece kolone: datum_isporuke, ukupno_isporuka_po_danu i vrednost_porudzbina.  
            1.2 Gde jedan red predstavlja jedan dan i ukupan broj isporuka i ukupna vrednost porudzbina za taj dan.  
            1.3 Posto se pitanje odnosi na kretanje iz dana u dan nema potreba da se cuva svaka dostava posebno, vec dostave po danu.  
            1.4 Na osnovu ove tabele mozemo da vidimo i kako se krece broj dostava i vrednost na mesecnom / nedeljnom nivou ako nam zatreba.  
            1.5 Ova nasa nova gold tabela moze da se povezuje sa drugim tabelama preko datuma_isporuke ako nam je potrebno da dodamo jos neki podatak.
    - U kojim regionima najcesce kasne kurirske sluzbe u odnosu na njihovo obecano vreme isporuke i koje je prosecno vreme isporuke po regionima.  
        1. Predlozena tabela za ovo je gold_dostave_po_regionu koja sadrzi sledece:  
            1.1 Sadrzi sledece kolone: region, naziv, broj_dostava, prosecno_trajanje_min i procenat_kasnih.  
            1.2 Gde jedan red predstavlja jedan region i jednu kurirsku sluzbu sa ukupnim brojem dostava, prosecnim vremenom isporuke u minutima i procenat kasnjenja za tu kurirsku sluzbi u tom regionu.  
            1.3 Poslovno pitanje trazi poredjenje regiona, a obecano vreme je definisano po kurirskoj sluzbi, a ne po regionu. Tabela ima mali broj redova pa je pogodna za izvestaje.  
            1.4 Preko kolone region povezuje se sa zone_dostave, za dodatne informacije o zonama, a onda se dalje moze povezati sa glavnom tabelom dostave. 