{% docs fact_mesecne_dostave_po_zoni_description %}

Jedan red predstavlja jednu kombinaciju meseca i zone, sa ukupnim brojem dostava, zbira predjenih kilometara i prosecna udaljenost.  
Kod ovog modela imamo drugaciju materilizaciju gde ce pri prvom pokretanju modela biti napravljena tabela sa svim dostupnim izvornim podacima u trenutko pokretanja modela.  
Svako sledece pokretanje ce pomocu unique kljuceva (kolone koje treba da uporedi da li ima promena) da doda samo nove podatke ili da azurira prethodne ako je potrebno.

{% enddocs %}

{% docs zona_description %}

Ukupan broj dostava za ovu zonu.

{% enddocs %}


{% docs agg_dostave_po_zoni_description %}

Jedan red predstavlja jednu zonu, sa ukupnim brojem dostava, prosecnom vrednoscu dostave i prosecnim trajanjem dostave.  
Takodje ovde imamo uslov koji mozemo da aktiviramo prilikom pravljenja modela da prikaze samo dostave cija je order_value > 1000

{% enddocs %}