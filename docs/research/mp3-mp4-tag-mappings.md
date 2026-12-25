# foobar2000 ID3v2.4 (MP3) and MP4/M4A Physical Tag Mappings

Research for Wayfinder ticket [#4](https://github.com/mak017/foobar-tagger/issues/4). Establishes the proposed physical tag mappings for all 21 logical fields in `PLAN.md` §4 so Milestone 2 MP3 (ID3v2.4) and M4A/MP4 readers/writers mirror the existing FLAC canonical-plus-alias pattern in `core/flac_input.py:16-37` and `core/tag_writer.py:164-171`.

**Status legend** used in the tables below:
- **Verified (spec/source)**: confirmed directly against ID3v2.4 / Hydrogenaudio / Mutagen 1.48.1 source or local Georgia-ReBORN scripts.
- **Verify round-trip**: strongly indicated by docs/conventions, but must be confirmed with a live write→read test in 32-bit `foobar2000 v2.25.10` (`C:\Users\USER\AppData\Roaming\foobar2000-v2\version.txt`) before locking the writer contract.

---

## 1. Local Baseline & Key Findings

- **Installed player**: `foobar2000 v2.25.10` (`C:\Users\USER\AppData\Roaming\foobar2000-v2\version.txt`).
- **Core basic fields** (`C:\Users\USER\AppData\Roaming\foobar2000-v2\LargeFieldsConfig.txt:12-27`): includes `album`, `album artist`, `artist`, `composer`, `conductor`, `date`, `discnumber`, `genre`, `keywords`, `performer`, `producer`, `style`, `title`, `totaldiscs`, `totaltracks`, `tracknumber`.
- **Installed Mutagen**: `1.48.1` (`mutagen.id3`, `mutagen.mp4`).
- **Existing FLAC pattern**: `core/flac_input.py:16-37` defines `FLAC_FIELDS` with 20 of the 21 logical fields (`%ARTISTCOUNTRY%` is omitted while deferred per `PLAN.md` §1/§4). Each entry is `(canonical, *aliases)`; on write, `core/tag_writer.py:164-171` deletes canonical and all aliases before writing `canonical` (or leaving all deleted for `DELETE`).
- **Georgia-ReBORN discrepancies & expectations** (read-only inspection of `C:\Users\USER\AppData\Roaming\foobar2000-v2\georgia-reborn\`):
  - **Vinyl tag name mismatch (actionable)**: `scripts/Base/gr-defaults.js:45-46` and `configs/georgia-reborn-config.jsonc:39-40` read **`%vinyl side%`** and **`%vinyl tracknumber%`** (with spaces), whereas `PLAN.md` §4 and `core/flac_input.py:35-36` use `%VINYLSIDE%` and `%VINYLTRACKNUMBER%` (no spaces). Decide before Milestone 2 whether to standardize on spaced names, alias both on read/cleanup, or update the theme config.
  - **Date precedence**: `gr-defaults.js:34,47` and `georgia-reborn-config.jsonc:28,41,483,487` evaluate `$if3(%original release date%,%originaldate%,%date%,%fy_upload_date%,)`. `%ORIGINAL RELEASE DATE%` matches first.
  - **Label precedence**: `gr-settings.js:1579-1583` checks `['label', 'publisher', 'discogs_label']`; `configs/georgia-reborn-config.jsonc:503` checks `$if($meta(label),$replace(label,', ', · ),$if3(%publisher%,%discogs_label%,))` (note: line 503 of the local config appears to contain a literal `label` typo instead of `%label%` inside `$replace(...)`, though `$meta(label)` is still tested first).
  - **Media precedence**: `gr-defaults.js:921` and `configs/georgia-reborn-config.jsonc:523` check `$if3(%media%,%mediatype%,%media type%)`. Either `TMED` (`MEDIA`) or `TXXX:MEDIATYPE` renders.
  - **Other exact names read**: `%releasetype%` (`config.jsonc:495`, `Playlist/main.js:5054`), `%discsubtitle%` (`gr-defaults.js:35`, `config.jsonc:496`), `%catalognumber%` / `%discogs_catalog%` (`gr-defaults.js:914`, `config.jsonc:507`), `%releasecountry%` / `%discogs_country%` (`gr-defaults.js:42`, `config.jsonc:511`), `%artistcountry%` (`gr-defaults.js:32`, `config.jsonc:26`), `%genre%` (comma-space split to ` · `, `config.jsonc:517`), `%bpm%` (`config.jsonc:530`).

---

## 2. MP3 — ID3v2.4 Physical Mapping

All text frames should be written with **UTF-8 encoding (`encoding=3`)** and saved explicitly with **`ID3.save(..., v2_version=4)`** (Mutagen's default in `mutagen/id3/_file.py`, saving ID3v2.4). Note `ID3.save()` defaults to `v1=1`, which updates an existing ID3v1 tag if present; decide explicitly whether to pass `v1=0` (strip legacy v1) or `v1=1` (keep existing v1 synced) when implementing the writer.

| Logical field (`PLAN.md` §4) | Canonical ID3v2.4 write target | Mutagen 1.48.1 frame class | Legacy / alias frames to read & clean up | Status & notes |
| --- | --- | --- | --- | --- |
| `%ARTIST%` | `TPE1` | `TextFrame` | — | Verified (spec/source): foobar2000 maps `ARTIST` ↔ `TPE1`. |
| `%TITLE%` | `TIT2` | `TextFrame` | — | Verified (spec/source): foobar2000 maps `TITLE` ↔ `TIT2`. |
| `%ALBUM%` | `TALB` | `TextFrame` | — | Verified (spec/source): foobar2000 maps `ALBUM` ↔ `TALB`. |
| `%DATE%` | `TDRC` (`YYYY`) | `TimeStampTextFrame` | `TYER`, `TDAT`, `TIME`, `TRDA` | Verified (spec/source): ID3v2.4 unified timestamp frame replacing v2.3 `TYER`/`TDAT`/`TIME`. Mutagen `update_to_v24()` merges `TYER`+`TDAT`+`TIME` into `TDRC` and deletes the old frames (`mutagen/id3/_tags.py`). |
| `%GENRE%` | `TCON` (single string, `, `-separated) | `TCON(TextFrame)` | — | Verified (spec/source): write plain text (e.g. `Trance, Progressive Trance`), not `(xx)` ID3v1 numeric codes. Note Mutagen's `__update_common()` expands numeric codes when reading. |
| `%ALBUM ARTIST%` | `TPE2` | `TextFrame` | `TXXX:ALBUM ARTIST`, `TXXX:ALBUMARTIST`, `TXXX:BAND` (verify if needed) | Verified (spec/source): since foobar2000 1.1.6, `ALBUM ARTIST` maps to `TPE2` by default (previously `BAND`). |
| `%TRACKNUMBER%` | `TRCK` (`n` or `n/total`) | `NumericPartTextFrame` | `TXXX:TRACKNUMBER` | Verified (spec/source): shares `TRCK` with `%TOTALTRACKS%`; see §4. |
| `%TOTALTRACKS%` | `TRCK` (`n/total`) | `NumericPartTextFrame` | `TXXX:TOTALTRACKS`, `TXXX:TRACKTOTAL` | Verified (spec/source): foobar2000 stores total in `TRCK` after `/`; falls back to `TXXX:TOTALTRACKS` only if `TRACKNUMBER` is absent. |
| `%DISCNUMBER%` | `TPOS` (`n` or `n/total`) | `NumericPartTextFrame` | `TXXX:DISCNUMBER` | Verified (spec/source): multi-disc CD/DVD only (`PLAN.md` §7). Delete whole `TPOS` frame on Vinyl/LP/WEB. |
| `%TOTALDISCS%` | `TPOS` (`n/total`) | `NumericPartTextFrame` | `TXXX:TOTALDISCS`, `TXXX:DISCTOTAL` | Verified (spec/source): shares `TPOS` with `%DISCNUMBER%`. Delete with `TPOS` on Vinyl/LP/WEB. |
| `%BPM%` | `TBPM` | `NumericTextFrame` | `TXXX:BPM` | Verified (spec/source): ID3v2.4 `TBPM` is numeric string; verify decimal BPM acceptance in foobar2000 v2.25.10 if provider supplies non-integer BPM. |
| `%LABEL%` | `TXXX:LABEL` **or** `TPUB` — *decide & verify* | `TXXX` / `TextFrame` | `TXXX:ORGANIZATION`, `TXXX:PUBLISHER` (if consolidating) | **Verify round-trip**: foobar2000 natively maps `TPUB` ↔ `%PUBLISHER%` (not `%LABEL%`), while Picard maps `label` ↔ `TPUB`. Writing `TXXX:LABEL` matches `PLAN.md` §4's FLAC `LABEL` rationale and Georgia-ReBORN's `label`-first lookup, but leaves `TPUB`/`%PUBLISHER%` untouched unless explicitly aliased. Confirm exact foobar2000 v2.25.10 behavior. |
| `%CATALOGNUMBER%` | `TXXX:CATALOGNUMBER` | `TXXX` | `TXXX:CATALOG NUMBER`, `TXXX:CATALOG#`, `TXXX:CATALOG` | Verified (docs) / verify casing round-trip: no native ID3v2.4 frame; Picard & Hydrogenaudio use `TXXX:CATALOGNUMBER`. |
| `%RELEASETYPE%` | `TXXX:RELEASETYPE` | `TXXX` | `TXXX:RELEASE TYPE`, `TXXX:MusicBrainz Album Type` (read-only alias? decide) | **Verify round-trip**: foobar2000 maps custom `RELEASETYPE` to `TXXX:RELEASETYPE` (Georgia-ReBORN reads `%releasetype%`). Note Picard uses `TXXX:MusicBrainz Album Type` with different vocabulary (`album`/`ep`/etc.), so do not auto-copy Picard values without validation against `PLAN.md` §8. |
| `%ORIGINAL RELEASE DATE%` | `TDOR` (`YYYY-MM-DD`) | `TimeStampTextFrame` | `TORY`, `TXXX:ORIGINAL RELEASE DATE`, `TXXX:ORIGINALDATE`, `TXXX:RELEASE DATE` | **Verify round-trip**: ID3v2.4 `TDOR` replaces v2.3 `TORY` (Mutagen `update_to_v24()` converts `TORY`→`TDOR`). Hydrogenaudio wiki maps `TDOR` ↔ `ORIGINAL RELEASE DATE`, while Picard maps `TDOR` ↔ `originaldate`. Confirm whether foobar2000 v2.25.10 displays `TDOR` as `%ORIGINAL RELEASE DATE%` or `%ORIGINALDATE%` (and test full `YYYY-MM-DD`). |
| `%RELEASECOUNTRY%` | `TXXX:RELEASECOUNTRY` | `TXXX` | `TXXX:RELEASE COUNTRY` | **Verify round-trip**: no native ID3v2.4 frame. Georgia-ReBORN reads `%releasecountry%`. (Picard uses `TXXX:MusicBrainz Album Release Country`.) |
| `%ARTISTCOUNTRY%` | `TXXX:ARTISTCOUNTRY` | `TXXX` | `TXXX:ARTIST COUNTRY` | **Verify round-trip** (deferred field): no native ID3v2.4 frame. Georgia-ReBORN reads `%artistcountry%`. |
| `%MEDIATYPE%` | `TMED` **or** `TXXX:MEDIATYPE` — *decide & verify* | `TextFrame` / `TXXX` | `TXXX:MEDIA`, `TXXX:MEDIA TYPE` | **Verify round-trip**: foobar2000's ID3 mapping maps `TMED` ↔ `%MEDIA%` (not `%MEDIATYPE%`), whereas `PLAN.md` §4 names `%MEDIATYPE%`. Georgia-ReBORN reads `$if3(%media%,%mediatype%,%media type%)`, so either displays in the theme; decide whether `%MEDIATYPE%` writes `TMED` (standard frame) or `TXXX:MEDIATYPE` (exact name match). |
| `%DISCSUBTITLE%` | `TSST` | `TextFrame` | `TXXX:DISCSUBTITLE`, `TXXX:SET SUBTITLE` | Verified (spec/docs) / **verify round-trip**: ID3v2.4 `TSST` ("Set subtitle"); Hydrogenaudio notes foobar2000 1.1.10+ supports `TSST`. Confirm foobar2000 v2.25.10 exposes it as `%DISCSUBTITLE%`. |
| `%VINYLSIDE%` | `TXXX:VINYLSIDE` *(or `TXXX:VINYL SIDE`)* | `TXXX` | The alternate spaced/unspaced form | **Verify naming decision**: no native ID3v2.4 frame. See Georgia-ReBORN mismatch in §1 (`%vinyl side%` vs `%VINYLSIDE%`). |
| `%VINYLTRACKNUMBER%` | `TXXX:VINYLTRACKNUMBER` *(or `TXXX:VINYL TRACKNUMBER`)* | `TXXX` | The alternate spaced/unspaced form | **Verify naming decision**: no native ID3v2.4 frame. See Georgia-ReBORN mismatch in §1 (`%vinyl tracknumber%` vs `%VINYLTRACKNUMBER%`). |

### ID3v2.4 Multi-Value & Encoding Notes
- **NUL separation (`0x00`)**: Per ID3v2.4.0 native frames spec (`id3v2.4.0-frames`), all `T***` text frames (and `TXXX`) store multiple strings as a null-separated list using the character encoding's terminator (`b"\x00"` for UTF-8 `encoding=3` and ISO-8859-1 `encoding=0`; `b"\x00\x00"` for UTF-16 `encoding=1/2`). Mutagen's `MultiSpec(..., sep='\u0000')` (`mutagen/id3/_frames.py`, `mutagen/id3/_specs.py`) reads and writes NUL-separated lists natively.
- **Avoid `/` and `;` delimiters**: `/` is the legacy ID3v2.3 separator pitfall (foobar2000 historically used `" / "` for ID3v2.3 multi-value compatibility). Never split on `/` or `;` when reading ID3v2.4 tags, and never join multi-value tags with `/` (except inside `TRCK`/`TPOS` `n/total`).
- **Exception — `TDRC` / `TDOR`**: Mutagen defines `TimeStampTextFrame` with `sep=','` (`mutagen/id3/_frames.py`). Per `PLAN.md` §5, we always write a single timestamp string (`YYYY` for `TDRC`, `YYYY-MM-DD` for `TDOR`).
- **`TXXX` key uniqueness**: Mutagen's `TXXX.HashKey` is `'TXXX:%s' % self.desc` — **case-sensitive** in Python dict lookup (`mutagen/id3/_frames.py`). When reading or cleaning aliases, match `frame.desc.casefold()` across `audio.getall("TXXX")` so e.g. `TXXX:catalognumber` and `TXXX:CATALOGNUMBER` cannot leave duplicates behind.
- **Contract note on `%GENRE%`**: Even though ID3v2.4 supports multiple NUL-separated values in `TCON`, `PLAN.md` §6 requires **one comma-and-space-separated text value** in `%GENRE%`, matching FLAC and Georgia-ReBORN (`$replace(%genre%,', ', · )`).

---

## 3. M4A / MP4 (iTunes `moov.udta.meta.ilst`) Physical Mapping

All standard atoms live under `moov.udta.meta.ilst`. Freeform atoms use key format `----:com.apple.iTunes:<NAME>` and are stored by Mutagen as `list[MP4FreeForm]` with `dataformat=AtomDataType.UTF8` (UTF-8 bytes, no null terminator; `mutagen/mp4/__init__.py:74-76,612-637`).

| Logical field (`PLAN.md` §4) | Canonical MP4 write target | Mutagen 1.48.1 value type | Legacy / alias atoms to read & clean up | Status & notes |
| --- | --- | --- | --- | --- |
| `%ARTIST%` | `©ART` (`\xa9ART`) | `list[str]` (UTF-8) | — | Verified (spec/source): `MP4Tags` text atom. |
| `%TITLE%` | `©nam` (`\xa9nam`) | `list[str]` (UTF-8) | — | Verified (spec/source): `MP4Tags` text atom. |
| `%ALBUM%` | `©alb` (`\xa9alb`) | `list[str]` (UTF-8) | — | Verified (spec/source): `MP4Tags` text atom. |
| `%DATE%` | `©day` (`\xa9day`) | `list[str]` (`["YYYY"]`) | — | Verified (spec/source): `MP4Tags` text atom. |
| `%GENRE%` | `©gen` (`\xa9gen`) | `list[str]` (single `, `-separated string) | `gnre` (legacy ID3v1 enum atom; read-only in Mutagen) | Verified (spec/source): Mutagen refuses to render `gnre` (`__atoms[b"gnre"] = (__parse_genre, None)`, `mutagen/mp4/__init__.py:846`). Remove `gnre` if replacing `%GENRE%` so players don't fall back to it. |
| `%ALBUM ARTIST%` | `aART` | `list[str]` (UTF-8) | `----:com.apple.iTunes:ALBUM ARTIST`, `----:com.apple.iTunes:ALBUMARTIST` | Verified (spec/source): standard iTunes Album Artist atom. |
| `%TRACKNUMBER%` | `trkn` | `list[tuple[int, int]]` (`[(track, total)]`) | `----:com.apple.iTunes:TRACKNUMBER` | Verified (spec/source): Mutagen `__render_pair` packs `>4H` (`0, track, total, 0`, 8 bytes, `AtomDataType.IMPLICIT`, `mutagen/mp4/__init__.py:648-657`). See §4. |
| `%TOTALTRACKS%` | `trkn` | `list[tuple[int, int]]` (`[(track, total)]`) | `----:com.apple.iTunes:TOTALTRACKS`, `----:com.apple.iTunes:TRACKTOTAL` | Verified (spec/source): packed as second uint16 in `trkn` tuple (`0` means unset). |
| `%DISCNUMBER%` | `disk` | `list[tuple[int, int]]` (`[(disc, total)]`) | `----:com.apple.iTunes:DISCNUMBER` | Verified (spec/source): Mutagen `__render_pair_no_trailing` packs `>3H` (`0, disc, total`, 6 bytes, `AtomDataType.IMPLICIT`, `mutagen/mp4/__init__.py:659-666`). Multi-disc CD/DVD only; delete whole `disk` atom on Vinyl/LP/WEB. |
| `%TOTALDISCS%` | `disk` | `list[tuple[int, int]]` (`[(disc, total)]`) | `----:com.apple.iTunes:TOTALDISCS`, `----:com.apple.iTunes:DISCTOTAL` | Verified (spec/source): packed as second uint16 in `disk` tuple. Verify foobar2000 v2.25.10 reads Mutagen's 6-byte `disk` atom cleanly. |
| `%BPM%` | `tmpo` | `list[int]` (signed 16-bit int, `min_bytes=2`) | `----:com.apple.iTunes:BPM` | Verified (spec/source) / **verify non-integer BPM**: `tmpo` is integer-only in `mutagen/mp4/__init__.py:856`. Reject/flag non-integer BPM rather than silently truncating/rounding unless explicitly approved. |
| `%LABEL%` | `----:com.apple.iTunes:LABEL` | `list[MP4FreeForm]` | `©pub` (`\xa9pub`), `----:com.apple.iTunes:ORGANIZATION`, `----:com.apple.iTunes:PUBLISHER` | **Verify round-trip**: Picard uses `----:com.apple.iTunes:LABEL`; Hydrogenaudio `Tag_Mapping` references `©pub` for `PUBLISHER`, which is **not** in Mutagen's known `__atoms` table (`mutagen/mp4/__init__.py:869-875`, though unknown UTF-8 atoms still parse/render via fallback). Confirm what foobar2000 v2.25.10 reads/writes for `%LABEL%` vs `%PUBLISHER%`. |
| `%CATALOGNUMBER%` | `----:com.apple.iTunes:CATALOGNUMBER` | `list[MP4FreeForm]` | `----:com.apple.iTunes:CATALOG NUMBER`, `----:com.apple.iTunes:CATALOG#` | Verified (Picard docs) / **verify round-trip**: matches MusicBrainz Picard MP4 mapping. |
| `%RELEASETYPE%` | `----:com.apple.iTunes:RELEASETYPE` | `list[MP4FreeForm]` | `----:com.apple.iTunes:RELEASE TYPE`, `----:com.apple.iTunes:MusicBrainz Album Type` (read-only alias? decide) | **Verify round-trip**: confirm foobar2000 v2.25.10 exposes `----:com.apple.iTunes:RELEASETYPE` as `%RELEASETYPE%`. (Picard uses `MusicBrainz Album Type`.) |
| `%ORIGINAL RELEASE DATE%` | `----:com.apple.iTunes:ORIGINAL RELEASE DATE` | `list[MP4FreeForm]` | `----:com.apple.iTunes:ORIGINALDATE`, `----:com.apple.iTunes:RELEASE DATE`, `----:com.apple.iTunes:ORIGINAL RELEASE TIME` | **Verify round-trip**: MP4 has no standard Apple atom for original release date (Picard lists `n/a`). Confirm foobar2000 v2.25.10 maps `----:com.apple.iTunes:ORIGINAL RELEASE DATE` cleanly without colliding with `©day`. |
| `%RELEASECOUNTRY%` | `----:com.apple.iTunes:RELEASECOUNTRY` | `list[MP4FreeForm]` | `----:com.apple.iTunes:RELEASE COUNTRY` | **Verify round-trip**: no standard Apple atom. |
| `%ARTISTCOUNTRY%` | `----:com.apple.iTunes:ARTISTCOUNTRY` | `list[MP4FreeForm]` | `----:com.apple.iTunes:ARTIST COUNTRY` | **Verify round-trip** (deferred field): no standard Apple atom. |
| `%MEDIATYPE%` | `----:com.apple.iTunes:MEDIATYPE` | `list[MP4FreeForm]` | `----:com.apple.iTunes:MEDIA`, `----:com.apple.iTunes:MEDIA TYPE` | **Verify round-trip**: do **not** use `stik` (iTunes integer enum for Music/Movie/Audiobook/Podcast — cannot store `WEB`/`CD`/`Vinyl`/`LP`/`DVD`). Picard uses `----:com.apple.iTunes:MEDIA`. |
| `%DISCSUBTITLE%` | `----:com.apple.iTunes:DISCSUBTITLE` | `list[MP4FreeForm]` | `----:com.apple.iTunes:SET SUBTITLE` | Verified (Picard docs, Hydrogenaudio) / **verify round-trip**. |
| `%VINYLSIDE%` | `----:com.apple.iTunes:VINYLSIDE` *(or `VINYL SIDE`)* | `list[MP4FreeForm]` | Alternate spaced/unspaced form | **Verify naming decision**: see §1 Georgia-ReBORN mismatch. |
| `%VINYLTRACKNUMBER%` | `----:com.apple.iTunes:VINYLTRACKNUMBER` *(or `VINYL TRACKNUMBER`)* | `list[MP4FreeForm]` | Alternate spaced/unspaced form | **Verify naming decision**: see §1 Georgia-ReBORN mismatch. |

### MP4 Multi-Value & Freeform Notes
- **Multi-atom handling**: In Mutagen `MP4Tags`, every text and `----` freeform key holds a `list` and serializes multiple values as repeated `data` sub-atoms inside the parent atom (`mutagen/mp4/__init__.py:612-637,780-817`). When reading, Mutagen merges duplicate atoms with the same key into the list (`self.setdefault(key, []).extend(value)`).
- **foobar2000 v2.x multi-value preference**: The official foobar2000 changelog documents improved multi-value MP4/M4A compatibility and an Advanced Preferences toggle for alternate multi-value MP4 tag storage (`https://www.foobar2000.org/changelog`). Test any future multi-value field (note: all 21 current `PLAN.md` §4 fields are single-value in normal usage, including comma-space `%GENRE%`) against both settings.
- **Freeform casing**: Mutagen's `MP4Tags` dict keys are **case-sensitive**. When reading or cleaning aliases for `----:com.apple.iTunes:*`, compare the suffix case-insensitively (e.g. `key.casefold()`) so mixed-case legacy atoms (`CatalogNumber`, `ReleaseType`, `Label`) are detected and cleaned without duplicates.
- **Unused/unmanaged `cpil` atom**: Do **not** auto-toggle iTunes `cpil` (compilation boolean) without an explicit `PLAN.md` rule; preserve any existing value as unmanaged metadata.

---

## 4. Composite Track / Disc Encoding Pitfalls

Unlike FLAC (where `TRACKNUMBER`, `TOTALTRACKS`, `DISCNUMBER`, `TOTALDISCS` are independent keys), MP3 `TRCK`/`TPOS` and MP4 `trkn`/`disk` pack **number and total into a single frame/atom**:

| Logical pair | ID3v2.4 (`TRCK` / `TPOS`) | MP4 (`trkn` / `disk`) |
| --- | --- | --- |
| Read `(n, total)` | Split `"n/total"` on `"/"`; if absent, fall back to `TXXX:TOTALTRACKS` / `TXXX:TOTALDISCS` | Unpack `audio["trkn"][0]` / `audio["disk"][0]` `(n, total)`; treat `0` as unset |
| Set only one half | Read existing other half first and rewrite combined `"n/total"` | Read existing other half first and rewrite combined `(n, total)` |
| Delete only `TOTAL*` | Rewrite `"n"` (if `n` still exists), else delete whole frame; also delete `TXXX:TOTAL*` | Rewrite `(n, 0)` (if `n > 0`), else delete whole atom; also delete `----:...:TOTAL*` |
| Delete both (e.g. Vinyl/LP/WEB disc tags) | Delete `TPOS` and all `TXXX` disc/total aliases | Delete `disk` and all `----:...` disc/total aliases |

---

## 5. Embedded Front Cover & Unmanaged Metadata Preservation

### Front Cover (`PLAN.md` §9)
- **MP3 (ID3v2.4)**: `APIC` frame with `encoding=3`, `type=PictureType.COVER_FRONT` (`3`), `mime="image/png"` or `"image/jpeg"`, `desc=""`, raw image `data` (`mutagen/id3/_frames.py`, `mutagen/id3/_specs.py`).
  - **Mutagen `HashKey` pitfall**: `APIC.HashKey` is `'APIC:%s%s' % (self.FrameID, self.desc, self.salt)` — keyed by **description**, *not* picture type! Calling `tags.add(APIC(..., type=3, desc=""))` will **not** replace an existing front cover whose `desc` is `"Cover"` or `"Front"`. Remove every existing `APIC` where `frame.type == PictureType.COVER_FRONT` before adding the new one (matching `core/tag_writer.py:157-162` for FLAC), while preserving all non-front `APIC` frames (e.g. back cover `type=4`, media `type=6`).
  - **MIME normalization**: Mutagen `__update_common()` rewrites non-standard `"PNG"`/`"JPG"` MIME strings to `"image/png"`/`"image/jpeg"`. Always write RFC MIME types.
- **M4A/MP4**: `covr` atom containing `[MP4Cover(data, imageformat=MP4Cover.FORMAT_PNG)]` (`AtomDataType.PNG = 14`) or `MP4Cover.FORMAT_JPEG` (`AtomDataType.JPEG = 13`) (`mutagen/mp4/__init__.py:100-149,753-789`).
  - **No picture-type enum**: MP4 `covr` has no front/back cover type field — replacing the front cover replaces the `covr` list (if multiple images exist in `covr`, flag them in review rather than silently dropping extra images).

### Preserving Unmanaged Frames & Atoms
- **ID3v2.4**:
  - Unknown frames are stored in `ID3Tags.unknown_frames` and written back **only** when `self._unknown_v2_version == config.v2_version` (`mutagen/id3/_tags.py:220-226`). When saving an originally ID3v2.3 file as ID3v2.4, unknown v2.3 frames will be **dropped** by Mutagen! Check `audio.version` during inspection/preflight and warn (or refuse automatic v2.3→v2.4 conversion if unknown frames are present).
  - Non-managed standard frames (`COMM`, `USLT`, `SYLT`, `POPM`, `UFID`, `TXXX:REPLAYGAIN_*`, `TXXX:MUSICBRAINZ_*`, non-front `APIC`, `PRIV`, etc.) remain untouched when modifying only managed frame keys.
- **M4A/MP4**:
  - Unmanaged atoms (including `iTunSMPB`, `iTunNORM`, `©too`, `cpil`, `pgap`, ReplayGain freeform atoms, etc.) remain in `MP4Tags` automatically.
  - Atoms that failed to parse are preserved verbatim in `MP4Tags._failed_atoms` and written back on `save()` (`mutagen/mp4/__init__.py:354-360,398-406`).
  - Note Mutagen updates `stco`/`co64`/`tfhd` chunk offsets when resizing `ilst` (`mutagen/mp4/__init__.py:520-564`); the writer should verify stream info + unmanaged atom equality on the staged copy before atomic replacement.

---

## 6. Live `foobar2000 v2.25.10` Round-Trip Verification Checklist

Before implementing Milestone 2 MP3/M4A writers, run disposable-fixture round-trips (write with Mutagen → read in foobar2000 Properties & Title Formatting → edit/save in foobar2000 → re-read with Mutagen) to confirm:

1. **ID3v2.4 `TDOR`**: confirm `%ORIGINAL RELEASE DATE%` vs `%ORIGINALDATE%` display and full `YYYY-MM-DD` round-trip.
2. **ID3v2.4 `TPUB` vs `TXXX:LABEL`**: confirm foobar2000 maps `TPUB`→`%PUBLISHER%` and `TXXX:LABEL`→`%LABEL%`, and decide canonical target.
3. **ID3v2.4 `TMED` vs `TXXX:MEDIATYPE`**: confirm foobar2000 maps `TMED`→`%MEDIA%` and `TXXX:MEDIATYPE`→`%MEDIATYPE%`, and decide canonical target.
4. **ID3v2.4 `TSST`**: confirm foobar2000 v2.25.10 displays `TSST` as `%DISCSUBTITLE%`.
5. **ID3v2.4 `TBPM` & MP4 `tmpo`**: test integer and decimal BPM values.
6. **MP4 `©pub` vs `----:com.apple.iTunes:LABEL` vs `----:com.apple.iTunes:PUBLISHER`**: confirm what foobar2000 v2.25.10 actually reads and writes.
7. **MP4 freeform atoms**: confirm casing and display of `ORIGINAL RELEASE DATE`, `RELEASETYPE`, `CATALOGNUMBER`, `RELEASECOUNTRY`, `ARTISTCOUNTRY`, `MEDIATYPE`, `DISCSUBTITLE`.
8. **MP4 `disk` 6-byte vs 8-byte**: confirm foobar2000 reads Mutagen's 6-byte `disk` (`>3H`) atom cleanly.
9. **MP4 `trkn`/`disk` with `total=0` or `n=0`**: confirm foobar2000 treats `0` as unset rather than displaying `0`.
10. **Vinyl field naming**: resolve `%VINYLSIDE%` / `%VINYLTRACKNUMBER%` (`PLAN.md` §4, `core/flac_input.py:35-36`) vs `%vinyl side%` / `%vinyl tracknumber%` (Georgia-ReBORN `gr-defaults.js:45-46`).
11. **ID3v2.3 → ID3v2.4 unknown-frame guard**: verify handling of files loaded with `v2.3` headers and unknown frames.

---

## 7. Primary Sources

- **ID3v2.4.0 Native Frames Specification**: <https://id3.org/id3v2.4.0-frames> (text frame NUL-separation rules, `TDRC`, `TDOR`, `TPUB`, `TSST`, `TMED`, `TBPM`, `TCON`, `TRCK`, `TPOS`, `TPE1`, `TPE2`, `TIT2`, `TALB`, `TXXX`, `APIC`).
- **Hydrogenaudio — Foobar2000:ID3 Tag Mapping**: <https://wiki.hydrogenaudio.org/index.php?title=Foobar2000:ID3_Tag_Mapping> (`TPE2`, `TDRC`, `TDOR`, `TPUB`, `TSST`, `TMED`, `TBPM`, `TRCK`/`TPOS` slash totals and `TXXX` fallback, `TXXX`/`WXXX` custom fields).
- **Hydrogenaudio — Cross-Format Tag Mapping**: <https://wiki.hydrogenaudio.org/index.php?title=Tag_Mapping> (iTunes MP4 atoms vs ID3v2 vs Vorbis).
- **MusicBrainz Picard Tag Mapping (cross-check)**: <https://picard-docs.musicbrainz.org/en/appendices/tag_mapping.html> (`CATALOGNUMBER`, `DISCSUBTITLE`, `LABEL`, `MEDIA`, `ORIGINALDATE`, `RELEASETYPE`, ID3v2 & iTunes MP4 `----:com.apple.iTunes:*`).
- **Mp3tag Tag Field Mappings (cross-check)**: <https://docs.mp3tag.de/mapping/>.
- **foobar2000 Official Changelog**: <https://www.foobar2000.org/changelog> (MP4 multi-value compatibility & alternate storage preference, `tmpo`/publisher fixes, ID3v2 multi-value `TPUB`/`TLAN`).
- **Mutagen 1.48.1 API docs & local source**:
  - <https://mutagen.readthedocs.io/en/latest/api/id3.html>
  - <https://mutagen.readthedocs.io/en/latest/api/mp4.html>
  - `.venv/Lib/site-packages/mutagen/id3/_frames.py`, `_specs.py`, `_tags.py`, `_file.py`
  - `.venv/Lib/site-packages/mutagen/mp4/__init__.py`
- **Repository files**: `PLAN.md` (§4–§9, §12), `core/flac_input.py:16-37`, `core/tag_writer.py:157-171`.
- **Local foobar2000 / Georgia-ReBORN files (read-only)**:
  - `C:\Users\USER\AppData\Roaming\foobar2000-v2\version.txt`
  - `C:\Users\USER\AppData\Roaming\foobar2000-v2\LargeFieldsConfig.txt`
  - `C:\Users\USER\AppData\Roaming\foobar2000-v2\georgia-reborn\scripts\Base\gr-defaults.js`
  - `C:\Users\USER\AppData\Roaming\foobar2000-v2\georgia-reborn\scripts\Base\gr-settings.js`
  - `C:\Users\USER\AppData\Roaming\foobar2000-v2\georgia-reborn\scripts\Playlist\main.js`
  - `C:\Users\USER\AppData\Roaming\foobar2000-v2\georgia-reborn\configs\georgia-reborn-config.jsonc`
