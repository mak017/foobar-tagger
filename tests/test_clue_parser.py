import unittest

from core.clue_parser import FolderClues, parse_folder_clues


class ClueParserTests(unittest.TestCase):
    def test_parses_trailing_catalog_and_media_before_year(self):
        cases = (
            (
                "Sander van Doorn - Koko (The Remixes) (DOORN068) WEB (2011)",
                FolderClues("DOORN068", "Sander van Doorn", "Koko (The Remixes)", "2011", "WEB"),
            ),
            (
                "[FSM005] Jason van Wyk & Audien - Someday (2011) WEB",
                FolderClues("FSM005", "Jason van Wyk & Audien", "Someday", "2011", "WEB"),
            ),
            (
                "[FSM005] Jason van Wyk & Audien - Someday (2011) Vinyl",
                FolderClues("FSM005", "Jason van Wyk & Audien", "Someday", "2011", "Vinyl"),
            ),
            (
                "Artist - Album (2011) [CAT-01] [WEB]",
                FolderClues("CAT-01", "Artist", "Album", "2011", "WEB"),
            ),
            (
                "Artist - Album [2CD] (2015) [ANJCD050]",
                FolderClues("ANJCD050", "Artist", "Album", "2015", "CD"),
            ),
            (
                "Artist - Album (CAT001) WEB FLAC (2011)",
                FolderClues("CAT001", "Artist", "Album", "2011", "WEB"),
            ),
            (
                'Artist - Album (SG-01) 12" (2010)',
                FolderClues("SG-01", "Artist", "Album", "2010", "Vinyl"),
            ),
            (
                "Artist - Album (CD) (2018)",
                FolderClues(None, "Artist", "Album", "2018", "CD"),
            ),
            (
                "(DOORN068) Sander van Doorn - Koko (2011) WEB",
                FolderClues("DOORN068", "Sander van Doorn", "Koko", "2011", "WEB"),
            ),
            (
                "[2011] Sander van Doorn - Koko [WEB FLAC]",
                FolderClues(None, "Sander van Doorn", "Koko", "2011", "WEB"),
            ),
        )
        for folder_name, expected in cases:
            with self.subTest(folder_name=folder_name):
                self.assertEqual(parse_folder_clues(folder_name), expected)

    def test_preserves_non_catalog_subtitles_in_album_title(self):
        for subtitle in (
            "(The Remixes)",
            "(Original Mix)",
            "(Part 2)",
            "(Vol. 3)",
            "(2020 Remaster)",
            "(10th Anniversary)",
            "(2011 Mix)",
        ):
            folder_name = f"Artist - Track {subtitle} (2020) WEB"
            with self.subTest(subtitle=subtitle):
                self.assertEqual(
                    parse_folder_clues(folder_name),
                    FolderClues(None, "Artist", f"Track {subtitle}", "2020", "WEB"),
                )

    def test_does_not_treat_mismatched_delimiters_as_trailing_token(self):
        self.assertEqual(
            parse_folder_clues("Artist - Album (DOORN068]"),
            FolderClues(None, "Artist", "Album (DOORN068]", None, None),
        )


if __name__ == "__main__":
    unittest.main()
