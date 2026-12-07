# Changelog

## Unreleased

### Added (the catalog remembers where you were)
- **The search, the filters, the order, the page and the open vacancy live in the address**
  (`/catalog?q=python&l=senior&p=1&v=djinni:123`): a reload, a dropped connection or a shared link opens
  the same list at the same vacancy. Values that the page does not offer are dropped.

### Changed (filters that close)
- **A list closes after a choice** (the page then updates once), and a panel of filters has a "Готово"
  button at its top; Escape and a click outside still close both (`dashboard_panels.py`).
- **Panels and lists look like sheets**: rounded, with a soft shadow, room around the options and a short
  opening motion (none with reduced motion).

### Added (directions in groups)
- **Every direction belongs to a group** (`warehouse/seeds/category_group.csv`): "DevOps", "SysAdmin", "DBA"
  and "FinOps" are "DevOps та інфраструктура"; IT, marketing, sales, finance and HR are separate groups
  (20 in all, "Інше" last). `fct_vacancy_catalog` and `fct_market_daily` carry `category_group`; a direction
  without a row in the seed is published in "Інше" and a dbt test warns about it.
- **Filters in two steps** on the market, the home page and the catalog: "Напрямок" (the group) and,
  narrowed by it, "Піднапрямок". "Ділити за" has both, the market page ranks the groups above the
  directions. An export from before the groups keeps the single filter.

### Fixed (clean data)
- **Titles and companies are clean text** for the whole history: non-breaking and zero-width spaces,
  tabs and doubled spaces are gone (about 150 rows had them), a name wrapped in quotes loses them.
- **One employer, one spelling**: "EVOPLAY" and "Evoplay", "RISK Inc" and "Risk Inc." are counted as one
  company (38 such groups), by the spelling most vacancies use. Two dbt tests guard both rules.

### Changed (faster pages, clearer graphs)
- **The data is read once per version of its files**, not again every five minutes: the cache key carries
  the file's modification time, so the first visitor after a pause no longer waits for the catalog to be
  read, and a new export is still picked up at once. Pages get a shallow copy, so one page's added column
  does not reach another.
- **Lines** end in a dot and their last value, thousands are spaced ("6 436") on the axis and in the
  tooltip, and a name with a dot (".NET") no longer breaks the tooltip.
- **Vacancies by day** has the same controls on both pages in two aligned rows: what to count and how
  to split it; then the period, the view and (home) the filters. "Ринок праці" opens it as lines too.
- **New and closed by day** are bars up and down from one line, in place of rows of dots.

### Changed (a clearer home page)
- **Vacancies by day** opens as lines, one per part (source, level or direction), with a number for each day
  under the pointer; "Кільце" next to the period keeps the ring of dots.
- **Структура ринку** is a bar of its parts with the shares and numbers listed under it, instead of squares
  of 100 dots.
- The figures of the day say how they moved: the open ones against yesterday, the new and the closed
  against the average of the week before.
- The content starts about 50 px from the menu instead of 100, and stays at its side on a wide window.

### Changed (the accent is the brand orange)
- The accent is `#E85002`; the three blocks of the figures are silver, orange and graphite; chosen filters,
  the open vacancy and the required skills are orange, so that what is on stands out at a glance.
- Chart marks are orange, blue, teal and yellow, and the practice grid climbs from dark to orange.

### Fixed (search and narrow pages)
- The search field no longer shows "Press Enter to apply" and the character counter over what is typed; a
  long placeholder ends with an ellipsis instead of being cut.
- Below 1100 px a list of vacancies has the whole row and the card of a tapped one covers the screen, as on
  a phone; beside the list the card was squeezed to about 220 px and its values were cut off.
- The columns of the skills of a vacancy shrink with the card, so "% ринку" is no longer pushed out of it.

### Changed (the ring, fewer frames, one name per direction)
- **Vacancies by day** shows 7, 14 or 30 days; on the home page it also has filters of source, level and
  direction under "Фільтри", the set ones shown as tags with a button that clears them.
- **Структура ринку** is a section of its own without frames: three figures side by side on a wide window,
  each beside its key on a narrow one.
- The ring, the top skills, "Що змінюється" and the figures of "Ринок праці" have no frames; "Що
  змінюється" is a list instead of a table.
- **One name per direction**: spellings of the same direction from the two sites are merged (159 to 147)
  by the new seed `category_map`.
- A local profile saved with an old name of a direction follows the new one.

### Fixed (the ring, filters and Safari)
- Pointing at a day of the ring no longer draws its figures over those of the last day.
- A cleared filter of a popover ("Скинути фільтри" on the home page, "Скинути" and the chips of the
  catalog) no longer comes back with the next click.
- An explanation tip can no longer widen the page; the script that moved tips is removed.
- In a narrow window the tiles of directions and vacancies go to the next line instead of breaking words,
  and the choices of filters and the labels of figures wrap instead of being cut off.

### Changed (the look and the figures)
- **Vacancies by day** is a ring of the last 30 days instead of columns: it keeps its shape at any window
  width. The older days stay in the table of "Ринок праці".
- **One heading per page**; the big title that repeated the label above it is gone.
- **No coloured stripes** on the left edge of cards and notes.
- **Lists in filters** are in the order of the alphabet, without "Select all"; the roles of the salary
  survey are shown in Ukrainian.

### Fixed (narrow windows)
- The sidebar no longer disappears for good after a desktop window is narrowed and widened again.
- The dots of "Нові й закриті за днями" stay round on a phone instead of being squeezed into ovals.
- The link to the resume page in the catalog wraps on a phone instead of being cut off.
- "Стан системи" no longer shows the health status twice.

### Added (the resume stays and the page asks)
- The resume **survives a reload**: its skill names and the page's choices are kept in a cookie of that
  browser for 30 days. The file and its text are never kept; the toggle "Пам’ятати на цьому пристрої" (on
  by default) and "Прибрати резюме" erase it.
- The resume page shows **three steps** and what is still open, picks the level from the headline and says
  so, offers the directions that fit best, warns when few skills were found and adds a missing skill by a
  click.
- A **search** on the resume page, with typo correction, a button to clear the filters, and icons.

### Changed (the resume in the catalog)
- The match in the catalog is now **optional**: "Моє резюме" in the filters turns it off, shows it, or
  leaves only the vacancies that fit. It replaces the button "Не враховувати резюме".

### Added (a resume against the vacancies)
- A new public page **Підбір за резюме** (`g r`): upload a PDF, DOCX or TXT, check the skills found in it
  and see the open vacancies ordered by how well they fit, with what the resume has and lacks and the
  skills most often missing. The skills are found by the project's own dictionary, no external service.
  The file is not kept, only the names of the skills.
- Limits on the upload: 5 MB (`server.maxUploadSize`, down from Streamlit's 200 MB), 15 pages, caps on
  the text and on what a file may unpack to, 6 seconds for a PDF, 2 at a time, 5 a minute for one tab and
  60 for the site.
- New dependency of the `dashboard` group: `pypdf`, to read the text of a PDF.

### Changed (search, order and the list of vacancies)
- **Search** reads titles, skills, companies, directions and places, knows synonyms and Ukrainian
  spellings, understands `-word`, corrects a typo or a wrong keyboard layout when nothing is found, and
  tells "java" from "javascript". "Front-end", "front end" and "frontend" find the same vacancies (so do
  the spellings of back end, full stack, dev ops, e-commerce, Node.js and React). An empty result says
  which filter or word to drop, also when the query has a typo.
- **Order**: by relevance for a search, by match with a resume or a profile; salary up and down by the
  middle of the range, title and company in the order of the Ukrainian alphabet; open vacancies first.
- **Filters**: city and years of experience; every set filter is a chip that a click removes. One spelling
  per city, whichever site it came from; choosing a country also finds its cities.
- **The match** counts as "підходить" from 60 % and "partly" from 35 % (were 70 % and 40 %), needs two
  shared skills, shows "6 з 8", and one skill out of one no longer stands first.

### Fixed
- The CSV download of the vacancy list could carry a spreadsheet formula taken from a listing; such cells
  are now written as text.
- A figure cut from a description (an allowance, a budget, a yearly sum) is no longer taken for a monthly
  salary the employer declared.

### Fixed (the run no longer goes red for what is not its fault)
- Of the five failed runs in a week, three (2026-11-20) were the DOU survey listing answered with a 403 by
  the GitHub API (60 requests an hour for an anonymous caller on a shared address) and one (2026-11-21) a 403
  on the push of the export. The survey step is now **optional** (a failure is shown, the run is a
  success) and calls the API with the run's read-only token; the push is tried up to four times.
  See `docs/orchestration.md`.

### Added (a licence)
- `LICENSE`: all rights reserved. The code and the documentation may be read, and forked on GitHub to
  propose a change (as GitHub's terms say of a public repository); copying, reusing, hosting, building
  on it or training a model on it needs written permission. `pyproject.toml` and the README say so.

### Changed (the phone menu: solid, with bare icons)
- The burger and the cross that closes the menu were icons in rounded boxes with an outline. They are now
  bare drawn icons of one size on the same centre line as the mark, with a tap area that lights up when
  pressed, as on GitHub.
- The phone drawer and the top bar are solid (the page colour and a hairline) instead of translucent
  frosted glass.

### Changed (the lavender is the accent violet)
- Everything that was the pale lavender `#B7A3EA` (the menu's labels, the section marks, rings, the second
  block of a row, meter bars) is now the violet of the status pill and the links, `#A78BFA`: one violet
  instead of two close ones.

### Changed (a fixed sidebar, a compact phone)
- **The sidebar has one width, about 300 px, and cannot be dragged.** Its items and groups sit closer
  together (a 1.75 rem row, a small gap between groups).
- **The phone is tighter and of a piece with the desktop, in the manner of GitHub's**: a 15 px root size,
  12 px corners, a 0.75 rem gutter, smaller gaps, a slim top bar.

### Changed (plain names in the menu, a steadier tab icon, the README)
- **The menu has no group headings** (Вакансії, Аналітика ...) and its pages have plain names: Вакансії,
  Вакансії для мене, Збережені вакансії, План навчання, Практика співбесід, Ринок праці, Навички у
  вакансіях, Зарплати, Стан системи, Про проєкт. A gap separates the groups. The open page and a hovered
  one are squarish blocks (10 px corners), not pills.
- **The tab icon no longer jumps between pictures**: the script that swapped the icon links removed the
  ones written into the page head and added the same ones again after every navigation; it now keeps any
  link that points into our static folder and removes only foreign ones.
- The README links the live dashboard (https://dataward.onrender.com). The gold labels are credited to
  "an LLM" without a model name (the history had no co-author line to remove: every commit is yours).

### Changed (the open page without colour, a pager that sits together)
- The open page of the menu is no longer coloured: bold white text on a quiet grey pill (the lavender pill
  was too loud next to the lavender group names).
- The pager of the vacancy list (catalog and market): a round chevron button each way with the count
  between them, at the right of the sort, instead of two wide ovals with tiny arrows at the far ends; on a
  phone it is one centred row under the sort.

### Changed (a black-and-white mark, one lavender)
- **The logo and the tab icon are black and white**: the rising bars and the stop in the light ink of the
  page, the tab icon on a black disc (the pixel logo: ink and grey).
- **One colour for the whole menu**: the group names, the labels above titles, section marks and rings
  all wear the lavender of the blocks, and the open page is a lavender pill with dark ink. The four
  colours per part of the product (#68) read as four themes.

### Changed (the tab icon, the head of the page, the menu)
- **The tab icon is ours.** Safari kept Streamlit's crown because Streamlit serves `favicon.png` as
  `immutable` for a year; the page now links the icon at an address with a hash of the file.
- **A head a crawler or a link preview can read**: title, description, `lang="uk"`, canonical,
  Open Graph, Twitter, JSON-LD and a `<noscript>` text with links (`dashboard_head.py`, run at image build).
- **The site is kept awake**: while it waits, the pipeline chain asks `/_stcore/health` every 8 minutes, so
  a free Render service does not fall asleep (a visitor waited about a minute after 15 idle minutes).
- **The menu**: a visible group "Система" with the new page "Про проєкт" (the task, the path of the
  data, why the numbers can be trusted, their limits, the code); under the menu, how long ago the data was
  refreshed; the chain icon next to headings is gone; the logo looks clickable
  (it already led to the home page).

### Changed (one family of colours for the parts of the product)
- The colours of the menu groups and heading marks (vacancies sky, analytics mint, the system amber) did
  not belong together. They are now one cool pastel ramp, powder blue, periwinkle, violet and orchid, about
  25 degrees of hue apart and about as light, so the sidebar, the eyebrows and the section marks read as
  one family and match the powder and lavender blocks of the home page.

### Changed (commits straight to main)
- One author, no reviewer: a pull request per change was a click for nothing. Changes are committed and
  pushed to `main`; CI runs on the push and the deploy to Render waits for it. `docs/branches.md` says so.

### Added (the hourly flow starts itself)
- GitHub's own hourly `schedule` arrived every four to six hours, so the data on the site was hours old.
  The last job of every run, `rearm`, now waits for the next `:17` UTC and starts the next run with the
  run's own `GITHUB_TOKEN` (`actions: write` only; no outside scheduler, no secret). Only the newest run
  carries the chain on, the full sweep starts when none succeeded in 20 hours (a failed one is retried
  after six), and the schedules stay as a net. The waiting job has no queue of its own, so the jobs that
  write keep theirs (`concurrency` moved from the workflow to `scrape` and `publish-data`).
  See `docs/orchestration.md`.

### Changed (one branch)
- The `develop` branch is dropped: PRs go straight into `main` (squash), and Render deploys each one.
  `docs/branches.md` says so; `ci.yml` runs on `main` and on pull requests.

### Changed (back to the sidebar)
- The desktop menu is the **sidebar again**, as before the top header (the glass bar, then the plain
  header, and the mark of dots, are taken back). A phone keeps its drawer. Design work continues from the
  sidebar.

### Fixed (Djinni's listing shrank from 5 700 to 800 a day)
- The nightly sweep kept failing `listing_volume`, and the cause was upstream: Djinni used to answer the
  unknown keyword "QA Manual" with the whole site (5 697 vacancies) and on 2026-11-16 started to answer it
  with its real 108. The catalog's wide Djinni base had come from that accident. The scraper now lists
  **every vacancy** (`/jobs/`, about 370 pages) on purpose, first, and the 16 keyword lists after it, so
  the market stays complete and a repeat of such a change shows as a failed check, not a silent shrink.

### Added (branches: develop and main)
- `develop` is where work lands and `main` is what runs (Render, the workflows). PRs go to `develop` (squash);
  a release PR `develop` > `main` is merged with a merge commit, so the two do not conflict on every release.
  `ci.yml` also runs on pushes to `develop`. See `docs/branches.md`.

### Fixed (the hourly flow no longer fails every morning)
- The hourly flow failed `listing_volume` (941 vacancies against a median of 6 791) in the first run of every
  UTC day, because it sees only the top of each listing until the night's full sweep has run. It now
  **waits for the day's successful sweep**: nothing is scraped or published and the run is not a failure
  (`--force` overrides it); the site keeps the previous full data. The public-export step tolerates an
  hour that exported nothing.

### Added (an outside hourly trigger)
- `docs/orchestration.md` explains how to start the hourly flow from a free outside scheduler (a
  fine-grained token with *Actions: Read and write* on this repository, a `POST` to the
  `workflow_dispatch` endpoint, HTTP 204 on success), because GitHub's own hourly cron arrives about
  every four to six hours.

### Fixed (the nightly sweep failed its quality check)
- The nightly full sweep failed `dq_silver` ("939 vacancies listed, the days before: median 6 791") eight
  times and published nothing. The hourly run parses only the first listing pages of today and marks the
  day done, so `parse --missing` skipped the day and the sweep's full listings never reached silver. The
  full parse now goes over the last three days again (`make parse-recent`); parsing a day twice is harmless.

### Changed (phone header, one colour)
- On a phone the top bar is the mark on the left and a **burger icon on the right**, as in most services
  (no text label); the open menu is a plain panel without the rounded outline that floated above the
  browser's bottom bar.
- Analytics (the menu group, its page labels and the section numbers) is **mint** instead of the rose
  that did not fit the violet and blue.

### Changed (dark, like GitHub)
- The page is **GitHub's dark surface** (`#0D1117`, cards `#161B22`) instead of cream. Text and labels wear
  light steps of the colours, the powder and lavender blocks carry dark ink, the violet block and the open
  menu page white; statuses use GitHub's green, amber and red. Chart marks, the heat ramp, the logo and
  the tab icon were redone for a dark page (the marks pass the palette validator in dark mode).
- **A burger menu on a phone**: a button with three lines and "Меню" opens it, a cross closes it, instead of
  the unlabelled double arrow.

### Changed (violet accent)
- The accent is **violet** (`#5B3FB5`, from the owner's reference) instead of wine: links, the open menu
  page, lit dots, the mark and the tab icon. The three blocks are powder blue, lavender and violet. Chart
  colours are violet, blue, gold and rose and pass the palette validator; the heat ramp is violet.

### Changed (the salary calculator in words)
- The calculator showed the survey's codes (`analyst`, `unknown`, `advanced`, `abroad`) and started on the
  first one in alphabetical order. It now shows **words** (Розробник, Middle, Вище середнього (B2), В
  Україні), orders levels and English by meaning, starts on a developer at Middle level with B2 English in
  Ukraine, and explains "Не вказано". The tiles read "Нижня межа / Типова / Верхня межа" with the unit and
  the meaning of p10, p50 and p90 in a tip, so their labels are no longer cut off.

### Changed (plain words)
- "Розріз ринку за днями" is **"Вакансії по днях"** with a tip that says what it is, and its selectors read
  "Що рахувати" and "Ділити за". On "Зарплати" the tips no longer all say "Як читати": each has its own
  label (how accurate it is, units, the sample, the survey).

### Changed (the site icon)
- The tab and search-result icon is a **round badge with our mark** (three rising bars and a dot) of
  192 px, with a `favicon.ico` and a full-square touch icon; the image copies all three over Streamlit's
  own. The deploy hook and how to set it up are described under "Public hosting".

### Fixed (tips, phone menu)
- A "?" tip near the right edge ran past the screen and made the page scroll sideways; a small script
  (`dashboard_tips.py`) now shifts its text left by exactly as much as needed. The labels of the figures
  on the home page stay on one line.
- On a phone the menu drawer is **frosted glass** (a translucent cream with a strong blur and a bright
  rim) instead of fully transparent; on a desktop it still sits on the page with no panel.

### Changed (hints, charts, calculator)
- Long grey explanations became a small **"?" that shows its text when pointed at** (or focused with the
  keyboard); card notes sit beside the card title the same way.
- **Market page**: the stacked bars are columns of dots with the total over each; "new and closed" is one
  axis with arrivals above and departures below, and the first day (where "new" is everything) is left
  out and explained in a tip.
- **Skills table** fits its box (fewer, narrower columns). The two selects on the home page show their
  whole value. Direction and vacancy tiles grow with their tags instead of cutting them.
- **The salary calculator works on the public site**: the trained grid ships with the app
  (`dashboard/model/`), used when the export has none; `make train` on your machine still wins.

### Changed (clearer figures)
- The page is a creamier plombir (`#FBF3E1`). The dot columns now carry **the total over every column, the
  day under it and what one dot is worth**; the waffle has a key with each part's share and value. Softer
  chart colours (berry, periwinkle, gold, rose) that still pass the palette validator.

### Changed (the look, second pass)
- **"Soft signal"** replaces the calm serif design the owner did not like: a plombir page, powder, mauve
  and wine worn as whole blocks, a heavy grotesque, small-capital labels, self-numbering sections, a menu
  without a panel, and **numbers and figures made of dots**: a ring of dots, stacked columns of dots and a
  waffle of 100 dots on the home page (`dashboard_dots.py`, plain SVG). New chart colours passed the
  palette validator.

### Changed (the look)
- **A light, calm design** replaces the dark pixel-terminal one: a warm off-white page, white cards with
  soft corners, serif headings (Source Serif 4) over sans text (Inter), a clay accent and pastel tints per
  part of the product. The prompt, brackets, cursor, stepped corners and capitals are gone. New chart
  colours passed the palette validator on the white card; text colours clear 4.5:1 (tested). A calm
  wordmark replaces the pixel logo in the menu.
### Added (hourly updates)
- **New vacancies every hour.** `jobmarket flow fresh` (`make pipeline-fresh`) reads the first two listing
  pages of every category again and fetches only vacancy pages not stored yet, then parses today, builds
  gold and exports. The nightly full sweep stays (closures need it: a vacancy closes after two days without
  a sighting, so an hourly run can never close one). `pipeline-daily.yml` runs it at minute 17 of every hour.
- The public site refreshes its data every 20 minutes, and **at a start fetches data older than two hours
  before serving**, so a host that slept or an old image no longer shows stale data for the first minute.
- An optional `deploy` job asks Render to deploy after a green merge (secret `RENDER_DEPLOY_HOOK_URL`).

### Changed (the public site)
- The **vacancy catalog is public**: `fct_vacancy_catalog` is no longer `meta.private`, so the nightly
  export carries it and the public site lists the vacancies (no description text, no contacts, a link to
  the original, a note on whose listings they are). It shows up on the site after the next nightly run.
- The public copy shows **the market and the vacancies, not a person**: Головна, Каталог, Ринок, Навички,
  Зарплати and Стан системи. The pages about you (Для мене, Збережені, Профіль, Навчання, Практика), the
  avatar, the undo bar and the "Сьогодні" block are not registered there, so no visitor meets a profile
  that is not theirs. The list has no save button or fit there. Everything personal stays on your machine.
- Menu colours follow the page a group holds, not its position, so the shorter public menu is coloured right.

### Changed (public site)
- Where the vacancy catalog is missing (the public export never has it: the listings belong to others),
  the **public demo** says so plainly and names what it does have (market, skills, salaries, profile,
  practice) instead of telling the visitor to run `make pipeline`. A local run still gets the build hint.

### Changed (workspace)
- The **filters of the catalog moved out of the sidebar** into a bar above the list (search, direction,
  skills, level, source, and a "Ще фільтри" popover), so the menu no longer scrolls. The profile is the
  **avatar at the foot of the sidebar** (the whole card is a link) and no longer appears in the menu twice.
- The **home page** answers "what to do today": up to three coloured actions, rings for the daily goal and
  readiness, the market as rings by source, level and direction beside the daily breakdown, four
  directions, three fresh vacancies and the state of the pipeline (DQ checks, SLOs, rows in silver).
- Parts of the product have a colour (vacancies teal, learning violet, analytics red, system yellow) in the
  headings, markers and the menu.

- The vacancy list is **paged** (15 a page) with few columns that fit without a sideways scroll; the
  full set of columns stays in the card and the CSV. The header chips that flew off the home page are
  gone: the pipeline state sits in its own block at the end. The menu scrolls on its own and the avatar
  is pinned below it, so no menu item is out of reach on a short window. The filter bar has a label of one
  height above every control, so the rows line up.

- The vacancy list is no longer a table you click into: **rows on the left and the vacancy already open on
  the right** (the first one at once, a click on a row opens another). "Save the whole page" replaces
  ticking rows. "Стан і дані" is now **"Стан системи"** without a heading above it (the heading looked like
  a button that did nothing). The filter bar has more room, and its pills wrap.

- **Faster cold start on the hosted site**: bytecode is compiled when the image is built (the server cannot
  write `.pyc` files, so every start used to compile streamlit, pandas and altair again), the export of the
  build is baked into the image instead of being downloaded at every start, and the file watcher is off.
  The first refresh from the `data` branch comes a minute after the first visit.
- **Public hosting on Render**: `render.yaml`, a start script that serves on `$PORT`, and a data path that
  needs no volume. The nightly workflow publishes the public export (no third-party listings) to the `data`
  branch from a job of its own; the container downloads it on start and every 6 hours
  (`dashboard_sync.py`, only whitelisted files named by the archive's manifest). With
  `DASHBOARD_PROFILE=session` a visitor's profile lives in their tab instead of one shared file. An error
  about missing data names the file, not the server's path.
- **One tab icon in every browser**: Chrome showed ours, Safari Streamlit's own logo. Streamlit's page links
  its own `favicon.png` before any script runs, then swaps it for `page_icon` as a JPEG, and Safari keeps
  what it finds at load. The image now replaces Streamlit's `favicon.png` with ours; a local run gets the
  same from a small script (`dashboard_icon.py`) that sets a PNG and an `apple-touch-icon` from the
  static folder the app now serves. Safari keeps icons hard: close the tab, or quit Safari once.
- **A phone**: the menu is a drawer that starts closed (the buttons that hide it are now only hidden on a
  desktop; before, an open menu covered the page and could not be closed). Figures sit in pairs, the
  catalog filter bar is about half as tall, the pills wrap, the sort and the pager share two rows. A
  tapped vacancy opens as a full-screen card with a "← До списку" button (below the list it was a page
  away). Targets are at least 44 px on a touch screen.
- **Smoother page changes**: the old per-element arrival (figures rising one after another, charts
  wiped in) showed the page being built and read as jumping. Now the page body is hidden while it is
  built and shown at once, with no fade (no `html.dw-go`, then `html.dw-enter`); meters and the typed
  subtitle stay. The "Навички" page builds only the open tab instead of all three (its tables and the
  graph were drawn while hidden). Vacancy rows in the catalog have one fact per line: the title, the
  company and level, then the pay (in the accent colour) and the fit.
- **Arrival animations are back, once per page**: figures and tiles rise, charts are wiped in, meters grow,
  the subtitle types itself, but only when a page opens (`html.dw-enter` for 2.8 s), never after a click.
- **Lighter on a small machine**: nothing animates on its own any more, the
  `:has()` rule over all wrappers is gone, progress rings are CSS, home draws one chart of the market at a
  time instead of three. The toolbar over tables and charts (full screen, search, download) is hidden
  everywhere. On a short window the menu drops its headings (the group colour stays) so "Стан системи"
  is never below the fold.

### Added (workspace)
- **Undo** for every hand-made change of the profile: a bar with "Скасувати" (and `z` / `Ctrl Z`), the newest
  action first, 20 actions, three minutes.
- A **vacancy list** shared by the catalog and a new "Вакансії" tab of the market page: sort, pick one row
  for a card with an analysis against the market (each skill's share, salary against the direction's
  median, days listed), pick several to save them together, CSV.
- **Keyboard**: `g` + a letter to go to a page, `/` for the search, `Ctrl K` for a palette, `?` for the
  list, `Space` and `1`-`3` in the trainer. Not printed on the pages.
- Charts: **donut**, **ring** and a 20-week **activity grid** (profile).

### Changed (proportions)
- Headings and figures are set in **Tektur** (technical, no longer pixelated; Tiny5 is gone).
- **One type scale** of six steps (0.75, 0.85, 1, 1.25, 1.75, 2.5 rem) replaces twenty-one ad-hoc sizes, one
  spacing scale, equal-height cards in a row, and the menu sections are plain headings (no fold, no chevron;
  `expanded=True`). A test refuses any font size outside the scale.

### Added (cabinet v2)
- The profile became a **cabinet of five pages** under a menu grouped by what you do: Для мене, Збережені,
  Профіль, Навчання, Практика. The sidebar cannot be collapsed and carries a **pixel frog** (a tadpole that
  grows into a king of frogs, six moods) with a level, experience bar, streak and the questions due.
- **Learning resources** for about 45 skills (links checked when written), with a "finished" tick; the
  trainer can be aimed at one skill; experience, levels, a streak, ten achievements and "what to do next".
- Smoother: the question card and the breakdown panels are fragments (a click redraws only them), a rerun
  no longer dims the page, entrances are shorter.

### Fixed
- Hot reload did not work for modules inside a package: `from jobmarket import dashboard_ui` read the
  package attribute, which still held the old module. Both are dropped now (a regression test uses a real
  package).

### Added (profile)
- **Профіль** page: skills you know and learn, a target, vacancies ranked by how well they fit (with what is
  missing and a readiness figure), saved vacancies with a stage and a note, a learning plan ordered by what
  completes the most vacancies, and an **interview trainer** (60 questions for 12 skills, Leitner boxes). A
  saved vacancy and its fit with the profile are also available in the catalog; the home page shows a
  profile strip. Everything lives in a local JSON file (`data/profile/`, git-ignored, written atomically).

### Changed (dashboard v3)
- **Home page** rebuilt: pipeline runs as squares, bracketed figures, a "BREAKDOWN" panel (thin stacked bars,
  a metric and a cut from two selectors), direction tiles that open their vacancies, top skills and what
  changed, fresh vacancy tiles.
- **Filters you can tell apart**: toggle pills for short lists, dashed idle and accent-filled active
  selects, tags of the active filters, a count and a reset button (market and catalog).
- **Logo**: rising bars + the name + a static full stop (no blinking). **Motion**: stepped entrances, chart
  wipes, growing meters, a typed subtitle; off for reduced motion. A fourth and third series colour,
  validated.
- A running dashboard now picks up edited modules (`dashboard_reload`) instead of failing with "no
  attribute" until restarted.

### Fixed
- A source lost its colour when the other was filtered away (colour followed position, not the entity).

### Added
- **Vacancy catalog**: the dbt model `fct_vacancy_catalog` (one row per real vacancy, with skills, salary,
  dates and the link) and a Каталог page: filters in the sidebar, a table, a card of the chosen vacancy, what
  the selection asks for and which companies hire. The table is flagged `meta.private`; `jobmarket export-public` makes a copy of
  the export without it, the nightly workflow uploads only that copy, and tests cover both.
- A pixel logo (`dashboard_logo.py`), the sidebar grouped into Огляд / Вакансії / Аналітика / Система.

### Changed
- **Dashboard redesign**: a home page with six numbered tiles, five pages with tabs (Головна, Ринок,
  Навички, Зарплати, Стан і дані), a searchable and sortable skill ranking with the change against the
  previous month, declared salaries by skill, CSV downloads, and a dark "smoky lilac" theme with monospace
  type. The stack graph now draws at most 60 of the strongest links.
- The look is now pixel and terminal: Tiny5 headings, stepped corners, a prompt and a blinking cursor,
  square chart marks.

## 0.2.1: the first measured accuracy

### Added
- **Gold set**: `gold-label` (blind terminal labelling), `--labelled-by` provenance recorded in the gold
  file and on the metrics page, taxonomy gaps (`+ Name`) kept as `wanted`, `regression_min_f1` kept on
  re-import. First measurement on 150 vacancies: dictionary F1 0.81, LLM F1 0.80 (labels by an LLM).
- LLM client: `--rpm` limiter, patient 429 handling, `--sheet`; verified Gemini prices.

### Fixed
- Evaluation counted a method that ran and found nothing as "not run", leaving its misses out of the score.

## 0.2.0: the pipeline, its checks, and what sits on top

The first release that is more than ingestion. Everything below was built between 2026-11-06 and
2026-11-09.

### Added
- **Silver**: parsers for DOU and Djinni, salary parsing with USD conversion at the National Bank rate,
  seniority, experience and English from the text, a skill dictionary (trie, strict ambiguous words), an
  LLM method with a cache and a cost cap, deduplication across the two sites, the DOU salary survey.
- **Gold (dbt)**: vacancy lifecycle and SCD2 history, deduplicated skill demand with roll-ups to parent
  skills, skill co-occurrence (lift, PMI, NPMI), salary percentiles that are not published for small
  samples, how long vacancies stay open, a daily market mart, features for the salary model. Enforced
  column contracts and tests on every mart.
- **Export**: parquet checked against the dbt contracts, `last_update.json`, skill clusters (Louvain).
- **Reliability**: a test that a date run twice leaves silver and gold unchanged, `make backfill`, a
  contract file for silver, 13 data-quality checks with warn and error levels, SLOs.
- **Operations**: one flow (`make pipeline`) with timeouts, retries for scraping, step dependencies and
  run records; Docker images for the pipeline and the dashboard; a Telegram summary when a bot is set up.
- **Observability**: `ops_pipeline_runs`, `jobmarket status`, `status.json`, a postmortem template and a
  first real postmortem.
- **Consumers**: a Streamlit dashboard (six pages, Ukrainian) and a salary model (CatBoost p10/p50/p90 on
  the survey, MLflow tracking and promotion) with a calculator.
- **Docs**: architecture, data sources, data model, a generated dbt lineage, data quality, taxonomy guide,
  decisions, operations, a test that the docs' links and `make` targets exist.

### Known gaps
- Bronze is kept in a rolling GitHub Actions cache, not in durable object storage.
- No Postgres warehouse, no hosted dashboard, no monthly retraining.
- Precision and recall of the skill methods are not measured yet (the hand-labelled set is not done), and
  the LLM method has not been run on the corpus.
- The history is days, not weeks: no trends yet, and the reliability record is short.

## 0.1.0: ingestion into bronze

Scrapers for DOU, Djinni, the National Bank and the DOU survey, an immutable bronze store, run records,
CI and a daily workflow.
