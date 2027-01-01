import unicodedata

from mimicvoice.text import apply_pronunciations, normalize, parse, split_sentences, suggest_diacritics


def test_normalize_cedilla_and_decomposed():
    assert normalize("ţŢşŞ") == "țȚșȘ"
    assert normalize("t\u0327 s\u0326 a\u0306 a\u0302 i\u0302 S\u0327") == "ț ș ă â î Ș"
    assert normalize("şi ţară", language="tr") == "şi ţară"
    assert normalize("s\u00ad\u0326i") == "și"


def test_normalize_spaces():
    assert normalize("a\u00a0 \t b\u200bc\u00ad\r\nd\n\ne") == "a bc\nd\n\ne"
    assert normalize("") == ""


def test_normalize_idempotent():
    for text in ["  ţ\u200b\u00a0\u00a0s\u0327 \r x ", "Ție îți place.", "a\u200b\u0306"]:
        for language in ("ro", "en"):
            once = normalize(text, language)
            assert normalize(once, language) == once


def test_suggest_common():
    assert suggest_diacritics("si in inca cand atat") == "și în încă când atât"
    assert suggest_diacritics("Imi, iti: multumesc!") == "Îmi, îți: mulțumesc!"
    assert suggest_diacritics("Buna ziua, astazi branza") == "Bună ziua, astăzi brânză"
    assert suggest_diacritics("SOTIE romania") == "SOȚIE România"
    assert suggest_diacritics("o informatiune") == "o informațiune"
    assert suggest_diacritics("Tie iti place sa mananci telina si branza in fata casei?") == (
        "Ție îți place să mănânci țelină și brânză în fața casei?")


def test_suggest_leaves_ambiguous():
    for text in ["", "fata din tara mea", "casa sa nu e mare", "mama sa", "o tie", "a doua oara",
                 "un as", "vacanta masina strada mana saptamana", "o chestiune", "are o pana", "Ea e buna", "Și în țară", "check-in",
                 "Capitolul II", "vezi www.si.ro sau si@in.ro", "[laughter]"]:
        assert suggest_diacritics(text) is None, text


def test_suggest_context_and_hyphens():
    assert suggest_diacritics("vreau sa merg") == "vreau să merg"
    assert suggest_diacritics("ca sa nu") == "ca să nu"
    assert suggest_diacritics("as vrea doua, pana la noapte") == "aș vrea două, până la noapte"
    assert suggest_diacritics("tie iti spun") == "ție îți spun"
    assert suggest_diacritics("Sa-l vezi intr-o zi, ti-am zis") == "Să-l vezi într-o zi, ți-am zis"
    assert suggest_diacritics("Noapte buna") == "Noapte bună"


def test_split_basic():
    assert split_sentences("") == []
    assert split_sentences("...") == []
    assert split_sentences("Unu doi trei. Patru cinci șase! Șapte opt nouă? Zece la final…") == [
        "Unu doi trei.", "Patru cinci șase!", "Șapte opt nouă?", "Zece la final…"]
    assert split_sentences("prima linie aici\na doua linie aici") == ["prima linie aici", "a doua linie aici"]
    assert split_sentences("salut ce faci. eu sunt bine.") == ["salut ce faci.", "eu sunt bine."]


def test_split_not_inside():
    for text in ["Dl. Pop și d-na Ana stau pe str. Lungă nr. 3 azi.",
                 "Mr. and Mrs. Smith like fruit, e.g. ripe apples.",
                 "Pi este 3.14 și ora 12.30 e bună.", "Cartea lui I. L. Caragiale e bună.",
                 "Am mere, pere, etc. și alte fructe.", "Ion, Ana ș.a. au venit aici.",
                 "Eu cred că... nu mai știu.", "„Ce mai faci?” a întrebat el.", "1. Cumpără pâine de azi."]:
        assert split_sentences(text) == [text], text


def test_split_closers_and_final_abbreviations():
    assert split_sentences("El a zis: „Vin mâine seară.” Apoi a plecat.") == [
        "El a zis: „Vin mâine seară.”", "Apoi a plecat."]
    assert split_sentences("(Era deja foarte târziu.) Am plecat acasă.") == [
        "(Era deja foarte târziu.)", "Am plecat acasă."]
    assert len(split_sentences("Avem mere, pere etc. Apoi mergem acasă.")) == 2


def test_split_merges_short_and_loses_nothing():
    assert split_sentences("Da. Mergem acum acasă. Bine.") == ["Da. Mergem acum acasă. Bine."]
    assert split_sentences("Salut!") == ["Salut!"]
    text = 'Da. „Nu!” zise el...  Dr. X a venit.\n\n Ok? «Sigur.» Gata'
    assert " ".join(split_sentences(text)).split() == text.split()


def test_parse_pauses():
    assert parse("Da. [pause] Nu.") == [("say", "Da."), ("pause", 0.5), ("say", "Nu.")]
    assert [v for _, v in parse("[pause 1.5][pauză 1,5][PAUZA 2s][pause 0][pause 99]")] == [1.5, 1.5, 2.0, 0.1, 5.0]
    assert parse("[pauza\u0306 1]") == [("pause", 1.0)]
    assert parse("Ha [laughter] ha ha.") == [("say", "Ha [laughter] ha ha.")]
    assert parse("") == []
    assert parse("Unu doi trei. Patru cinci șase.") == [("say", "Unu doi trei."), ("say", "Patru cinci șase.")]


def rules(**pairs):
    return [{"word": w, "say": s} for w, s in pairs.items()]


def test_pronunciations():
    assert apply_pronunciations("", rules(a="b")) == ""
    assert apply_pronunciations("abc", []) == "abc"
    assert apply_pronunciations("Ana are anale, ANA!", rules(ana="Anna")) == "Anna are anale, Anna!"
    assert apply_pronunciations("a b", rules(a="b", b="c")) == "b c"
    assert apply_pronunciations("New  York and York", rules(york="Iorc", **{"new york": "Niu Iorc"})) == \
        "Niu Iorc and Iorc"
    assert apply_pronunciations("Site-ul meu", rules(site="sait")) == "Sait-ul meu"
    assert apply_pronunciations("Știu C++, nu C. wi-fi", [
        {"word": "c++", "say": "ce plus plus"}, {"word": "Wi-Fi", "say": "uai fai"}]) == \
        "Știu Ce plus plus, nu C. uai fai"
    assert apply_pronunciations("Țară, țarăși", [{"word": unicodedata.normalize("NFD", "țară"), "say": "x"}]) == \
        "X, țarăși"


def test_the_sample_sentence_without_diacritics():
    typed = "Tie iti place sa mananci telina si branza in fata casei?"
    assert suggest_diacritics(typed) == "Ție îți place să mănânci țelină și brânză în fața casei?"
    assert suggest_diacritics("fata casei") is None
