{{
    config(
        materialized='incremental',
        unique_key= ['mesec_key', 'zona_key']
    )
}}
select
date_format(datum_key, 'yyyy-MM') as mesec_key,
dropoff_zona_key as zona_key,
count(delivery_id) as broj_dostava,
round(sum(delivery_distance), 2) as ukupna_udaljenost_km,
round(avg(delivery_distance), 2) as prosecna_udaljenost_km
from {{ ref('fact_dostave') }}
group by mesec_key, zona_key