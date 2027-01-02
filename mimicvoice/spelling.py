"""Offline spelling check, for the languages that have a dictionary in dictionaries/."""
import re
import threading
import unicodedata
from functools import lru_cache
from itertools import islice
from pathlib import Path

from .text import normalize

FOLDER = Path(__file__).parent / "dictionaries"
LANGUAGES = {path.stem for path in FOLDER.glob("*.dic")}
_lock = threading.Lock()

_LETTER = r"[^\W\d_][\u0300-\u036f]*"
_WORD = re.compile(rf"(?:{_LETTER})+(?:['’\-‑](?:{_LETTER})+)*")
# Links, addresses, file names, [pause] marks and anything with a digit are not words to check.
_SKIP = re.compile(r"\[[^\]\n]*\]|\S*(?:://|@|\w\.\w|\d)\S*")
_INSIDE = re.compile(r"[\w,;][ \t\"'„“”«»‘’()\[\]–—-]*$")  # before a word that does not start a sentence

# The English dictionary is American; British spellings are not typos.
_BRITISH = [(r"our", "or"), (r"is(?=e|ing|ation|able)", "iz"), (r"ys(?=e|ing)", "yz"), (r"re(?=s?$)", "er"), (r"red$", "ered"),
            (r"ll(?=ed|ing|er)", "l"), (r"ogue", "og"), (r"ence(?=s?$)", "ense"), (r"ae|oe", "e"), (r"l(?=ful|ment)", "ll"), (r"l(?=s?$)", "ll"),
            (r"mme(?=s?$)", "m"), (r"grey", "gray")]


@lru_cache(maxsize=1)  # Romanian needs about 110 MB, so only the language in use is kept
def _load(language):
    from spylls.hunspell import Dictionary
    return Dictionary.from_files(str(FOLDER / language))


def _dictionary(language):
    """The dictionary, or None. The first use takes up to 10 seconds."""
    if language not in LANGUAGES:
        return None
    with _lock:
        try:
            return _load(language)
        except ImportError:  # updated without running the installer again
            return None


def _clean(word, language):
    return normalize(word, language).replace("’", "'").replace("‑", "-")


def _known(dictionary, word, language):
    if dictionary.lookup(word):
        return True
    return language == "en" and any(
        new != word and dictionary.lookup(new) for new in (re.sub(old, us, word) for old, us in _BRITISH))


def typos(text, language, ignore=()):
    """[start, end] of each misspelled word, counted as JavaScript does (UTF-16)."""
    dictionary = _dictionary(language)
    if not dictionary:
        return []
    ignore = {_clean(w, language).lower() for w in ignore}
    skip = [m.span() for m in _SKIP.finditer(text)]
    found, checked = [], {}
    for match in _WORD.finditer(text):
        start, end = match.span()
        if any(a < end and start < b for a, b in skip):
            continue
        word = _clean(match.group(), language)
        # Short forms in capitals, and names: a capital inside a sentence.
        if len(word) == 1 or word.isupper() or word.lower() in ignore:
            continue
        if word[0].isupper() and _INSIDE.search(text[max(0, start - 20):start]):
            continue
        if word not in checked:
            checked[word] = _known(dictionary, word, language)
        if not checked[word]:
            units = len(text[:start].encode("utf-16-le")) // 2
            found.append([units, units + len(text[start:end].encode("utf-16-le")) // 2])
    return found


def corrections(word, language, count=4):
    """The likeliest correct words; those that differ only in accents come first."""
    dictionary = _dictionary(language)
    if not dictionary:
        return []

    def plain(s):
        return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))

    word = _clean(word, language)
    found = list(dict.fromkeys(islice(dictionary.suggest(word.lower() if word.istitle() else word), 12)))
    if word[:1].isupper():
        found = [s[:1].upper() + s[1:] for s in found]
    return sorted(found, key=lambda s: (plain(s) != plain(word), " " in s))[:count]
