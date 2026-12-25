"""Tkinter review session for one local FLAC release."""

from collections import Counter
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Literal, TypeVar

from core.clue_parser import parse_folder_clues
from core.flac_input import LocalRelease, inspect_release
from core.matching import MAX_DURATION_DIFFERENCE, TrackEvidence, TrackSuggestion, suggest_track_mappings
from core.release_classification import VALID_RELEASE_TYPES
from core.rules_engine import (
    EDITABLE_TEXT_FIELDS, MULTIVALUE_FIELDS, FieldDecision, ManualDate, ManualField, MetadataPolicy,
    ReleaseContext, propose_metadata,
)
from core.tag_writer import ApplyResult, StagingReview, apply_metadata, cleanup_staging_files, review_staging_files
from providers.discogs import DiscogsRelease, ReleaseCandidate, load_release
from ui.artwork_panel import ArtworkWindow
from ui.diff_table import DiffTable
from ui.edition_search import EditionSearchWindow, duration_text
from ui.theme import BACKGROUND, INPUT, TEXT, apply_theme


T = TypeVar("T")


def _track_evidence(candidate: TrackEvidence, source: str) -> str:
    agreeing_title = (f"Title and version agree ({source})" if candidate.version_explicit else
                      f"Title agrees ({source}) · Version unspecified")
    title = {
        "match": agreeing_title,
        "version_missing": "Version missing on one side",
        "version_conflict": "Versions differ",
    }[candidate.title]
    duration = ("Duration unavailable" if candidate.duration_difference is None else
                f"Duration difference {candidate.duration_difference:.1f} s")
    position = {"match": "Position agrees", "conflict": "Position differs", "unknown": "Position unavailable"}[candidate.position]
    notes = [title, duration, position]
    if candidate.claimed:
        notes.append("Already mapped")
    return " · ".join(notes)


class ReviewWindow:
    def __init__(self, root: tk.Tk, discogs_url: str, accepted_styles: frozenset[str]) -> None:
        self.root = root
        self.local: LocalRelease | None = None
        self.release: DiscogsRelease | None = None
        self.artwork_window: ArtworkWindow | None = None
        self.edition_search: EditionSearchWindow | None = None
        self.mapping: dict[str, str] = {}
        self.suggestions: dict[str, TrackSuggestion] = {}
        self.manual_date: ManualDate | None = None
        self.manual_styles: tuple[str, ...] | None = None
        self.manual_release_type: str | None = None
        self.manual_fields: dict[tuple[str, str], ManualField] = {}
        self.manual_vinyl_positions: dict[str, str] = {}
        self.genre_action: Literal["delete", "skip"] | None = None
        self.skip_dates = False
        self.policy = MetadataPolicy(accepted_styles=accepted_styles)
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.busy = False
        self.writing = False
        self.needs_refresh = False
        self.staged = StagingReview((), ())
        self.path_text = tk.StringVar(master=root, value="Open a folder or select FLAC files.")
        self.scope_text = tk.StringVar(master=root, value="No release open")
        self.edition_text = tk.StringVar(master=root, value="Confirm the file grouping to load an edition.")
        self.warnings = tk.StringVar(master=root)
        self.status = tk.StringVar(master=root)
        self.approval_text = tk.StringVar(master=root)
        self.url = tk.StringVar(master=root, value=discogs_url)
        self.confirmed = tk.BooleanVar(master=root)
        self._layout()
        self.url.trace_add("write", self._url_changed)
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self._controls()

    def _layout(self) -> None:
        root = self.root
        root.title("foobar-tagger · Release review")
        root.geometry("1190x760")
        root.minsize(930, 610)
        apply_theme(root)
        shell = ttk.Frame(root, padding=(20, 16))
        shell.pack(fill="both", expand=True)
        shell.columnconfigure(0, weight=1)
        shell.rowconfigure(2, weight=1)

        header = ttk.Frame(shell)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        header.columnconfigure(1, weight=1)
        ttk.Label(header, text="Release review", style="Title.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(header, textvariable=self.path_text, style="Muted.TLabel", width=60).grid(row=1, column=0, columnspan=2, sticky="ew")
        self.folder_button = ttk.Button(header, text="Open folder…", command=self._choose_folder)
        self.folder_button.grid(row=0, column=2, padx=(8, 0))
        self.files_button = ttk.Button(header, text="Select FLACs…", command=self._choose_files)
        self.files_button.grid(row=0, column=3, padx=(6, 0))

        provider = ttk.Frame(shell, style="Panel.TFrame", padding=(12, 10))
        provider.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        provider.columnconfigure(1, weight=1)
        ttk.Label(provider, text="Discogs release URL", style="Panel.TLabel").grid(row=0, column=0, padx=(0, 10), sticky="w")
        self.url_entry = ttk.Entry(provider, textvariable=self.url)
        self.url_entry.grid(row=0, column=1, sticky="ew")
        self.url_entry.bind("<Return>", lambda _event: self._load_edition())
        self.load_button = ttk.Button(provider, text="Load edition", command=self._load_edition)
        self.load_button.grid(row=0, column=2, padx=(8, 0))
        self.search_button = ttk.Button(provider, text="Find editions…", command=self._search_editions)
        self.search_button.grid(row=0, column=3, padx=(6, 0))
        edition_label = ttk.Label(provider, textvariable=self.edition_text, style="Panel.TLabel")
        edition_label.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(6, 0))
        edition_label.bind("<Configure>", self._wrap)

        panes = ttk.Panedwindow(shell, orient="horizontal")
        panes.grid(row=2, column=0, sticky="nsew")
        local = ttk.Frame(panes, style="Panel.TFrame", padding=12, width=310)
        review = ttk.Frame(panes, style="Panel.TFrame", padding=12)
        panes.add(local, weight=0)
        panes.add(review, weight=1)
        local.columnconfigure(0, weight=1)
        local.rowconfigure(2, weight=1)
        ttk.Label(local, text="Release files", style="Section.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Label(local, textvariable=self.scope_text, style="Panel.TLabel").grid(row=1, column=0, sticky="w", pady=(2, 8))
        file_area = ttk.Frame(local, style="Panel.TFrame")
        file_area.grid(row=2, column=0, sticky="nsew")
        file_area.columnconfigure(0, weight=1)
        file_area.rowconfigure(0, weight=1)
        self.file_tree = ttk.Treeview(file_area, columns=("scope", "track", "position"),
                                     show="headings", selectmode="browse", height=6)
        for key, heading, width in (("scope", "Scope", 70), ("track", "File", 155), ("position", "Map", 60)):
            self.file_tree.heading(key, text=heading)
            self.file_tree.column(key, width=width, minwidth=42, stretch=key == "track")
        scroll = ttk.Scrollbar(file_area, orient="vertical", command=self.file_tree.yview)
        self.file_tree.configure(yscrollcommand=scroll.set)
        self.file_tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.file_tree.bind("<<TreeviewSelect>>", lambda _event: self._sync_mapping())
        self.file_tree.bind("<space>", self._toggle_file_key)
        self.file_tree.bind("<Double-1>", self._toggle_file_click)
        self.local_tag = ttk.Label(local, style="Panel.TLabel", wraplength=284)
        self.local_tag.grid(row=3, column=0, sticky="ew", pady=(6, 0))
        local_actions = ttk.Frame(local, style="Panel.TFrame")
        local_actions.grid(row=4, column=0, sticky="ew", pady=(4, 8))
        self.toggle_file_button = ttk.Button(local_actions, text="Include / exclude", command=self._toggle_file)
        self.toggle_file_button.pack(side="left")
        self.refresh_button = ttk.Button(local_actions, text="Refresh files", command=self._refresh)
        self.refresh_button.pack(side="right")
        self.confirm_button = ttk.Checkbutton(local, text="Confirm release grouping", variable=self.confirmed,
                                              command=self._confirm_grouping)
        self.confirm_button.grid(row=5, column=0, sticky="w")
        ttk.Label(local, text="Map selected file to Discogs track", style="Panel.TLabel").grid(row=6, column=0, sticky="w", pady=(8, 2))
        mapping_bar = ttk.Frame(local, style="Panel.TFrame")
        mapping_bar.grid(row=7, column=0, sticky="ew")
        mapping_bar.columnconfigure(0, weight=1)
        self.track_choice = ttk.Combobox(mapping_bar, state="disabled", width=17)
        self.track_choice.grid(row=0, column=0, sticky="ew")
        self.track_choice.bind("<<ComboboxSelected>>", self._map_file)
        self.suggestion_button = ttk.Button(mapping_bar, text="Use suggestion", command=self._use_suggestion, state="disabled")
        self.suggestion_button.grid(row=0, column=1, padx=(6, 0))
        self.mapping_evidence = ttk.Label(local, style="Panel.TLabel", wraplength=284, justify="left")
        self.mapping_evidence.grid(row=8, column=0, sticky="ew", pady=(7, 0))
        warning_label = ttk.Label(local, textvariable=self.warnings, style="Panel.TLabel", foreground="#f3bd76",
                                  wraplength=284)
        warning_label.grid(row=9, column=0, sticky="ew", pady=(6, 0))
        self.staging_button = ttk.Button(local, text="Staging files…", command=self._show_staging)
        self.staging_button.grid(row=10, column=0, sticky="w", pady=(6, 0))
        self.staging_button.grid_remove()

        review.columnconfigure(0, weight=1)
        review.rowconfigure(1, weight=1)
        review_bar = ttk.Frame(review, style="Panel.TFrame")
        review_bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(review_bar, text="Metadata changes", style="Section.TLabel").pack(side="left")
        self.artwork_button = ttk.Button(review_bar, text="Artwork…", command=self._open_artwork)
        self.artwork_button.pack(side="right")
        self.styles_button = ttk.Button(review_bar, text="Edit styles…", command=self._edit_styles)
        self.styles_button.pack(side="right", padx=(0, 6))
        self.type_button = ttk.Button(review_bar, text="Edit type…", command=self._edit_release_type)
        self.type_button.pack(side="right", padx=(0, 6))
        self.date_button = ttk.Button(review_bar, text="Edit date…", command=self._edit_date)
        self.date_button.pack(side="right", padx=(0, 6))
        self.diff = DiffTable(review)
        self.diff.grid(row=1, column=0, sticky="nsew")
        self.diff.bind("<<ApprovalsChanged>>", lambda _event: self._controls())
        self.diff.tree.bind("<Double-1>", self._edit_field)
        self.diff.tree.bind("<Return>", lambda _event: self._edit_selected())
        self.diff.tree.bind("<<TreeviewSelect>>", lambda _event: self._controls(), add="+")
        row_actions = ttk.Frame(review, style="Panel.TFrame")
        row_actions.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        self.edit_button = ttk.Button(row_actions, text="Edit selected field…", command=self._edit_selected)
        self.edit_button.pack(side="left")
        self.show_matching = tk.BooleanVar(master=root)
        self.show_matching_button = ttk.Checkbutton(row_actions, text="Show matching fields", variable=self.show_matching,
                                                    command=lambda: self.diff.set_show_matching(self.show_matching.get()))
        self.show_matching_button.pack(side="left", padx=(8, 0))
        detail = tk.Text(review, height=4, wrap="word", font=("Segoe UI", 10), background=INPUT,
                         foreground=TEXT, borderwidth=0, highlightthickness=0, padx=8, pady=6, takefocus=False)
        detail.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        self.diff.detail.trace_add("write", lambda *_args: self._fill_text(detail, self.diff.detail.get()))
        self._fill_text(detail, self.diff.detail.get())

        footer = ttk.Frame(shell)
        footer.grid(row=3, column=0, sticky="ew", pady=(12, 0))
        footer.columnconfigure(2, weight=1)
        self.approve_button = ttk.Button(footer, text="Select all changes", command=lambda: self.diff.pick_all(True))
        self.approve_button.grid(row=0, column=0, padx=(0, 6))
        self.clear_button = ttk.Button(footer, text="Clear selection", command=lambda: self.diff.pick_all(False))
        self.clear_button.grid(row=0, column=1)
        ttk.Label(footer, textvariable=self.approval_text, style="Muted.TLabel").grid(row=0, column=2, padx=12, sticky="w")
        self.apply_button = ttk.Button(footer, text="Apply approved…", style="Apply.TButton", command=self._apply)
        self.apply_button.grid(row=0, column=3, sticky="e")
        status = ttk.Label(footer, textvariable=self.status, style="Muted.TLabel")
        status.grid(row=1, column=0, columnspan=4, sticky="ew", pady=(6, 0))
        status.bind("<Configure>", self._wrap)

    @staticmethod
    def _fill_text(widget: tk.Text, value: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", value)
        widget.configure(state="disabled")

    @staticmethod
    def _wrap(event: tk.Event) -> None:
        widget = event.widget
        if isinstance(widget, ttk.Label):
            widget.configure(wraplength=max(1, event.width - 2))

    def _controls(self) -> None:
        busy = self.busy or self._artwork_writing()
        local_available = self.local is not None and not busy
        local = local_available and not self.needs_refresh
        grouped = local and self.confirmed.get()
        editing = grouped and self.release is not None
        approval = self.diff.approval
        row = self._selected_decision()
        approved = approval.selected() if approval is not None else ()
        self.approval_text.set(f"{len(approved)} approved" if approval is not None else "")
        for widget, enabled in (
            (self.folder_button, not busy), (self.files_button, not busy),
            (self.url_entry, not busy), (self.load_button, grouped and bool(self.url.get().strip())),
            (self.search_button, grouped),
            (self.confirm_button, local), (self.refresh_button, local_available),
            (self.staging_button, local_available),
            (self.toggle_file_button, local and bool(self.file_tree.selection())),
            (self.artwork_button, local), (self.styles_button, editing), (self.date_button, editing),
            (self.type_button, editing),
            (self.edit_button, editing and row is not None and self._editable(row)),
            (self.show_matching_button, editing),
            (self.approve_button, editing and bool(approval and approval.decisions)),
            (self.clear_button, editing and bool(approved)), (self.apply_button, editing and bool(approved)),
        ):
            widget.state(("!disabled" if enabled else "disabled",))
        self.diff.locked = busy
        self._sync_mapping()
        if self.artwork_window is not None and self.artwork_window.window.winfo_exists():
            self.artwork_window.update_controls()

    def _artwork_writing(self) -> bool:
        return self.artwork_window is not None and self.artwork_window.writing

    def _start(self, text: str, task: Callable[[], T], done: Callable[[T], None], *, writing: bool = False) -> None:
        if self.busy:
            return
        self.busy, self.writing = True, writing
        self.status.set(text)
        self._controls()
        future = self.pool.submit(task)
        self.root.after(45, self._finish, future, done)

    def _finish(self, future: Future[T], done: Callable[[T], None]) -> None:
        if not future.done():
            self.root.after(45, self._finish, future, done)
            return
        self.busy, self.writing = False, False
        try:
            result = future.result()
        except (OSError, ValueError) as exc:
            self.status.set(str(exc))
        else:
            done(result)
        self._controls()

    def _close(self) -> None:
        if self.writing or self._artwork_writing():
            self.status.set("Wait for the current write to finish before closing.")
            return
        if self.artwork_window is not None and self.artwork_window.window.winfo_exists():
            self.artwork_window.close()
        if self.edition_search is not None and self.edition_search.window.winfo_exists():
            self.edition_search.close()
        self.pool.shutdown(wait=False, cancel_futures=True)
        self.root.destroy()

    def _open_artwork(self) -> None:
        local = self.local
        if self.busy or self.needs_refresh or local is None or self._artwork_writing():
            return
        if self.artwork_window is not None and self.artwork_window.window.winfo_exists():
            self.artwork_window.close()
        release = self.release if self.confirmed.get() else None

        def can_apply() -> bool:
            return (not self.busy and not self.needs_refresh and self.confirmed.get()
                    and self.local is local and self.release is release)

        self.artwork_window = ArtworkWindow(self.root, local, release, can_apply=can_apply,
                                            on_state_change=self._controls, refresh_flacs=self._refresh)

    def open_paths(self, paths: list[Path], release_folder: Path | None = None) -> None:
        def opened(local: LocalRelease) -> None:
            self.local = local
            self.needs_refresh = False
            self.release = None
            self.mapping.clear()
            self._reset_edits()
            self.confirmed.set(False)
            self.status.set("Confirm which files belong to this release.")
            self._check_staging()
            self._show_files()
            self._rebuild()

        self._start("Reading FLAC tags…", lambda: inspect_release(paths, release_folder), opened)

    def _choose_folder(self) -> None:
        choice = filedialog.askdirectory(parent=self.root)
        if choice:
            self.open_paths([Path(choice)])

    def _choose_files(self) -> None:
        paths = filedialog.askopenfilenames(parent=self.root, filetypes=(("FLAC files", "*.flac"),))
        if paths:
            self.open_paths([Path(path) for path in paths])

    def _refresh(self) -> None:
        if self.local is None or self.busy:
            return
        previous = self.local
        self.needs_refresh = True
        self.confirmed.set(False)
        self._rebuild()

        def refreshed(local: LocalRelease) -> None:
            self.local = replace(local, selected_file_ids=previous.selected_file_ids.intersection(local.file_states))
            self.needs_refresh = False
            self.mapping = {file_id: track for file_id, track in self.mapping.items() if file_id in local.file_states}
            self.status.set("Files refreshed. Confirm the grouping and review any remaining changes.")
            self._check_staging()
            self._show_files()
            self._rebuild()

        self._start("Refreshing file comparisons…", lambda: inspect_release([previous.root]), refreshed)

    def _check_staging(self) -> None:
        local = self.local
        self.staged = StagingReview((), ())
        if local is not None:
            try:
                self.staged = review_staging_files(local)
            except (OSError, ValueError) as exc:
                self.status.set(f"Could not check for staging files. {exc}")
        if self.staged.removable or self.staged.other:
            self.staging_button.grid()
            self.status.set("Temporary copies found. Open Staging files to review them.")
        else:
            self.staging_button.grid_remove()

    def _show_staging(self) -> None:
        if self.busy or self._artwork_writing() or self.local is None:
            return
        self._check_staging()
        local, staged = self.local, self.staged
        if not staged.removable and not staged.other:
            self.status.set("No temporary copies found.")
            return
        details: list[str] = []
        if staged.removable:
            details.extend(("Temporary copies from exited writers", *(str(path.relative_to(local.root)) for path, _, _ in staged.removable)))
        if staged.other:
            details.extend(("", "Other temporary files. The writer is active or its owner cannot be verified.",
                            *(str(path.relative_to(local.root)) for path in staged.other)))

        def confirm_cleanup() -> None:
            if self.local is not local or self.busy or self._artwork_writing():
                return
            if not messagebox.askyesno("Remove temporary copies",
                                       f"Remove the {len(staged.removable)} reviewed temporary copies from exited writers?",
                                       default="no", parent=self.root):
                return

            def done(result: ApplyResult) -> None:
                self._check_staging()
                self._report("Staging cleanup results", "\n\n".join(
                    f"{item.status.title()} · {item.file_id}\n{item.reason}" for item in result.fields
                ))

            self._start("Removing the reviewed temporary copies…", lambda: cleanup_staging_files(local, staged), done, writing=True)

        action = ("Remove reviewed copies…", confirm_cleanup) if staged.removable else None
        self._report("Staging files", "\n".join(details), action=action)

    def _show_files(self) -> None:
        local = self.local
        if local is None:
            return
        selected = self.file_tree.selection()
        self.file_tree.delete(*self.file_tree.get_children())
        self.path_text.set(f"{local.root.name}   ·   {local.root.parent}")
        self.scope_text.set(f"{len(local.selected_file_ids)} selected · {len(local.files) - len(local.selected_file_ids)} context only")
        tracks = {} if self.release is None else {track.track_id: track.position or "Confirmed" for track in self.release.edition.tracks}
        self.suggestions.clear()
        if self.release is not None and self.confirmed.get():
            context = ReleaseContext(local.files, local.selected_file_ids, self.release.edition, self.mapping)
            self.suggestions = {suggestion.file_id: suggestion for suggestion in suggest_track_mappings(context)}
        for file in local.files:
            in_selection = file.file_id in local.selected_file_ids
            position = tracks.get(self.mapping.get(file.file_id, ""), "—") if in_selection else "—"
            suggestion = self.suggestions.get(file.file_id)
            if suggestion is not None:
                if suggestion.suggested_id is not None:
                    position = f"{tracks[suggestion.suggested_id]}?"
                elif suggestion.candidates:
                    position = "Review"
            self.file_tree.insert("", "end", iid=file.file_id,
                                  values=("Selected" if in_selection else "Context", file.file_id, position))
        if selected and self.file_tree.exists(selected[0]):
            self.file_tree.selection_set(selected[0])
        elif local.files:
            first = next((file.file_id for file in local.files if file.file_id in local.selected_file_ids), local.files[0].file_id)
            self.file_tree.selection_set(first)
            self.file_tree.focus(first)
        self.warnings.set(local.warnings[0] if local.warnings else "")

    def _confirm_grouping(self) -> None:
        self._show_files()
        self._rebuild()

    def _toggle_file_key(self, _event: tk.Event) -> str:
        self._toggle_file()
        return "break"

    def _toggle_file_click(self, event: tk.Event) -> None:
        if self.file_tree.identify_row(event.y):
            self._toggle_file()

    def _toggle_file(self) -> None:
        selected = self.file_tree.selection()
        if not selected or self.local is None or self.busy or self.needs_refresh or self._artwork_writing():
            return
        file_id = selected[0]
        self.local = replace(self.local, selected_file_ids=self.local.selected_file_ids.symmetric_difference({file_id}))
        if file_id not in self.local.selected_file_ids:
            self.mapping.pop(file_id, None)
            self._forget_track_edits(file_id)
        self._show_files()
        self._rebuild()

    def _sync_mapping(self) -> None:
        selection = self.file_tree.selection()
        file_id = selection[0] if selection else ""
        local, release = self.local, self.release
        tracks = release.edition.tracks if release is not None else ()
        track_id = self.mapping.get(file_id)
        mapped = next((track for track in tracks if track.track_id == track_id), None)
        if local is not None:
            file = next((file for file in local.files if file.file_id == file_id), None)
            details: list[str] = []
            if file is not None:
                details.extend(file.tags.get("%TITLE%", ()) + file.tags.get("%ALBUM%", ()))
                if file.duration_seconds is not None:
                    details.append(duration_text(file.duration_seconds))
                    if mapped is not None and mapped.duration_seconds is not None:
                        delta = abs(file.duration_seconds - mapped.duration_seconds)
                        if delta > MAX_DURATION_DIFFERENCE:
                            details.append(f"Discogs length differs by {delta:.1f} s")
            self.local_tag.configure(text=" · ".join(details))
        if (self.busy or self._artwork_writing() or local is None or release is None
                or not self.confirmed.get() or file_id not in local.selected_file_ids):
            self.track_choice.configure(state="disabled", values=())
            self.track_choice.set("")
            self.suggestion_button.state(("disabled",))
            self.mapping_evidence.configure(text="")
            return
        self.track_choice.configure(state="readonly", values=("Unmapped", *(
            " · ".join(filter(None, (f"{index}. {track.position or '—'}", track.title or "Untitled",
                                     duration_text(track.duration_seconds))))
            for index, track in enumerate(tracks, 1)
        )))
        match = next((index for index, track in enumerate(tracks, 1) if track.track_id == track_id), 0)
        self.track_choice.current(match)
        suggestion = self.suggestions.get(file_id)
        self.suggestion_button.state(("!disabled" if suggestion is not None and suggestion.suggested_id is not None else "disabled",))
        self.mapping_evidence.configure(text=self._suggestion_text(suggestion))

    @staticmethod
    def _suggestion_text(suggestion: TrackSuggestion | None) -> str:
        if suggestion is None:
            return ""
        if suggestion.suggested_id is not None:
            candidate = next(item for item in suggestion.candidates if item.track.track_id == suggestion.suggested_id)
            position = f"{candidate.track.position} · " if candidate.track.position else ""
            return f"Suggested: {position}{candidate.track.title}\n{_track_evidence(candidate, suggestion.title_source)}"
        candidates = [item for item in suggestion.candidates if item.plausible] or list(suggestion.candidates)
        if len(candidates) == 1:
            candidate = candidates[0]
            return f"{suggestion.reason}\n{candidate.track.position or candidate.track.title} · {_track_evidence(candidate, suggestion.title_source)}"
        positions = ", ".join(item.track.position or item.track.title for item in candidates[:3])
        if len(candidates) > 3:
            positions += f" and {len(candidates) - 3} more"
        return f"{suggestion.reason}\nCandidates: {positions}" if positions else suggestion.reason

    def _map_file(self, _event: tk.Event) -> None:
        index = self.track_choice.current()
        selection = self.file_tree.selection()
        if self.busy or self._artwork_writing() or not selection or self.release is None or index < 0:
            return
        track_id = self.release.edition.tracks[index - 1].track_id if index else None
        self._set_mapping(selection[0], track_id)

    def _use_suggestion(self) -> None:
        selection = self.file_tree.selection()
        if not selection:
            return
        suggestion = self.suggestions.get(selection[0])
        if suggestion is not None and suggestion.suggested_id is not None:
            self._set_mapping(suggestion.file_id, suggestion.suggested_id)

    def _set_mapping(self, file_id: str, track_id: str | None) -> None:
        if (self.busy or self._artwork_writing() or self.local is None or not self.confirmed.get()
                or file_id not in self.local.selected_file_ids):
            return
        previous_track = self.mapping.get(file_id)
        if track_id is None:
            self.mapping.pop(file_id, None)
        else:
            if any(mapped == track_id for other, mapped in self.mapping.items() if other != file_id):
                self.status.set("That Discogs track is already mapped to another selected file.")
                self._sync_mapping()
                return
            self.mapping[file_id] = track_id
        if track_id != previous_track:
            self._forget_track_edits(file_id)
        self.status.set("Mapping updated. Review the new proposal before applying.")
        self._show_files()
        self._rebuild()

    def _url_changed(self, *_args: object) -> None:
        if self.release is not None:
            self.release = None
            self.mapping.clear()
            self._reset_edits()
            self._show_files()
        self._rebuild()

    def _search_editions(self) -> None:
        local = self.local
        if self.busy or self._artwork_writing() or self.needs_refresh or local is None or not self.confirmed.get():
            return
        if self.edition_search is not None and self.edition_search.window.winfo_exists():
            self.edition_search.window.lift()
            return

        def chosen(candidate: ReleaseCandidate, preview: DiscogsRelease | None) -> None:
            if self.local is not local or not self.confirmed.get() or self.busy or self._artwork_writing():
                self.status.set("The local review changed. Confirm the release grouping before choosing an edition.")
                return
            self.url.set(candidate.url)
            if preview is None:
                self._load_edition()
            else:
                self._accept_edition(preview)

        self.edition_search = EditionSearchWindow(self.root, local, chosen)

    def _load_edition(self) -> None:
        url = self.url.get().strip()
        if self.busy or self._artwork_writing() or self.local is None or not self.confirmed.get() or not url:
            return
        self.release = None
        self.mapping.clear()
        self._reset_edits()
        self._show_files()
        self._rebuild()

        self._start("Loading the Discogs edition…", lambda: load_release(url), self._accept_edition)

    def _accept_edition(self, release: DiscogsRelease) -> None:
        self.release = release
        self.status.set("Review the track suggestions or choose a track manually.")
        self._show_files()
        self._rebuild()

    def _rebuild(self) -> None:
        local, release = self.local, self.release
        if local is None or self.needs_refresh or not self.confirmed.get():
            self.edition_text.set("Refresh the release files before reviewing." if self.needs_refresh else
                                  "Confirm the file grouping to load an edition.")
            self.diff.show(None)
        elif release is None:
            self.edition_text.set("Find editions or load a specific Discogs release URL.")
            self.diff.show(None)
        else:
            edition = release.edition
            cues = [f"Discogs {edition.release_id} · {release.title} · {edition.media_type or 'Media unresolved'}"]
            if not edition.tracklist_complete:
                cues.append("Incomplete tracklist")
            clues = parse_folder_clues(local.root.name)
            if clues.media_type and edition.media_type and clues.media_type != edition.media_type:
                cues.append(f"Folder media: {clues.media_type}")
            if clues.artist and clues.album and clues.album.casefold() != release.title.strip().casefold():
                cues.append(f"Folder album: {clues.album}")
            self.edition_text.set("  |  ".join(cues))
            context = ReleaseContext(local.files, local.selected_file_ids, edition, self.mapping, membership_complete=True,
                                     manual_genres=self.manual_styles, manual_date=self.manual_date,
                                     manual_release_type=self.manual_release_type, manual_fields=self.manual_fields,
                                     manual_vinyl_positions=self.manual_vinyl_positions, genre_action=self.genre_action,
                                     skip_dates=self.skip_dates)
            try:
                self.diff.show(propose_metadata(context, self.policy))
            except ValueError as exc:
                self.diff.show(None)
                self.status.set(str(exc))
        self._controls()

    def _edit_field(self, event: tk.Event) -> None:
        if self.diff.tree.identify_column(event.x) == "#1":
            return
        self._edit_selected(self.diff.rows.get(self.diff.tree.identify_row(event.y)))

    def _reset_edits(self) -> None:
        self.manual_date = self.manual_styles = self.manual_release_type = self.genre_action = None
        self.skip_dates = False
        self.manual_fields.clear()
        self.manual_vinyl_positions.clear()

    def _forget_track_edits(self, file_id: str) -> None:
        self.manual_fields = {key: edit for key, edit in self.manual_fields.items() if key[0] != file_id}
        self.manual_vinyl_positions.pop(file_id, None)

    def _selected_decision(self) -> FieldDecision | None:
        selection = self.diff.tree.selection()
        return self.diff.rows.get(selection[0]) if selection else None

    def _editable(self, decision: FieldDecision) -> bool:
        if decision.field in ("%DATE%", "%ORIGINAL RELEASE DATE%", "%GENRE%", "%RELEASETYPE%"):
            return True
        return decision.file_id in self.mapping and (
            decision.field in EDITABLE_TEXT_FIELDS or decision.field in ("%VINYLSIDE%", "%VINYLTRACKNUMBER%")
        )

    def _edit_selected(self, decision: FieldDecision | None = None) -> None:
        decision = decision or self._selected_decision()
        if (decision is None or not self._editable(decision) or self.busy or self._artwork_writing()
                or self.needs_refresh or not self.confirmed.get() or self.release is None):
            return
        if decision.field in ("%DATE%", "%ORIGINAL RELEASE DATE%"):
            self._edit_date()
        elif decision.field == "%GENRE%":
            self._edit_styles()
        elif decision.field == "%RELEASETYPE%":
            self._edit_release_type()
        elif decision.field in ("%VINYLSIDE%", "%VINYLTRACKNUMBER%"):
            result = self._edit("Vinyl position", (("Side or position, such as A or B2 (blank uses Discogs)",
                                                    self.manual_vinyl_positions.get(decision.file_id, "")),))
            if result is not None:
                value = result[0]
                if value:
                    self.manual_vinyl_positions[decision.file_id] = value
                else:
                    self.manual_vinyl_positions.pop(decision.file_id, None)
                self._rebuild()
        else:
            self._edit_track_field(decision)

    def _edit_track_field(self, decision: FieldDecision) -> None:
        key = decision.file_id, decision.field
        edit = self.manual_fields.get(key)
        actions: dict[str, Literal["set", "delete", "skip"]] = {
            "Set reviewed value": "set", "Keep existing value": "skip",
        }
        if decision.field not in ("%ARTIST%", "%TITLE%", "%ALBUM%"):
            actions["Remove field"] = "delete"
        automatic = "Use edition evidence"
        current = next((label for label, action in actions.items() if edit is not None and edit.action == action),
                       "Set reviewed value")
        values = edit.values if edit is not None else decision.proposed_values or decision.existing_values or ()
        label = "Value (separate multiple values with ' | ')" if decision.field in MULTIVALUE_FIELDS else "Value"
        result = self._edit(decision.field.strip("%"), ((decision.file_id, current), (label, " | ".join(values))),
                            choices=(*actions, automatic))
        if result is not None:
            mode, value = result
            if mode == automatic:
                self.manual_fields.pop(key, None)
            else:
                action = actions[mode]
                values = tuple(value.split(" | ")) if decision.field in MULTIVALUE_FIELDS else (value,)
                self.manual_fields[key] = ManualField(action, values if action == "set" else ())
            self.status.set("Field updated. Review the new proposal before applying.")
            self._rebuild()

    def _edit_date(self) -> None:
        if self.busy or self._artwork_writing() or self.release is None or not self.confirmed.get():
            return
        date = self.manual_date
        automatic, change, clear, keep = ("Use edition evidence", "Set date or year", "Set year and remove exact date",
                                           "Keep existing dates")
        mode = keep if self.skip_dates else automatic if date is None else clear if date.clear_exact_date else change
        result = self._edit("Release date", (("Action for the whole release", mode), ("Release date or year", date.value if date else "")),
                            choices=(automatic, change, clear, keep))
        if result is not None:
            mode, value = result
            if mode in (change, clear) and not value:
                self.status.set("Enter a release date or year.")
                return
            self.skip_dates = mode == keep
            self.manual_date = ManualDate(value, mode == clear) if mode in (change, clear) else None
            self.status.set("Date updated. Review the new proposal before applying.")
            self._rebuild()

    def _edit_styles(self) -> None:
        if self.busy or self._artwork_writing() or self.release is None or not self.confirmed.get():
            return
        styles = tuple(dict.fromkeys(style for source in self.release.edition.genre_sources or () for style in source.styles))
        automatic, change, delete, keep = "Use edition evidence", "Set selected styles", "Remove genres", "Keep existing genres"
        mode = keep if self.genre_action == "skip" else delete if self.genre_action == "delete" else change if self.manual_styles else automatic
        result = self._edit("Release styles", (("Action for the whole release", mode),
            (f"Discogs styles: {', '.join(styles) or 'None supplied'}\nAccepted vocabulary (optional, comma separated; blank accepts Discogs styles)", ", ".join(sorted(self.policy.accepted_styles))),
            ("Selected styles (comma separated)", ", ".join(self.manual_styles or ())),
        ), choices=(automatic, change, delete, keep))
        if result is not None:
            mode, vocabulary, chosen = result
            self.policy = replace(self.policy, accepted_styles=frozenset(style.strip() for style in vocabulary.split(",") if style.strip()))
            self.manual_styles = tuple(style.strip() for style in chosen.split(",") if style.strip()) if mode == change else None
            self.genre_action = "delete" if mode == delete else "skip" if mode == keep else None
            self.status.set("Styles updated. Review the new proposal before applying.")
            self._rebuild()

    def _edit_release_type(self) -> None:
        if self.busy or self._artwork_writing() or self.release is None or not self.confirmed.get():
            return
        automatic = "Use edition evidence"
        current = self.manual_release_type or automatic
        result = self._edit("Release type", (("Type for the selected edition", current),),
                            choices=(automatic, *VALID_RELEASE_TYPES))
        if result is not None:
            (value,) = result
            self.manual_release_type = None if value == automatic else value
            self.status.set("Release type updated. Review the new proposal before applying.")
            self._rebuild()

    def _edit(self, title: str, fields: tuple[tuple[str, str], ...],
              *, choices: tuple[str, ...] | None = None) -> tuple[str, ...] | None:
        dialog = tk.Toplevel(self.root, background=BACKGROUND)
        dialog.title(title)
        dialog.transient(self.root)
        body = ttk.Frame(dialog, padding=16)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        entries: list[ttk.Entry] = []
        for index, (label, value) in enumerate(fields):
            ttk.Label(body, text=label, wraplength=420).pack(anchor="w")
            if index == 0 and choices is not None:
                entry = ttk.Combobox(body, state="readonly", values=choices, width=38)
                entry.set(value)
            else:
                entry = ttk.Entry(body, width=57)
                entry.insert(0, value)
            entry.pack(fill="x", pady=(4, 10))
            entries.append(entry)
        actions = ttk.Frame(body)
        actions.pack(fill="x", pady=(10, 0))
        result = None

        def accept() -> None:
            nonlocal result
            result = tuple(entry.get().strip() for entry in entries)
            dialog.destroy()

        ttk.Button(actions, text="Update proposal", command=accept).pack(side="right")
        ttk.Button(actions, text="Cancel", command=dialog.destroy).pack(side="right", padx=(0, 6))
        dialog.bind("<Return>", lambda _event: accept())
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.wait_visibility()
        dialog.grab_set()
        entries[0].focus_set()
        dialog.wait_window()
        return result

    def _apply(self) -> None:
        local, proposal, approval = self.local, self.diff.proposal, self.diff.approval
        if (self.busy or self._artwork_writing() or not self.confirmed.get()
                or local is None or proposal is None or approval is None):
            return
        approved = approval.selected()
        if not approved:
            return
        files = len({decision.file_id for decision in approved})
        if not messagebox.askyesno("Apply approved metadata", f"Write {len(approved)} approved field changes to {files} FLAC file(s)?",
                                   default="no", parent=self.root):
            return
        self.diff.pick_all(False)
        self._start("Verifying and applying approved metadata…", lambda: apply_metadata(local, proposal, approved),
                    self._after_apply, writing=True)

    def _after_apply(self, result: ApplyResult) -> None:
        counts = Counter(field.status for field in result.fields)
        text = [f"{counts['changed']} changed · {counts['failed']} failed · {counts['skipped']} skipped", ""]
        for field in result.fields:
            text.append(f"{field.file_id} · {field.field} · {field.status.title()}\n  {field.reason}")
        if result.inconsistent_fields:
            text.extend(("", "Inconsistent fields: " + ", ".join(result.inconsistent_fields)))
        text.extend(result.warnings)
        self._report("Metadata results", "\n".join(text))
        self._refresh()

    def _report(self, title: str, body: str, *, action: tuple[str, Callable[[], None]] | None = None) -> None:
        popup = tk.Toplevel(self.root, background=BACKGROUND)
        popup.title(title)
        popup.transient(self.root)
        popup.geometry("680x420")
        frame = ttk.Frame(popup, padding=12)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        details = tk.Text(frame, wrap="word", font=("Segoe UI", 10), background=INPUT, foreground=TEXT,
                          borderwidth=0, padx=10, pady=8)
        details.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=details.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        details.configure(yscrollcommand=scroll.set)
        self._fill_text(details, body)
        ttk.Button(frame, text="Close", command=popup.destroy).grid(row=1, column=0, sticky="e", pady=(8, 0))
        if action is not None:
            label, callback = action

            def invoke() -> None:
                popup.destroy()
                callback()

            ttk.Button(frame, text=label, command=invoke).grid(row=1, column=0, sticky="w", pady=(8, 0))
        popup.bind("<Escape>", lambda _event: popup.destroy())


def run_review(paths: list[Path], release_folder: Path | None, discogs_url: str, accepted_styles: frozenset[str]) -> int:
    root = tk.Tk()
    app = ReviewWindow(root, discogs_url, accepted_styles)
    if paths:
        app.open_paths(paths, release_folder)
    root.mainloop()
    return 0
