-- A title or company with a stray space, tab, non-breaking space or zero-width character means the cleaning
-- in stg_vacancies (macros/clean_text.sql) was bypassed: the same text would again be two spellings.
select vacancy_id, title, company
from {{ ref('fct_vacancy_catalog') }}
where regexp_matches(title || ' ' || company, '[\x{00A0}\x{2007}\x{202F}\x{200B}-\x{200D}\x{2060}\x{FEFF}\t\r\n]|\s\s')
    or title <> trim(title)
    or company <> trim(company)
