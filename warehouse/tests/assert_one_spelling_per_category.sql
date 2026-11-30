-- A new spelling of a known direction splits its numbers in two: add it to seeds/category_map.csv.
-- A warning, so that a new name on a site does not stop the daily publication.
{{ config(severity='warn') }}

select
    lower(regexp_replace(category, '[\s_-]+', '', 'g')) as spelling,
    string_agg(distinct category, ', ') as names
from {{ ref('stg_vacancies') }}
where category is not null
group by 1
having count(distinct category) > 1
