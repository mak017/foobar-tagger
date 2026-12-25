# Provider API Capabilities: Apple Music, Beatport, Deezer, and Bandcamp

Research ticket: [#2](https://github.com/mak017/foobar-tagger/issues/2)  
Date checked: 2026-12-25  
Constraint: Free public endpoints or free personal API tokens only (no paid subscriptions, no CAPTCHA/anti-bot bypass, no scraping gated pages).

> **Verification legend**
> - **Verified (live):** Observed directly via unauthenticated HTTP request on 2026-12-25.
> - **Verified (primary doc):** Read directly from the provider's official documentation or policy page on 2026-12-25.
> - **Secondary / unverified:** Reported by search-indexed docs or third-party sources, not directly fetched (e.g., behind login, Cloudflare/403, or anti-bot gate).

---

## Executive Summary Matrix

| Provider | Free API Access | Rate Limit | Cat# Search | Artist + Title Search | ISRC Lookup | UPC Lookup | BPM | Exact `YYYY-MM-DD` | High-Res Artwork (≥1000×1000) | Primary Risk / Blocker |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Apple Music API** (`/v1/...`) | **No** ($99/yr Apple Developer Program required) | Dynamic (HTTP 429; no published hard cap) | Unverified | Yes (requires token) | Yes (`filter[isrc]`, requires token) | Unverified | No (not in `Songs.Attributes`) | Yes (`releaseDate`) | Yes (requires token) | Paid developer membership required |
| **iTunes Search & Lookup API** (free Apple public endpoint) | **Yes** (no key) | ~20 calls/min per doc | **No** (tested: 0 results for `FSM005`) | **Yes** | **No** (tested: 0 results for `NLNP61100023`) | **Yes** (`/lookup?upc=`) | **No** | **Yes** (`releaseDate`, ISO timestamp) | **Yes** (`artworkUrl100` → `3000x3000bb.jpg`/`.png` verified) | Promo-only Terms wording; `.png` may transcode JPEG source; `sr` upscales |
| **Beatport API v4** | **No** (401 unauth; no self-serve keys) | Throttling reserved; no published cap | Unverified (gated) | Gated (licensee/OAuth) | Gated | Gated | Gated (v4 has BPM per secondary docs) | Gated | Gated | Pre-approved licensees only; `/v4/docs/` has no open signup |
| **Deezer Public API** | **Yes, today** (no key for catalog reads) | ~50 req / 5s (secondary; ToS defers to unspecified quotas) | **No** (fuzzy false positives) | **Yes** (`/search/album`) | **Yes** (`/track/isrc:{ISRC}`) | **Yes** (`/album/upc:{UPC}`) | **Yes** (per-track `/track/{id}`, **not** in album tracklist) | **Yes** (`release_date`) | **Yes** (`cover_xl` = 1000×1000 JPEG) | **High continuity risk:** portal docs behind login, new apps closed, ToS updated 2026-10-27, future of public API explicitly under review (Dec 2026) |
| **Bandcamp** | **No** (partner-only OAuth APIs) | Undocumented (gated) | No public API | No public API | No public API | No public API | No public API | No public API | No public API | Acceptable Use Policy **explicitly bans scraping, bots, crawlers, and data mining** |

---

## 1. Apple Music & iTunes Search API

Apple exposes two separate catalog surfaces: the paid **Apple Music API** and the legacy free **iTunes Search & Lookup API**.

### 1.1 Authentication & Rate Limits

- **Apple Music API (`api.music.apple.com/v1`):**
  - **Auth:** Requires an ES256-signed JWT developer token with maximum lifetime `15777000` seconds (6 months), generated using a MusicKit private key from a **paid Apple Developer Program membership ($99/year)**.  
    Sources (Verified primary doc): <https://developer.apple.com/programs/>, <https://developer.apple.com/documentation/applemusicapi/generating-developer-tokens> (exact JWT claims/ES256/15777000s summary via search-indexed doc; page itself is JS-rendered).
  - **Rate limits:** Apple does not publish a fixed numerical cap; exceeding dynamic limits returns `HTTP 429 Too Many Requests`.  
    Source (Verified primary doc, search-indexed): <https://developer.apple.com/documentation/applemusicapi>.
  - **Assessment:** Does **not** satisfy the free-only constraint unless the user already holds a paid Apple Developer Program account (fee waivers exist only for eligible nonprofits, schools, and governments).

- **iTunes Search & Lookup API (`itunes.apple.com/search`, `itunes.apple.com/lookup`):**
  - **Auth:** **None required** (Verified live: HTTP 200 without headers/keys).
  - **Rate limits:** Official doc states: *"The Search API is limited to approximately 20 calls per minute (subject to change). If you require heavier usage, we suggest you consider using our Enterprise Partner Feed (EPF)."*  
    Source (Verified primary doc): <https://performance-partners.apple.com/search-api>.

### 1.2 Search & Lookup Capabilities (iTunes Search / Lookup API — Verified Live)

Tested on `Jason van Wyk - Someday` (`collectionId=427769992`, `UPC=8715197270502`, `ISRC=NLNP61100023`, `catno=FSM005`):

- **Artist + release title:** **Yes.** `GET https://itunes.apple.com/search?term=Jason+van+Wyk+Someday&entity=album&limit=3` → HTTP 200, `resultCount=1`, matched `Someday - Single`.
- **UPC / EAN lookup:** **Yes.** `GET https://itunes.apple.com/lookup?upc=8715197270502&entity=album` → HTTP 200, `resultCount=1`, matched `Someday - Single`. Also documented on <https://performance-partners.apple.com/search-api> alongside iTunes IDs and AMG IDs.
- **Album ID → tracklist lookup:** **Yes.** `GET https://itunes.apple.com/lookup?id=427769992&entity=song` → HTTP 200, `resultCount=3` (1 album object + 2 track objects).
- **Catalog number search:** **No.** `GET https://itunes.apple.com/search?term=FSM005&entity=album&limit=3` → HTTP 200, `resultCount=0`.
- **ISRC search:** **No.** `GET https://itunes.apple.com/search?term=NLNP61100023&entity=song&limit=3` → HTTP 200, `resultCount=0`.
- **Store URL input:** `collectionViewUrl` contains the numeric `collectionId` (e.g., `https://music.apple.com/us/album/someday-single/427769992?uo=4`), which can be extracted directly and passed to `/lookup?id={id}&entity=song`. (Note: URL parsing is local; we did not scrape storefront HTML.)

*(For reference, the paid Apple Music API additionally supports `GET /v1/catalog/{storefront}/songs?filter[isrc]={isrc}` — secondary/search-indexed Apple docs: <https://developer.apple.com/documentation/applemusicapi/songs/attributes>.)*

### 1.3 Available Fields vs. `PLAN.md` (iTunes Search / Lookup API — Verified Live)

| `PLAN.md` field | iTunes Search/Lookup field | Observed example (`collectionId=427769992`) | Gap / Caveat |
| --- | --- | --- | --- |
| Tracklist & positions | `trackName`, `artistName`, `trackNumber`, `trackCount`, `discNumber`, `discCount`, `trackTimeMillis` | `Someday`, `1`/`2`, `disc 1/1`, `428341` ms | Returned via `/lookup?id={collectionId}&entity=song`. Notice `artistName` listed only `Jason van Wyk` (omitting `& Audien`!). |
| Exact release date (`YYYY-MM-DD`) | `releaseDate` | `2011-04-18T07:00:00Z` (album), `2011-04-18T12:00:00Z` (track) | ISO-8601 UTC timestamp; strip to `YYYY-MM-DD`, watch for timezone offset drift. |
| BPM | **Not available** | — | Absent in both iTunes Search/Lookup and Apple Music API `Songs.Attributes`. |
| Genres / styles | `primaryGenreName` | `Dance` | Coarse single store genre only; never overrides Discogs styles (`PLAN.md` §6). |
| Label | **Not structured** (`copyright` only) | `℗ 2011 First State Music` | Paid Apple Music API adds `recordLabel` (<https://developer.apple.com/documentation/applemusicapi/albums/attributes>). |
| Catalog number | **Not available** | — | Absent. |
| Release country | `country` | `USA` (storefront requested) | Reflects queried storefront (`country=` param), **not** verified edition country. |
| Release type | `collectionType` / title suffix | `collectionType: "Album"`, `collectionName: "Someday - Single"` | `collectionType` is `"Album"` even for a single; suffix (`- Single`, `- EP`) is only a clue. |
| Artwork | `artworkUrl60`, `artworkUrl100` | `https://is1-ssl.mzstatic.com/image/thumb/Music/39/26/a1/mzi.lbmbjsjw.jpg/100x100bb.jpg` | See §1.4. |

### 1.4 Apple Music High-Resolution Artwork Verification (`PLAN.md` §9)

**Verified live without any MusicKit developer token** using `artworkUrl100` from the free iTunes Search API and Pillow decoding:

**Test A — Older 2011 release (`Someday`, `collectionId=427769992`)**  
Source path ends in `mzi.lbmbjsjw.jpg`:

| Suffix | HTTP | `Content-Type` | Bytes | Decoded Format & Size | Notes |
| --- | --- | --- | --- | --- | --- |
| `100x100bb.jpg` | 200 | `image/jpeg` | 6,175 | JPEG `100×100` RGB | Raw API response URL |
| `1000x1000bb.jpg` | 200 | `image/jpeg` | 312,856 | JPEG `1000×1000` RGB | Meets ≥1000 px, <5 MB |
| `3000x3000bb.jpg` | 200 | `image/jpeg` | 584,560 | JPEG `1417×1417` RGB | **Capped at native size (no upscale)** |
| `4000x4000bb.jpg` | 200 | `image/jpeg` | (truncated probe >100 KB) | JPEG `1417×1417` | **Capped at native size (no upscale)** |
| `9999x9999bb.jpg` | 200 | `image/jpeg` | (truncated probe >100 KB) | JPEG `1417×1417` | **Capped at native size (no upscale)** |
| `3000x3000bb.png` | 200 | `image/png` | 2,649,297 | PNG `1417×1417` RGB | **Real PNG bytes, but source filename is `.jpg`** — server-side transcode, **not** proof of lossless studio master |
| `3000x3000sr.jpg` | 200 | `image/jpeg` | (>100 KB) | JPEG **`3000×3000`** | **WARNING: `sr` upscales** past native `1417×1417`! Violates `PLAN.md` §9 |
| `100000x100000-999.jpg` | **400** | `application/json` | 129 | — | Rejected: `{"code":{"code":2,"name":"Bad Request"},"errorMessage":"Invalid request parameter"}` |
| `100000x100000-999.png` | **400** | `application/json` | 129 | — | Rejected (same 400 error) |

**Test B — Newer 2024 release (`Armin van Buuren - Breathe In`, `2024-01-12`)**  
Source path ends in `8718522444746.png`:

| Suffix | HTTP | `Content-Type` | Bytes | Decoded Format & Size | Notes |
| --- | --- | --- | --- | --- | --- |
| `100x100bb.jpg` | 200 | `image/jpeg` | 4,078 | JPEG `100×100` RGB | Raw API response URL |
| `1400x1400bb.jpg` | 200 | `image/jpeg` | 248,627 | JPEG `1400×1400` RGB | Meets ≥1000 px, <5 MB |
| `3000x3000bb.jpg` | 200 | `image/jpeg` | 752,747 | JPEG `3000×3000` RGB | Genuine 3000×3000 JPEG, well under 5 MB |
| `3000x3000bb.png` | 200 | `image/png` | 1,723,742 | PNG `3000×3000` RGB | Genuine 3000×3000 PNG, under 5 MB (source is `.png`) |
| `100000x100000-999.jpg` / `.png` | **400** | `application/json` | 129 | — | Rejected |

**Key `PLAN.md` §9 takeaways for Apple artwork:**
1. High-resolution artwork **works without a paid MusicKit token** via the free iTunes Search/Lookup API's `artworkUrl100` + `bb` (bounding-box) substitution (e.g., `3000x3000bb.jpg` or `3000x3000bb.png`).
2. **Never use `sr` suffixes** — `3000x3000sr.jpg` silently upscales smaller masters to 3000×3000.
3. **Do not rely on `100000x100000-999`** — Apple's CDN now returns HTTP 400 (`Invalid request parameter`).
4. **Always decode and inspect the response** — `.png` can be a lossless transcode from a `.jpg` master (wasting bytes without adding quality), and complex 3000×3000 PNGs can easily exceed the 5,000,000-byte limit.
5. **Unverified:** Whether Apple guarantees the `bb` template remains supported long-term, or whether the filename extension in the path (`.jpg` vs `.png`) reliably reflects the original uploaded master format in all cases.

### 1.5 Blockers, Terms Restrictions, and Risks

- Official Search API documentation states (Verified primary doc, <https://performance-partners.apple.com/search-api>): *"Developers may use promotional content in the API, including previews of songs, music videos, album art and App icons only to promote store content and not for entertainment purposes. Use of sound samples and other assets from the API must be proximate to a store badge."* This creates a terms mismatch for an offline personal tagger/cover-art tool.
- URL substitution (`100x100bb` → `3000x3000bb`) is undocumented behavior and could change without notice.
- `collectionName` appends `- Single` / `- EP` suffixes, and collaborator credits can be truncated (`Jason van Wyk` instead of `Jason van Wyk & Audien`).
- No catalog number, no BPM, no structured label in the free endpoint.

---

## 2. Beatport (API v4)

### 2.1 Authentication & Rate Limits

- **Base URL:** `https://api.beatport.com/v4`
- **Auth:** OAuth 2.0 Bearer token required.
  - **Verified live:** `GET https://api.beatport.com/v4/catalog/releases/?page=1&per_page=1` returns `HTTP 401 {"detail":"Authentication credentials were not provided."}`.
  - **No self-serve signup:** `HEAD/GET https://api.beatport.com/v4/docs/` returns HTTP 200 HTML titled `API Docs` (Verified live), but Beatport does **not** offer public API key registration for individuals (Secondary/search-indexed: <https://github.com/sammchardy/beets-beatport4> / Sonovault / API Terms references). Official API access is restricted to **pre-approved licensees** via manual review through Beatport Customer Support (<https://support.beatport.com/hc/en-us/articles/4414997837716-Terms-and-Conditions> — direct HTTP fetch returned 403, so terms content is **Secondary / search-indexed**).
  - *Note on community workarounds:* Open-source tools (e.g., `beets-beatport4`) extract a public OAuth `client_id` from Beatport's docs frontend bundle and authenticate via a Beatport user account. Because this relies on undocumented frontend client IDs rather than an official public developer credential, we **do not treat it as an approved free API path** here and note it only as a fragile, unsupported pattern.
- **Rate limits:** No published hard numerical quota found. Beatport's API Terms (search-indexed snippet from <https://support.beatport.com/hc/en-us/articles/4414997837716-Terms-and-Conditions>) reserve the right to throttle calls if traffic impacts site/API stability.

### 2.2 Search Capabilities & Fields

Because `api.beatport.com/v4` returned 401 unauthenticated and we did not use an undocumented frontend client ID, **all v4 response fields below are Secondary / unverified against live responses**:

- Catalog endpoints documented in secondary summaries of v4: `/v4/catalog/tracks`, `/v4/catalog/releases`, `/v4/catalog/artists`, `/v4/catalog/labels`, `/v4/catalog/genres`, `/v4/catalog/charts`.
- Secondary sources report tracks include BPM, key, mix name, duration, ISRC, and release dates; releases include catalog number, label, release date, tracklist, and artwork. **Unverified directly** without approved licensee credentials.

### 2.3 Blockers, Terms Restrictions, and Risks

- **Hard blocker for Milestone 1/2 under constraints:** No free self-service API token exists.
- Official access requires manual Beatport approval and adherence to Beatport API Terms and Conditions (`support.beatport.com` Terms — direct fetch returned 403).
- Beatport's genre taxonomy (e.g., `Melodic House & Techno`) is explicitly **secondary** to Discogs styles per `PLAN.md` §6 and requires approved explicit mappings.
- Using undocumented frontend OAuth client IDs risks sudden breakage and possible Terms violations.

---

## 3. Deezer

### 3.1 Authentication & Rate Limits

- **Base URL:** `https://api.deezer.com`
- **Auth (Catalog reads):** **None required today** (Verified live: HTTP 200 on `/search/album`, `/album/{id}`, `/album/{id}/tracks`, `/track/{id}`, `/track/isrc:{ISRC}`, `/album/upc:{UPC}`).
- **Developer portal / OAuth status:**
  - `https://developers.deezer.com/api` **redirects to login** (`https://developers.deezer.com/login?redirect=/api`, Verified live).
  - Multiple community reports since 2024 state **new application creation is disabled** (*"We're not accepting new application creation at this time"*, Secondary / search-indexed).
- **Rate limits:**
  - Official Terms of Use (<https://developers.deezer.com/termsofuse>, Verified primary doc, **last updated 27 October 2026**) defer to *"use limitations, quotas, rate limits or technical restrictions specified in these Terms, the Site or otherwise communicated by DEEZER"* without listing a number on the Terms page.
  - Widely cited historical quota is **50 requests per 5 seconds** (returning error code `4` `"Quota limit exceeded"`), **Secondary / unverified** against login-gated docs.

### 3.2 Search & Lookup Capabilities (Verified Live)

Tested on `Jason van Wyk - Someday` (`id=958035`, `track id=10470856`, `UPC=8715197270502`, `ISRC=NLNP61100023`, `catno=FSM005`):

- **Artist + release title:** **Yes.** `GET https://api.deezer.com/search/album?q=Someday+Jason+van+Wyk&limit=3` → HTTP 200, `total=2`.
- **UPC lookup:** **Yes.** `GET https://api.deezer.com/album/upc:8715197270502` → HTTP 200, exact match (`id=958035`, `Someday`).
- **ISRC lookup:** **Yes.** `GET https://api.deezer.com/track/isrc:NLNP61100023` → HTTP 200, exact match (`id=10470856`).
- **ISRC via general search:** **No.** `GET https://api.deezer.com/search?q=NLNP61100023&limit=3` → HTTP 200, `total=0`.
- **Catalog number search:** **No.** `GET https://api.deezer.com/search/album?q=FSM005&limit=3` → HTTP 200, `total=20`, returning unrelated fuzzy matches (`Fs100`, `FTA005`, `FS001 Katatonic Silentio`).
- **Release URL input:** Album ID can be parsed locally from `https://www.deezer.com/album/{id}` and passed to `/album/{id}`.

### 3.3 Available Fields vs. `PLAN.md` (Verified Live)

| `PLAN.md` field | Deezer field | Observed example (`album/958035`, `track/10470856`) | Gap / Caveat |
| --- | --- | --- | --- |
| Tracklist & positions | `tracks.data[]` on `/album/{id}`; `track_position`, `disk_number`, `duration`, `title`, `title_short`, `title_version` | `Someday`, pos `1`, disk `1`, `428` s | Full `nb_tracks` returned; `title_version` is empty string when none. |
| Exact release date (`YYYY-MM-DD`) | `release_date` (album & track) | `"2011-04-18"` | Clean `YYYY-MM-DD` string. |
| BPM | `bpm` on **`/track/{id}` only** | `132.1` | **Absent from `/album/{id}/tracks`** (Verified live: `has_bpm=False`). Requires 1 extra HTTP request per track. Coverage/accuracy across catalog unverified (`0` may indicate missing). |
| ISRC | `isrc` (on both `/album/{id}/tracks` and `/track/{id}`) | `"NLNP61100023"` | Useful for cross-provider track identity checks. |
| Genres / styles | `genres.data[].name` (on `/album/{id}`) | `["Dance", "Trance"]` | Coarse store categories; never overrides Discogs styles (`PLAN.md` §6). |
| Label | `label` (on `/album/{id}`) | `"First State Music"` | Structured string. |
| Catalog number | **Not available** | — | Absent (`upc` is provided instead). |
| Release country | **Not available** | — | Only `available_countries` (streaming territory list) on `/track/{id}`. |
| Release type | `record_type` (on `/album/{id}`) | `"single"` | Maps partially (`album`, `ep`, `single`, `compile` — exact full enum unverified due to login-gated docs). |
| Artwork | `cover_small`, `cover_medium`, `cover_big`, `cover_xl` | `https://cdn-images.dzcdn.net/images/cover/6afaacd653faa8615a43f6352426a64d/1000x1000-000000-80-0-0.jpg` | `cover_xl` verified live: JPEG `1000×1000`, 236,420 B (`Content-Type: image/jpeg`). CDN also served `1200×1200` (for both `1200x1200` and `1500x1500` requests), `1400×1400` JPEG (417,942 B), and `1000×1000` PNG (1,350,642 B); `3000×3000` returned `HTTP 403 unauthorized`. |

*(Note: `gain` is also returned on `/track/{id}` — e.g. `-9.9` — though not part of `PLAN.md`'s metadata contract.)*

### 3.4 Blockers, Terms Restrictions, and **Major Continuity Risk**

- **Public API future is actively uncertain / at high shutdown risk:**
  - On **2026-12-19**, Deezer Community Manager `Jaime.Deezer` posted on thread #83699 (<https://en.deezercommunity.com/features-feedback-44/permission-to-use-deezer-30-second-previews-in-a-music-quiz-game-app-not-video-83699>, Verified primary doc):  
    > *"Deezer is currently reviewing the timeline and future approach regarding access to its developer platform and public API. Should any changes be planned, we will share further information with the developer community. The change does not affect the regular Deezer service for listeners."*
  - A follow-up thread on **2026-12-20** (<https://en.deezercommunity.com/features-feedback-44/deezer-api-shutdown-in-january-2027-why-has-there-been-no-formal-announcement-83774>, Verified primary doc) states the Dec 19 reply originally announced closing `developers.deezer.com` and discontinuing unauthenticated public API access in **January 2027** (the post on #83699 appears to have been edited to the softer "reviewing the timeline" wording).
- **Terms of Use (<https://developers.deezer.com/termsofuse>, updated 2026-10-27, Verified primary doc):**
  - Access is *"granted on a selective basis"* via application approval (Section II(a)).
  - Use is limited to *"private, personal and non-commercial purpose(s) described and approved in its application"* (Section III.1).
  - Section III.10 prohibits modifying Content or circumventing rate limits, quotas, or access controls.
  - Section IX allows suspension/termination *"at any time, with or without cause, and with or without prior notice"*.
- **Reliability assessment:** Technically rich today (`bpm`, `isrc`, `upc`, `label`, `release_date`, `1000×1000` art, no key), **but do NOT make Deezer a hard dependency** given the login-gated docs, closed app registrations, and imminent public API review/shutdown risk.

---

## 4. Bandcamp

### 4.1 Authentication & Rate Limits

- **Public catalog API:** **None exists.** Bandcamp's official APIs (Account, Sales Report, Merch Orders) are strictly OAuth 2.0 partner APIs intended for record labels, distributors, and fulfillment partners — not public catalog search or tagging (Secondary / search-indexed: <https://github.com/api-evangelist/bandcamp>).
- Direct requests to `https://bandcamp.com/developer` and `https://bandcamp.com/terms_of_use` returned small `3038`-byte pages (likely JS/anti-bot interstitials; Verified live, not bypassed).
- **Rate limits:** Undocumented (gated APIs).

### 4.2 Search Capabilities & Fields

- No official public endpoint exists for catalog number, artist + title, ISRC, UPC, or release URL metadata lookups.
- While community scrapers parse server-rendered HTML / embedded JSON-LD from Bandcamp pages, doing so **conflicts with Bandcamp's published Acceptable Use Policy** (below) and is excluded under our project's no-scraping/no-bypass constraints.

### 4.3 Blockers & Policy Restrictions

- **Verified primary doc:** Bandcamp's *Acceptable Use and Moderation Policy* (<https://get.bandcamp.help/en/articles/15263124-bandcamp-s-acceptable-use-and-moderation-policy>) explicitly obligates users:
  - *"Not to scrape any text, media, or other data or content from the site, including through the use of scripts, robots, bots, spiders, scrapers, crawlers, or other automated means;"*
  - *"Not to undertake any form of text and/or data mining of content, including where collected through the use of robots or other automated data gathering and/or extraction tools;"*
  - *"Not to train any machine learning or AI model using content on our site or otherwise ingest any data or content..."*
- **Assessment:** **Blocked for automated integration** without an explicit Bandcamp partnership/permission. Keep `providers/bandcamp.py` deferred (or manual URL/user-supplied import only if ever revisited under legal permission).

---

## 5. Practical Implications for `PLAN.md`

1. **Keep Discogs as Milestone 1's authoritative metadata source** (`PLAN.md` §3, §6). None of the four providers support catalog-number search on a free public API, and none provide Discogs-style subgenre granularity.
2. **Artwork supplementation (Apple iTunes Search / Lookup API):** Free, no key, works reliably today with `artworkUrl100` → `3000x3000bb.jpg` (or `.png` only when beneficial, always decoding pixels/bytes per §9 and never using `sr` upscaling or `100000x100000-999`). Note the promotional-content Terms wording as a legal/policy caveat before shipping broadly.
3. **Optional Deezer enrichment (BPM, ISRC, UPC, label, `release_date`, `1000×1000` cover):** Treat as **best-effort, easily disabled/removable** because of the December 2026 public API review/shutdown risk, closed app portal, and login-gated docs. Note that BPM requires per-track `/track/{id}` calls.
4. **Defer Beatport API v4 and Bandcamp:** Neither offers a compliant, free, self-service API. Revisit only if official partner/licensee access becomes available.
