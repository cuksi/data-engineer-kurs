{{
    config(
        materialized='view'
    )
}}
select
payment_type,
count(delivery_id) as broj_dostava,
round(sum(order_value), 2) as ukupna_vrednost,
round(avg(order_value), 2) as prosecna_vrednost_dostave,
round(count(delivery_id) * 100.0 / sum(count(delivery_id)) over (), 2) as procenat_u_ukupnom_broju
from {{ ref('fact_dostave') }}
group by payment_type