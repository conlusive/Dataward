-- Silver vacancies with one date a vacancy can be placed on: the page's publication date, or the day we
-- first fetched it when the page has none (DOU often has none). A direction gets its one published name
-- here (seeds/category_map.csv), so every mart and the whole history agree on it. Title and company are
-- clean text (macros/clean_text.sql), and one company has one spelling: the one most vacancies use, so
-- "EVOPLAY" and "Evoplay", or a name in quotes and without, are counted as one employer. A direction
-- also gets its group (seeds/category_group.csv): DevOps and SysAdmin are both "DevOps та інфраструктура".
with cleaned as (

    select
        v.*,
        {{ clean_text('v.title') }} as title_clean,
        -- one pair of quotes around the whole name is decoration; quotes inside it are part of it
        regexp_replace(
            {{ clean_text('v.company') }}, '^["«“„]([^"«»“”„]*)["»”“]$', '\1'
        ) as company_clean
    from {{ source('silver', 'silver_vacancies') }} as v

),

keyed as (

    select
        *,
        lower(regexp_replace(company_clean, '[^\p{L}\p{N}]+', '', 'g')) as company_key
    from cleaned

),

spellings as (

    select
        company_key,
        company_clean,
        row_number() over (
            partition by company_key
            order by count(*) desc, company_clean = upper(company_clean), company_clean
        ) as place
    from keyed
    where company_key <> ''
    group by company_key, company_clean

)

select
    v.id,
    v.source,
    v.url,
    v.title_clean as title,
    coalesce(s.company_clean, v.company_clean) as company,
    coalesce(m.category, v.category) as category,
    coalesce(g.category_group, 'Інше') as category_group,
    v.seniority,
    v.remote,
    v.locations,
    v.english_level,
    v.experience_years_text,
    v.salary_usd_min,
    v.salary_usd_max,
    v.dedup_group_id,
    coalesce(v.published_at, cast(v._fetched_at as date)) as listed_on
from keyed as v
left join spellings as s on s.company_key = v.company_key and s.place = 1
left join {{ ref('category_map') }} as m on m.category_raw = v.category
left join {{ ref('category_group') }} as g on g.category = coalesce(m.category, v.category)
