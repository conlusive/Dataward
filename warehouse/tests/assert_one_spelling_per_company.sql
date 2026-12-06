-- "EVOPLAY" and "Evoplay" are one employer: a company has one published spelling (stg_vacancies picks the
-- one most vacancies use), so its vacancies are counted together.
select
    lower(regexp_replace(company, '[^\p{L}\p{N}]+', '', 'g')) as spelling,
    string_agg(distinct company, ', ') as names
from {{ ref('fct_vacancy_catalog') }}
group by 1
having count(distinct company) > 1
