"""Extract search clues from a release folder name."""

from dataclasses import dataclass
import re


_YEAR_PATTERN = re.compile(r"[1-9][0-9]{3}")
_AUDIO_FORMAT_PART = r"(?:flac|wav|aiff|alac|mp3|320(?:kbps)?|v0|(?:16|24)bit|16-44|24-(?:48|96|192))"
_AUDIO_FORMAT_ONLY = re.compile(_AUDIO_FORMAT_PART, flags=re.IGNORECASE)
_TRAILING_AUDIO_FORMAT = re.compile(rf"(?:\s+|[-/]){_AUDIO_FORMAT_PART}$", flags=re.IGNORECASE)
_MEDIA_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"(?:web|digital)", flags=re.IGNORECASE), "WEB"),
    (re.compile(r"(?:(?:[1-9]\d*x?)?cd|cds|cdm|cd-?r|cdda|sacd|mcd)", flags=re.IGNORECASE), "CD"),
    (re.compile(r"(?:(?:[1-9]\d*x?)?vinyl|(?:[1-9]\d*x?)?(?:7|10|12)\"|12in(?:ch)?|vls)", flags=re.IGNORECASE), "Vinyl"),
    (re.compile(r"(?:[1-9]\d*x?)?lp", flags=re.IGNORECASE), "LP"),
    (re.compile(r"(?:(?:[1-9]\d*x?)?dvd|dvd-?a)", flags=re.IGNORECASE), "DVD"),
)
_CATALOG_SHAPE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._\-/ ]*")
_NON_CATALOG_WORD = re.compile(
    r"\b(?:part|pt|vol|volume|chapter|ep|episode|disc|disk|cd|dvd|lp|side|track|"
    r"mix|remix|remixes|edit|version|dub|rework|remaster(?:ed)?|reissue|repress|"
    r"edition|deluxe|anniversary|bonus|promo|single|album|sampler|compilation|"
    r"live|radio|show|kbps|bit|flac|mp3|wav|web|vinyl)\b",
    flags=re.IGNORECASE,
)


@dataclass(frozen=True)
class FolderClues:
    catalog: str | None
    artist: str | None
    album: str | None
    year: str | None
    media_type: str | None


def _parse_media_token(token: str) -> str | None:
    base = token.strip()
    while True:
        trimmed = _TRAILING_AUDIO_FORMAT.sub("", base).strip()
        if trimmed == base or not trimmed:
            break
        base = trimmed
    for pattern, media_type in _MEDIA_PATTERNS:
        if pattern.fullmatch(base):
            return media_type
    return None


def _looks_like_catalog(token: str) -> bool:
    cleaned = token.strip()
    if (
        not cleaned
        or len(cleaned) > 24
        or not 1 <= len(cleaned.split()) <= 3
        or not _CATALOG_SHAPE.fullmatch(cleaned)
    ):
        return False
    if not (re.search(r"[A-Za-z]", cleaned) and re.search(r"[0-9]", cleaned)):
        return False
    if _parse_media_token(cleaned) is not None or _AUDIO_FORMAT_ONLY.fullmatch(cleaned):
        return False
    return _NON_CATALOG_WORD.search(cleaned) is None


def parse_folder_clues(folder_name: str) -> FolderClues:
    name = folder_name.strip()
    catalog: str | None = None
    year: str | None = None
    media_type: str | None = None

    leading_match = re.match(r"^(?:\[([^\[\]]+)\]|(\([^()]+\)))\s+", name)
    if leading_match:
        bracketed = leading_match[1] is not None
        token = (leading_match[1] if bracketed else leading_match[2][1:-1]).strip()
        if bracketed:
            if _YEAR_PATTERN.fullmatch(token):
                year = token
            elif (parsed_media := _parse_media_token(token)) is not None:
                media_type = parsed_media
            elif not _AUDIO_FORMAT_ONLY.fullmatch(token):
                catalog = token or None
            name = name[leading_match.end():]
        elif _YEAR_PATTERN.fullmatch(token):
            year = token
            name = name[leading_match.end():]
        elif _looks_like_catalog(token):
            catalog = token
            name = name[leading_match.end():]

    while True:
        delimited = re.search(r"\s+(?:\(([^()]+)\)|\[([^\[\]]+)\])$", name)
        if delimited:
            token = (delimited[1] if delimited[1] is not None else delimited[2]).strip()
            if year is None and _YEAR_PATTERN.fullmatch(token):
                year = token
                name = name[:delimited.start()]
                continue
            if media_type is None and (parsed_media := _parse_media_token(token)) is not None:
                media_type = parsed_media
                name = name[:delimited.start()]
                continue
            if _AUDIO_FORMAT_ONLY.fullmatch(token):
                name = name[:delimited.start()]
                continue
            if catalog is None and _looks_like_catalog(token):
                catalog = token
                name = name[:delimited.start()]
                continue
            break

        bare = re.search(r"\s+([^\s()\[\]]+)$", name)
        if not bare:
            break
        token = bare[1].strip()
        if media_type is None and (parsed_media := _parse_media_token(token)) is not None:
            media_type = parsed_media
            name = name[:bare.start()]
            continue
        if _AUDIO_FORMAT_ONLY.fullmatch(token):
            name = name[:bare.start()]
            continue
        break

    artist, separator, album = name.partition(" - ")
    if not separator:
        return FolderClues(catalog, None, name.strip() or None, year, media_type)
    return FolderClues(catalog, artist.strip() or None, album.strip() or None, year, media_type)
