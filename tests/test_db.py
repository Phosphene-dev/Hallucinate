"""The library database's text folding (searching and sorting ignore case and accents)."""
import string
import unicodedata

from hallucinate.core import genres
from hallucinate.core.db import fold


def test_folding_plain_text_quickly_gives_the_same_as_the_full_way():
    def slow(s):
        s = unicodedata.normalize("NFKD", (s or "").casefold())
        return "".join(c for c in s if not unicodedata.combining(c))

    samples = [string.printable, "AC/DC", "The Beatles", "Sigur Ros", "", None, "MiXeD 123 _-!?"]
    samples += [chr(c) * 3 for c in range(128)]
    for s in samples:
        assert fold(s) == slow(s) == genres.fold(s), repr(s)
    assert fold("Sigur Rós") == "sigur ros" and fold("Straße") == "strasse" and genres.fold("Björk") == "bjork"
