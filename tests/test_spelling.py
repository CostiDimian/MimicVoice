"""The dictionaries are real here: what matters is that correct text stays unmarked."""
import pytest

from mimicvoice.spelling import corrections, typos


def marked(text, language):
    raw = text.encode("utf-16-le")
    return [raw[2 * a:2 * b].decode("utf-16-le") for a, b in typos(text, language)]


@pytest.mark.parametrize("text", [
    "Bună ziua! Astăzi vorbim despre învățământ. Ție îți place să mănânci brânză?",
    "Dă-mi-o! Nu-i așa? Într-adevăr, m-am gândit s-o iau, dar n-a ajuns. Las-o baltă, uită-te.",
    "Ştiu că ţie îţi place.",  # old cedilla letters
    "Copiii se joacă în grădină, iar bunica le pregătește plăcinte cu mere.",
    "Ieri Andreea și Ionuț au mers la Xyzești cu d-na Popescu.",  # names
    "Al 5-lea copil [pauză 0.5] www.sitte.ro MIPE",
])
def test_correct_romanian(text):
    assert marked(text, "ro") == []


def test_romanian_typos():
    assert marked("😀 Astazi mergm la scoala, mergm!", "ro") == ["Astazi", "mergm", "scoala", "mergm"]
    assert corrections("Astazi", "ro")[0] == "Astăzi"
    assert corrections("scoala", "ro")[0] == "școala"


def test_english():
    assert marked("It’s my favourite colour, I realised. Don't analyse the skilful theatre [pause 0.5].", "en") == []
    assert marked("Teh hous is definately", "en") == ["Teh", "hous", "definately"]


def test_other_languages():
    assert typos("xqzt", "fr") == [] and corrections("xqzt", "../ro") == []
