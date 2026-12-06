# Dashboard

A Streamlit app that reads **only the parquet files of `make export`** (and `status.json`), never the
database. The UI is in Ukrainian.

```bash
make pipeline            # or `make export` after a dbt build: writes data/export
make dashboard           # http://localhost:8501
make docker-dashboard    # the same in a container (reads ./data/export read-only)
```

Set `DASHBOARD_DATA_DIR` to read another directory, and `DBT_DOCS_URL` to show a link to the dbt docs
on the "about the data" page.

## Pages

Thirteen pages in a sidebar under the pixel logo, with plain names and **no group headings**: a gap
separates the groups (Головна / Вакансії, Підбір за резюме, Вакансії для мене, Збережені вакансії / План
навчання, Практика співбесід / Ринок праці, Навички у вакансіях, Зарплати / Стан системи, Про проєкт; the
public site has eight of them). On a desktop the sidebar is part of the layout and cannot be collapsed; **the menu scrolls on its own
and the avatar stays pinned below it**, so no page is out of reach on a short window. **You are the
avatar at its foot** (the frog in a frame, a name, a level bar): the whole card opens the profile, so
there is no "Мій профіль" in the menu (the page exists; its menu link is hidden). The open page is a
squarish block (10 px corners) of bold white text on a quiet grey, with no colour. Tabs inside a page split one
topic into views. Filters live on the page, in a bar above the list, never in the sidebar.

| Page | Tabs | Shows | Reads |
|---|---|---|---|
| Головна | - | a header with a typed line; four bracketed figures; **Сьогодні**: up to three things to do now (coloured by where they lead) and two rings, the daily goal and readiness; **Ринок зараз**: the vacancies by day as a ring beside a figure of the market that you switch between source, level and direction; the four biggest **directions** as tiles with a button that opens their vacancies; the top-10 skills and what changed; the three freshest vacancies (with a catalog); **Конвеєр даних**: the health chip, the last runs as squares, when the data was exported, DQ checks passed, SLOs kept, rows in silver | `fct_market_daily`, `fct_skill_demand_monthly`, `dim_skill`, `status.json`, `last_update.json`, the catalog |
| Каталог | Вакансії / Що вимагають / Компанії | **the vacancies themselves**: a filter bar (search, direction, skills, level and source as pills, and a "Ще фільтри" popover with city, years of experience, all/any skills, only open, only with a salary, remote, minimum salary, when it appeared; the popover title counts what is changed), the set filters as chips that a click removes, four tiles describing the selection, a **list with the vacancy already open beside it** (rows on the left, 15 a page with a pager, each row two lines: title, then company, level, salary and fit; the first vacancy is open at once and a click on a row opens another; no table to click into), the open vacancy's card with the market comparison and a save button, "save the whole page" (all skills, required ones marked, dates, both links when it is on both sites), what the selection asks for, which companies hire, a CSV download (see "Search, order and the resume") | `fct_vacancy_catalog` |
| Підбір за резюме | - | upload a resume (PDF, DOCX or TXT): three steps with the open questions, the skills found in it (editable), a search, filters for direction, level, remote and how good the fit must be, how many vacancies fit and fit partly, the skills most often missing (a click adds one), and the vacancy list ordered by match with the open card; a reload keeps the skills and the choices | the catalog, the uploaded file, the visitor's cookie |
| Для мене | - | the open vacancies that suit your target, ranked by how well your skills cover them (a required skill counts twice), with what you have and what is missing, a readiness figure, a minimum-match slider and a card with a save button | the catalog, the profile |
| Збережені | - | saved vacancies by stage (збережено, відгукнувся, співбесіда, оффер, відмова) with a note, edited in a table | the profile |
| Профіль (the avatar) | - | **your frog**, its level and experience, the streak, a 20-week **activity grid**, what to do next, achievements, and the settings: skills you know and learn, a target (direction, level, minimum salary, remote), a daily goal | the profile file, `dim_skill`, `fct_market_daily` |
| Навчання | - | skills you are learning with their progress, the plan ("what completes the most vacancies") and **learning resources** for any skill, with a "finished" tick | the profile, the catalog, `learning_resources.yaml` |
| Практика | - | the interview trainer: a session of questions with a reacting frog, and your progress by skill | the profile, `interview_questions.yaml` |
| Ринок | Динаміка / Категорії / Рівні / Таблиця | the same tiles for the filtered slice (source, category, level), the ring of the days, new vs closed per day, ranked bars, and the rows as a table with a CSV download | `fct_market_daily` |
| Навички | Рейтинг / Навичка / Стеки | a searchable, sortable ranking (share, how often a hard requirement, change against the previous month in percentage points, declared salary) with a CSV download; one skill with its trend, salary and related skills; the stack clusters and a graph of one of them | demand, `dim_skill`, `fct_skill_pairs`, `fct_salary_by_skill`, `skill_clusters` |
| Зарплати | Калькулятор / Орієнтири DOU / За навичками / Тривалість вакансій | the model's p10-p50-p90 for a profile; the survey's median by year with its p25-p75 band; declared salaries by skill; how long a vacancy stays open | `salary_model_grid` (optional), `fct_salary_survey`, `fct_salary_by_skill`, `fct_vacancy_lifetime` |
| Стан системи | Стан / Перевірки / Скрапінг / Про дані | health in one line, SLOs, recent runs, quality checks, scraping errors, volumes, the export's time and tables, sources and limitations | `status.json`, `last_update.json` |

## The vacancy catalog is public

`fct_vacancy_catalog` has one row per real vacancy (the same job on DOU and Djinni is one row): title,
company, direction (category), level, salary, place, skills (all, and the required ones), dates, open or
closed, and the link to the original page. It has **no description text and no contacts** on purpose: the
listings belong to their authors, so the page shows only what is needed to find and filter them and the
link leads to the original. The catalog page says so under its heading.

It is published like every other mart: the nightly workflow runs `jobmarket export-public`, which copies
the export to `data/export_public` without any table flagged `meta.private` in
`warehouse/models/marts/schema.yml` (none is at the moment, and `tests/test_export.py` tests the copy
with a synthetic one), and uploads only that copy; `publish-data` puts it on the `data` branch that the
public site reads. An export from before the catalog was built says so on the page instead of failing
(`make pipeline` locally builds it).

A vacancy that is gone from the source is marked closed and is hidden by the default "only open"
filter; closed ones stay in the catalog (the market history needs them) with the same fields.

## Search, order and the resume

**Search** (`dashboard_search.py`). Every word of the query must be found in the title, the skills, the
company or the rest of the vacancy (direction, place, level), and they count in that order. A word matches
from the start of a word; short words and `c++`/`c#` only as a whole, so "java" does not find
"javascript". Common synonyms and Ukrainian or Russian spellings of a term find the same vacancies,
"front-end", "front end" and "frontend" are one word (the same for back end, full stack, dev ops and
e-commerce), and `-word` leaves vacancies out. Only when nothing is found, a typo or a word typed in the wrong keyboard
layout is corrected, and the page says what it searched for. A query is read up to 100 characters and 10
words, because every word is looked for in every row of a public page. An empty result offers to drop the one
filter or word that stands in the way, with the number of vacancies that would come back.

**Places.** The city filter counts a city abroad under its country too ("Варшава (Польща)" is also found
under Польща), and a country marked "(remote)" under that country.

**Order.** Open vacancies always come before closed ones. A search is ordered by relevance, the resume page
by match, anything else newest first; an order picked by hand is kept while it applies. The others: salary
up or down, number of skills, title or company in the order of the Ukrainian alphabet. Vacancies without the
value go last.

**The resume** (`dashboard_resume.py`) works on the public site too and needs no account. The skills are
found by the same dictionary the pipeline reads vacancies with; no external service sees the file. The file
is read in memory and removed from the server's upload store right after (Streamlit may spool a larger one
to a temporary file while it receives it, and closes it at once); only the names of the skills stay, in the
session of that browser tab. Limits, because anybody can upload: 5 MB (also `server.maxUploadSize`), 15
pages, 60 000 characters of text, a cap on what a DOCX or a PDF stream may unpack to, 6 seconds to read a
PDF, 2 files read at a time, 5 a minute for one tab and 60 a minute for the whole site. The content must be
what the extension says (TXT may be UTF-8, UTF-16 with its mark, or cp1251); a locked PDF and a scan without text get a message instead. A log records the type
of a parser error, never the text.

What these limits do not cover: the tab limit counts sessions, so a script that opens new ones is stopped
only by the site-wide number, and Streamlit's own upload route keeps any number of files of up to 5 MB per
session. Closing either needs a limit in front of the app (a proxy), which the current hosting does not have.

**The verdict.** The match is the share of the vacancy's skills found in the resume, a required skill
counting twice. "Підходить" from 60 %, "підходить частково" from 35 %, otherwise "підходить слабко", as is
every vacancy that shares fewer than 2 skills. The order by match also holds back vacancies that name only
a skill or two and those that share fewer than 3, so 100 % of one skill does not stand above 6 of 8. The
row shows both ("збіг 75% (6 з 8)"), an icon in the row repeats the verdict, and the card shows what the
resume has and what it lacks.

**The page.** Three steps at the top (Резюме, Уточнення, Вакансії) say what is done and how many questions
are open. The page asks instead of guessing in silence: the level read from the resume's headline is chosen
and said so (a question when there is none), the directions that fit best are offered as buttons, fewer
than 4 found skills bring a warning, and the skills the nearest vacancies miss can be added by a click.
Below are a search (with the same typo correction as the catalog), filters for level, direction, remote and
how good the fit must be, and the vacancies ordered by match.

**In the catalog** the resume is an option. While one is loaded, the filters have "Моє резюме": не
враховувати, показувати збіг (the default) or лише ті, що підходять (the vacancies at 35 % and more,
ordered by match).

**Surviving a reload** (`dashboard_memory.py`). "Пам’ятати на цьому пристрої" is on by default and keeps
the skill names, the chosen levels and directions and the two toggles in a first-party cookie, `dw_resume`,
for 30 days (SameSite=Lax, Secure over https). It never holds the file or its text. It travels with every
request to the site, the server reads it once per visit and trusts none of it: a damaged or foreign value
is ignored, only skills of the dictionary and known levels are taken, and the size and the counts are
capped (a very long skill list loses its tail). The search and the "Показати" choice are not kept.
Turning the toggle off or "Прибрати резюме" erases it. Tabs share the cookie, so each remembered resume
has a random mark and removing it records the mark in `dw_resume_off` (the last 10): another open tab
that still holds the resume cannot write it back.

## The profile, the frog and learning

The profile is one small JSON file on this machine, `data/profile/profile.json` (git-ignored; set
`PROFILE_PATH` to move it). There is no account and no server-side storage: it is a single-user tool. The
file is written atomically (a half-written file is never visible), readable by the owner only, every field
is coerced when it is read (a hand-edited file cannot break the page) and a damaged file is set aside as
`profile.json.damaged-<time>`. If it cannot be written (a read-only mount) the page says so. In the
dashboard container mount a folder to keep it: `-v "$PWD/data/profile:/app/data/profile"`.

- **Match**: a vacancy's skills that you know, weighted (a required skill counts twice), as a percentage.
  Vacancies come from the catalog, narrowed by your target; a minimum salary hides only vacancies that state
  a lower one (most state none). The order and the verdict are those of "Search, order and the resume"; an
  uploaded resume, when there is one, takes the place of the profile's skills in the vacancy lists.
  **Readiness** is the median of your 20 highest matches.
- **Learning plan**: for the vacancies that fit your target, which skills you lack. "Відкриває" counts the
  vacancies where a skill is the only required one still missing, so learning it completes the vacancy.
- **Learning resources** (`learning_resources.yaml`): about 45 skills with official docs first, then
  practice platforms and courses, in Ukrainian where there is a good one. Every link was opened when the list
  was made, and a test checks the shape (https, a known kind, skills from the taxonomy). A skill without a
  list gets two search links marked as not curated. Tick a material "Пройшов" and it is remembered.
- **Saved vacancies** keep a snapshot (title, company, link), so they outlive the catalog, which is rebuilt.
- **Trainer** (`interview_questions.yaml`): 60 questions with short model answers for 12 skills at three
  levels. A session draws from your skills, from the plan, from one skill or from everything. You reveal the
  answer and rate yourself: "Знаю" moves the question up a Leitner box (it comes back after 2, 4, 8, 16
  days), "Частково" keeps the box, "Не знаю" sends it back to box 1 (tomorrow). The session card is a
  Streamlit fragment, so a click redraws only the card.
- **The frog** is a pixel mascot drawn from character grids (`dashboard_mascot.py`): a tadpole, a froglet
  (level 3), a frog (level 6) and a king of frogs (level 10), each in a mood: idle, happy (answered today),
  party (the daily goal is met), sleepy (three days away), sad and thinking (reacting to an answer). It bobs
  and blinks in steps and stops for reduced motion.
- **Experience** is worked out from the saved profile, so it cannot drift or be earned twice: 2 per answer,
  10 per question learned (box 4 or higher), 5 per finished material, 2 per saved vacancy, 5 per application,
  1 per known skill. Level n starts at 25 (n - 1)^2 XP. The **streak** is days in a row with an answer
  (yesterday still counts until today is over). There are ten achievements and a list of "what to do next".

## Keyboard

Shortcuts exist but are not printed on the pages: `?` lists them, `Ctrl K` (`⌘ K`) opens a palette.

| Keys | Does |
|---|---|
| `g` then a letter | go to a page: `h` Головна, `c` Каталог, `r` Підбір за резюме, `f` Для мене, `b` Збережені, `u` Профіль, `l` Навчання, `p` Практика, `m` Ринок, `s` Навички, `w` Зарплати, `d` Стан системи |
| `/` | focus the search field of the page |
| `Ctrl K` | the palette: type a part of a page name, arrows and Enter |
| `Space`, `1` `2` `3` | trainer: reveal the answer, then "Знаю", "Частково", "Не знаю" |
| `z` / `Ctrl Z` | take back the last action (see below) |
| `Esc` | close the window, or leave a field |

The table lives in `dashboard_keys.py` and the script is generated from it (`st.html` with
`unsafe_allow_javascript`); it clicks the sidebar links and the trainer's buttons, so it knows nothing
about Streamlit's routing. Keys are matched by position (`KeyboardEvent.code`), so they work in the
Ukrainian layout. A test keeps the table equal to the menu and checks the script with `node --check`.

## The salary calculator on a host that cannot train

`make train` writes `salary_model_grid.parquet` and `salary_model.json` into the export; the public
export does not carry them (no model is trained in CI). The trained grid is therefore committed in
`dashboard/model/` and `dashboard_data.read_grid` falls back to it. After retraining (`make train`),
copy the two files from `data/export/` to `dashboard/model/` to publish the new grid.

## Taking an action back

Every change to the profile that you make by hand (saving vacancies, editing the saved ones, ticking
plan or material marks, the profile form) keeps the state before it. A slim bar over the page says
"↶ Збережено вакансій: 15" with a **Скасувати** button (or press `z`); each press undoes one action, the
newest first, up to 20 actions and for three minutes. Routine writes (a trainer answer) and writes that
change nothing are not offered. The undo restores the file as it was, so XP, streak and the saved list go
back together. Nothing is kept on disk besides the profile itself.

## Filters you can tell apart

An idle filter and an active one must not look alike. Short lists (source, level) are toggle pills: the
chosen ones are filled with the accent. Long lists are selects with a dashed border and the placeholder
"Усі ..." while idle, and an accent border and filled tags once something is chosen. Under the filters the
active ones are listed as tags (`Джерело: dou`), a quiet "фільтри не задано" when none is set, a count of
what is shown ("57 з 462") and a reset button. The catalog's default "only open" is itself a filter, so it
is shown as a tag too.

**The options of a list are in the order of the alphabet** (`dd.alphabetical`: A to Z, then А to Я,
"Інші" last), not by how many vacancies each has; levels keep their own order (intern to lead), and the
skills to learn keep their order of priority. There is no "Select all" row: nothing chosen already means
all.

## The look

"Soft signal" (`dashboard_theme.py`, `dashboard_dots.py`, `.streamlit/config.toml`), after the owner's two
references: a three-colour study and a dot-matrix dashboard; the colours are now the owner's brand palette
(orange, silver and graphite greys).

- **Page**: GitHub's dark canvas (`#0D1117`) with dark cards (`#161B22`), a hairline (`#30363D`) and 22 px
  corners. The menu has no panel of its own: it sits on the page, and the open page is a quiet grey pill.
- **Colour**: silver `#A7A7A7`, the brand orange `#E85002` (the accent) and graphite `#333333` are worn as
  whole blocks (the row of figures): dark ink on the first two, white on the graphite. The accent is also
  the colour of what is chosen (a pill, a tag, the open vacancy's border and tint, the required skills) and
  of small text (links, labels; a test checks 4.5:1 on the card). The chart marks are `#E85002`,
  `#2E8FD0`, `#2FB5A3` and `#E3C34F`; each keeps 3:1 on the card (a test), but they were not run through a
  palette validator. The practice grid climbs from dark to orange.
- **A phone**: the menu is a solid drawer, as GitHub's is (the page colour, a hairline on its edge); the top
  bar is solid too. It holds the mark and a burger on the right; the open menu closes with a cross of the
  same size on the same line. Both are bare drawn icons with no box round them (a 2.75 rem tap area that
  lights up when pressed).
- **Type**: one grotesque (Inter), weight 800 and tight tracking in titles; labels are small capitals with
  wide tracking; **numbers are made of dots** (the Doto face, Latin only, so Cyrillic falls back).
- **Sections number themselves** (`01`, `02`, a CSS counter), under a hairline rule.
- **A page has one heading** ("Вакансії · каталог", `ui.header`), a small label in the accent that says
  the group and the page; only the home page has a big title. No card or note wears a coloured stripe on
  its left edge.
- **Figures made of dots** (plain SVG, no chart library, each dot a unit you can count): a ring of dots for
  a share; a **ring of days** for a metric per day (`days_ring`: the last 30 days, one spoke a day,
  clockwise, the busiest day fills its spoke, so a dot means the same amount everywhere; the centre
  shows the latest day or the one pointed at, by CSS only, and the figure says what one dot is worth); a
  **waffle of 100 dots** for parts of a whole with a key (name, share, value). The ring keeps its shape
  at any width, and the two cards of the home page go one under the other when the window is narrow. In
  the new-and-closed chart every dot is one round size, smaller on a narrow screen. Tooltips carry the
  real numbers; a part that exists never rounds to no dot. The Altair charts on the other pages use the
  same four colours, relatives of the study that passed the palette validator on the card (the three
  originals are too pale or too dark to be marks).
- **Motion**: a page arrives **once, as a whole**. When the address changes, `dashboard_motion.py` hides
  the page body (`html.dw-go` is taken away; the stylesheet hides the body from the very first paint
  too), waits until the run has finished (the app's own script state) and the page has stopped changing (lazy widgets and charts mount after
  the run; at most 1.7 s, and the stylesheet frees the body after 2 s even if the script fails),
  shows it at once with no fade (a fade made the whole page its own layer and flickered when it ended), then switches `html.dw-enter` on for 2.8 s: the meters grow and the subtitle of the
  home page types itself. Nothing rises or is staggered per element, so the building of a page is never
  seen. A rerun after a click plays none of it (a test refuses an arrival animation outside
  `html.dw-enter`). Only a state moves by itself: the frog, the newest pipeline square and the title
  cursor. All of it stops for `prefers-reduced-motion`.
- **Tabs build only the open one** (the page "Навички"): `st.tabs(..., on_change="rerun")` and
  `if tab.open:`, so a hidden table or graph is never drawn. Their widgets keep their values through
  `ui.keep(...)`, because Streamlit forgets a widget it did not draw.
- **A phone** (`_PHONE` in the theme, `dashboard_mobile.py`): Streamlit shows the sidebar as a drawer below
  768 px and stacks columns below 640 px; the stylesheet only adjusts what is too big. The drawer is closed
  by a small script once per page load and its buttons are hidden only above 768 px. Figures go two to a
  row, the filter bar of the catalog is two columns wide, the pills wrap. On the list of vacancies a tapped
  row gives its "back" button the key `*_close_open`, and the stylesheet lays the card (`:has()` on that
  key, phone only) over the screen; the card itself keeps its key, so a click does not mount it anew.
- **The tab icon** (`dashboard_icon.py`): the page ships Streamlit's own `favicon.png` and swaps it for
  `page_icon` after load, as a JPEG; Chrome follows, Safari keeps what it read at load. So the container
  image overwrites Streamlit's `favicon.png` with ours (`Dockerfile.dashboard`), and a script does the
  same for a local run: it removes the icon links and adds a PNG one and an `apple-touch-icon` from
  `/app/static` (`enableStaticServing`). The address carries a hash of the icon. `page_icon` is not set.
- **Colour by part of the product**: one, the accent orange `#E85002` (it was a violet until the owner's palette of 2026-12-06). The four parts (vacancies, learning,
  analytics, the system) each had a colour, and that read as four themes; now the menu group names, the
  labels above the titles, the section marks and the rings wear the same orange, and the open page of
  the menu has no colour at all: white, bold, on a quiet grey pill. `DOMAINS` in the theme keeps the
  four names, so a part can be given its own colour again in one place. Not the chart series colours.
- **The mark is black and white**: the wordmark and the tab icon are the rising bars and a stop in the
  light ink of the page (the tab icon on a black disc); the pixel logo is ink and grey.
- **Smooth on a small machine**: no selector that rescans every wrapper (`:has()` over all containers), no
  entrance animation, progress rings are CSS (a conic gradient) instead of charts, one ring of the market
  at a time (a radio, not three tabs that would all draw), and the toolbar over tables and charts (full
  screen, search, download) is hidden everywhere. Where a download makes sense there is a button.
- **Charts** (`dashboard_charts.py`, Altair) follow the dataviz rules in a pixel style: thin square-ended
  bars, two-pixel lines, square markers, a hairline grid, a tooltip on every mark, a legend only when two
  series share a chart. The four series colours (`#8481F5`, `#E5603B`, `#26A08F`, `#B58A1F`) were checked with the palette
  validator on the card surface (dark lightness band, colour-blind separation at least 12.7, normal-vision
  at least 17.5, contrast over 3:1); a chart never needs a fifth: the tail of a breakdown is folded into a
  grey "Інші". A source always wears the same colour (dou the first, djinni the second) whatever the filter
  leaves. The accent itself is too light for large
  fills, so it is used for text, lines and highlights.
- **State is never colour alone**: a status chip or table cell carries an icon and a word (✓ ▲ ✕); a
  required skill is marked with a square as well as the accent.
- **Graph of a stack** shows at most 60 of the strongest links and only the skills they touch; a big
  cluster drawn in full is a hairball nobody can read.

## A running dashboard picks up edits

Streamlit reruns a page script when it changes, but the modules it imports from `src/` stayed in memory,
so a dashboard that was running during a `git pull` answered "module has no attribute ..." until it was
restarted. `dashboard/app.py` now calls `dashboard_reload.refresh()` first: when any dashboard module was
edited after the process started, all of them are forgotten and imported again (all, because the importer
of an edited module keeps the old copy). The reload module itself cannot reload itself, so restart once
after the very first update to this version.

## How it is built

- `src/jobmarket/dashboard_data.py`: plain functions over DataFrames (filters, ranking, trends, related
  skills, the stack graph, benchmarks, health). No Streamlit, so they are tested directly.
- `src/jobmarket/dashboard_theme.py`: colour tokens, the stylesheet and small HTML pieces (header, status
  chip, section label, skill tags, fact list); text is escaped. No Streamlit import either.
- `src/jobmarket/dashboard_logo.py`: the pixel logo, the sidebar icon and the favicon.
- `src/jobmarket/dashboard_search.py` and `dashboard_resume.py`: the search over the catalog, and reading
  the skills out of an uploaded file. No Streamlit either.
- `src/jobmarket/dashboard_profile.py`, `dashboard_interview.py`, `dashboard_resources.py`,
  `dashboard_progress.py` and `dashboard_mascot.py`: the profile file and matching, the question bank and
  its schedule, the learning resources, experience and levels, and the frog. No Streamlit, so they are
  tested directly.
- `src/jobmarket/dashboard_charts.py`: the charts, each taking a frame with fixed column names: lines, ranked
  and stacked bars, **donut** and **ring** (parts of a whole, one value), the **activity grid**.
- `src/jobmarket/dashboard_keys.py`: the shortcut table and the script generated from it.
- `src/jobmarket/dashboard_motion.py`: the script that plays the arrival once per page.
- `src/jobmarket/dashboard_ui.py`: cached loading (`st.cache_data`, 5 minutes), one place that turns a
  missing file or column into a message instead of a stack trace, and the tile/card helpers.
- `dashboard/app.py` and `dashboard/views/*.py`: navigation and one script per page.
- `REQUIRED` in `dashboard_data.py` lists the columns each table must have; a test keeps it inside the
  dbt contracts, so the producer cannot rename a column the dashboard reads without a failing test.

The dependencies (Streamlit, which brings pandas, and pypdf for the text of a PDF resume) are the optional
`dashboard` group, so the pipeline image does not carry them. `Dockerfile.dashboard` installs only that group, without dbt or dev tools, and copies
`.streamlit/` (the theme).

## Looking at it with real data

The nightly run keeps its export for 14 days as the `gold-export` artifact:

```bash
gh run download "$(gh run list --workflow pipeline-daily.yml --limit 1 --json databaseId -q '.[0].databaseId')" \
  -n gold-export -D /tmp/gold-export
DASHBOARD_DATA_DIR=/tmp/gold-export make dashboard
```

The calculator tab stays empty there: the model is trained locally (`make train`), not in CI.
The first time Streamlit runs on a machine it asks for an email; press Enter (or add
`--server.headless true`).

## Tests

`tests/test_dashboard_data.py` checks the functions on a small made-up export whose answers are worked
out by hand. `tests/test_dashboard_app.py` runs every page headlessly (Streamlit's `AppTest`, through the
entry point so that the page links work) and checks the numbers shown, the filters, search, the empty
states and a missing data directory. `tests/test_dashboard_search.py` checks what a query finds and in
what order, `tests/test_dashboard_resume.py` the reading of each file type and every limit. `tests/test_dashboard_charts.py` checks the chart specs (a colour per
series, a bar thickness cap, square marks, tick density), `tests/test_dashboard_theme.py` the stylesheet,
the escaping and the contrast of the colour tokens, and `tests/test_dashboard_logo.py` the pixel logo. They are skipped when Streamlit is not installed
(`uv sync --group dashboard`); CI installs it. Every page and tab was also opened in a real browser on the
nightly export, which found two bugs the unit tests had not (a shadowed argument that emptied a chart,
and repeating date labels).

## Public hosting (Render)

Streamlit is a long-running server with WebSockets, so it needs a host that runs a container (not a
serverless platform such as Vercel). `render.yaml` is a Render Blueprint for the image of
`Dockerfile.dashboard`:

- **Data.** The nightly workflow (`publish-data` in `pipeline-daily.yml`, its own job, the only one
  with a write token) force-pushes the *public* export, the artifact already stripped of third-party
  listings, to the `data` branch. `jobmarket.dashboard_sync` downloads that branch as an archive and
  writes only the files the archive's own `last_update.json` names (plus `status.json`). It runs at
  build time, so the image holds the export of its build and a start needs no download; a running
  server refreshes it a minute after the first visit and every 20 minutes; at a start, data older than two hours is fetched before serving (a host that slept, an old image). A failed download keeps the old
  files. `DASHBOARD_DATA_URL` is the archive URL (Render passes its env vars to the build as well);
  unset, nothing is fetched, and `scripts/dashboard-start.sh` fetches only if the image has no data.
- **The public copy shows the market and the vacancies, not a person.** On Render
  (`DASHBOARD_PROFILE=session`) the menu is Головна, Вакансії, Підбір за резюме, Ринок праці, Навички у
  вакансіях, Зарплати, Стан системи and Про проєкт. The pages about you (Профіль, Навчання, Практика, Для мене, Збережені), the
  avatar, the undo bar and the "Сьогодні" block do not exist there: they are not hidden but not registered,
  so their URLs do not open, and the shortcuts and the palette do not offer them. The vacancy list is
  there without a profile: no save button, and no match until the visitor uploads a resume (whose skills
  stay in that visitor's own browser). Run it on your own machine for
  the whole product.
- **Start time.** A cold start on the free plan (a tenth of a CPU) is mostly Python importing. The
  packages belong to root and the server runs as `app`, which cannot write `.pyc` files, so the image
  compiles bytecode at build time (`UV_COMPILE_BYTECODE`, `compileall`); without it every start compiled
  streamlit, pandas and altair again. The file watcher is off.
- **Profiles.** `DASHBOARD_PROFILE=session` is also the storage rule: should a profile ever be created on
  the public copy it lives in the visitor's session and never in the server's file, because one file on a
  shared server would be one profile for everybody. Today nothing on the public copy creates one.
- **Deploying every merge.** Render's own auto-deploy has missed merges. `ci.yml` has a `deploy` job that,
  after green checks on `main`, posts to a **Deploy Hook**. Set it up once: in Render open the service
  > Settings > Deploy Hook and copy the URL, then in the repository run `gh secret set
  RENDER_DEPLOY_HOOK_URL` and paste it (the value is never printed in a log). Without the secret the job
  does nothing and Render's auto-deploy is all there is.
- **The site icon.** A round badge (three rising bars and a dot, cream on violet) of 192 px, a multiple of
  48 px as search engines ask, plus `favicon.ico` (16, 32, 48) and the touch icon; the image copies all
  three over Streamlit's own, and the page links ours. A browser keeps old icons hard (Safari most): to see
  a changed icon, close the tab and reopen it, or clear the site's data.
- **Free plan.** The service sleeps after about 15 minutes without a visit and wakes in under a
  minute; it has 512 MB of memory.

Set up once: merge to `main`, publish the first `data` branch (run the workflow, or push the public
export yourself), then on Render: New > Blueprint > this repository.

## Not here yet

- **Other hosts**: Streamlit Community Cloud and the Hugging Face mirror (see "Public hosting" for Render).
- **English UI**: only Ukrainian for now.

## The page head, the icon and keeping the site awake

- **`dashboard_head.py`** writes the head of Streamlit's `index.html` once, at `docker build`: the
  title, the description, `lang="uk"`, the canonical address, Open Graph and Twitter tags, a JSON-LD
  `WebApplication`, a `<noscript>` text with links to the pages, and the icons. Streamlit serves one
  static page for every address and fills it with JavaScript, so a crawler or a link preview (Telegram,
  Slack) reads only this. What a crawler cannot get from a Streamlit app: a `robots.txt`, a sitemap and
  server-rendered text per page; the head and the noscript text are the part that can be improved.
- **The tab icon** had stayed Streamlit's crown in Safari: Streamlit serves `favicon.png` as `immutable`
  for a year, so a browser that once saw the crown at that address keeps it, whatever the file holds. The
  icon links now point at `./app/static/favicon.png?v=<hash of the icon>`: a changed icon is a new address.
- **Slow first visit.** A free Render service falls asleep after 15 idle minutes and a visitor then waits
  about a minute. The waiting job of the pipeline chain (`rearm`, `orchestration.md`) asks the site for
  `/_stcore/health` every 8 minutes, which keeps it awake (about 750 free hours a month is one service
  running all the time). A warm page shows its first heading in about 6 s.
- **The menu**: the last group is "Система" (Стан системи, Про проєкт); under the menu a small foot shows
  how long ago the data was refreshed (a green dot, amber after the 36 h of the SLO). Heading anchors (the chain icon) are hidden; the logo is a button to the home page.

## Sidebar and phone

- **The sidebar is one fixed width, about 300 px, and cannot be dragged** (its resize handle is hidden on a
  desktop). The items are close together (a 1.75 rem row), and the groups are separated by a small gap.
- **A window that changes width** (`dashboard_mobile.py`): Streamlit closes the sidebar of a narrowed
  window and leaves it closed when the window is widened again, where our stylesheet hides the button
  that would open it. The script watches the width: above 768 px it opens a closed sidebar, and a window
  that becomes narrow starts with the drawer closed, as a phone does. The state is read from which of
  Streamlit's two buttons is in the page (the sidebar has no attribute for it).
- **A phone in the manner of GitHub's**: the same look as on a desktop, only closer together (the closing
  block of the stylesheet): a root size of 15 px (every size is in rem, so one value shrinks all), 12 px
  corners instead of 22, a 0.75 rem gutter, tighter gaps between blocks and a slim top bar. Tap targets stay
  44 px (`pointer: coarse`).
