"""Text handling before speech: Romanian letters, sentences, pauses and pronunciations."""
import re
import unicodedata

_INVISIBLE = dict.fromkeys(map(ord, "\u00ad\u200b\u200c\u200d\u2060\ufeff"))
_CEDILLA = str.maketrans("ţŢşŞ", "țȚșȘ")


def normalize(text, language="ro"):
    """Composed letters, plain spaces and, for Romanian, comma-below ș and ț."""
    text = unicodedata.normalize("NFC", text.translate(_INVISIBLE))
    if language.lower().startswith("ro"):
        text = text.translate(_CEDILLA)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"[^\S\n]+", " ", text)


# Only words whose spelling without diacritics is not another Romanian word.
_WORDS = """
și în îmi îți își îl îi mă că_ci încă încât încotro înainte înapoi înăuntru însă însuși întâi întotdeauna
între într întreb întrebare întrebări început începe începem încerc încercăm înțeleg înțelegi înțelege
înțeles învăț înveți învățat înseamnă întâlnire întâlnit întâmplat întâmplă întârziat întors
încredere încheiat îndrăznesc înălțime închis închide
când cât câte câți câtva câțiva câteva cândva câteodată atât atâția atâtea oricând oricât
până_ci după fără către deși totuși așa așadar așijderea aș_ci
astăzi mâine poimâine aseară diseară niciodată întruna deodată imediat devreme târziu
mulțumesc mulțumim mulțumită scuzați poftiți
ești sunteți ați aveți puteți vreți faceți mergeți veniți știți doriți spuneți vedeți dați luați
știu știi știe știm știut poți toți toată mulți puțin puțini puține câștig câștigat
fiți fiți-mi aibă aibă-n făcând făcut făcut-o mănânc mănânci mănâncă mâncat mâncare mâncăm
aștept așteaptă așteptăm aștepta-mă vorbește vorbești gândesc gândești gândit găsesc găsești găsit
plătesc răspund răspunde răspuns rămân rămâi rămâne rămas văd văzut vândut
brânză pâine câine câini mâini mâinile sănătate sănătos fericiți drăguț
soție soția soțul soț soților părinți părinții tătic
băiat băieți băiatul fetițe bărbat bărbați bărbatul
țelină ție_ci țara_ci roșii cartofi_ci usturoi prăjituri
mașini străzi școală școli școala_ci bucătărie bucătăria
ușă_ci ușor greșit greșeli obișnuit
săptămâni săptămânii sâmbăta_ci duminică_ci marți miercuri_ci
dimineața_ci
român români românesc românească românește România București Brașov Iași Timișoara Constanța
frumoși frumusețe răcoare călduros friguros ninsoare_ci
lucrează lucrăm lucrând călătorie călătoria călătorii vacanțe
pământ cuvânt cuvinte_ci sfârșit sfârșitul gând gânduri rând rânduri vânt
mâncăruri fierbinți
întreg întregi împreună împotriva împrejur împlinit îmbrățișez îmbrățișare
îndată îndeajuns îngrijit înnorat însorit întuneric învățământ
țânțar țipăt țesut ținut ținem ține-mă
șapte șase șaisprezece șaptesprezece șaizeci șaptezeci cincizeci treizeci patruzeci
două_ci douăzeci nouăzeci optsprezece nouăsprezece
"""
_PLAIN = str.maketrans("ăâîșțĂÂÎȘȚ", "aaistAAIST")
# A "_ci" mark means the word depends on context and is left out of the plain lookup.
_KNOWN = {w.translate(_PLAIN).lower(): w for w in _WORDS.split()
          if not w.endswith("_ci") and w.translate(_PLAIN) != w}
# Also definite forms ("brânza"), but the bare noun is the usual meaning.
_KNOWN.update(branza="brânză", telina="țelină")

# After "sa", these show the conjunction "să" rather than the possessive.
_AFTER_SA = set("""nu ma mă te se ne va vă imi îmi iti îți ii îi il îl isi își mai fie fii fiu fim fiti fiți
aiba aibă am ai avem aveti aveți fac faci facem faceti faceți merg mergi mergem mearga meargă vin vii
vina vină vad văd vezi vedem stii știi stiu știu poti poți pot putem spun spui iau iei dau dai
mananc mănânc mananci mănânci manance mănânce manancam mâncăm mâncam ajung ajungi plec pleci stau stai""".split())
_BEFORE_AS = set("vrea dori putea fi avea merge face veni zice spune lua da sta".split())
_BEFORE_PANA = set("la acum cand când in în maine mâine atunci si și nu dupa după diseara diseară".split())
_GREETINGS = {("buna", "ziua"), ("buna", "seara"), ("buna", "dimineata"), ("buna", "dimineața")}

_WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")


def _suggest_word(word, before, after):
    """The corrected lower-case (or proper noun) form of a plain word, or None."""
    if word == "sa":
        # "mama sa", "casa sa" are possessives: they follow a word ending in -a.
        possessive = before.endswith("a") and before not in ("ca", "vrea", "putea", "voia", "trebuia")
        return "să" if after in _AFTER_SA and not possessive else None
    if word == "as":
        return "aș" if after in _BEFORE_AS else None
    if word == "pana":
        return "până" if after in _BEFORE_PANA else None
    if word == "tie":
        return "ție" if after in ("iti", "îți") else None
    if word == "fata":
        # "în fața casei" (in front of) takes a genitive next; "în fata" (the girl) hardly ever does.
        return "fața" if before in ("in", "în", "din") and re.search(r"(ei|ii|lui|lor)$", after) else None
    if word == "doua":
        return None if before == "a" else "două"
    if word == "buna":
        return "bună" if (word, after) in _GREETINGS or before == "noapte" else None
    if word == "dimineata":
        return "dimineața" if before in ("buna", "bună") else None
    if word in _KNOWN:
        return _KNOWN[word]
    # -țiune, but not "chestiune" or "gestiune".
    fixed = re.sub(r"(?<=[^s])tiun(?=(e|ea|i|ii|ile|ilor)$)", "țiun", word)
    return fixed if fixed != word else None


def _fix_compound(token, before, after):
    """Correct a word or each part of a hyphenated one, keeping the capitals."""
    parts = token.split("-")
    out = []
    for i, part in enumerate(parts):
        low = part.lower()
        if set(low) & set("ăâîșțşţ") or (low == "ii" and part.isupper()) or (i and low == "in"):
            new = None
        elif len(parts) > 1 and i == 0 and low in ("sa", "ti"):
            new = {"sa": "să", "ti": "ți"}[low]
        else:
            new = _suggest_word(low, before if i == 0 else parts[i - 1].lower(),
                                after if i == len(parts) - 1 else parts[i + 1].lower())
        if new is None:
            out.append(part)
        elif len(part) > 1 and part.isupper():
            out.append(new.upper())
        elif part[0].isupper():
            out.append(new[0].upper() + new[1:])
        else:
            out.append(new)
    return "-".join(out)


def suggest_diacritics(text):
    """A corrected text to offer the user, or None if there is nothing to suggest."""
    text = unicodedata.normalize("NFC", text)
    skip = [m.span() for m in re.finditer(r"\S*(?:://|@|\w\.\w)\S*|\[[^\]\n]*\]", text)]
    words = list(_WORD.finditer(text))
    pieces, end = [], 0
    for i, m in enumerate(words):
        if any(a <= m.start() < b for a, b in skip):
            continue
        # Neighbours count only when nothing but spaces lies between.
        before = after = ""
        if i and not text[words[i - 1].end():m.start()].strip():
            before = words[i - 1].group().lower()
        if i + 1 < len(words) and not text[m.end():words[i + 1].start()].strip():
            after = words[i + 1].group().lower()
        pieces += [text[end:m.start()], _fix_compound(m.group(), before, after)]
        end = m.end()
    result = "".join(pieces) + text[end:]
    return result if result != text else None


# Never the end of a sentence.
_ABBREVIATIONS = set("""dl dlui dna d-na d-lui d-voastră dra d-ra dr prof conf ing av ec arh pr sf st str bd
bld bl sc ap et nr art alin pag pg p fig cap vol ex tel jud com mun mr mrs ms jr sr vs e.g i.e""".split())
# May end a sentence, if a capital follows.
_FINAL_ABBREVIATIONS = set("etc ș.a ș.a.m.d a.m p.m dvs".split())
_END = re.compile(r"""([.!?…]+)([”“"»«’')\]}]*)(?=\s|$)""")


def _ends_sentence(line, match, start):
    marks, closers = match.groups()
    rest = line[match.end():].lstrip()
    if not rest:
        return True
    first = re.search(r"\w", rest)
    lower = bool(first) and first.group().islower()
    if lower and (closers or marks == "…" or marks.startswith("..")):
        return False
    if marks != ".":
        return True
    sentence = line[start:match.start()]
    if sentence.strip().isdigit():  # a numbered list
        return False
    token = (sentence.split() or [""])[-1].lstrip("„“\"«‘'([{")
    low = token.lower()
    if low in _FINAL_ABBREVIATIONS:
        return not lower
    if low in _ABBREVIATIONS or (low == "no" and rest[0].isdigit()):
        return False
    if re.fullmatch(r"(?:[^\W\d_]\.)+[^\W\d_]", token):  # S.U.A., B.P.
        return False
    return not (len(token) == 1 and token.isupper())  # an initial


def _count_words(text):
    return sum(any(c.isalnum() for c in token) for token in text.split())


def split_sentences(text):
    """Sentences to generate one by one. Those under 3 words join a neighbour."""
    found = []
    for line in text.splitlines():
        start = 0
        for match in _END.finditer(line):
            if _ends_sentence(line, match, start):
                found.append(line[start:match.end()].strip())
                start = match.end()
        found.append(line[start:].strip())
    result, held = [], ""
    for sentence in filter(None, found):
        held = f"{held} {sentence}".strip()
        if _count_words(held) >= 3:
            result.append(held)
            held = ""
    if held:
        if result:
            result[-1] += " " + held
        elif _count_words(held):
            result.append(held)
    return result


_PAUSE = re.compile(r"\[\s*(?:pause|pauză|pauza)(?:\s+(\d+(?:[.,]\d+)?|[.,]\d+)\s*s?)?\s*\]", re.I)


def parse(text):
    """("say", sentence) and ("pause", seconds) items, in order."""
    parts = _PAUSE.split(unicodedata.normalize("NFC", text))
    items = [("say", s) for s in split_sentences(parts[0])]
    for seconds, said in zip(parts[1::2], parts[2::2]):
        seconds = float((seconds or "0.5").replace(",", "."))
        items.append(("pause", min(max(seconds, 0.1), 5.0)))
        items += [("say", s) for s in split_sentences(said)]
    return items


def apply_pronunciations(text, rules):
    """Replace whole words by the way they should be said, in a single pass."""
    nfc = lambda s: unicodedata.normalize("NFC", s)
    rules = sorted(((nfc(r["word"]).strip(), r["say"]) for r in rules), key=lambda r: -len(r[0]))
    rules = [r for r in rules if r[0]]
    if not rules:
        return text
    pattern = "|".join("(" + r"\s+".join(map(re.escape, word.split())) + ")" for word, _ in rules)

    def replace(match):
        say = rules[match.lastindex - 1][1]
        return say[:1].upper() + say[1:] if match.group()[0].isupper() else say

    return re.sub(rf"(?<!\w)(?:{pattern})(?!\w)", replace, nfc(text), flags=re.I)
