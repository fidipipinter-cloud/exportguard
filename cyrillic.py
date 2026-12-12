"""Understanding Ukrainian and Russian input without AI: transliteration and keyword patterns."""
import re

_CYRILLIC = re.compile(r"[Ѐ-ӿ]")

# Official Ukrainian system (Cabinet Resolution No. 55 of 2010). Second value: at the start of a word.
_UKRAINIAN = dict(zip("абвгґдежзиіклмнопрстуфхцчшщ",
                      "a b v h g d e zh z y i k l m n o p r s t u f kh ts ch sh shch".split()))
_UKRAINIAN |= {"є": "ie", "ї": "i", "й": "i", "ю": "iu", "я": "ia", "ь": "", "ъ": "", "ё": "e", "ы": "y", "э": "e"}
_UKRAINIAN_START = {"є": "ye", "ї": "yi", "й": "y", "ю": "yu", "я": "ya"}

# Common Russian spelling, the one most sanctions lists use (Grigory, not Hryhorii)
_RUSSIAN = {**_UKRAINIAN, "г": "g", "и": "i", "й": "y", "є": "e", "ю": "yu", "я": "ya"}
_KAZAKH = {"ә": "a", "ғ": "g", "қ": "k", "ң": "n", "ө": "o", "ұ": "u", "ү": "u", "һ": "h"}


def has_cyrillic(*texts) -> bool:
    return any(_CYRILLIC.search(t or "") for t in texts)


def _convert(text: str, table: dict, start: dict) -> str:
    out, previous = [], " "
    for c in re.sub(r"(?<=\w)['’ʼ`](?=\w)", "", text):
        low = c.lower()
        at_start = not previous.isalpha()
        latin = (start.get(low) if at_start else None) or table.get(low, _KAZAKH.get(low, c))
        out.append(latin.capitalize() if c.isupper() else latin)
        previous = c
    return "".join(out)


# English words often seen in company names, written by sound. Stems, Ukrainian and Russian.
_ENGLISH_WORDS = {
    r"трейд[іи]нг": "Trading", r"трейд": "Trade", r"сол[юу]ш[еі]?н[сз]": "Solutions", r"пр[еи]с[іи]ж[еі]?н": "Precision",
    r"балт[іи]к": "Baltic", r"касп[іи]ан": "Caspian", r"но[рз]т?ерн": "Northern", r"стар": "Star",
    r"лог[іи]ст[іи]к[сз]": "Logistics", r"холд[іи]нг[сз]": "Holdings", r"холд[іи]нг": "Holding", r"групп?": "Group",
    r"глобал": "Global", r"[іи]нтерне[йш]ш?[еі]?нл": "International", r"компонент[сз]": "Components", r"партнер[сз]": "Partners",
    r"техноло[дж]+[іи][сз]": "Technologies", r"систем[сз]": "Systems", r"[іи]ндастр[іи][сз]": "Industries",
    r"електрон[іи]кс|электроникс": "Electronics", r"робот[іи]кс": "Robotics", r"к[еэ]п[іи]тал": "Capital",
}


def transliterate(text: str) -> list:
    """Likely Latin spellings: the official Ukrainian one, the common Russian one, and one with English words restored."""
    ukrainian = _convert(re.sub("зг", "zgh", text), _UKRAINIAN, _UKRAINIAN_START)
    russian = re.sub(r"(?:iy|yy)\b", "y", _convert(text, _RUSSIAN, {}))  # Grigoriy -> Grigory
    english = text
    for pattern, word in _ENGLISH_WORDS.items():
        english = re.sub(rf"\b(?:{pattern})\b", word, english, flags=re.I)
    restored = [re.sub(r"(?:iy|yy)\b", "y", _convert(english, _RUSSIAN, {}))] if english != text else []
    return list(dict.fromkeys([ukrainian, russian, *restored]))


# Cyrillic counterparts of engine.KEYWORD_RULES, by control code. Word stems, Ukrainian and Russian.
ITEM_PATTERNS = {
    "9A012 / ML10": r"дрон|бпла|безпілот|беспилот|коптер|баражу",
    "6A003": r"тепловіз|тепловиз|теплов\w+ (?:камер|приц)|термальн|інфрачерв|инфракрасн|нічн\w+ бачен|ночн\w+ виден",
    "7A003 / 7A005": r"навігац|навигац|інерц\w*альн|інерційн|инерциальн",
    "5A002": r"шифр|криптограф",
    "5A001 / ML11": r"радіо|радио|переда\w+ дан\w+|\bреб\b|\bрэб\b|глушилк|заглуш\w+ сигнал",
    "ML4 / ML5": r"боєприпас|боеприпас|вибухов|вибухів|взрывчат|взрывн|боєголов|боєголів|боеголов|ски(?:д|н)\w+ вантаж|сброс\w* груз|наведення|наведения",
    "1A002 / 1C010": r"вуглеволок|вуглецев\w+ волок|углеволок|углеродн\w+ волок|карбон|композит",
}

# Cyrillic counterparts of engine.RED_FLAG_TERMS, by flag. "без" guards stop "cashless" counting as "cash".
FLAG_PATTERNS = {
    "Unusual payment terms (cash or crypto)": r"(?<!без)готівк|(?<!без)наличн|крипт|біткоїн|биткоин|биткойн|usdt",
    "Buyer is a reseller or trading company, end user unclear":
        r"посередник|посредник|перепрод|реселер|реселлер|торг\w+ (?:компан|фірм|фирм)|трейд[іи]нг",
    "Freight forwarder named as destination": r"експедитор|экспедитор",
    "Unusual urgency or willingness to pay above market":
        r"терміново|якнайшвидше|негайно|срочно|как можно скорее|(?:вище|вищу|выше|понад|сверх)\s+(?:за\s+)?ринк|выше рыноч",
    "Buyer declines installation, training or support":
        r"(?:без|не потр\w+|не нужн\w*|відмов\w+ від|отказ\w+ от) (?:\w+ ){0,2}(?:встановлен|монтаж|установк|навчан|обучен|супров|сопровожд)"
        r"|(?:встановлен|монтаж|установк|навчан|обучен)\w* (?:\w+ ){0,3}не (?:потр|нужн)",
    "Mention of onward re-export":
        r"ре-?експорт|реэкспорт|ре-экспорт|(?:подальш|дальнейш)\w+ (?:перепрод|відправ|отправ|постав|експорт|экспорт|передач)"
        r"|(?:відправ|отправ|перевез|перевоз|постав|переда)\w* (?:\w+ ){0,3}(?:далі|дальше)\b"
        r"|(?:далі|дальше) (?:\w+ ){0,3}(?:відправ|отправ|перевез|постав|переда)|трет\w+ (?:країн|стран)",
    "End use not stated":
        r"(?:кінцев|конечн)\w+ (?:користувач|споживач|використан|пользовател|потребител|использован)\w*[^.!?\n]{0,60}"
        r"(?:\bне\b|невідом|неизвест)",
}


def matches(patterns: dict, text: str) -> set:
    """Keys of the patterns found in a text that contains Cyrillic. Nothing for other texts."""
    return {key for key, p in patterns.items() if re.search(p, text.lower())} if has_cyrillic(text) else set()
