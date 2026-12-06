{#
  Text as people read it: a non-breaking space or a tab is a space, a run of spaces is one, zero-width
  characters and the word joiner are dropped, a non-breaking hyphen is a hyphen, the ends are trimmed.
  Pages carry these from their editors; left in, "Python  Developer" and "Python Developer" are two
  spellings of one title and a search for the second misses the first.
#}
{% macro clean_text(column) -%}
trim(
    regexp_replace(
        regexp_replace(replace({{ column }}, chr(8209), '-'), '[\x{200B}-\x{200D}\x{2060}\x{FEFF}]', '', 'g'),
        '[\s\x{00A0}\x{2007}\x{202F}]+',
        ' ',
        'g'
    )
)
{%- endmacro %}
