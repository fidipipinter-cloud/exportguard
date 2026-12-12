"""Interface languages. The English text is the key, so English output never depends on this file."""
import re

LANGUAGES = {"en": "English", "uk": "Українська"}


def tr(text: str, lang: str = "en", /, **values) -> str:
    """Translate a text and fill in its {placeholders}. Unknown texts stay in English."""
    if lang == "uk":
        text = UK.get(text, text)
    return text.format(**values) if values else text


# Added to prompts when Ukrainian is selected
UKRAINIAN_RULE = (
    "Write everything in natural, correct Ukrainian, including headings, even if the data below is in English or Russian. "
    "Keep these exactly as they are: control codes such as 6A003, company and personal names, names of sanctions lists, "
    "legal citations such as Regulation 2021/821, the names SIEL, LITE and SPIRE, and the words STOP, ESCALATE and CLEAR."
)

COUNTRY_UK = {
    "Armenia": "Вірменія", "Australia": "Австралія", "Austria": "Австрія", "Belarus": "Білорусь", "Belgium": "Бельгія",
    "Bulgaria": "Болгарія", "Canada": "Канада", "Croatia": "Хорватія", "Cyprus": "Кіпр", "Czechia": "Чехія",
    "Denmark": "Данія", "Estonia": "Естонія", "Finland": "Фінляндія", "France": "Франція", "Georgia": "Грузія",
    "Germany": "Німеччина", "Greece": "Греція", "Hungary": "Угорщина", "Iceland": "Ісландія", "Iran": "Іран",
    "Ireland": "Ірландія", "Italy": "Італія", "Japan": "Японія", "Kazakhstan": "Казахстан", "Kyrgyzstan": "Киргизстан",
    "Latvia": "Латвія", "Liechtenstein": "Ліхтенштейн", "Lithuania": "Литва", "Luxembourg": "Люксембург", "Malta": "Мальта",
    "Netherlands": "Нідерланди", "New Zealand": "Нова Зеландія", "North Korea": "Північна Корея", "Norway": "Норвегія",
    "Poland": "Польща", "Portugal": "Португалія", "Romania": "Румунія", "Russia": "Росія", "Slovakia": "Словаччина",
    "Slovenia": "Словенія", "Spain": "Іспанія", "Sweden": "Швеція", "Switzerland": "Швейцарія", "Turkey": "Туреччина",
    "Ukraine": "Україна", "United Arab Emirates": "Об'єднані Арабські Емірати", "United Kingdom": "Велика Британія",
    "United States": "Сполучені Штати Америки", "(not given)": "(не вказано)",
}
# What people may type, in Ukrainian or Russian. Embargoed and diversion-risk countries matter most.
COUNTRY_ALIASES = {uk.lower(): en for en, uk in COUNTRY_UK.items()} | {
    "російська федерація": "Russia", "рф": "Russia", "россия": "Russia", "российская федерация": "Russia",
    "республіка білорусь": "Belarus", "беларусь": "Belarus", "белоруссия": "Belarus", "иран": "Iran", "кндр": "North Korea",
    "северная корея": "North Korea", "киргизия": "Kyrgyzstan", "кыргызстан": "Kyrgyzstan", "армения": "Armenia",
    "грузия": "Georgia", "турция": "Turkey", "оае": "United Arab Emirates", "оаэ": "United Arab Emirates",
    "объединенные арабские эмираты": "United Arab Emirates", "об’єднані арабські емірати": "United Arab Emirates",
    "сша": "United States", "эстония": "Estonia", "польша": "Poland", "германия": "Germany",
}


def country_name(country: str, lang: str = "en") -> str:
    return COUNTRY_UK.get(country, country) if lang == "uk" else country


# Texts from ownership_live.py, which contain names and numbers: (pattern, Ukrainian). Order matters.
_REGISTER_UK = [(re.compile(pattern), uk) for pattern, uk in [
    (r"it says no person or company is known to control it \(for example, widely held shares\)",
     "компанія повідомляє, що не знає особи чи компанії, яка її контролює (наприклад, акції належать багатьом власникам)"),
    (r"it says it is controlled by individuals, who GLEIF does not name", "компанію контролюють фізичні особи, яких GLEIF не називає"),
    (r"it says its owner does not prepare consolidated accounts covering it, and the owner is not named",
     "власник не складає консолідованої звітності, що охоплює компанію, і його не названо"),
    (r"it says its parent has no LEI, so the parent is not named", "материнська компанія не має LEI, тому її не названо"),
    (r"it says its parent is not public information", "компанія повідомляє, що дані про материнську компанію не є публічними"),
    (r"it says legal commitments prevent it from naming its parent", "юридичні зобов'язання не дозволяють назвати материнську компанію"),
    (r"it says the law prevents it from naming its parent", "закон не дозволяє назвати материнську компанію"),
    (r"it says its parent did not agree to be named", "материнська компанія не погодилася, щоб її назвали"),
    (r"it says naming its parent could cause harm", "компанія повідомляє, що розкриття материнської компанії може завдати шкоди"),
    (r"it gave a reason for not naming a parent", "компанія пояснила, чому не називає материнську компанію"),
    (r"it has not reported a parent", "компанія не повідомила про материнську компанію"),
    (r"no company with this exact name", "немає компанії з такою точною назвою"),
    (r"(\d+) companies match this name, so none was chosen", r"назві відповідають кілька компаній (\1), тому жодну не обрано"),
    (r"too many companies have similar names, so add the legal form \(such as Ltd or GmbH\)",
     "забагато компаній зі схожими назвами, додайте організаційно-правову форму (наприклад, Ltd або GmbH)"),
    (r"lookup failed", "не вдалося отримати дані"),
    (r"an owner's details are protected", "дані одного з власників захищено"),
    (r"no active person with significant control is listed", "у реєстрі немає чинних осіб зі значним контролем"),
    (r"depth limit of (\d+) reached, owners not looked up", r"досягнуто межі глибини (\1), власників далі не перевіряли"),
    (r"reported as the ultimate parent, owners above it not looked up",
     "зазначено як кінцеву материнську компанію, власників вище не перевіряли"),
    (r"no owner found", "власника не знайдено"),
    (r"its GLEIF record has lapsed, so it may be out of date", "термін дії запису GLEIF минув, тому він може бути застарілим"),
    (r"UK company, but COMPANIES_HOUSE_API_KEY is not set, so its UK owners were not checked",
     "британська компанія, але COMPANIES_HOUSE_API_KEY не задано, тому власників у британському реєстрі не перевірено"),
    (r": incomplete, ", ": дані неповні, "),
    (r"found in the registers as ", "знайдено в реєстрах як "),
]]


def register_text(text: str, lang: str = "en") -> str:
    """A reason or note from ownership_live.py, without its internal [CODE]."""
    text = re.sub(r" \[[A-Z_]+\]", "", text)
    if lang == "uk":
        for pattern, uk in _REGISTER_UK:
            text = pattern.sub(uk, text)
    return text


UK = {
    # ---------- Page ----------
    "Export control and sanctions checks for small defence tech teams, in minutes not weeks.":
        "Перевірка експортного контролю та санкцій для невеликих оборонних стартапів: хвилини замість тижнів.",
    "AI on": "ШІ увімкнено",
    "AI off (demo heuristics)": "ШІ вимкнено (демонстраційні правила)",
    "screening: real OpenSanctions data (live API)": "перевірка: реальні дані OpenSanctions (API)",
    "screening: real OpenSanctions data": "перевірка: реальні дані OpenSanctions",
    "screening: demo (fictional watchlist)": "перевірка: демо (вигаданий список)",
    "{mode} ({date}) plus fictional demo entities": "{mode} ({date}) та вигадані демонстраційні записи",
    "ownership: live registers ({registers}), then demo (fictional)": "власність: реєстри онлайн ({registers}), потім демо (вигадані дані)",
    "ownership: live registers ({registers}), then OpenSanctions": "власність: реєстри онлайн ({registers}), потім OpenSanctions",
    "Loading sanctions data...": "Завантаження санкційних даних...",
    "Mode: ": "Режим: ",
    "Export check": "Перевірка експорту",
    "Investor and supplier screen (VC)": "Перевірка інвесторів і постачальників (VC)",
    "Batch screen": "Пакетна перевірка",
    "Item or parts list": "Товар або перелік деталей",
    "Buyer": "Покупець",
    "Destination country": "Країна призначення",
    "Pick from the list, or type another country. Unlisted countries are ESCALATE at minimum.":
        "Оберіть зі списку або введіть іншу країну. Для країн поза списком результат щонайменше ESCALATE.",
    "Order notes or buyer email": "Примітки до замовлення або лист покупця",
    "Load Ukrainian sample": "Завантажити приклад українською",
    "Mode": "Режим",
    "Quick check": "Швидка перевірка",
    "Investigate": "Розслідування",
    "Fixed steps, a few seconds": "Фіксовані кроки, кілька секунд",
    "AI team with web research, up to 90 seconds": "Команда ШІ з пошуком в інтернеті, до 90 секунд",
    "Run check": "Почати перевірку",
    "Startup under diligence": "Стартап, який перевіряють",
    "Counterparties, one per line: name, country, role": "Контрагенти, по одному в рядку: назва, країна, роль",
    "Run screen": "Перевірити",
    "Screening counterparties...": "Перевірка контрагентів...",
    "Upload a CSV with the columns **name, country, role** to screen many companies at once.":
        "Завантажте CSV зі стовпцями **name, country, role**, щоб перевірити багато компаній одразу.",
    "CSV file": "Файл CSV",
    "Run batch": "Перевірити всі",
    "Get sample CSV": "Отримати приклад CSV",
    "These lines were **not screened**:": "Ці рядки **не перевірено**:",
    "Screening {name}": "Перевірка: {name}",
    "Verdict": "Вердикт", "Name": "Назва", "Country": "Країна", "Role": "Роль", "Reasons": "Причини",
    "Click a column header to sort. Goods are not checked here, only companies, owners and countries.":
        "Натисніть заголовок стовпця, щоб відсортувати. Тут перевіряються лише компанії, власники та країни, а не товари.",
    "Download results as CSV": "Завантажити результати у CSV",
    "Decision support only. Not legal advice. Demo data must be verified against current UK and EU lists.":
        "Лише для підтримки рішень. Не є юридичною консультацією. Демонстраційні дані слід звірити з чинними списками Великої Британії та ЄС.",
    "Sanctions data: {source}, licensed {licence} (non-commercial use).":
        "Санкційні дані: {source}, ліцензія {licence} (некомерційне використання).",

    # ---------- Results ----------
    "Regulatory basis": "Нормативна база",
    "**Next step with the regulator** (depends on where you export from)":
        "**Наступний крок із регулятором** (залежить від країни, з якої ви експортуєте)",
    "Decision support only, not legal advice. Check the current official texts before acting.":
        "Лише для підтримки рішень, не є юридичною консультацією. Перш ніж діяти, перевірте чинні офіційні тексти.",
    "Draft email to buyer": "Підготувати лист покупцеві",
    "Draft internal note": "Підготувати внутрішню записку",
    "Drafting...": "Готуємо текст...",
    "Drafted by Claude": "Підготовлено Claude",
    "Standard template": "Стандартний шаблон",
    "Nothing is sent, review it before use.": "Нічого не надсилається, перевірте текст перед використанням.",
    "It does not tell the buyer what the check found.": "У листі немає результатів перевірки.",
    "Internal only, do not share with the buyer.": "Лише для внутрішнього використання, не передавайте покупцеві.",
    "Web sources": "Джерела з інтернету",
    "Found by AI web search. Open and check a source before relying on it.":
        "Знайдено ШІ під час пошуку в інтернеті. Відкрийте та перевірте джерело, перш ніж на нього покладатися.",
    "Ownership chain": "Ланцюг власності",
    "No ownership records found for this buyer.": "Записів про власників цього покупця не знайдено.",
    "Agent steps": "Кроки перевірки",
    "1. Classification": "1. Класифікація",
    "2. Sanctions screen": "2. Перевірка за санкційними списками",
    "2b. Hidden owner search": "2b. Пошук прихованих власників",
    "3. Destination": "3. Країна призначення",
    "4. End-use red flags": "4. Тривожні ознаки щодо кінцевого використання",
    "0. Translation": "0. Переклад",

    # ---------- Live steps ----------
    "Reading Ukrainian or Russian text": "Читання українського або російського тексту",
    "Classifying item": "Класифікація товару",
    "Screening buyer against sanctions lists": "Перевірка покупця за санкційними списками",
    "Tracing hidden owners": "Пошук прихованих власників",
    "Checking destination": "Перевірка країни призначення",
    "Scanning order notes for red flags": "Пошук тривожних ознак у примітках",
    "Writing memo": "Підготовка висновку",
    "Starting checks...": "Починаємо перевірку...",
    "All checks complete": "Усі перевірки завершено",
    "AI unavailable, item needs a manual check": "ШІ недоступний, товар потрібно перевірити вручну",
    "no controlled categories matched": "збігів із контрольованими категоріями немає",
    "no codes suggested": "коди не запропоновано",
    "controlled": "контрольований товар",
    "may be controlled": "товар може бути контрольованим",
    "matches {names}": "збіги: {names}",
    "no direct match": "прямих збігів немає",
    "spellings checked: {names}": "перевірені написання: {names}",
    "a sanctioned owner controls this buyer": "покупця контролює підсанкційний власник",
    "sanctioned owner found, without confirmed control": "знайдено підсанкційного власника, контроль не підтверджено",
    "no sanctioned owners found": "підсанкційних власників не знайдено",
    "no ownership records found": "записів про власників не знайдено",
    "none found": "не знайдено",
    "done": "готово",
    "sanctioned": "під санкціями",
    "clean": "без збігів",
    "Level {depth} owner: {name}, {mark}": "Власник {depth}-го рівня: {name}, {mark}",

    # ---------- Agent team ----------
    "Investigator": "Дослідник", "Sanctions": "Санкції", "Ownership": "Власність", "Classifier": "Класифікатор",
    "Licence": "Ліцензування", "Lead": "Керівник",
    "Researches the buyer on the web": "Шукає інформацію про покупця в інтернеті",
    "Screens names against sanctions lists": "Перевіряє імена та назви за санкційними списками",
    "Traces hidden owners": "Шукає прихованих власників",
    "Checks if the item is controlled": "Перевіряє, чи контролюється товар",
    "Checks the destination and licence route": "Перевіряє країну призначення та шлях ліцензування",
    "Runs the team and decides the verdict": "Керує командою та ухвалює вердикт",
    "Waiting": "Очікує", "Working": "Працює", "Done": "Готово", "Problem": "Проблема",
    "Starting the team": "Запускаємо команду",
    "{used} of {calls} tool calls · {elapsed} of {limit} seconds": "Виклики інструментів: {used} з {calls} · секунди: {elapsed} з {limit}",
    "The investigation stopped because {reason}. Running the Quick check instead.":
        "Розслідування зупинено: {reason}. Натомість виконується швидка перевірка.",
    "Translating the order": "Переклад замовлення",
    "Planning the investigation": "Планування розслідування",
    "Calling {team}": "Залучає: {team}",
    "Weighing the evidence": "Оцінює докази",
    "Revising the report": "Доопрацьовує звіт",
    "Stopped": "Зупинено",
    "Verdict: {verdict}": "Вердикт: {verdict}",
    "Searching: {query}": "Пошук: {query}",
    "Tracing owners of {name}": "Пошук власників: {name}",
    "Classifying the item": "Класифікація товару",
    "Checking {country}": "Перевірка країни: {country}",
    "Working out the licence route": "Визначення шляху ліцензування",
    "Search failed: {reason}": "Пошук не вдався: {reason}",
    "no match": "збігів немає",
    "{owner} owns {share} of {asset}": "{owner} володіє часткою {share} у {asset}",
    "an unknown share": "невідомого розміру",
    "demo ownership records": "демонстраційні записи про власність",
    "ownership records": "записи про власність",
    "{owners} (from {records}). Sanctioned owners: {problems}": "{owners} (джерело: {records}). Підсанкційні власники: {problems}",
    "none": "немає",
    "No entry in the {records}, so the owners are unknown": "Даних немає (джерело: {records}), тому власники невідомі",
    "The checks so far do not point to a licence. Confirm the item's rating before shipping.":
        "Перевірки не вказують на потребу в ліцензії. Підтвердьте класифікацію товару перед відправленням.",
    "it took longer than {seconds} seconds": "минуло понад {seconds} с",
    "the Lead did not reach a conclusion": "керівник команди не дійшов висновку",
    "it needs an Anthropic API key": "потрібен ключ Anthropic API",

    # ---------- AI failures ----------
    "{step}: AI unavailable ({reason}), used {fallback} instead.": "{step}: ШІ недоступний ({reason}), натомість використано {fallback}.",
    "Classification": "Класифікація", "Memo": "Висновок", "Draft": "Чернетка", "Translation": "Переклад",
    "demo keyword rules": "демонстраційні правила за ключовими словами",
    "the standard template": "стандартний шаблон",
    "built-in transliteration and keyword lists": "вбудовану транслітерацію та списки ключових слів",
    "Claude declined the request": "Claude відхилив запит",
    "the reply was cut off": "відповідь обірвалася",
    "the reply was empty": "відповідь порожня",
    "the reply was not valid JSON": "відповідь має неправильний формат",
    "the reply had no clear classification": "у відповіді немає чіткої класифікації",
    "the reply had no usable translation": "у відповіді немає придатного перекладу",
    "the search did not finish": "пошук не завершився",
    "the web search returned an error": "пошук в інтернеті повернув помилку",
    "no web search was run": "пошук в інтернеті не виконано",
    "the anthropic package is not installed": "пакет anthropic не встановлено",
    "the API key was rejected": "ключ API відхилено",
    "model {model} was not found": "модель {model} не знайдено",
    "the rate limit was reached": "досягнуто ліміту запитів",
    "API error {code}": "помилка API {code}",
    "the request timed out": "час очікування запиту минув",
    "could not reach the API": "немає зв'язку з API",
    "unexpected error": "неочікувана помилка",

    # ---------- Classification ----------
    "Unmanned aerial vehicles and related equipment": "Безпілотні літальні апарати та пов'язане обладнання",
    "Cameras and thermal imaging": "Камери та тепловізійна техніка",
    "Navigation and inertial equipment": "Навігаційне та інерційне обладнання",
    "Information security / encryption": "Захист інформації / шифрування",
    "Telecoms and electronic warfare equipment": "Засоби зв'язку та радіоелектронної боротьби",
    "Munitions, fire control and targeting (military list)": "Боєприпаси, керування вогнем і наведення (військовий список)",
    "Composite structures and fibrous materials": "Композитні конструкції та волокнисті матеріали",
    "Keyword match against demo rules": "Збіг за ключовими словами в демонстраційних правилах",
    "No controlled keywords found": "Ключових слів контрольованих товарів не знайдено",
    "Exact performance specs (range, payload, sensor resolution)?": "Точні технічні характеристики (дальність, корисне навантаження, роздільна здатність сенсора)?",
    "Is it designed or modified for military use?": "Чи розроблено або модифіковано товар для військового використання?",
    "The item does not appear to be controlled": "Схоже, товар не є контрольованим",
    "The item is controlled": "Товар є контрольованим",
    "The item may be controlled": "Товар може бути контрольованим",
    ". Likely categories: {codes}": ". Імовірні категорії: {codes}",
    ". AI classification failed and only keyword rules were used, so classify it manually":
        ". Класифікація за допомогою ШІ не вдалася, застосовано лише правила за ключовими словами, тому класифікуйте товар вручну",

    # ---------- Sanctions and owners ----------
    " and {n} more lists": " та ще в {n} списках",
    ", counter-sanctions only, not a UK or EU restriction": ", лише контрсанкції, а не обмеження Великої Британії чи ЄС",
    "{name} ({score}) on {lists}{more}{note}": "{name} ({score}), списки: {lists}{more}{note}",
    "on counter-sanctions lists only, not a UK or EU restriction": "лише у списках контрсанкцій, а не обмеження Великої Британії чи ЄС",
    "CONTROLLING (over 50% chain, treat buyer as sanctioned)": "КОНТРОЛЬ (ланцюг часток понад 50%, вважайте покупця підсанкційним)",
    "minority stake": "міноритарна частка",
    "{path}, effective {pct}%, {kind}": "{path}, ефективна частка {pct}%, {kind}",
    "SANCTIONED": "ПІД САНКЦІЯМИ",

    "The owners of {name} are unknown: {reason}": "Власники {name} невідомі: {reason}",
    "The live ownership registers could not be reached, so owners may be missing.":
        "Не вдалося з'єднатися з реєстрами власності, тому дані про власників можуть бути неповними.",
    "CONTROLLING (company registers show control, treat buyer as sanctioned)":
        "КОНТРОЛЬ (за даними реєстрів компаній, вважайте покупця підсанкційним)",
    "{name} has told GLEIF that no one is known to control it (for example, widely held shares)":
        "{name}: за повідомленням компанії до GLEIF, ніхто відомий її не контролює (наприклад, акції належать багатьом власникам)",
    "no one is known to control this buyer": "немає відомостей, що покупця хтось контролює",
    "control not confirmed": "контроль не підтверджено",
    "share not published": "частку не оприлюднено",
    "at least {pct}%": "щонайменше {pct}%",
    "owners unknown": "власники невідомі",
    "more than 25%, up to 50%": "понад 25%, до 50%",
    "more than 50%, less than 75%": "понад 50%, менше 75%",
    "75% or more": "75% або більше",
    "live company registers": "реєстри компаній онлайн",
    "no sanctioned owners found, but part of the chain is unknown": "підсанкційних власників не знайдено, але частина ланцюга невідома",
    "Source: live company registers (GLEIF, and Companies House if a key is set).":
        "Джерело: реєстри компаній онлайн (GLEIF, а також Companies House, якщо задано ключ).",

    # ---------- Identity and verification ----------
    "What we could and couldn’t verify": "Що вдалося та що не вдалося перевірити",
    "Verified": "Перевірено", "Risk found": "Виявлено ризик", "Not found": "Не знайдено", "Opaque": "Непрозоро",
    "Demo record": "Демозапис", "Not checked": "Не перевірялося",
    "“{name}” matches {n} companies. Which one is the buyer?": "Знайдено кілька компаній за назвою «{name}» ({n}). Яка з них є покупцем?",
    "“{name}” was not found. Did you mean one of these?": "Компанію «{name}» не знайдено. Можливо, ви мали на увазі одну з цих?",
    "None of these": "Жодна з цих",
    "Not listed? Type the full legal name in the Buyer field and run the check again.":
        "Немає у списку? Введіть повну юридичну назву в поле «Покупець» і запустіть перевірку ще раз.",
    "Identifying the buyer in public registers": "Пошук покупця в публічних реєстрах",
    "0b. Buyer identity": "0b. Ідентифікація покупця",
    "The name matches several companies. Choose the right one below.": "За цією назвою знайдено кілька компаній. Оберіть потрібну нижче.",
    "Waiting for you": "Очікує на ваш вибір",
    "Buyer identified in GLEIF as {name}, LEI {lei}": "Покупця знайдено в GLEIF: {name}, LEI {lei}",
    "Company identified in GLEIF as {name}, LEI {lei}": "Компанію знайдено в GLEIF: {name}, LEI {lei}",
    "Buyer identified in Companies House as {name}, company number {number}": "Покупця знайдено в Companies House: {name}, номер компанії {number}",
    "Company identified in Companies House as {name}, company number {number}": "Компанію знайдено в Companies House: {name}, номер компанії {number}",
    "Buyer is a fictional demo company, not a real register entry": "Покупець — вигадана демонстраційна компанія, а не реальний запис у реєстрі",
    "Company is a fictional demo company, not a real register entry": "Це вигадана демонстраційна компанія, а не реальний запис у реєстрі",
    "Buyer identity not verified": "Покупця не ідентифіковано",
    "Identity of {name} not verified": "Компанію {name} не ідентифіковано",
    "the name matches {n} companies in the registers": "у реєстрах кілька компаній із такою назвою ({n})",
    "the registers could not be reached": "не вдалося з'єднатися з реєстрами",
    "not found in any public register": "не знайдено в жодному публічному реєстрі",
    "Enter the full legal name": "Введіть повну юридичну назву",
    "Try again later": "Спробуйте пізніше",
    "GLEIF not checked (could not be reached)": "GLEIF не перевірено (немає з'єднання)",
    "Companies House number {number}, taken from the GLEIF record": "Номер у Companies House: {number}, за записом GLEIF",
    "Companies House not checked (no key)": "Companies House не перевірено (немає ключа)",
    "Companies House not checked (not a UK company)": "Companies House не перевірено (компанія не британська)",
    "Companies House not checked (could not be reached)": "Companies House не перевірено (немає з'єднання)",
    "{name}: no match in OpenSanctions data of {date}": "{name}: збігів у даних OpenSanctions від {date} немає",
    "{name}: no match in live OpenSanctions data": "{name}: збігів у поточних даних OpenSanctions немає",
    "Real sanctions lists not checked, only the fictional demo watchlist": "Реальні санкційні списки не перевірено, лише вигаданий демонстраційний список",
    "Owners found, none of them on a sanctions list: {names}": "Власників знайдено, жодного немає в санкційних списках: {names}",
    "Owner not named in public registers. {text}": "Власника не названо в публічних реєстрах. {text}",
    "No owners are listed in the demo data": "У демонстраційних даних власників не вказано",
    "No ownership records found, so the owners are unknown": "Записів про власників не знайдено, тому власники невідомі",
    "Owners not checked, because the company is not identified yet": "Власників не перевірено, бо компанію ще не ідентифіковано",
    "{country}: no embargo or diversion risk in the app's country data": "{country}: у даних застосунку немає ембарго чи ризику перенаправлення",
    "{country}: {note}": "{country}: {note}", "{country}: {level} ({note})": "{country}: {level} ({note})",
    "Item checked by AI against UK and EU categories and not controlled. An engineer should confirm this":
        "ШІ порівняв товар із категоріями Великої Британії та ЄС: товар не контролюється. Це має підтвердити інженер",
    "Item only compared with a short keyword list, which cannot rule out that it is controlled":
        "Товар порівняно лише з коротким списком ключових слів, а це не виключає, що він контролюється",
    "Order notes checked, no warning signs found": "Примітки до замовлення перевірено, тривожних ознак немає",
    "End use not checked (no order notes)": "Кінцеве використання не перевірено (немає приміток до замовлення)",
    "Web research not done (only Investigate does this)": "Пошук в інтернеті не виконувався (доступний лише в режимі «Розслідування»)",
    "Web research done, {n} sources found. Open them before relying on them":
        "Пошук в інтернеті виконано, знайдено джерел: {n}. Перегляньте їх, перш ніж на них покладатися",
    "Web research found no sources": "Пошук в інтернеті не дав джерел",

    # ---------- Main reason ----------
    "Main reason: {reason}": "Головна причина: {reason}",
    "{name} matches a sanctions list entry": "{name} збігається із записом у санкційному списку",
    "{owner}, who is on a sanctions list, controls {asset}": "{owner} із санкційного списку контролює {asset}",
    "{country} is under embargo": "{country} під ембарго",
    "{name} may match a sanctions list entry, so a person must check it":
        "{name} може збігатися із записом у санкційному списку, тому це має перевірити людина",
    "{owner}, who is on a sanctions list, is linked to {asset}": "{owner} із санкційного списку пов'язано з {asset}",
    "{name}, linked to the buyer, may match a sanctions list entry":
        "{name}, пов'язано з покупцем, може збігатися із записом у санкційному списку",
    "{country} is a known route for diverting controlled goods": "{country}: відомий маршрут перенаправлення контрольованих товарів",
    "{country} is not in the country data and needs a manual check": "{country}: країни немає в даних, потрібна перевірка вручну",
    "Who owns {name} is not known": "Невідомо, хто володіє {name}",
    "The item may need an export licence": "Для товару може знадобитися експортна ліцензія",
    "Warning sign in the order notes: {flag}": "Тривожна ознака в примітках до замовлення: {flag}",
    "An AI check failed, so a person must finish it": "Перевірка за допомогою ШІ не вдалася, її має завершити людина",
    "No sanctions match, hidden owner, country risk or other warning sign was found":
        "Не знайдено санкційних збігів, прихованих власників, ризику країни чи інших тривожних ознак",

    # ---------- Destination ----------
    "STANDARD": "СТАНДАРТНИЙ РИЗИК", "EMBARGOED": "ЕМБАРГО", "DIVERSION RISK": "РИЗИК ПЕРЕНАПРАВЛЕННЯ", "UNVERIFIED": "НЕ ПЕРЕВІРЕНО",
    "Not in the country data, check manually.": "Країни немає в наших даних, перевірте вручну.",
    " Did you mean {country}?": " Можливо, ви мали на увазі: {country}?",
    "No embargo or diversion flag in demo data": "У демонстраційних даних немає ознак ембарго чи перенаправлення",
    "UK and EU sanctions regimes ban most military and dual-use exports":
        "Санкційні режими Великої Британії та ЄС забороняють більшість експорту військових товарів і товарів подвійного використання",
    "UK and EU arms embargo and dual-use restrictions": "Збройне ембарго та обмеження щодо товарів подвійного використання Великої Британії та ЄС",
    "UN, UK and EU arms embargo": "Збройне ембарго ООН, Великої Британії та ЄС",
    "Commonly flagged transit route for controlled goods reaching Russia": "Відомий транзитний маршрут контрольованих товарів до Росії",
    "Commonly flagged trans-shipment hub": "Відомий перевалочний пункт",

    # ---------- Red flags ----------
    "Unusual payment terms (cash or crypto)": "Незвичні умови оплати (готівка або криптовалюта)",
    "Buyer is a reseller or trading company, end user unclear": "Покупець є посередником або торговою компанією, кінцевий користувач незрозумілий",
    "Freight forwarder named as destination": "Місцем призначення вказано експедитора",
    "Unusual urgency or willingness to pay above market": "Незвична терміновість або готовність платити вище ринкової ціни",
    "Buyer declines installation, training or support": "Покупець відмовляється від встановлення, навчання або підтримки",
    "Mention of onward re-export": "Згадка про подальший реекспорт",
    "End use not stated": "Кінцеве використання не вказано",

    # ---------- Memo ----------
    "Hidden owner: {text}": "Прихований власник: {text}",
    "Sanctions hit: '{query}' matches {hit}": "Збіг у санкційних списках: «{query}» збігається з {hit}",
    "Names screened: {names}": "Перевірені написання назви: {names}",
    "AI translation failed, so only built-in word lists were used: have someone who reads the language check this order":
        "Переклад за допомогою ШІ не вдався, використано лише вбудовані списки слів: замовлення має перевірити людина, яка знає мову",
    "Destination {country}: {level} ({note})": "Країна призначення {country}: {level} ({note})",
    "{role} {entity} based in {country}: {level} ({note})": "{role} {entity}, країна {country}: {level} ({note})",
    "End-use red flag: {flag}": "Тривожна ознака: {flag}",
    "Decision support only. Not legal advice.": "Лише для підтримки рішень. Не є юридичною консультацією.",
    "Sanctions match: {hit}": "Збіг у санкційних списках: {hit}",
    "Item may be controlled: {codes}": "Товар може бути контрольованим: {codes}",
    "codes not confirmed": "коди не підтверджено",
    "Linked to the buyer: {hit}": "Пов'язано з покупцем: {hit}",

    # ---------- Drafts ----------
    "the buyer": "покупець", "the goods": "товар",
    "Subject:": "Тема:",
    "[Your name]": "[Ваше ім'я]", "[Your company]": "[Ваша компанія]",
    "INTERNAL: do not share with the buyer": "ДЛЯ ВНУТРІШНЬОГО ВИКОРИСТАННЯ: не передавати покупцеві",
    """Subject: Information needed for your order

Dear {buyer} team,

Thank you for your order. It covers: {item}. Destination: {country}.

Before we can proceed, our export compliance process requires the following from you:

1. A signed end-user certificate
2. The full legal name and address of the final end user
3. The intended end use, and where the goods will be used
4. Written confirmation that the goods will not be re-exported, resold or transferred without our prior written consent

We cannot release the goods until we have received and reviewed these. Please reply to this email with the documents, or with any questions.

Kind regards,
[Your name]
[Your company]""": """Тема: Інформація, необхідна для вашого замовлення

Шановна командо {buyer}!

Дякуємо за ваше замовлення. Товар: {item}. Країна призначення: {country}.

Щоб ми могли продовжити, відповідно до наших процедур експортного контролю просимо надати:

1. Підписаний сертифікат кінцевого користувача
2. Повну юридичну назву та адресу кінцевого користувача
3. Опис кінцевого використання товару та місця, де він використовуватиметься
4. Письмове підтвердження, що товар не буде реекспортовано, перепродано або передано третім особам без нашої попередньої письмової згоди

Ми не зможемо відвантажити товар, доки не отримаємо та не розглянемо ці документи. Будь ласка, надішліть їх у відповідь на цей лист або поставте запитання, якщо вони у вас є.

З повагою,
[Ваше ім'я]
[Ваша компанія]""",
    "Deal blocked: {buyer}": "Угоду заблоковано: {buyer}",
    "Item: {item}": "Товар: {item}",
    "Destination: {country}": "Країна призначення: {country}",
    "Why it is blocked:": "Чому заблоковано:",
    "Also noted:": "Також виявлено:",
    "Next steps:": "Наступні кроки:",
    "Do not ship, sign or take payment": "Не відвантажуйте товар, не підписуйте документи та не приймайте оплату",
    "Have a compliance lead or lawyer confirm the match": "Попросіть фахівця з комплаєнсу або юриста підтвердити збіг",
    "Keep a record of this check": "Збережіть запис про цю перевірку",

    # ---------- Regulatory basis (citations stay as they are) ----------
    "Names screened through the OpenSanctions API, which includes this list.": "Назви перевірено через API OpenSanctions, який містить цей список.",
    "Names screened against OpenSanctions data of {date}, which includes this list.":
        "Назви перевірено за даними OpenSanctions від {date}, які містять цей список.",
    "Not checked: this run used the fictional demo watchlist.": "Не перевірено: використано вигаданий демонстраційний список.",
    "Item compared with its control categories. Indicative only, an engineer must confirm the rating.":
        "Товар зіставлено з контрольними категоріями. Результат орієнтовний, класифікацію має підтвердити інженер.",
    "Not checked: this screen covers companies, not goods.": "Не перевірено: тут перевіряються компанії, а не товари.",
    "UK Sanctions List (FCDO), the single UK source since 28 January 2026":
        "UK Sanctions List (FCDO), єдине джерело Великої Британії з 28 січня 2026 року",
    "UK Strategic Export Control Lists, administered by the Export Control Joint Unit (ECJU). Licences via LITE":
        "UK Strategic Export Control Lists, адмініструє Export Control Joint Unit (ECJU). Ліцензії через LITE",
    'Ukraine: Law "On State Control over International Transfers of Military and Dual-Use Goods", and Cabinet '
    "Resolution No. 875 (in force 8 July 2026), the martial-law export procedure run by the State Service of Export Control":
        'Україна: Law "On State Control over International Transfers of Military and Dual-Use Goods" (Закон України «Про державний '
        "контроль за міжнародними передачами товарів військового призначення та подвійного використання») та Cabinet Resolution No. 875 "
        "(постанова Кабінету Міністрів України № 875, чинна з 8 липня 2026 року), порядок експорту в умовах воєнного стану, який "
        "застосовує Державна служба експортного контролю України",
    "Not checked by this app. Applies if you export from Ukraine.": "Цей застосунок це не перевіряє. Застосовується, якщо ви експортуєте з України.",
    "UK": "Велика Британія", "EU": "ЄС", "Ukraine": "Україна",
    "Do not apply for a SIEL to push this through: an export licence does not lift sanctions. Confirm the match on the "
    "UK Sanctions List, then ask OFSI (asset freezes) or ECJU (embargoes) whether you must report or need a licence.":
        "Не подавайте заявку на SIEL, щоб провести цю угоду: експортна ліцензія не скасовує санкцій. Підтвердьте збіг за UK Sanctions List, "
        "а потім з'ясуйте в OFSI (заморожування активів) або ECJU (ембарго), чи повинні ви повідомити про це та чи потрібна ліцензія.",
    "Contact your national competent authority for sanctions before taking any further step.":
        "Перш ніж робити будь-які подальші кроки, зверніться до національного органу, відповідального за санкції.",
    "Do not seek a permit until the match is resolved. Contact the State Service of Export Control.":
        "Не подавайте заяву на дозвіл, доки збіг не з'ясовано. Зверніться до Державної служби експортного контролю України.",
    "Confirm the item's rating and end user, then, if a licence is needed, apply for a SIEL on LITE "
    "(a few SIEL types still use SPIRE). If unsure, ask ECJU.":
        "Підтвердьте класифікацію товару та кінцевого користувача, а потім, якщо потрібна ліцензія, подайте заявку на SIEL через LITE "
        "(для кількох типів SIEL досі використовують SPIRE). Якщо не впевнені, зверніться до ECJU.",
    "If a licence is needed, apply to your national licensing authority under Regulation 2021/821.":
        "Якщо потрібна ліцензія, подайте заявку до національного ліцензійного органу відповідно до Regulation 2021/821.",
    "Permit from the State Service of Export Control. Check whether the Resolution No. 875 procedure or the general one applies.":
        "Потрібен дозвіл Державної служби експортного контролю України. Перевірте, чи застосовується порядок за Resolution No. 875 або загальний порядок.",
    "Resolve the flagged counterparties first. Before any controlled export to them, apply for a SIEL on LITE.":
        "Спершу з'ясуйте питання щодо позначених контрагентів. Перед будь-яким контрольованим експортом до них подайте заявку на SIEL через LITE.",
    "Resolve the flagged counterparties first, then check licensing with your national authority.":
        "Спершу з'ясуйте питання щодо позначених контрагентів, а потім уточніть вимоги до ліцензування в національному органі.",
    "Resolve the flagged counterparties first. Exports need a permit from the State Service of Export Control.":
        "Спершу з'ясуйте питання щодо позначених контрагентів. Для експорту потрібен дозвіл Державної служби експортного контролю України.",

    # ---------- Batch ----------
    'The file is not UTF-8. In Excel, save it as "CSV UTF-8" and upload it again.':
        "Файл не у форматі UTF-8. Збережіть його в Excel як «CSV UTF-8» і завантажте ще раз.",
    "Missing column: {columns}. The first row must be name, country, role.": "Бракує стовпця: {columns}. Перший рядок має бути name, country, role.",
    'Line {line} has too many columns. Put names that contain a comma in "quotes".':
        'Рядок {line} має забагато стовпців. Назви з комою беріть у "лапки".',
    "Line {line} has no name.": "У рядку {line} немає назви.",
    "Sanctions lookup failed, screen this name again": "Не вдалося перевірити за санкційними списками, перевірте цю назву ще раз",
    "Country: {level} ({note})": "Країна: {level} ({note})",
    "No flags": "Зауважень немає",
}


# Compliance record (audit.py)
UK.update({
    "Compliance record": "Запис перевірки відповідності", "Case": "Справа", "Order": "Замовлення", "Item": "Товар",
    "Buyer": "Покупець", "Destination": "Призначення", "Order notes": "Примітки до замовлення", "Verdict": "Вердикт",
    "Regulatory basis": "Нормативна база", "Human review and sign-off": "Перевірка та підпис відповідальної особи",
    "Reviewed by": "Перевірив(ла)", "Decision": "Рішення", "Proceed": "Продовжити", "Apply for licence": "Подати на ліцензію",
    "Request end-user certificate": "Запитати сертифікат кінцевого користувача", "Block deal": "Заблокувати угоду",
    "Date and signature": "Дата та підпис",
    "Decision support only, not legal advice. Keep this record with the order. Export control rules require exporters to keep records of controlled exports.":
        "Лише для підтримки рішень, не є юридичною консультацією. Зберігайте цей запис разом із замовленням. Правила експортного контролю вимагають від експортерів зберігати записи про контрольований експорт.",
    "Download compliance record": "Завантажити запис перевірки",
    "Timestamped record with a sign-off box. Open it and print to PDF to keep it with the order.":
        "Запис із часом перевірки та полем для підпису. Відкрийте його та збережіть у PDF разом із замовленням.",
})


# Buyer questions (questions.py)
UK.update({
    "Questions to ask the buyer": "Питання до покупця",
    "Send these before going further. Each one closes a gap the check found.": "Надішліть їх, перш ніж рухатися далі. Кожне закриває прогалину, яку виявила перевірка.",
    "Who is the final end user, and where exactly will the goods be installed and used?": "Хто кінцевий користувач і де саме товар буде встановлено та використано?",
    "Export licences and end-user undertakings name the final end user, not just the buyer": "Експортні ліцензії та зобов'язання кінцевого користувача вказують кінцевого користувача, а не лише покупця",
    "Please describe the intended end use and confirm it is not military or for weapons of mass destruction. Will you sign an end-user undertaking?": "Опишіть, будь ласка, мету використання та підтвердіть, що вона не військова і не пов'язана зі зброєю масового знищення. Чи підпишете ви зобов'язання кінцевого користувача?",
    "The item may be on a control list, so a licence application needs this": "Товар може бути в контрольному списку, тож це потрібно для заявки на ліцензію",
    "Please send your company registration number, registered address and LEI, if you have one.": "Надішліть, будь ласка, реєстраційний номер компанії, юридичну адресу та LEI, якщо він є.",
    "We could not find the buyer in any public register": "Ми не знайшли покупця в жодному публічному реєстрі",
    "Please provide your shareholder register and every beneficial owner holding 25% or more, directly or through other companies.": "Надайте, будь ласка, реєстр акціонерів і всіх кінцевих бенефіціарів із часткою від 25%, прямо чи через інші компанії.",
    "The ownership chain is hidden or leads to a sanctioned party": "Ланцюг власності прихований або веде до особи під санкціями",
    "Please confirm in writing that the goods will stay in {country} and will not be re-exported, in particular to Russia or Belarus.": "Підтвердіть, будь ласка, письмово, що товар залишиться в країні {country} і не буде реекспортований, зокрема до Росії чи Білорусі.",
    "The destination is a known diversion route or is not in our risk data": "Країна призначення є відомим маршрутом обходу санкцій або відсутня в наших даних про ризики",
    "Why do you need this payment method? Can you pay by bank transfer from an account in your company's own name?": "Чому вам потрібен такий спосіб оплати? Чи можете ви оплатити банківським переказом із рахунку на ім'я вашої компанії?",
    "Unusual payment terms are a classic warning sign": "Незвичні умови оплати є класичною ознакою ризику",
    "Are you buying for your own use or for a customer? If for a customer, who are they and in which country?": "Ви купуєте для себе чи для клієнта? Якщо для клієнта, то хто він і в якій країні?",
    "Resellers and forwarders can hide the real destination": "Посередники та експедитори можуть приховувати справжнє призначення",
    "What is driving the deadline for this order?": "Чим зумовлений термін цього замовлення?",
    "Unusual urgency can be a sign of pressure to skip checks": "Незвична терміновість може свідчити про тиск, щоб пропустити перевірки",
})


# Optional deal details and filling the form from an email
UK.update({
    "More deal details (optional)": "Докладніше про угоду (необов'язково)",
    "End user (if different from buyer)": "Кінцевий користувач (якщо це не покупець)",
    "End user": "Кінцевий користувач", "End-user country": "Країна кінцевого користувача",
    "Intended end use": "Мета використання", "Quantity": "Кількість", "Order value": "Вартість замовлення", "Currency": "Валюта",
    "Payment terms": "Умови оплати", "Delivery address country": "Країна адреси доставки", "Delivery address": "Адреса доставки",
    "Freight forwarder": "Експедитор", "Freight forwarder name": "Назва експедитора", "Incoterm": "Умови Incoterms",
    "HS code or control list code": "Код УКТ ЗЕД (HS) або код контрольного списку",
    "If known, for example 8525.89 or 6A003": "Якщо відомий, наприклад 8525.89 або 6A003",
    "Buyer website": "Сайт покупця", "Buyer registration number": "Реєстраційний номер покупця",
    "Has the buyer signed an end-user undertaking?": "Чи підписав покупець зобов'язання кінцевого користувача?",
    "End-user undertaking signed": "Зобов'язання кінцевого користувача підписано",
    "Yes": "Так", "No": "Ні", "Not asked": "Не запитували", "Not given": "Не вказано", "(currency not given)": "(валюту не вказано)",
    "Bank transfer from buyer": "Банківський переказ від покупця", "Letter of credit": "Акредитив", "Prepayment": "Передоплата",
    "Cash": "Готівка", "Crypto": "Криптовалюта", "Third-party payer": "Платить третя особа", "Other": "Інше",
    "Checking the other deal details": "Перевірка інших деталей угоди",
    "the end user could not be fully verified": "кінцевого користувача не вдалося повністю перевірити",
    "5. Deal details": "5. Деталі угоди",

    "Fill from buyer email": "Заповнити з листа покупця",
    "Paste an email or order text in English, Ukrainian or Russian. It is sent to Anthropic, where Claude picks out the "
    "order details. You review them before anything is checked.":
        "Вставте лист або текст замовлення англійською, українською чи російською. Його буде надіслано до Anthropic, де Claude "
        "знайде в ньому деталі замовлення. Ви переглянете їх до початку перевірки.",
    "Email or order text": "Текст листа або замовлення", "Fill in the form": "Заповнити форму",
    "Paste an email first.": "Спершу вставте лист.", "This needs an Anthropic API key.": "Для цього потрібен ключ Anthropic API.",
    "Reading the email...": "Читаємо лист...",
    "The email could not be read: {reason}. The form was not changed.": "Не вдалося прочитати лист: {reason}. Форму не змінено.",
    "No order details were found in this text. The form was not changed.": "У цьому тексті не знайдено деталей замовлення. Форму не змінено.",
    "Filled in from the email: {fields}.": "Заповнено з листа: {fields}.",
    "Not found, so left as they were: {fields}.": "Не знайдено, тому залишено без змін: {fields}.",
    "Your order notes were kept. Add the email there yourself if it should be searched for warning signs.":
        "Ваші примітки до замовлення збережено. Додайте туди лист самостійно, якщо в ньому треба шукати тривожні ознаки.",
    "AI can misread an email. Compare every field with it before you run the check.":
        "ШІ може помилитися. Перш ніж запускати перевірку, звірте кожне поле з листом.",

    "End user is in a different country from the destination": "Кінцевий користувач перебуває не в країні призначення",
    "Delivery address is in a different country from the destination": "Адреса доставки не в країні призначення",
    "Payment comes from a third party, not from the buyer": "Платить третя особа, а не покупець",
    "Buyer has not signed an end-user undertaking": "Покупець не підписав зобов'язання кінцевого користувача",
    "The stated end use mentions military or weapons use": "У меті використання згадано військове застосування або зброю",
    "A control list code was given, so a licence may be needed": "Вказано код контрольного списку, тому може знадобитися ліцензія",
    "Buyer registration number does not match the company register": "Реєстраційний номер покупця не збігається з реєстром компаній",
    "Warning sign in the deal details: {flag}": "Тривожна ознака в деталях угоди: {flag}",

    "Country not given, so not checked": "Країну не вказано, тому її не перевірено",
    "Stated end use checked, no warning signs found": "Вказану мету використання перевірено, тривожних ознак немає",
    "End user: the same as the buyer, or not given": "Кінцевий користувач: збігається з покупцем або не вказаний",
    "Freight forwarder: {name} has no sanctions match. Its identity and owners were not checked":
        "Експедитор: {name} не має збігів у санкційних списках. Його реєстрацію та власників не перевірено",
    "Freight forwarder: {name} was only compared with the fictional demo watchlist":
        "Експедитор: {name} порівняно лише з вигаданим демонстраційним списком",
    "Payment terms are marked as other, so check them yourself": "Для умов оплати вибрано «Інше», тому перевірте їх самостійно",
    "EXW: the buyer arranges the transport, so the real route and delivery place are not checked":
        "EXW: перевезення організовує покупець, тому справжній маршрут і місце доставки не перевірено",
    "Code {code} is not a control list code. An HS code does not show whether an item is controlled":
        "Код {code} не є кодом контрольного списку. Код HS не показує, чи контролюється товар",
    "You said the end-user undertaking is signed. This app has not seen it, so keep a copy with the order":
        "Ви вказали, що зобов'язання кінцевого користувача підписано. Застосунок його не бачив, тому зберігайте копію разом із замовленням",
    "The buyer has not been asked for an end-user undertaking": "У покупця не запитували зобов'язання кінцевого користувача",
    "Buyer registration number not checked (only UK numbers can be compared)":
        "Реєстраційний номер покупця не перевірено (порівняти можна лише британські номери)",
    "Buyer registration number matches the company register": "Реєстраційний номер покупця збігається з реєстром компаній",
    "Recorded but not checked: {fields}": "Записано, але не перевірено: {fields}",
})
