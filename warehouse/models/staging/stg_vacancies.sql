-- Silver vacancies with one date a vacancy can be placed on: the page's publication date, or the day we
-- first fetched it when the page has none (DOU often has none). A direction gets its one published name
-- here (seeds/category_map.csv), so every mart and the whole history agree on it.
select
    v.id,
    v.source,
    v.url,
    v.title,
    v.company,
    coalesce(m.category, v.category) as category,
    v.seniority,
    v.remote,
    v.locations,
    v.english_level,
    v.experience_years_text,
    v.salary_usd_min,
    v.salary_usd_max,
    v.dedup_group_id,
    coalesce(v.published_at, cast(v._fetched_at as date)) as listed_on
from {{ source('silver', 'silver_vacancies') }} as v
left join {{ ref('category_map') }} as m on m.category_raw = v.category
