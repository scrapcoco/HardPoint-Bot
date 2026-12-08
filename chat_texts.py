"""Bot chat messages in three languages: Polish (pl), Russian (ru), English (en).

Every message the bot writes in Telegram chats lives here. To change a text,
edit it in all three languages. {name}-style parts are filled in by the bot.

Club texts from club_info.json (prices, hours, promos) are translated by
club_phrase(): first the "i18n" block of club_info.json, then the common
phrases below, then simple patterns like "3 часа" → "3 godziny".
"""
import re
from typing import Dict, Optional

LANGS = ("pl", "ru", "en")


def lang_from_code(code: Optional[str]) -> str:
    """Telegram language_code → pl / ru / en (same rule as the mini-app)."""
    code = (code or "").lower()
    if code.startswith("pl"):
        return "pl"
    if re.match(r"^(ru|uk|be|kk)", code):
        return "ru"
    return "en" if code else "pl"


def _plural_ru(n: int, one: str, few: str, many: str) -> str:
    a, b = abs(n) % 10, abs(n) % 100
    if a == 1 and b != 11:
        return one
    if 2 <= a <= 4 and not 12 <= b <= 14:
        return few
    return many


def _plural_pl(n: int, one: str, few: str, many: str) -> str:
    if abs(n) == 1:
        return one
    a, b = abs(n) % 10, abs(n) % 100
    return few if 2 <= a <= 4 and not 12 <= b <= 14 else many


def _plural_en(n: int, one: str, many: str) -> str:
    return one if abs(n) == 1 else many


def teams_word(n: int, lang: str) -> str:
    if lang == "pl":
        return _plural_pl(n, "drużyna", "drużyny", "drużyn")
    if lang == "en":
        return _plural_en(n, "team", "teams")
    return _plural_ru(n, "команда", "команды", "команд")


def players_word(n: int, lang: str) -> str:
    if lang == "pl":
        return _plural_pl(n, "gracz", "graczy", "graczy")
    if lang == "en":
        return _plural_en(n, "player", "players")
    return _plural_ru(n, "игрок", "игрока", "игроков")


# ── Messages: key → {pl, ru, en} ──
T: Dict[str, Dict[str, str]] = {
    # commands menu (shown by Telegram next to the input field)
    "cmd_menu": {"pl": "Menu główne", "ru": "Главное меню", "en": "Main menu"},
    "cmd_prices": {"pl": "Ceny i karnety", "ru": "Цены и абонементы", "en": "Prices and passes"},
    "cmd_hours": {"pl": "Godziny otwarcia i adres", "ru": "Часы работы и адрес", "en": "Opening hours and address"},
    "cmd_series": {"pl": "Turnieje HardPoint Series", "ru": "Турниры HardPoint Series", "en": "HardPoint Series tournaments"},
    "cmd_app": {"pl": "Otwórz aplikację", "ru": "Открыть приложение", "en": "Open the app"},
    "cmd_lang": {"pl": "Język", "ru": "Язык", "en": "Language"},

    # /new
    "whats_new": {
        "pl": "Co nowego w HardPoint:\n\n"
              "- Ceny, godziny otwarcia i adres klubu w bocie\n"
              "- Turnieje HardPoint Series: drabinka w każdy poniedziałek o 04:00\n"
              "- Wynik liczy się, gdy potwierdzą go obaj kapitanowie\n"
              "- Bot mówi po polsku, rosyjsku i angielsku — /lang\n\n"
              "/menu - menu główne",
        "ru": "Что нового в HardPoint:\n\n"
              "- Цены, часы работы и адрес клуба прямо в боте\n"
              "- Турниры HardPoint Series: сетка каждый понедельник в 04:00\n"
              "- Счёт засчитывается после подтверждения обоих капитанов\n"
              "- Бот говорит по-польски, по-русски и по-английски — /lang\n\n"
              "/menu - главное меню",
        "en": "What's new at HardPoint:\n\n"
              "- Club prices, opening hours and address right in the bot\n"
              "- HardPoint Series tournaments: new bracket every Monday at 04:00\n"
              "- A score counts once both captains confirm it\n"
              "- The bot speaks Polish, Russian and English — /lang\n\n"
              "/menu - main menu",
    },
    # /help
    "help": {
        "pl": "/menu - menu główne klubu\n/prices - ceny i karnety\n/hours - godziny otwarcia i adres\n"
              "/series - turnieje HardPoint Series\n/app - otwórz aplikację\n/lang - zmień język\n/new - co nowego w bocie",
        "ru": "/menu - главное меню клуба\n/prices - цены и абонементы\n/hours - часы работы и адрес\n"
              "/series - турниры HardPoint Series\n/app - открыть приложение\n/lang - сменить язык\n/new - что нового в боте",
        "en": "/menu - club main menu\n/prices - prices and passes\n/hours - opening hours and address\n"
              "/series - HardPoint Series tournaments\n/app - open the app\n/lang - change language\n/new - what's new in the bot",
    },
    "chat_id": {"pl": "ID tego czatu: {id}", "ru": "ID этого чата: {id}", "en": "This chat's ID: {id}"},
    "app_no_url": {
        "pl": "Mini-aplikacja jest gotowa, ale Telegram potrzebuje publicznego linku HTTPS.",
        "ru": "Мини-приложение уже собрано, но для Telegram нужна публичная HTTPS-ссылка.",
        "en": "The mini-app is ready, but Telegram needs a public HTTPS link.",
    },
    "app_open_btn": {"pl": "Otwórz HardPoint", "ru": "Открыть HardPoint", "en": "Open HardPoint"},
    "app_open_text": {"pl": "Otwórz swoje konto HardPoint.", "ru": "Откройте личный кабинет HardPoint.", "en": "Open your HardPoint account."},

    # language choice
    "lang_choose": {
        "pl": "🌐 Wybierz język bota:",
        "ru": "🌐 Выберите язык бота:",
        "en": "🌐 Choose the bot language:",
    },
    "lang_saved": {"pl": "Gotowe: polski 🇵🇱", "ru": "Готово: русский 🇷🇺", "en": "Done: English 🇬🇧"},
    "btn_lang": {"pl": "🌐 Język", "ru": "🌐 Язык", "en": "🌐 Language"},

    # club menu
    "welcome_title": {"pl": "🎮 <b>Witaj w {name}!</b>", "ru": "🎮 <b>Добро пожаловать в {name}!</b>", "en": "🎮 <b>Welcome to {name}!</b>"},
    "welcome_text": {
        "pl": "Tutaj sprawdzisz ceny i godziny otwarcia, zapiszesz się na turniej HardPoint Series i otworzysz swoje konto.",
        "ru": "Здесь можно посмотреть цены и часы работы, записаться на турнир HardPoint Series и открыть личный кабинет.",
        "en": "Here you can check prices and opening hours, sign up for a HardPoint Series tournament and open your account.",
    },
    "prices_title": {"pl": "💰 <b>Ceny</b>", "ru": "💰 <b>Цены</b>", "en": "💰 <b>Prices</b>"},
    "promos_title": {"pl": "<b>🔥 Promocje</b>", "ru": "<b>🔥 Акции</b>", "en": "<b>🔥 Deals</b>"},
    "prices_soon": {
        "pl": "Ceny wkrótce pojawią się tutaj. Na razie zapytaj w klubie.",
        "ru": "Цены скоро появятся здесь. Пока уточняйте в клубе.",
        "en": "Prices will appear here soon. For now, ask at the club.",
    },
    "price_ask": {"pl": "zapytaj w klubie", "ru": "уточняйте в клубе", "en": "ask at the club"},
    "hours_title": {"pl": "🕒 <b>Godziny otwarcia</b>", "ru": "🕒 <b>Часы работы</b>", "en": "🕒 <b>Opening hours</b>"},
    "hours_soon": {"pl": "Wkrótce dodamy.", "ru": "Скоро добавим.", "en": "Coming soon."},
    "find_us": {"pl": "📍 <b>Jak nas znaleźć</b>", "ru": "📍 <b>Как нас найти</b>", "en": "📍 <b>How to find us</b>"},
    "series_default": {
        "pl": "Cotygodniowe turnieje CS2.",
        "ru": "Еженедельные турниры по CS2.",
        "en": "Weekly CS2 tournaments.",
    },
    "btn_back": {"pl": "« Menu", "ru": "« Меню", "en": "« Menu"},
    "btn_prices": {"pl": "💰 Ceny", "ru": "💰 Цены", "en": "💰 Prices"},
    "btn_hours": {"pl": "🕒 Godziny i adres", "ru": "🕒 Часы и адрес", "en": "🕒 Hours and address"},
    "btn_series": {"pl": "🏆 Turnieje HardPoint Series", "ru": "🏆 Турниры HardPoint Series", "en": "🏆 HardPoint Series tournaments"},
    "btn_book": {"pl": "📅 Zarezerwuj miejsce", "ru": "📅 Забронировать место", "en": "📅 Book a seat"},
    "btn_app": {"pl": "📱 Otwórz aplikację", "ru": "📱 Открыть приложение", "en": "📱 Open the app"},
    "btn_app_prices": {"pl": "📱 Ceny w aplikacji", "ru": "📱 Цены в приложении", "en": "📱 Prices in the app"},
    "btn_map": {"pl": "🗺 Otwórz na mapie", "ru": "🗺 Открыть на карте", "en": "🗺 Open in maps"},
    "btn_site": {"pl": "Strona", "ru": "Сайт", "en": "Website"},
    "btn_team": {"pl": "🎮 Zbierz drużynę", "ru": "🎮 Собрать команду", "en": "🎮 Build a team"},
    "btn_live": {"pl": "📡 Drabinka na żywo", "ru": "📡 Live-сетка", "en": "📡 Live bracket"},
    "group_open_bot_btn": {"pl": "Otwórz bota HardPoint", "ru": "Открыть бота HardPoint", "en": "Open the HardPoint bot"},
    "group_go_private": {
        "pl": "Ceny, godziny otwarcia i turnieje — w prywatnym czacie z botem 👇",
        "ru": "Цены, часы работы и турниры — в личке бота 👇",
        "en": "Prices, opening hours and tournaments — in a private chat with the bot 👇",
    },

    # tournament notifications
    "team_created": {
        "pl": "Twoja drużyna „{team}” została utworzona!\n\n🎮 Dołącz do HardPoint Hub na FACEIT:\n{hub}\n\nMecze turnieju rozgrywane są na FACEIT.",
        "ru": "Твоя команда «{team}» создана!\n\n🎮 Вступи в HardPoint Hub на FACEIT:\n{hub}\n\nМатчи турнира будут проходить через FACEIT.",
        "en": "Your team “{team}” has been created!\n\n🎮 Join the HardPoint Hub on FACEIT:\n{hub}\n\nTournament matches are played on FACEIT.",
    },
    "player_joined": {
        "pl": "🎮 Nowy gracz w drużynie!\n{player} dołączył do twojej drużyny „{team}”.\nObecny skład: {count} {players}.",
        "ru": "🎮 Новый игрок в команде!\n{player} вступил в твою команду «{team}».\nТекущий состав: {count} {players}.",
        "en": "🎮 New player on the team!\n{player} joined your team “{team}”.\nCurrent roster: {count} {players}.",
    },
    "captain_n": {"pl": "Kapitan {n}", "ru": "Капитан {n}", "en": "Captain {n}"},
    "match_group": {
        "pl": "⚔️ Mecz turnieju\n\n🟢 {t1} vs {t2}\n\nKapitanowie: {c1} i {c2}\nUmówcie się tutaj na godzinę meczu.\n"
              "Zagrajcie do niedzieli 23:59{hub}\n\nPo meczu wpiszcie wynik w aplikacji.",
        "ru": "⚔️ Матч турнира\n\n🟢 {t1} vs {t2}\n\nКапитаны: {c1} и {c2}\nДоговоритесь о времени матча здесь.\n"
              "Играйте до воскресенья 23:59{hub}\n\nПосле матча внесите результат в приложении.",
        "en": "⚔️ Tournament match\n\n🟢 {t1} vs {t2}\n\nCaptains: {c1} and {c2}\nAgree on the match time here.\n"
              "Play by Sunday 23:59{hub}\n\nAfter the match, enter the score in the app.",
    },
    "match_captain": {
        "pl": "🏆 Drabinka turnieju gotowa!\n\n{t1} vs {t2}\n\nOtwórz aplikację → LIVE, aby zobaczyć drabinkę.",
        "ru": "🏆 Сетка турнира готова!\n\n{t1} vs {t2}\n\nОткрой приложение → LIVE чтобы видеть сетку.",
        "en": "🏆 The tournament bracket is ready!\n\n{t1} vs {t2}\n\nOpen the app → LIVE to see the bracket.",
    },
    "captain_invite": {
        "pl": "👋 Jesteś kapitanem drużyny „{team}”.\n\nDołącz do czatu kapitanów HP Series — tu ustalamy godziny meczów "
              "i pary turnieju:\n{link}\n\nLink jest osobisty i działa tylko dla jednej osoby.",
        "ru": "👋 Ты капитан команды «{team}».\n\nВступай в чат капитанов HP Series — здесь договариваемся о времени матчей "
              "и публикуем пары турнира:\n{link}\n\nСсылка личная и сработает только для одного человека.",
        "en": "👋 You are the captain of “{team}”.\n\nJoin the HP Series captains chat — this is where we agree on match times "
              "and post the tournament pairs:\n{link}\n\nThe link is personal and works for one person only.",
    },
    "next_match_group": {
        "pl": "⚔️ {stage}\n\n🟢 {t1} vs {t2}\n\nKapitanowie: {c1} i {c2}\nUmówcie się tutaj na godzinę meczu.\n"
              "Zagrajcie do niedzieli 23:59{hub}\n\nPo meczu wpiszcie wynik w aplikacji.",
        "ru": "⚔️ {stage}\n\n🟢 {t1} vs {t2}\n\nКапитаны: {c1} и {c2}\nДоговоритесь о времени матча здесь.\n"
              "Играйте до воскресенья 23:59{hub}\n\nПосле матча внесите результат в приложении.",
        "en": "⚔️ {stage}\n\n🟢 {t1} vs {t2}\n\nCaptains: {c1} and {c2}\nAgree on the match time here.\n"
              "Play by Sunday 23:59{hub}\n\nAfter the match, enter the score in the app.",
    },
    "next_match_captain": {
        "pl": "⚔️ Następny mecz — {stage}\n\n{t1} vs {t2}\n\nUmów godzinę w czacie kapitanów. Otwórz aplikację → LIVE.",
        "ru": "⚔️ Следующий матч — {stage}\n\n{t1} vs {t2}\n\nДоговорись о времени в чате капитанов. Открой приложение → LIVE.",
        "en": "⚔️ Next match — {stage}\n\n{t1} vs {t2}\n\nAgree on the time in the captains chat. Open the app → LIVE.",
    },
    "stage_final": {"pl": "🏆 Finał", "ru": "🏆 Финал", "en": "🏆 Final"},
    "stage_third": {"pl": "🥉 Mecz o 3. miejsce", "ru": "🥉 Матч за 3-е место", "en": "🥉 Third-place match"},
    "stage_semi": {"pl": "Półfinał", "ru": "Полуфинал", "en": "Semi-final"},
    "stage_quarter": {"pl": "Ćwierćfinał", "ru": "1/4 финала", "en": "Quarter-final"},
    "stage_round": {"pl": "Mecz turnieju", "ru": "Матч турнира", "en": "Tournament match"},
    "hub_line": {"pl": "\n🎮 FACEIT Hub: {hub}", "ru": "\n🎮 FACEIT Hub: {hub}", "en": "\n🎮 FACEIT Hub: {hub}"},
    "not_enough_teams": {
        "pl": "⚠️ Turniej {fmt} nie wystartuje\nZapisało się: {count} {teams}. Minimum 4.\nZapisy trwają do następnej niedzieli.",
        "ru": "⚠️ Турнир {fmt} не стартует\nЗарегистрировалось {count} {teams}. Минимум 4.\nРегистрация продолжается до следующего воскресенья.",
        "en": "⚠️ The {fmt} tournament won't start\n{count} {teams} signed up. Minimum is 4.\nSign-up stays open until next Sunday.",
    },
    "reserve": {"pl": "Rezerwa: {count} {teams}", "ru": "Резерв: {count} {teams}", "en": "Reserve: {count} {teams}"},
    "bracket_ready": {
        "pl": "🏆 Turniej HardPoint Series — {fmt}\n\nDrabinka gotowa!\nUczestnicy: {n} z {size}\n{reserve}{hub}\n\n"
              "Otwórz aplikację, aby zobaczyć drabinkę — przycisk LIVE",
        "ru": "🏆 Турнир HardPoint Series — {fmt}\n\nСетка сгенерирована!\nУчастников: {n} из {size}\n{reserve}{hub}\n\n"
              "Открой приложение чтобы посмотреть сетку — кнопка LIVE",
        "en": "🏆 HardPoint Series tournament — {fmt}\n\nThe bracket is ready!\nParticipants: {n} of {size}\n{reserve}{hub}\n\n"
              "Open the app to see the bracket — LIVE button",
    },
}


def t(key: str, lang: str, **values: object) -> str:
    entry = T[key]
    text = entry.get(lang) or entry["ru"]
    return text.format(**values) if values else text


# ── Common club phrases (from club_info.json) that don't need the "i18n" block ──
# "Russian": (pl, en)
CLUB_PHRASES: Dict[str, tuple] = {
    "За час": ("Za godzinę", "Per hour"), "Пакеты PC": ("Pakiety PC", "PC packages"),
    "Ночные": ("Nocne", "Night"), "Абонементы": ("Karnety", "Passes"),
    "без срока действия": ("bez terminu ważności", "no expiry"), "разовые": ("jednorazowe", "single use"),
    "до 4 человек": ("do 4 osób", "up to 4 people"),
    "без лимита в часы работы": ("bez limitu w godzinach otwarcia", "unlimited during opening hours"),
    "час": ("godz.", "hour"),
    "Пн – Чт": ("Pn – Czw", "Mon – Thu"), "Пт – Сб": ("Pt – Sob", "Fri – Sat"), "Вс": ("Nd", "Sun"),
    "Пн–Чт": ("Pn–Czw", "Mon–Thu"), "Пт–Сб": ("Pt–Sob", "Fri–Sat"),
    "Пн – Вс": ("Pn – Nd", "Mon – Sun"), "Ежедневно": ("Codziennie", "Daily"),
    "Компьютерный клуб в Щецине · CS2 и турниры HardPoint Series": (
        "Klub komputerowy w Szczecinie · CS2 i turnieje HardPoint Series",
        "Computer club in Szczecin · CS2 and HardPoint Series tournaments",
    ),
}


def _hours_word(n: int, lang: str) -> str:
    if lang == "pl":
        return _plural_pl(n, "godzina", "godziny", "godzin")
    return _plural_en(n, "hour", "hours")


_PATTERNS = [
    (re.compile(r"^(\d+) (?:час|часа|часов)$"), lambda m, l: f"{m[1]} {_hours_word(int(m[1]), l)}"),
    (re.compile(r"^(\d+) (?:день|дня|дней)$"),
     lambda m, l: f"{m[1]} " + (("dzień" if int(m[1]) == 1 else "dni") if l == "pl" else _plural_en(int(m[1]), "day", "days"))),
    (re.compile(r"^((?:PC |PS5 )?\d[\d.,]*) zł/ч$"), lambda m, l: f"{m[1]} zł/h"),
    (re.compile(r"^с (\d\d:\d\d)$"), lambda m, l: f"od {m[1]}" if l == "pl" else f"from {m[1]}"),
    (re.compile(r"^до (\d\d:\d\d)$"), lambda m, l: f"do {m[1]}" if l == "pl" else f"until {m[1]}"),
]
_LEADING_EMOJI = re.compile(r"^([^\w\s]+)\s+(.+)$")


def _phrase(text: str, lang: str, extra: Dict[str, object]) -> Optional[str]:
    entry = extra.get(text)
    if isinstance(entry, dict) and entry.get(lang):
        return str(entry[lang])
    if text in CLUB_PHRASES:
        return CLUB_PHRASES[text][0 if lang == "pl" else 1]
    for pattern, build in _PATTERNS:
        match = pattern.match(text)
        if match:
            return build(match, lang)
    match = _LEADING_EMOJI.match(text)  # "⏱ За час" → "⏱ " + "Per hour"
    if match:
        rest = _phrase(match[2], lang, extra)
        if rest is not None:
            return f"{match[1]} {rest}"
    for sep in (": ", " · ", ", "):
        if sep in text:
            parts = text.split(sep)
            done = [_phrase(p, lang, extra) for p in parts]
            if any(d is not None for d in done):
                return sep.join(d if d is not None else p for p, d in zip(parts, done))
    return None


def club_phrase(text: str, lang: str, extra: Optional[Dict[str, object]] = None) -> str:
    """Translate a Russian text from club_info.json; untranslated text stays Russian."""
    if lang == "ru" or not text:
        return text
    return _phrase(text, lang, extra or {}) or text
