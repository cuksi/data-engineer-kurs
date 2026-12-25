{% set zone = ['1', '2', '3']%}

select
dks.naziv as naziv,
count(fd.delivery_id) as broj_dostava,
round(sum(fd.delivery_fee), 2) as ukupan_naplacen_iznos_dostave
{% for z in zone %}
,sum(case when dropoff_zona_key = '{{z}}' then 1 else 0 end) as zona_{{z}}
{% endfor %}
from {{ ref('fact_dostave') }} as fd
left join {{ ref('dim_kurirska_sluzba') }} dks on fd.sluzba_key = dks.sluzba_key
group by naziv