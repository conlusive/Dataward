-- A new direction on a site is published in "Інше" until it gets a row in seeds/category_group.csv.
-- A warning, so that a new name does not stop the daily publication.
{{ config(severity='warn') }}

select distinct v.category
from {{ ref('stg_vacancies') }} v
left join {{ ref('category_group') }} g on g.category = v.category
where v.category is not null and g.category is null
