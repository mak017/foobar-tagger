# Authoritative Sources for Primary-Act `%ARTISTCOUNTRY%`

Research findings for [mak017/foobar-tagger#5](https://github.com/mak017/foobar-tagger/issues/5).

Date verified: 2026-12-25 (live read-only API checks executed alongside official documentation review).

## Constraints from `PLAN.md` Section 4

Per `PLAN.md` §4 (`%ARTISTCOUNTRY%`), any source used for this optional tag must satisfy:

- Reliable explicit evidence about the **primary act** only (ignore featured collaborators).
- **Omit** for multinational acts.
- **Never infer** from label/release location, artist name, or individual members' nationalities unless the act itself has an explicit origin/area.
- Free public access or free personal token; no paid APIs or web scraping.

## Executive Summary

**No single free database cleanly handles all electronic-music edge cases on its own**, and **neither MusicBrainz nor Wikidata has a reliable built-in "multinational" flag**.

- **Best primary source: MusicBrainz** (free, no auth, CC0 core data, strict editorial guidelines distinguishing `Person` vs. `Group`, native ISO 3166-1 alpha-2 `country`, and direct Discogs URL-to-artist linkage via `/ws/2/url`).
- **Best secondary / cross-check source: Wikidata** (free, no auth, CC0 structured data, multi-valued `P495` / `P27` / `P740`, Discogs artist ID `P1953` + MusicBrainz ID `P434`). Use it to cross-check MusicBrainz, catch multi-country `P495` declarations, and fill gaps where MusicBrainz omits an artist's `country`.
- **Do NOT use Discogs artist profiles** for structured `%ARTISTCOUNTRY%`: neither the API (`/artists/{artist_id}`) nor the monthly `artists.xml` data dumps have a country/area field — only free-text `<profile>` bios (and unauthenticated live API requests now return HTTP 401).
- **Do NOT use Spotify, Deezer, Apple Music, Last.fm, or Bandcamp**: Spotify/Deezer/Apple Music expose no artist origin field; Last.fm `artist.getInfo` returns only an `mbid` plus free-text bio; Bandcamp has no official public REST API (would require scraping).
- **TheAudioDB** exposes `strCountry` / `strCountryCode` (ISO-3166-1 alpha-2) on a free test key (`123`, 30 req/min), keyed by MusicBrainz ID, **but** it is a secondary aggregator whose coverage and edit governance are weaker than MusicBrainz/Wikidata and requires a paid tier for production V2 endpoints/limits.

## Candidate Source Comparison

| Source | Structured country field? | Linkage from Discogs artist ID | Auth & Cost | Rate Limit / Policy | License | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| **MusicBrainz API v2** | Yes: `country` (ISO 3166-1 alpha-2), `area`, `begin-area`, `end-area` | Direct: `GET /ws/2/url?resource=https://www.discogs.com/artist/{id}&inc=artist-rels&fmt=json` | Free, no auth for reads; descriptive `User-Agent` required | ~1 req/s per IP; HTTP `503` when exceeded or under load | Core data **CC0** | **Primary** |
| **Wikidata** (Action API & WDQS SPARQL) | Yes: `P495` (country of origin), `P27` (citizenship), `P740` (location of formation) → `P297` (ISO 3166-1 alpha-2) | Direct: `P1953` (Discogs artist ID); also `P434` (MusicBrainz artist ID) | Free, no auth; descriptive `User-Agent` required | WDQS: 60 s query timeout, 60 s/min exec quota (burst 120 s), HTTP `429`; Action API: sequential / ≤3 concurrent, `maxlag=5` | **CC0** | **Secondary / Cross-check** |
| **Discogs API & Data Dumps** | **No** (free-text `profile` only; release `country` is release country, forbidden by `PLAN.md`) | Native `{artist_id}` | Free personal access token required (live unauth check returned **HTTP 401**) | 60 req/min authenticated; RFC 1945 `User-Agent` | Monthly XML dumps **CC0** | **Linkage anchor only** (never country) |
| **TheAudioDB** (v1 free key `123`) | Yes: `strCountry`, `strCountryCode` | Indirect via MusicBrainz ID (`artist-mb.php?i={mbid}`) | Free key `123` (test/basic); paid tiers for V2 & higher limits | 30 req/min free tier; HTTP `429` | Community/proprietary site terms (not CC0) | **Not recommended** (secondary copy; weaker provenance) |
| **Last.fm API** | **No** (only `mbid` and free-text `bio`) | No | Free API key | Standard key rate limits | Proprietary terms | **Skip** |
| **Spotify / Deezer / Apple Music** | **No** (country params are market/storefront availability, not artist origin) | No | Account / developer token | Platform limits | Proprietary | **Skip** |
| **Bandcamp** | Profile `Location` text exists on web pages, **no public REST API** | No | No official open API | N/A | Scraping violates `PLAN.md` research constraint | **Skip** |

## 1. Data Model Semantics

### MusicBrainz

Primary docs:
- [Artist entity](https://musicbrainz.org/doc/Artist)
- [Area entity](https://musicbrainz.org/doc/Area)
- [Style / Artist](https://musicbrainz.org/doc/Style/Artist)
- [MusicBrainz API](https://musicbrainz.org/doc/MusicBrainz_API) and [Examples](https://musicbrainz.org/doc/MusicBrainz_API/Examples)
- [MusicBrainz Database (Licensing)](https://musicbrainz.org/doc/MusicBrainz_Database)

Field semantics:
- **`type`**: `Person`, `Group`, `Orchestra`, `Choir`, `Character`, or `Other`.
- **`area`** (main area, **single-valued**):
  - For a **Person**: country where born and raised (or predominantly active if relocated early / career is entirely elsewhere).
  - For a **Group**: country where formed (or predominantly active).
  - For a **Character**: country where created.
  - May point to a sub-national area (`Subdivision`, `City`, `County`, `Municipality`, `District`, `Island`) rather than a `Country` entity.
- **`country`**: 2-letter ISO 3166-1 alpha-2 code (e.g., `"FR"`, `"GB"`, `"US"`). **Caveat:** When an artist's main `area` is set to a sub-national area (e.g., a city or subdivision) instead of a `Country` entity, `country` can be absent/`null` in API/search results unless the parent country area is resolved separately.
- **`begin-area`** / **`end-area`** (single-valued):
  - `Person`: birth place / death place (as precise as possible, usually a city).
  - `Group` / `Orchestra` / `Choir`: formation place / dissolution place.
  - Do **not** blindly fall back from `area` to `begin-area` without resolving to a parent `Country` entity and reviewing; birth/formation city can differ from the artist's main area.
- **Special area `[Worldwide]` (`XW`)**: Exists for releases/labels operating globally; community consensus treats `[Worldwide]` as **incorrect for artists**, though editors occasionally misuse it. Treat `XW` as non-country / omit.
- **Historical countries**: ISO 3166-1 includes formerly assigned codes in MusicBrainz `Country` areas (e.g., historical states such as Soviet Union, East Germany, Yugoslavia). Decide during implementation whether `%ARTISTCOUNTRY%` wants ISO alpha-2 codes or English country names and how historical codes are displayed.

### Wikidata

Primary docs:
- [P495 — country of origin](https://www.wikidata.org/wiki/Property:P495)
- [P27 — country of citizenship](https://www.wikidata.org/wiki/Property:P27)
- [P740 — location of formation](https://www.wikidata.org/wiki/Property:P740)
- [P17 — country](https://www.wikidata.org/wiki/Property:P17)
- [P297 — ISO 3166-1 alpha-2 code](https://www.wikidata.org/wiki/Property:P297)
- [P298 — ISO 3166-1 alpha-3 code](https://www.wikidata.org/wiki/Property:P298)
- [P527 — has part(s)](https://www.wikidata.org/wiki/Property:P527)
- [P742 — pseudonym](https://www.wikidata.org/wiki/Property:P742)
- [Wikidata:Licensing](https://www.wikidata.org/wiki/Wikidata:Licensing)

Property semantics (verified live via `https://www.wikidata.org/w/api.php?action=wbgetentities`):
- **`P495` (`country of origin`)**: Multi-valued `wikibase-item`. Used for musical groups, duos, and creative works (e.g., Daft Punk `Q185828` → France `FR`; Kraftwerk `Q44892` → Germany `DE`; Joy Division `Q172763` → United Kingdom `GB`; Vengaboys `Q936010` → Netherlands `Q55`). Note that `P495` can hold **multiple values** on multinational groups.
- **`P27` (`country of citizenship`)**: Multi-valued `wikibase-item`, scoped to humans/fictional characters (e.g., Armin van Buuren `Q62617` → Kingdom of the Netherlands `NL`; Eric Prydz `Q155141` → Sweden). Not valid for musical groups. Dual citizenship produces multiple `P27` values.
- **`P740` (`location of formation`)**: Scoped to organizations, musical groups (`Q215380`), and ensembles (`Q2088357`). Points to a city/region (e.g., Paris, Salford, Düsseldorf, London, New York City), whose parent sovereign state is via `P17`. **Caution:** Formation location alone is not guaranteed to equal country of origin (e.g., an international act recording/forming in London or NYC).
- **Live pitfall — deprecated `P297` on constituent countries (`Q55` Netherlands)**:
  - Verified live on 2026-12-25: `Q936010` (Vengaboys) sets `P495` → `Q55` (Netherlands, constituent country). On `Q55`, `P297 = "NL"` has **`rank: "deprecated"`** (pointing via qualifier `P8327` to `Q29999` Kingdom of the Netherlands, which carries the non-deprecated `P297 = "NL"`).
  - Therefore, a naive SPARQL query using `wdt:P495/wdt:P297` (truthy triples only) **silently returns `None` for ISO code** on Dutch groups whose `P495` points to `Q55`!
  - Fix: traverse `OPTIONAL { ?c wdt:P297 ?iso . } OPTIONAL { ?c wdt:P17/wdt:P297 ?sovereignIso . }` (and similarly handle UK constituent nations England/Scotland/Wales/Northern Ireland if encountered).
- **Constraints are advisory, not enforced**: Wikidata `P2302` constraints (e.g., `Q19474404` single-value, `Q21502410` distinct-values, `Q21503250` subject type) flag violations for editors but do **not** block multiple values in stored data. Code must always expect arrays and inspect qualifiers/ranks.

### Discogs

Primary docs:
- [Discogs Developers](https://www.discogs.com/developers)
- [Discogs Data Dumps](https://data.discogs.com/)

Artist resource (`GET https://api.discogs.com/artists/{artist_id}`) and monthly XML dumps (`artists.xml`) contain: `id`, `name`, `real_name`/`realname`, `profile`, `namevariations`, `aliases`, `members`, `groups`, `urls`, `images`, `data_quality` — **no structured country, nationality, or origin field**.
- Verified live on 2026-12-25: unauthenticated `GET https://api.discogs.com/artists/1289` returned **HTTP `401 Unauthorized`**. Even reading artist metadata via the API requires a free Discogs Personal Access Token (or OAuth / Consumer Key+Secret).
- **Never** substitute a release's `country` field (`GET /releases/{release_id}`): that describes the release edition (`%RELEASECOUNTRY%`), explicitly forbidden for `%ARTISTCOUNTRY%` by `PLAN.md` §4.

## 2. Multinational Acts & Electronic-Music Aliases / Projects

### Multinational groups and duos

Because **MusicBrainz allows only one `area`** and **Wikidata editors frequently record a single formation country in `P495`**, both databases assign a single country to groups with mixed-nationality members when formed in one city.

Verified live examples (2026-12-25):

| Act | Discogs ID | Members' countries (MB) | MusicBrainz `area` / `country` | Wikidata `P495` / `P740` |
| --- | --- | --- | --- | --- |
| **Above & Beyond** | `8221` | Jono Grant (`GB`), Tony McGuinness (`GB`), Paavo Siljamäki (`FI`) | `United Kingdom` / **`GB`** (begin-area: `United Kingdom`) | `Q145` (**United Kingdom**) / London |
| **Duck Sauce** | `224797` | A-Trak (`CA`), Armand van Helden (`US`) | `United States` / **`US`** (begin-area: `New York`) | **United States** / New York City |
| **Daft Punk** | `1289` | *(not fetched on MB)* | **`FR`** (via `/ws/2/url`) | **France** (`FR`) / Paris |
| **Kraftwerk** | `4654` | *(not fetched on MB)* | *(not fetched on MB)* | **Germany** (`DE`) / Düsseldorf |

Key implications for `PLAN.md` §4:
1. **Multinationality cannot be detected reliably from the act's `country` / `P495` alone.** Only cases where Wikidata carries **>1 distinct `P495` country** (or MusicBrainz leaves `area` blank / `XW`) expose it directly.
2. **Member-country veto (NOT inference):** Both MusicBrainz (`member of band` artist-rels) and Wikidata (`P527` → `P27`) expose member entities and their countries. Using member countries strictly as a **conflict/veto check** (flagging a group as potentially multinational so the user can omit or confirm) does **not** infer a country from members' nationalities — it only *prevents* silently emitting a questionable single-country tag for acts like Duck Sauce (`CA`+`US`) or Above & Beyond (`GB`+`GB`+`FI`).
3. **Open policy decision (defer to `/grilling` or `/to-spec`):** Should a group formed in one country with mixed-nationality members (e.g., Above & Beyond formed in London, Duck Sauce formed in NYC) use the formation/base country (`GB`, `US`) or be **omitted** as multinational? `PLAN.md` §4 does not yet specify which definition wins.

### Electronic-music aliases and side projects

Primary docs:
- [Style / Artist](https://musicbrainz.org/doc/Style/Artist) (aliases vs. separate artists)
- [Relationship / Artist-Artist](https://musicbrainz.org/doc/Relationship/Artist-Artist) (`member of band`, `collaboration`, `is person` / "performs as")

Real-world modeling divergence (verified live 2026-12-25):
- **MusicBrainz** separates distinct electronic projects into separate Artist entities linked via **`is person` ("performs as")** to the legal-name person entity (and `member of band` for permanent groups; `collaboration` only for short-term joint projects). Each artist entity has its own Discogs URL relation and its own `area`/`country`.
- **Wikidata** frequently **merges multiple aliases onto one `human` item**, violating the `Q19474404` single-value constraint on both `P1953` and `P434`. Verified live on **Eric Prydz (`Q155141`)**:
  - `P1953` (Discogs artist ID): **`["16619"` (qualifier `P1810: "Eric Prydz"`), `"238962"` (qualifier `P1810: "Pryda"`)]**
  - `P434` (MusicBrainz artist ID): **`["35dac7d2-..." (qualifier `P1810: "Eric Prydz"`), `"bbf594b2-..." (qualifier `P742: "Pryda"`)]**
  - `P27`: `["Sweden"]`; `P495`: empty.
- Similarly, **Joy Division (`Q172763`)** holds **two** `P434` MusicBrainz IDs (`9a58fda3-...`, `bb4adc50-...`) differentiated by qualifier `P1810` (subject named as).
- **Safe takeaway:** Never assume a `P1953` → Wikidata item or `P434` → MusicBrainz ID is strictly 1:1. Always read qualifiers (`P1810`, `P742`), ranks (`preferred`/`normal`/`deprecated`), and check that the matched entity's name/type matches the credited primary act. If a solo producer's aliases share one Wikidata `human` item with a single unambiguous `P27`, that is consistent; if a group/duo alias has multiple values or ambiguous linkage, leave `%ARTISTCOUNTRY%` unresolved for review.

## 3. Linkage from a Confirmed Discogs Artist ID (Avoiding Name Collisions)

Because Discogs is the initial metadata provider (`PLAN.md` §3), a matched release provides a **numeric Discogs artist ID** for each credited primary artist — never link by bare artist name string (electronic music is full of collisions like short monikers and labels).

### Primary lookup chain (recommended)

1. **MusicBrainz URL lookup** (1st call):
   ```http
   GET https://musicbrainz.org/ws/2/url?resource=https%3A%2F%2Fwww.discogs.com%2Fartist%2F{discogs_id}&inc=artist-rels&fmt=json
   ```
   Verified live on Discogs `1289` (Daft Punk) → HTTP `200`, `relations[0]`:
   - `type`: `"discogs"` (`type-id`: `"04a5b104-a4c2-4bac-99a1-7b837c37d9e4"`)
   - `direction`: `"backward"`
   - `artist`: `{id, name, sort-name, type, type-id, country, disambiguation}`
   - **Note:** The canonical URL form stored in MusicBrainz strips the slug suffix (`https://www.discogs.com/artist/{id}`, not `/artist/{id}-Name`).
   - **Note:** If `relations` contains **multiple** artists (rare, e.g., a Discogs profile split in MB), do not guess — flag for review.
   - **Note:** JSON v2 returns a `relations` array (not XML's `artist-relation-list`).
   - **Note:** The embedded `artist` object in `/ws/2/url?inc=artist-rels` omits `area`, `begin-area`, and `artist-rels`; if you need `area` resolution or `member of band` / `is person` checks (or `url-rels` for the Wikidata QID), follow up with:
     ```http
     GET https://musicbrainz.org/ws/2/artist/{mbid}?inc=artist-rels+url-rels+aliases&fmt=json
     ```
2. **Wikidata lookup by Discogs Artist ID `P1953`** (fallback or cross-check):
   - Via WDQS SPARQL (`https://query.wikidata.org/sparql?format=json&query=...`):
     ```sparql
     SELECT ?item ?itemLabel ?p495 ?p495iso ?p495sovIso ?p27 ?p27iso ?p27sovIso ?p740cIso WHERE {
       ?item wdt:P1953 "1289" .
       OPTIONAL {
         ?item wdt:P495 ?p495 .
         OPTIONAL { ?p495 wdt:P297 ?p495iso . }
         OPTIONAL { ?p495 wdt:P17/wdt:P297 ?p495sovIso . }
       }
       OPTIONAL {
         ?item wdt:P27 ?p27 .
         OPTIONAL { ?p27 wdt:P297 ?p27iso . }
         OPTIONAL { ?p27 wdt:P17/wdt:P297 ?p27sovIso . }
       }
       OPTIONAL {
         ?item wdt:P740/wdt:P17/wdt:P297 ?p740cIso .
       }
       SERVICE wikibase:label { bd:serviceParam wikibase:language "en". }
     }
     ```
   - Or, if you already got a Wikidata QID from MusicBrainz `url-rels` (`type == "wikidata"`), use the faster **Wikidata Action API** (`wbgetentities?ids=Q...&props=claims&format=json`) instead of SPARQL to inspect raw ranks/qualifiers directly.
   - Ignore deprecated statements (`rank == "deprecated"`) and check that `?item` count is exactly `1`. (Because `P1953` has a `distinct-values` constraint `Q21502410`, collisions are rare, but still guard against `>1` item returned.)
3. **Never substitute secondary/featured artists or compilation `Various` (`194`)**: skip lookup for `Various` and only resolve the primary credited release/track act (ignoring `feat.` / `ft.` credits).

## 4. Rate Limits, Auth, Reliability & Electronic-Music Coverage Trade-Offs

### Operational requirements

- **MusicBrainz** ([Rate Limiting](https://musicbrainz.org/doc/MusicBrainz_API/Rate_Limiting)):
  - Mandatory descriptive `User-Agent`: `AppName/Version ( contact-url-or-email )`.
  - Default limit: **~1 request/second per IP**; checks `User-Agent` → IP → global load in order.
  - Exceeding limits or hitting global load returns **HTTP `503 Service Temporarily Unavailable`**. During live testing on 2026-12-25, even sequential requests spaced 1.2 s apart hit **intermittent `503`s** (both first request and later `Pryda` lookup). Any client **must** implement exponential backoff / retry and gracefully leave `%ARTISTCOUNTRY%` unresolved without blocking other tags (`PLAN.md` §10).
  - No API key required for public read endpoints.
  - Local cache of `discogs_artist_id → lookup result` (with TTL) avoids repeat calls across tracks on a release and repeated sessions.
- **Wikidata** ([API:Etiquette](https://www.mediawiki.org/wiki/API:Etiquette) and Wikimedia Foundation User-Agent Policy):
  - Mandatory descriptive `User-Agent` with contact info (missing/generic agents risk `400`/`403` blocks).
  - **WDQS SPARQL**: 60 s per-query timeout, 60 s/min cumulative execution time quota (120 s burst), 30 errors/min cap, concurrency limits; returns HTTP `429` with `retryAfter`.
  - **Action API (`wbgetentities`)**: sequential (≤3 concurrent), batch IDs with `|`, pass `maxlag=5` for polite replication-lag backoff, use `Accept-Encoding: gzip`.
  - In live testing on 2026-12-25, both `wbgetentities` and simple keyed WDQS queries returned HTTP `200` reliably. (Broad unindexed graph scans time out — never run aggregate full-graph queries from the client.)
- **Discogs** ([Developers](https://www.discogs.com/developers)):
  - Requires Personal Access Token (or OAuth / Consumer Key+Secret) — unauthenticated calls returned HTTP `401`.
  - 60 req/min authenticated; track `X-Discogs-Ratelimit-Remaining`.
  - Only needed for the release/artist ID anchor (already fetched during Milestone 1 edition matching).

### Electronic-music coverage trade-offs (what is verified vs. unknown)

- **Verified:**
  - Underground/niche electronic music has far deeper release/alias coverage on **Discogs** than anywhere else — Discogs IDs are the right anchor.
  - **MusicBrainz** and **Wikidata** cover major and mid-tier electronic acts well (e.g., Daft Punk, Kraftwerk, Armin van Buuren, Above & Beyond, Duck Sauce, Vengaboys, Eric Prydz/Pryda all resolved cleanly via Discogs ID).
  - For obscure vinyl-only aliases, white labels, and brand-new bedroom producers, **neither MusicBrainz nor Wikidata is guaranteed to contain the Discogs URL / `P1953` link**. In those cases, `PLAN.md` §4 explicitly permits leaving `%ARTISTCOUNTRY%` unset/unresolved rather than guessing.
- **Not verified (unknowns):**
  - Exact percentage of Discogs electronic-music artist IDs that have a matching MusicBrainz Discogs URL relation or Wikidata `P1953` claim. (A full-graph WDQS `COUNT(DISTINCT)` query timed out against the public endpoint; measuring this accurately requires the offline CC0 Discogs + MusicBrainz + Wikidata dumps.)
  - Exact `503` frequency on MusicBrainz under normal home/residential IP traffic (our test IP may share rate-limit buckets with other cloud/CI traffic).
  - Exact completeness of MusicBrainz `member of band` and Wikidata `P527` coverage for electronic duos/collectives — missing member links mean member-country veto cannot guarantee catching every multinational act.

## Recommended Design Rules for Future Implementation

1. **Require a confirmed Discogs artist ID** (skip `Various` and featured artists); never match by name alone.
2. **Primary lookup: MusicBrainz** `/ws/2/url` → `/ws/2/artist/{mbid}` (with retry/backoff for `503`, 1 req/s throttle, local cache).
   - Accept `country` (ISO 3166-1 alpha-2) only if `country != "XW"` (`[Worldwide]`) and the entity is a single unambiguous artist match.
   - Do **not** infer from `begin-area` alone or release country.
3. **Cross-check / fallback: Wikidata** via `url-rels` QID (`wbgetentities`, fast) or `P1953` (WDQS SPARQL).
   - Prefer `P495` for groups/non-humans; `P27` for `human` (`Q5`). Do **not** automatically treat `P740` (formation city) as country of origin without review.
   - Ignore `deprecated` statements; traverse `P17` fallback when `P297` on the target country item is missing or deprecated (e.g., `Q55` Netherlands → `Q29999` → `NL`).
   - If multiple distinct countries appear in `P495` (or MusicBrainz and Wikidata disagree), **omit and flag for review**.
   - If `P27` has multiple citizenships on a human artist, flag for review rather than silently picking the first.
4. **Multinationality veto (pending policy decision):** Optionally inspect `member of band` (MB) / `P527`→`P27` (Wikidata) strictly to **flag** mixed-nationality groups for human review or omission — never to *assign* a country.
5. **Preserve provenance** in the review model (`PLAN.md` §3): provider (`musicbrainz` / `wikidata`), entity ID (`mbid` / `QID`), raw value/relation/qualifier, and any conflict warning. Never write provenance tags to audio files.
6. **Fail open:** Missing links, `503`/`429` timeouts, ambiguous aliases, or multinational disagreements leave `%ARTISTCOUNTRY%` unresolved without blocking unrelated tags.
