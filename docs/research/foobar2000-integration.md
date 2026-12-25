# foobar2000 Integration Research: `foo_run`, Multi-Process Batching, and Metadata Reload

Research for Wayfinder ticket [#3](https://github.com/mak017/foobar-tagger/issues/3) covering Milestone 3 of `PLAN.md` (section 12).

> **Source access note:** Direct HTTP requests to `wiki.hydrogenaud.io` returned `403 Forbidden` during this session, so wiki-only claims are cited from search-engine excerpts and explicitly marked as needing live confirmation against the local foobar2000 v2.25.10 instance before shipping Milestone 3. Official component pages (`foobar2000.org`), the author's page (`mp3tag.de`), Microsoft Learn Win32 documentation, Python 3.13 docs, Spider Monkey Panel generated API docs, and local read-only files were fetched/inspected directly.

---

## Local Environment Snapshot (Read-Only)

Observed on the target Windows machine (no files outside the repo were modified; running `foobar2000.exe` was **not** invoked):

| Item | Verified Value | Source |
| --- | --- | --- |
| foobar2000 executable | `32-bit`, `FileVersion 2.25.10.0` | `C:\Program Files (x86)\foobar2000\foobar2000.exe` |
| Profile version | `foobar2000 v2.25.10` | `C:\Users\USER\AppData\Roaming\foobar2000-v2\version.txt` |
| `foo_run` component | `FileVersion 0.4.5.0` (32-bit) | `C:\Users\USER\AppData\Roaming\foobar2000-v2\user-components\foo_run\foo_run.dll` |
| `user-components-x64` | Empty | `C:\Users\USER\AppData\Roaming\foobar2000-v2\user-components-x64` |
| Relevant installed components | `foo_run`, `foo_spider_monkey_panel`, `foo_jscript_panel3`, `foo_ui_columns`, `foo_uie_esplaylist`, `foo_bpm`, `foo_discogger`, `foo_discogs` | `C:\Users\USER\AppData\Roaming\foobar2000-v2\user-components\` |
| `foo_runcmd` installed? | **No** (absent from `user-components\`) | `C:\Users\USER\AppData\Roaming\foobar2000-v2\user-components\` |
| Theme / UI scripts | Georgia-ReBORN `3.0-RC1` (`Last change: 2023-06-02`) | `C:\Users\USER\AppData\Roaming\foobar2000-v2\georgia-reborn\scripts\Base\gr-main.js:1-10` |

Note: `foobar2000 v2.25.10` was released `2026-06-26` (latest listed at fetch time was `2.25.11` on `2026-10-01`, which includes FLAC/Vorbis/Opus cover-art writing fixes; source: <https://www.foobar2000.org/changelog>).

---

## 1. `foo_run` Invocation Behavior (32-bit foobar2000 v2.x)

### Verified Facts

- **Latest official release:** `foo_run` (Run Services) by Florian Heidenreich, current version **`0.4.5`**, released **`2022-09-19`**, supports Windows 32-bit and 64-bit, foobar2000 v2.0 compatible (dark mode and 64-bit added in `0.4.0` on `2022-09-03`; `0.4.1` added currently-playing item info; `0.4.5` fixed non-ASCII filenames in XML config import/export).
  - Sources: <https://www.foobar2000.org/components/view/foo_run>, <https://www.foobar2000.org/components/view/foo_run/releases>, <https://mp3tag.de/en/fb2k.html>
- **Quoting requirement:** Since `foo_run 0.3.3` (`2008-01-15`), release notes state: *"all paths containing blanks must be put in quotes now."*
  - Source: <https://mp3tag.de/en/fb2k.html>
- **Windows command-line limits:**
  - `CreateProcessW` `lpCommandLine` maximum length is **32,767 characters**, including the terminating Unicode null character (if `lpApplicationName` is `NULL`, the module name portion is limited to `MAX_PATH`).
    - Source: <https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw>
  - `cmd.exe` (Command Prompt and batch files `.bat`/`.cmd` executed via Command Prompt) enforces a maximum command-line / expanded-environment-variable length of **8,191 characters** (KB 830473).
    - Source: <https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/command-line-string-limitation>
- **Python 3.13 on Windows Unicode handling:** Windows Python uses wide/Unicode APIs for OS/path interfaces (PEP 528/529, introduced in Python 3.6) and exposes `sys.argv` as decoded Unicode strings. Passing file paths directly to `python.exe`/`pythonw.exe` avoids `cmd.exe`'s 8,191-char limit and batch-script metacharacter/codepage hazards.
  - Sources: <https://peps.python.org/pep-0528/>, <https://peps.python.org/pep-0529/>, <https://docs.python.org/3.13/library/sys.html>

### Secondary / Search-Excerpt Claims (Confirm Against Local `foo_run` 0.4.5 UI)

- **Multi-file selection = one process per file:** `foo_run` evaluates title-formatting placeholders against each selected track and invokes the configured command **once per selected file**, **not** as a single invocation containing all selected paths.
- **`Simultaneous runs` and `Minimize`:** `foo_run` exposes a `Simultaneous runs` concurrency cap (e.g., `1`, `N`, or `Unlimited`) and a `Minimize` window option.
  - **Implication:** With `Simultaneous runs = 1`, `foo_run` can serialize launches (or drop/delay depending on whether the child blocks until exit); for a fast fire-and-forget enqueue shim that exits immediately after IPC handoff, `Unlimited` (or high cap) ensures the entire selection is handed off promptly without stalling the queue. **Unverified** whether `foo_run` waits for process exit before counting against `Simultaneous runs` (must test in Milestone 3).
- **Placeholder syntax (`%path%` vs `%_path%`):** `%path%` is the documented current field in foobar2000 Title Formatting; `%_path%` is a legacy alias kept for compatibility. Prefer `"%path%"` (with explicit double quotes).
  - *Note:* Always quote both the executable path and `"%path%"`.
- **Alternative component:** `foo_run_xgrp` (*Run Service x Group*) is mentioned in search results as grouping selected items by Title Formatting, though `ghDaYuYu/foo_run_xgrp` returned HTTP 404 via the GitHub API and no official `foobar2000.org` component page exists for it. Do not depend on it without a verified distribution.

### Recommendation for `Tag_Selection.bat` vs. Direct Launch

- `PLAN.md` lists `Tag_Selection.bat` as the foobar2000 launcher. A `.bat` file routes every invocation through `cmd.exe`, introducing:
  - the **8,191-char** `cmd.exe` limit,
  - legacy ANSI codepage issues unless `chcp 65001 >nul` is set (and even then, batch argument parsing can mangle filenames containing `&`, `^`, `!`, `%`, or `)`).
- **Prefer** configuring `foo_run` to invoke `.venv\Scripts\pythonw.exe` (or `python.exe` during debugging) directly with `"C:\path\to\main.py" "%path%"`, **or** keep `Tag_Selection.bat` as a thin convenience wrapper tested explicitly against Unicode and special-character filenames (`&`, `!`, `%`, non-ASCII).

### Unverified / Unknown (Test in Milestone 3)

1. Exact Win32 API used by `foo_run.dll` (`0.4.5.0`): `CreateProcessW` vs `ShellExecuteExW` (and therefore exact handling of embedded quotes or non-BMP Unicode paths).
2. Exact behavior of `Simultaneous runs = Unlimited` vs `1` on a 10–50 track selection (ordering, process launch burst timing, and whether `foo_run` waits for child exit).
3. Exact behavior when a track is inside a `.cue` sheet or archive (where `%path%` points to the container file, not a standalone FLAC).

---

## 2. Multi-Process Queue Aggregation on Windows

### `foobar-dedupe` Status

- **Not found.** Web searches for `"foobar-dedupe"` and `"foobar_dedupe"` (both globally and on `github.com`) returned **no matching repository or documented pattern**. Do not reference `foobar-dedupe` as an established source; design from first principles using standard Windows IPC primitives below.

### Comparison of Windows Aggregation Mechanisms

Because `foo_run` spawns one process per selected file, a fast enqueue client must elect exactly one aggregator/UI process and forward every file path to it reliably.

| Mechanism | Python 3.13 Support | Pros | Cons / Pitfalls |
| --- | --- | --- | --- |
| **Windows Named Pipe** (`\\.\pipe\<name>`) | Built-in via `multiprocessing.connection.Listener` / `Client` with `family='AF_PIPE'` (<https://docs.python.org/3.13/library/multiprocessing.html>, <https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipes>) | Kernel-managed, no TCP port conflict, no firewall prompt, no leftover file on crash (pipe disappears when server handle closes), message-oriented framing. | Only one listener creates the pipe name at a time; concurrent startups require retry-on-`FileNotFoundError`/`OSError` loop (start server vs. connect as client). Watch `authkey` or restrict pipe ACL / per-user pipe name (`...-<username>` or session ID). |
| **Localhost TCP socket** (`127.0.0.1:<ephemeral>`) | Built-in `socket` | Familiar, portable. | Needs a lock/state file to publish the ephemeral port (or fixed port risking collisions), may trigger Windows Firewall prompts depending on policy, stale port file after crash. |
| **Lockfile + queue directory** | Built-in `os` / `pathlib` / `msvcrt` | Easy to inspect on disk. | Race conditions on append/rename/unlink on Windows (antivirus/indexer locks), stale lockfiles after crash, polling latency, harder cleanup. |

**Recommended design:** **Windows Named Pipe (`AF_PIPE`)** per user/instance:

1. Each launched client receives `[path]` (Unicode `sys.argv[1:]`).
2. Loop with short jittered backoff (e.g., up to 2–3 s):
   - Try connecting to `\\.\pipe\foobar-tagger-<user>` as a `Client`.
   - On connection, send the path list (UTF-8 JSON or `pickle`-free length-prefixed JSON), wait for an explicit `"OK"` ack, and exit `0`.
   - If the pipe does not exist, attempt to become the server (`Listener(address, family='AF_PIPE')`). If binding fails with busy/already-exists because another sibling won the race, loop back and connect as a client.
3. **Avoid `pickle` serialization** across IPC (use plain JSON bytes over a minimal framing protocol or `send_bytes`/`recv_bytes`).
4. **Optional named-pipe server concurrency:** Keep client connection handling fast (enqueue onto a thread-safe `queue.Queue`, send ack, close immediately) so burst launches from `foo_run` never time out on `WaitNamedPipe`/accept backlog.

### Batching Window & Termination Behavior

`PLAN.md` mentions **350 ms** as a candidate batching window to test, *not* a correctness guarantee.

- **Single fixed timer pitfall:** A single fixed 350 ms countdown from the first file can split a large selection if `foo_run` takes >350 ms to spawn all child processes (e.g., under CPU load, AV scanning, or Python interpreter cold-start).
- **Recommended debounce policy:**
  - Use a **sliding idle window** (reset the timer each time a new path arrives; e.g., test 350–750 ms empirically with Python cold-start latency on Windows).
  - Add a **maximum collection cap** (e.g., 2–3 s) so continuous rapid additions cannot starve launching the review UI forever.
  - Because each enqueue child starts a fresh Python process (cold-start ~100–300 ms on Windows, slower under Defender), **measure actual arrival gaps** for 2-, 10-, and 50-track selections in Milestone 3—and consider a tiny native shim or allowing "add to open session" in the UI if a late arrival misses the window.
  - **Clean termination:** If the server receives zero valid paths (or is cancelled), close the listener cleanly so the named pipe handle is released immediately with no stale lock state left on disk.

---

## 3. Reloading File Tags and Cover Art in Running 32-bit foobar2000 v2.x

### A. Native foobar2000 CLI Switches

Per search excerpts of the Hydrogenaudio *Foobar2000:Commandline Guide* (direct wiki fetch returned 403 — **verify exact syntax on local foobar2000 v2.25.10 in Milestone 3**):

- `/context_command:<context menu command> <files>` — invokes a context menu command on specified file(s).
- `/playlist_command:<context menu command>` — invokes a context menu command on the current playlist selection.
- `/playing_command:<context menu command>` — invokes a context menu command on the currently playing track.

**Important ambiguity found in sources (MUST test locally before hardcoding):**
- Some guides/snippets pass **only the final command name** (derived from `Preferences > Keyboard Shortcuts` `[context]` section, e.g., `/context_command:"Reload info from file(s)" "<file>"`).
- Other guides/snippets pass the **submenu path** (e.g., `/context_command:"Tagging/Reload info from file(s)" "<file>"`).
- In the UI, `Tagging > Reload info from file(s)` is often hidden unless holding `Shift` while right-clicking; confirm its exact string in foobar2000 v2.25.10's `Preferences > Keyboard Shortcuts` dialog.
- **Command-line length caveat:** Calling `foobar2000.exe /context_command:... file1 file2 ...` via Python `subprocess.run([...])` uses `CreateProcessW` (32,767-char limit), **not** `cmd.exe` (8,191 chars). For very large batches, chunk file lists safely well below 32,767 chars (e.g., ~20,000 chars per call).

### B. `foo_runcmd` (Run Command by foosion)

- Current version: **`1.1`**, released **`2010-01-07`**. Windows **32-bit only**.
  - Sources: <https://www.foobar2000.org/components/view/foo_runcmd>, <https://www.foobar2000.org/components/view/foo_runcmd/releases>
- Works on 32-bit foobar2000 v1.0+, provides `/runcmd-files="..."` and `/runcmd-playlist="..."`.
- **Not installed** on the user's machine (`user-components\` has no `foo_runcmd`). Avoid requiring an unmaintained 2010 32-bit-only component if native `/context_command` works reliably in v2.25.10.

### C. Cover Art & Georgia-ReBORN Caching (Verified in Local Scripts)

Inspecting the user's local Georgia-ReBORN `3.0-RC1` scripts (read-only) revealed **critical behavior** for Milestone 3:

1. **`ArtCache` invalidates only by file size:**
   - `C:\Users\USER\AppData\Roaming\foobar2000-v2\georgia-reborn\scripts\Base\gr-main-components.js:24-57`:
     - `ArtCache` is an LRU cache (`maxCacheSize = 15`, instantiated at `gr-callbacks.js:628`).
     - `getImage(location)` checks `if (!f || f.Size === this.cache[location].filesize)` before returning the cached bitmap. If a folder cover file is replaced with a **different byte size**, the cache marks it stale on next lookup; if it happens to have the **exact same byte size**, it stays stale.
2. **`on_metadb_changed` does NOT reload artwork or clear `artCache`:**
   - `C:\Users\USER\AppData\Roaming\foobar2000-v2\georgia-reborn\scripts\Base\gr-callbacks.js:2839-2952`:
     - `on_metadb_changed(handle_list, fromhook)` updates text metadata strings (`str.tracknum`, `str.title`, `str.artist`, `str.year`, `str.album`, etc.), `updateMetadataGrid(...)`, country flags, forwards `on_metadb_changed` to `playlist`, `library`, and `biography` sub-panels, and calls `repaintWindow()`.
     - It does **not** call `artCache.clear()` or re-fetch `albumArt` via `utils.GetAlbumArtV2(metadb)` for the currently playing track.
   - By contrast, the double-click theme refresh handler (`gr-callbacks.js:2985-2992`) explicitly runs:
     ```js
     albumArt = null;
     artCache.clear();
     discArtArray = [];
     discArt = null;
     repaintWindow();
     on_playback_new_track(fb.GetNowPlaying());
     ```
3. **Optional disk preload cache:** Georgia-ReBORN also defines `albumArtPreLoad` (`Options > Settings > Theme cache > Library > Preload images in disk cache`, `gr-defaults.js:1213, 1231`).
4. **Spider Monkey Panel API (available locally):** `foo_spider_monkey_panel` exposes `fb.RunContextCommandWithMetadb(command, handle_or_handle_list, flags)` returning `boolean` (`https://theqwertiest.github.io/foo_spider_monkey_panel/assets/generated_files/docs/html/fb.html`), which Georgia-ReBORN itself uses (`gr-callbacks.js:2580, 2585`). This is a viable future option if a lightweight panel/script hook is ever needed to clear `artCache` or trigger reloads inside foobar2000.

### D. Playback Safety & Failure Reporting

- **Playback:** Modifying a currently playing file on disk can interact with Windows file locks/sharing depending on foobar2000's decoder handle (in Milestone 1/3 tests, test atomic replacement on a track actively playing in foobar2000 v2.25.10).
- **Silent failures / exit codes:** **Unverified** whether `foobar2000.exe /context_command:...` returns a meaningful non-zero exit code when the command string is misspelled, a file is not in the active playlist/library, or foobar2000 ignores the IPC forward. **Do not** treat exit code `0` as proof that tags or artwork reloaded. As `PLAN.md` section 12 already requires, report refresh outcomes separately from verified file writes.

---

## Summary of Open Questions for Milestone 3 Prototype / Live Test

1. Confirm `foo_run 0.4.5` exact launch API (`CreateProcessW` vs `ShellExecuteExW`), quoting with `&` / `!` / `%` / non-ASCII paths, and `Simultaneous runs` exit-waiting semantics.
2. Measure actual per-process arrival gaps from `foo_run` across 2, 10, and 50 selected FLACs to tune the sliding idle window + max cap for the `AF_PIPE` aggregator.
3. On a disposable copy loaded in 32-bit `foobar2000 v2.25.10`, test the exact `/context_command` string (`"Reload info from file(s)"` vs `"Tagging/Reload info from file(s)"`), verify its return code on invalid command names, test whether it reloads **embedded and folder cover art** (not just tags), test behavior when targeting a currently playing file, and observe whether Georgia-ReBORN updates cover art without a manual refresh.
