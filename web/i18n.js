// HardPoint mini-app translations: PL / RU / EN.
// The app is written in Russian; this layer translates every text node and a few
// attributes on screen (exact phrases, then patterns, then " · "-separated parts).
// Language: manual choice (saved) → Telegram language → phone language → English.
// Club texts (prices, promos) can also be translated in club_info.json → "i18n".
(function () {
  "use strict";
  const LANGS = ["pl", "ru", "en"];
  const STORE_KEY = "hp_lang";

  // ── Plurals ──
  const plPl = (n, one, few, many) => {
    n = Math.abs(Number(n));
    if (n === 1) return one;
    const a = n % 10, b = n % 100;
    return a >= 2 && a <= 4 && !(b >= 12 && b <= 14) ? few : many;
  };
  const plEn = (n, one, many) => (Math.abs(Number(n)) === 1 ? one : many);

  // ── Exact phrases: "Russian": [pl, en] ──
  const D = {
    // navigation
    "Главная": ["Start", "Home"], "Клуб": ["Klub", "Club"], "Турниры": ["Turnieje", "Tournaments"],
    "Турнир": ["Turniej", "Tournament"], "Заявка": ["Zgłoszenie", "Sign-up"], "Таблица": ["Tabela", "Standings"],
    "Админ": ["Admin", "Admin"], "Разделы": ["Sekcje", "Sections"], "Подразделы": ["Podsekcje", "Subsections"],
    "Назад": ["Wstecz", "Back"], "Закрыть": ["Zamknij", "Close"],
    // home / club status
    "Клуб HardPoint": ["Klub HardPoint", "HardPoint club"], "Маршрут": ["Trasa", "Directions"],
    "Позвонить": ["Zadzwoń", "Call"], "до сетки": ["do drabinki", "until bracket"], "Открыть": ["Otwórz", "Open"],
    "Сейчас закрыто": ["Teraz zamknięte", "Closed now"], "● Открыто": ["● Otwarte", "● Open"],
    "Открыто": ["Otwarte", "Open"], "Закрыто": ["Zamknięte", "Closed"], "Акция": ["Promocja", "Deal"], "Идёт сейчас": ["Trwa teraz", "On now"],
    "Главная новость": ["Najważniejsze", "Top story"], "Новости": ["Aktualności", "News"], "Подробнее": ["Szczegóły", "Details"],
    "до старта": ["do startu", "to kick-off"], "д": ["d", "d"], "Старт": ["Start", "Starts"], "Бот": ["Bot", "Bot"],
    "Акции": ["Promocje", "Deals"], "Цены": ["Ceny", "Prices"], "Часы работы": ["Godziny otwarcia", "Opening hours"],
    "Контакты": ["Kontakt", "Contacts"], "сегодня": ["dziś", "today"], "Открыть турниры": ["Otwórz turnieje", "Open tournaments"],
    "Уточняйте по телефону": ["Zapytaj telefonicznie", "Ask by phone"], "уточняйте": ["zapytaj", "ask"],
    "Цены скоро появятся": ["Ceny wkrótce", "Prices coming soon"], "Не удалось загрузить цены": ["Nie udało się wczytać cen", "Couldn't load prices"],
    "Лучшее предложение": ["Najlepsza oferta", "Best deal"], "Подробнее в разделе Клуб": ["Szczegóły w sekcji Klub", "Details in the Club tab"],
    "Забронировать место": ["Zarezerwuj miejsce", "Book a seat"], "Выбрать время и компьютер": ["Wybierz godzinę i komputer", "Pick a time and PC"],
    "Открыть на карте": ["Otwórz na mapie", "Open in maps"], "Сообщество игроков": ["Społeczność graczy", "Player community"],
    "Сайт клуба": ["Strona klubu", "Club website"], "Мой логин в клубе": ["Mój login w klubie", "My club login"],
    "Логин в клубе": ["Login w klubie", "Club login"], "Сохранить": ["Zapisz", "Save"],
    "Логин, под которым вы играете в HardPoint.": ["Login, którego używasz w HardPoint.", "The login you use at HardPoint."],
    "Логин сохранён.": ["Login zapisany.", "Login saved."], "Не удалось.": ["Nie udało się.", "Failed."],
    "твой_логин": ["twój_login", "your_login"],
    "Компьютерный клуб в Щецине · CS2 и турниры HardPoint Series": ["Klub komputerowy w Szczecinie · CS2 i turnieje HardPoint Series", "Computer club in Szczecin · CS2 and HardPoint Series tournaments"],
    // prices (generic parts; club-specific texts live in club_info.json → i18n)
    "zł/ч": ["zł/h", "zł/h"], "За час": ["Za godzinę", "Per hour"], "Пакеты PC": ["Pakiety PC", "PC packages"],
    "Ночные": ["Nocne", "Night"], "Абонементы": ["Karnety", "Passes"], "без срока действия": ["bez terminu ważności", "no expiry"],
    "разовые": ["jednorazowe", "single use"], "до 4 человек": ["do 4 osób", "up to 4 people"],
    "без лимита в часы работы": ["bez limitu w godzinach otwarcia", "unlimited during opening hours"],
    // days of week
    "Пн – Чт": ["Pn – Czw", "Mon – Thu"], "Пт – Сб": ["Pt – Sob", "Fri – Sat"], "Вс": ["Nd", "Sun"],
    "Пн–Чт": ["Pn–Czw", "Mon–Thu"], "понедельник 04:00": ["poniedziałek 04:00", "Monday 04:00"],
    // tournaments overview
    "Открыта регистрация": ["Zapisy otwarte", "Registration open"], "Набор открыт": ["Zapisy otwarte", "Sign-ups open"],
    "CS2 · HardPoint Szczecin · призовые часы": ["CS2 · HardPoint Szczecin · godziny gry w nagrodę", "CS2 · HardPoint Szczecin · free play hours as prizes"],
    "форматa": ["formaty", "formats"], "слотов": ["miejsc", "slots"], "Статус": ["Status", "Status"],
    "Игрок": ["Gracz", "Player"], "Капитан": ["Kapitan", "Captain"], "гость": ["gość", "guest"],
    "Твой следующий шаг": ["Twój następny krok", "Your next step"], "Выбери действие": ["Wybierz akcję", "Choose an action"],
    "Укажи FACEIT nickname, вступи по коду или создай команду.": ["Podaj nick FACEIT, dołącz kodem lub utwórz drużynę.", "Enter your FACEIT nickname, join with a code or create a team."],
    "Начать": ["Zacznij", "Start"], "Моя команда": ["Moja drużyna", "My team"], "Форматы": ["Formaty", "Formats"],
    "5 игроков · приз 8 ч игры": ["5 graczy · nagroda 8 h gry", "5 players · prize 8 h of play"],
    "2 игрока · приз 4 ч игры": ["2 graczy · nagroda 4 h gry", "2 players · prize 4 h of play"],
    "Как проходит турнир": ["Jak przebiega turniej", "How the tournament works"],
    "Команда и запись — до воскресенья 23:59": ["Drużyna i zapis — do niedzieli 23:59", "Team and sign-up — by Sunday 23:59"],
    "Собери состав, капитан записывает команду на турнир недели": ["Zbierz skład, kapitan zapisuje drużynę na turniej tygodnia", "Build your roster, the captain enters the team into the weekly tournament"],
    "Сетка — в понедельник в 04:00": ["Drabinka — w poniedziałek o 04:00", "Bracket — Monday at 04:00"],
    "Бот сам составит пары, нужно минимум 4 команды": ["Bot sam ułoży pary, potrzeba minimum 4 drużyn", "The bot pairs teams itself, at least 4 teams needed"],
    "Матчи на FACEIT": ["Mecze na FACEIT", "Matches on FACEIT"],
    "Один матч до победы (BO1), оба капитана вносят счёт": ["Jeden mecz do zwycięstwa (BO1), obaj kapitanowie wpisują wynik", "One match decides it (BO1), both captains report the score"],
    "Призы": ["Nagrody", "Prizes"], "Победители получают часы игры в клубе": ["Zwycięzcy dostają godziny gry w klubie", "Winners get play hours at the club"],
    "HardPoint Hub на FACEIT": ["HardPoint Hub na FACEIT", "HardPoint Hub on FACEIT"],
    "Вступи заранее — здесь проходят матчи": ["Dołącz wcześniej — tu odbywają się mecze", "Join in advance — matches are played here"],
    "Пока без команды": ["Na razie bez drużyny", "No team yet"], "Вступи по коду или создай свою": ["Dołącz kodem lub utwórz własną", "Join with a code or create your own"],
    "Пригласить": ["Zaproś", "Invite"], "Состав полный": ["Skład pełny", "Roster full"],
    // next step
    "Зарегистрируйся": ["Zarejestruj się", "Sign up"],
    "Укажи ник FACEIT, потом вступи в команду или создай свою. Это займёт минуту.": ["Podaj nick FACEIT, potem dołącz do drużyny lub utwórz własną. To zajmie minutę.", "Enter your FACEIT nick, then join a team or create one. It takes a minute."],
    "Начать регистрацию": ["Rozpocznij rejestrację", "Start sign-up"], "Заявку отклонили": ["Zgłoszenie odrzucone", "Application rejected"],
    "Можно подать новую заявку или вступить в другую команду.": ["Możesz złożyć nowe zgłoszenie lub dołączyć do innej drużyny.", "You can apply again or join another team."],
    "Подать заявку": ["Złóż zgłoszenie", "Apply"], "Найди команду": ["Znajdź drużynę", "Find a team"],
    "Вступи по коду капитана или создай свою команду.": ["Dołącz kodem kapitana lub utwórz własną drużynę.", "Join with the captain's code or create your own team."],
    "Продолжить": ["Dalej", "Continue"], "Пригласить игроков": ["Zaproś graczy", "Invite players"],
    "Ваш турнир идёт": ["Wasz turniej trwa", "Your tournament is on"],
    "Смотри пары в сетке и вноси счёт после матча.": ["Sprawdź pary w drabince i wpisz wynik po meczu.", "Check the pairings and report the score after the match."],
    "Сетка LIVE": ["Drabinka LIVE", "LIVE bracket"], "Команда записана на эту неделю": ["Drużyna zapisana na ten tydzień", "Team entered for this week"],
    "Запись закрывается в воскресенье в 23:59, сетка появится в понедельник в 04:00 (нужно минимум 4 команды).": ["Zapisy kończą się w niedzielę o 23:59, drabinka pojawi się w poniedziałek o 04:00 (minimum 4 drużyny).", "Sign-up closes Sunday 23:59, the bracket appears Monday 04:00 (at least 4 teams needed)."],
    "Команда в резерве": ["Drużyna w rezerwie", "Team on the reserve list"],
    "В сетке этой недели не хватило мест — запишитесь на следующую.": ["W tym tygodniu zabrakło miejsc — zapiszcie się na następny.", "This week's bracket is full — sign up for the next one."],
    "Заявка на проверке": ["Zgłoszenie w weryfikacji", "Application under review"], "Состав собран.": ["Skład kompletny.", "Roster complete."],
    "Отправь игрокам код команды — они вступят через «Заявку».": ["Wyślij graczom kod drużyny — dołączą przez „Zgłoszenie”.", "Send players the team code — they join via “Sign-up”."],
    "Капитан ещё добирает игроков.": ["Kapitan jeszcze kompletuje graczy.", "The captain is still recruiting players."],
    "Запиши команду на турнир недели": ["Zapisz drużynę na turniej tygodnia", "Enter your team into this week's tournament"],
    "Состав собран. Запись до воскресенья 23:59, сетка — в понедельник в 04:00.": ["Skład kompletny. Zapisy do niedzieli 23:59, drabinka — w poniedziałek o 04:00.", "Roster complete. Sign-up until Sunday 23:59, bracket on Monday 04:00."],
    "Записаться на турнир": ["Zapisz się na turniej", "Enter the tournament"], "Состав собран": ["Skład kompletny", "Roster complete"],
    "Капитан должен записать команду на турнир этой недели.": ["Kapitan musi zapisać drużynę na turniej tego tygodnia.", "The captain needs to enter the team into this week's tournament."],
    "Команда записана.": ["Drużyna zapisana.", "Team entered."], "Не удалось записать команду.": ["Nie udało się zapisać drużyny.", "Couldn't enter the team."],
    // statuses
    "Набор": ["Zapisy", "Sign-ups"], "Идёт": ["Trwa", "Live"], "Завершён": ["Zakończony", "Finished"],
    "На проверке": ["W weryfikacji", "Under review"], "Отклонена": ["Odrzucona", "Rejected"], "Сыгран": ["Rozegrany", "Played"],
    "Скоро": ["Wkrótce", "Soon"], "Проход без игры": ["Awans bez gry", "Bye"], "⚠ Спор · решает админ": ["⚠ Spór · decyduje admin", "⚠ Dispute · admin decides"],
    // wizard
    "FACEIT аккаунт": ["Konto FACEIT", "FACEIT account"], "Как будешь играть?": ["Jak zagrasz?", "How will you play?"],
    "Вступить по коду": ["Dołącz kodem", "Join with a code"], "Новая команда": ["Nowa drużyna", "New team"], "Готово": ["Gotowe", "Done"],
    "Регистрация": ["Rejestracja", "Sign-up"],
    "Матчи турнира проходят на FACEIT. Напиши свой ник там — мы проверим, что он существует.": ["Mecze turnieju odbywają się na FACEIT. Wpisz swój nick stamtąd — sprawdzimy, czy istnieje.", "Tournament matches are played on FACEIT. Enter your nick there — we'll check that it exists."],
    "Ник на FACEIT": ["Nick na FACEIT", "FACEIT nick"], "твой_ник": ["twój_nick", "your_nick"], "Дальше →": ["Dalej →", "Next →"],
    "У меня есть код команды": ["Mam kod drużyny", "I have a team code"], "Капитан уже создал команду и дал код": ["Kapitan już utworzył drużynę i dał kod", "The captain already created a team and gave you a code"],
    "Создать свою команду": ["Utwórz własną drużynę", "Create your own team"], "Ты капитан: соберёшь состав сам": ["Jesteś kapitanem: sam zbierzesz skład", "You're the captain: you build the roster"],
    "изменить": ["zmień", "change"], "Введи код, который дал капитан. Он выглядит так:": ["Wpisz kod od kapitana. Wygląda tak:", "Enter the code from your captain. It looks like this:"],
    "Код команды": ["Kod drużyny", "Team code"], "Вступить в команду": ["Dołącz do drużyny", "Join the team"], "Формат": ["Format", "Format"],
    "Full Squad · 5 игроков": ["Full Squad · 5 graczy", "Full Squad · 5 players"], "Duo Strike · 2 игрока": ["Duo Strike · 2 graczy", "Duo Strike · 2 players"],
    "приз 8 ч игры": ["nagroda 8 h gry", "prize 8 h of play"], "приз 4 ч игры": ["nagroda 4 h gry", "prize 4 h of play"],
    "Название команды": ["Nazwa drużyny", "Team name"],
    "Заявку проверит админ, после этого команда попадёт в сетку.": ["Zgłoszenie sprawdzi admin, potem drużyna trafi do drabinki.", "An admin reviews the application, then the team joins the bracket."],
    "Код для игроков": ["Kod dla graczy", "Code for players"], "Отправить код в Telegram": ["Wyślij kod w Telegramie", "Send the code via Telegram"],
    "Включи уведомления о матчах": ["Włącz powiadomienia o meczach", "Turn on match notifications"], "Напиши": ["Napisz", "Message"],
    "боту, иначе он не сможет написать тебе, когда начнётся матч.": ["do bota, inaczej nie napisze do ciebie, gdy zacznie się mecz.", "the bot, otherwise it can't message you when the match starts."],
    "Открыть бота →": ["Otwórz bota →", "Open the bot →"], "Открыть бота": ["Otwórz bota", "Open the bot"], "К турниру": ["Do turnieju", "To the tournament"],
    "Подождите...": ["Chwileczkę...", "Please wait..."], "Напиши ник, под которым играешь на FACEIT.": ["Wpisz nick, którego używasz na FACEIT.", "Enter the nick you use on FACEIT."],
    "Проверяем ник на FACEIT...": ["Sprawdzamy nick na FACEIT...", "Checking your FACEIT nick..."],
    "Не удалось сохранить. Попробуй ещё раз.": ["Nie udało się zapisać. Spróbuj ponownie.", "Couldn't save. Try again."],
    "Введи код от капитана.": ["Wpisz kod od kapitana.", "Enter the code from your captain."],
    "Капитан увидит тебя в составе. Сетка турнира появится в понедельник в 04:00.": ["Kapitan zobaczy cię w składzie. Drabinka pojawi się w poniedziałek o 04:00.", "The captain will see you on the roster. The bracket appears Monday 04:00."],
    "Код не подошёл. Проверь его у капитана.": ["Kod nie pasuje. Sprawdź go u kapitana.", "The code didn't work. Check it with your captain."],
    "Придумай название команды.": ["Wymyśl nazwę drużyny.", "Come up with a team name."], "Заявка отправлена": ["Zgłoszenie wysłane", "Application sent"],
    "Не удалось отправить заявку. Попробуй ещё раз.": ["Nie udało się wysłać zgłoszenia. Spróbuj ponownie.", "Couldn't send the application. Try again."],
    "Откройте из Telegram, чтобы участвовать в турнирах.": ["Otwórz w Telegramie, aby brać udział w turniejach.", "Open in Telegram to join tournaments."],
    // LIVE
    "Сетка": ["Drabinka", "Bracket"], "Загрузка...": ["Ładowanie...", "Loading..."], "Финал": ["Finał", "Final"], "Матч за 3-е место": ["Mecz o 3. miejsce", "Third-place match"],
    "Полуфинал": ["Półfinał", "Semi-final"], "1/4 финала": ["Ćwierćfinał", "Quarter-final"], "1/8 финала": ["1/8 finału", "Round of 16"],
    "Записаться": ["Zapisz się", "Sign up"], "Чемпион недели": ["Mistrz tygodnia", "Champion of the week"], "Твой матч": ["Twój mecz", "Your match"],
    "Ждём соперника": ["Czekamy na rywala", "Waiting for opponent"], "Открыть комнату FACEIT ↗": ["Otwórz pokój FACEIT ↗", "Open FACEIT room ↗"],
    "Добавить комнату FACEIT": ["Dodaj pokój FACEIT", "Add FACEIT room"], "✓ Ваш счёт отправлен · ждём соперника": ["✓ Wasz wynik wysłany · czekamy na rywala", "✓ Your score is sent · waiting for opponent"],
    "Изменить счёт": ["Zmień wynik", "Change score"], "Внести счёт": ["Wpisz wynik", "Report score"], "Засчитать счёт": ["Zatwierdź wynik", "Confirm score"],
    "Как админ": ["Jako admin", "As admin"], "Команда 1": ["Drużyna 1", "Team 1"], "Команда 2": ["Drużyna 2", "Team 2"], "Отправить": ["Wyślij", "Send"],
    "Готово.": ["Gotowe.", "Done."], "Не удалось отправить счёт.": ["Nie udało się wysłać wyniku.", "Couldn't send the score."],
    "⚠️ Не удалось загрузить.": ["⚠️ Nie udało się wczytać.", "⚠️ Couldn't load."], "1. Создать матч в Hub FACEIT ↗": ["1. Utwórz mecz w Hubie FACEIT ↗", "1. Create the match in the FACEIT Hub ↗"],
    "2. Вставьте ссылку на комнату": ["2. Wklej link do pokoju", "2. Paste the room link"], "Сохранить ссылку": ["Zapisz link", "Save link"],
    "Сохранено.": ["Zapisano.", "Saved."], "Не удалось сохранить ссылку.": ["Nie udało się zapisać linku.", "Couldn't save the link."],
    // standings / teams / admin
    "Рейтинг": ["Ranking", "Ranking"], "Команды": ["Drużyny", "Teams"], "очк.": ["pkt", "pts"], "новая": ["nowa", "new"],
    "Пока нет команд": ["Na razie brak drużyn", "No teams yet"], "Стань первым — подай заявку во вкладке «Заявка»": ["Bądź pierwszy — złóż zgłoszenie w zakładce „Zgłoszenie”", "Be the first — apply in the “Sign-up” tab"],
    "Рейтинг появится после первых матчей": ["Ranking pojawi się po pierwszych meczach", "The ranking appears after the first matches"],
    "Рейтинг виден в Telegram": ["Ranking widać w Telegramie", "The ranking is visible in Telegram"],
    "Открой приложение через бота, чтобы увидеть команды и очки": ["Otwórz aplikację przez bota, aby zobaczyć drużyny i punkty", "Open the app via the bot to see teams and points"],
    "Заявки команд на проверке": ["Zgłoszenia drużyn do weryfikacji", "Team applications to review"], "Раздел для администратора": ["Sekcja dla administratora", "Admin section"],
    "Здесь принимают заявки команд": ["Tutaj zatwierdza się zgłoszenia drużyn", "Team applications are approved here"],
    "Новых заявок нет": ["Brak nowych zgłoszeń", "No new applications"], "Когда капитан подаст заявку, она появится здесь": ["Gdy kapitan złoży zgłoszenie, pojawi się tutaj", "When a captain applies, it shows up here"],
    "Принять": ["Przyjmij", "Approve"], "Отклонить": ["Odrzuć", "Reject"], "Принята.": ["Przyjęta.", "Approved."],
    // team sheet
    "Команда": ["Drużyna", "Team"], "Логотип команды": ["Logo drużyny", "Team logo"],
    "Квадратная картинка PNG или JPG. Её увидят в таблице и в сетке.": ["Kwadratowy obrazek PNG lub JPG. Będzie widoczny w tabeli i drabince.", "A square PNG or JPG. It shows in the standings and the bracket."],
    "Загрузить": ["Wgraj", "Upload"], "Убрать": ["Usuń", "Remove"], "Пригласить игрока": ["Zaproś gracza", "Invite a player"],
    "Скопировать": ["Kopiuj", "Copy"], "Скопировано ✓": ["Skopiowano ✓", "Copied ✓"], "Отправить в Telegram": ["Wyślij w Telegramie", "Send via Telegram"],
    "Убираем...": ["Usuwamy...", "Removing..."], "Загружаем...": ["Wgrywamy...", "Uploading..."], "Не удалось сохранить логотип.": ["Nie udało się zapisać logo.", "Couldn't save the logo."],
    "Не получилось открыть картинку. Попробуй PNG или JPG.": ["Nie udało się otworzyć obrazka. Spróbuj PNG lub JPG.", "Couldn't open the image. Try PNG or JPG."],
    "Вступай в команду HardPoint Series!": ["Dołącz do drużyny HardPoint Series!", "Join my HardPoint Series team!"], "Код:": ["Kod:", "Code:"],
    // server messages
    "В этом сезоне у вас уже есть команда": ["W tym sezonie masz już drużynę", "You already have a team this season"],
    "Для этого матча счёт внести нельзя.": ["Dla tego meczu nie można wpisać wyniku.", "You can't report a score for this match."],
    "Доступно только админу": ["Dostępne tylko dla admina", "Admins only"],
    "Команда ещё не подтверждена администратором": ["Drużyna nie została jeszcze zatwierdzona przez admina", "The team isn't approved by an admin yet"],
    "Команда не найдена": ["Nie znaleziono drużyny", "Team not found"], "Логотип убран": ["Logo usunięte", "Logo removed"],
    "Матч не найден": ["Nie znaleziono meczu", "Match not found"], "Матч не найден.": ["Nie znaleziono meczu.", "Match not found."],
    "Неверный статус заявки": ["Nieprawidłowy status zgłoszenia", "Invalid application status"], "Неверный формат данных": ["Nieprawidłowe dane", "Invalid data"],
    "Нет активного сезона": ["Brak aktywnego sezonu", "No active season"], "Никнейм не найден на FACEIT": ["Nie znaleziono nicku na FACEIT", "Nickname not found on FACEIT"],
    "Ничьей быть не может — укажите победителя.": ["Nie może być remisu — wskaż zwycięzcę.", "There can't be a draw — pick a winner."],
    "Нужна ссылка вида https://www.faceit.com/…/room/…": ["Potrzebny link w formacie https://www.faceit.com/…/room/…", "A link like https://www.faceit.com/…/room/… is needed"],
    "Регистрация на этот турнир закрыта": ["Zapisy na ten turniej są zamknięte", "Sign-up for this tournament is closed"],
    "Результат может внести только капитан команды": ["Wynik może wpisać tylko kapitan drużyny", "Only the team captain can report the result"],
    "Сетка будет сгенерирована в понедельник в 04:00": ["Drabinka zostanie utworzona w poniedziałek o 04:00", "The bracket is generated on Monday at 04:00"],
    "Сначала создай или вступи в команду": ["Najpierw utwórz drużynę lub do niej dołącz", "Create or join a team first"],
    "Сначала укажите игровой ник для этой дисциплины": ["Najpierw podaj nick do tej gry", "Enter your in-game nick for this game first"],
    "Ссылка на комнату сохранена.": ["Link do pokoju zapisany.", "Room link saved."],
    "Ссылку добавляют капитаны этих команд или админ.": ["Link dodają kapitanowie tych drużyn lub admin.", "The link is added by these teams' captains or an admin."],
    "Счёт вносят только капитаны этих команд.": ["Wynik wpisują tylko kapitanowie tych drużyn.", "Only these teams' captains report the score."],
    "Счёт засчитан администратором.": ["Wynik zatwierdzony przez admina.", "Score confirmed by an admin."],
    "Укажите FACEIT никнейм": ["Podaj nick FACEIT", "Enter your FACEIT nickname"], "Логин слишком длинный": ["Login jest za długi", "Login is too long"],
    "Выберите дисциплину CS2": ["Wybierz grę CS2", "Choose CS2"], "Выберите формат CS2": ["Wybierz format CS2", "Choose a CS2 format"],
    "Для этой дисциплины нет активного сезона": ["Dla tej gry nie ma aktywnego sezonu", "There's no active season for this game"],
    "Неверный формат CS2": ["Nieprawidłowy format CS2", "Invalid CS2 format"],
  };

  // ── Patterns: [regex, (match, lang) => text] ──
  const L = (lang, pl, en) => (lang === "pl" ? pl : en);
  const hoursWord = (n, lang) => L(lang, plPl(n, "godzina", "godziny", "godzin"), plEn(n, "hour", "hours"));
  const teamsWord = (n, lang) => L(lang, plPl(n, "drużyna", "drużyny", "drużyn"), plEn(n, "team", "teams"));
  const P = [
    [/^Открыто до (.+)$/, (m, l) => L(l, `Otwarte do ${m[1]}`, `Open until ${m[1]}`)],
    [/^Откроемся в (.+)$/, (m, l) => L(l, `Otwieramy o ${m[1]}`, `Opens at ${m[1]}`)],
    [/^Сегодня (.+)$/, (m, l) => L(l, `Dziś ${m[1]}`, `Today ${m[1]}`)],
    [/^(\d+) д (\d+) ч$/, (m, l) => L(l, `${m[1]} d ${m[2]} h`, `${m[1]}d ${m[2]}h`)],
    [/^(\d+) ч (\d+) мин$/, (m, l) => L(l, `${m[1]} h ${m[2]} min`, `${m[1]}h ${m[2]}m`)],
    [/^(\d+) мин$/, m => `${m[1]} min`],
    [/^(.*\d) zł\/ч$/, m => `${m[1]} zł/h`],
    [/^сейчас$/, (m, l) => L(l, "teraz", "now")],
    [/^(\d+) (?:час|часа|часов)$/, (m, l) => `${m[1]} ${hoursWord(m[1], l)}`],
    [/^(\d+) (?:день|дня|дней)$/, (m, l) => L(l, `${m[1]} ${Number(m[1]) === 1 ? "dzień" : "dni"}`, `${m[1]} ${plEn(m[1], "day", "days")}`)],
    [/^экономия (\d+) zł$/, (m, l) => L(l, `oszczędzasz ${m[1]} zł`, `save ${m[1]} zł`)],
    [/^≈ (\d+) zł \/ день$/, (m, l) => L(l, `≈ ${m[1]} zł / dzień`, `≈ ${m[1]} zł / day`)],
    [/^с (\d\d:\d\d)$/, (m, l) => L(l, `od ${m[1]}`, `from ${m[1]}`)],
    [/^до (\d\d:\d\d)$/, (m, l) => L(l, `do ${m[1]}`, `until ${m[1]}`)],
    [/^до$/, (m, l) => L(l, "do", "to")],
    [/^(\d+) (?:игрок|игрока|игроков)$/, (m, l) => L(l, `${m[1]} ${plPl(m[1], "gracz", "graczy", "graczy")}`, `${m[1]} ${plEn(m[1], "player", "players")}`)],
    [/^(🏆|⚠️?|✓)\s+(.+)$/u, (m) => { const t = tr(m[2]); return t == null ? null : `${m[1]} ${t}`; }],
    [/^Раунд (\d+)$/, (m, l) => L(l, `Runda ${m[1]}`, `Round ${m[1]}`)],
    [/^Шаг (\d+) из (\d+)$/, (m, l) => L(l, `Krok ${m[1]} z ${m[2]}`, `Step ${m[1]} of ${m[2]}`)],
    [/^Собери состав: (\d+) из (\d+)$/, (m, l) => L(l, `Zbierz skład: ${m[1]} z ${m[2]}`, `Build the roster: ${m[1]} of ${m[2]}`)],
    [/^Пока собирай состав: (\d+) из (\d+)\.$/, (m, l) => L(l, `Na razie zbieraj skład: ${m[1]} z ${m[2]}.`, `Keep building the roster: ${m[1]} of ${m[2]}.`)],
    [/^игроков (\d+) из (.+)$/, (m, l) => L(l, `graczy ${m[1]} z ${m[2]}`, `players ${m[1]} of ${m[2]}`)],
    [/^сыграно (\d+) из (\d+)$/, (m, l) => L(l, `rozegrano ${m[1]} z ${m[2]}`, `played ${m[1]} of ${m[2]}`)],
    [/^игр (\d+)$/, (m, l) => L(l, `meczy ${m[1]}`, `games ${m[1]}`)],
    [/^капитан (.+)$/, (m, l) => L(l, `kapitan ${m[1]}`, `captain ${m[1]}`)],
    [/^(\d+) (?:команда|команды|команд)$/, (m, l) => `${m[1]} ${teamsWord(m[1], l)}`],
    [/^записано (\d+) (?:команда|команды|команд)$/, (m, l) => L(l, `zapisano ${m[1]} ${teamsWord(m[1], l)}`, `${m[1]} ${teamsWord(m[1], l)} signed up`)],
    [/^Сейчас идёт набор$/, (m, l) => L(l, "Trwają zapisy", "Sign-ups are open")],
    [/^Команды · (\d+)$/, (m, l) => L(l, `Drużyny · ${m[1]}`, `Teams · ${m[1]}`)],
    [/^Ты в команде «(.*)»$/, (m, l) => L(l, `Jesteś w drużynie „${m[1]}”`, `You're in team “${m[1]}”`)],
    [/^Ник «(.*)» не найден на FACEIT\. Проверь написание\.$/, (m, l) => L(l, `Nie znaleziono nicku „${m[1]}” na FACEIT. Sprawdź pisownię.`, `Nick “${m[1]}” wasn't found on FACEIT. Check the spelling.`)],
    [/^Админ проверит команду «(.*)»\. (.*)$/, (m, l) => L(l, `Admin sprawdzi drużynę „${m[1]}”. `, `An admin will review team “${m[1]}”. `) + (tr(m[2]) ?? m[2])],
    [/^Команда «(.*)» \((.+)\) на проверке у админа\. А пока позови игроков — отправь им этот код:$/, (m, l) => L(l, `Drużyna „${m[1]}” (${m[2]}) czeka na weryfikację admina. W międzyczasie zaproś graczy — wyślij im ten kod:`, `Team “${m[1]}” (${m[2]}) is awaiting admin review. Meanwhile invite players — send them this code:`)],
    [/^FACEIT никнейм «(.*)» не найден\. Проверьте правильность$/, (m, l) => L(l, `Nie znaleziono nicku FACEIT „${m[1]}”. Sprawdź pisownię`, `FACEIT nickname “${m[1]}” not found. Check the spelling`)],
    [/^Команда зарегистрирована! Всего команд: (\d+)$/, (m, l) => L(l, `Drużyna zapisana! Wszystkich drużyn: ${m[1]}`, `Team entered! Teams in total: ${m[1]}`)],
    [/^Сейчас регистрация на (.+) закрыта$/, (m, l) => L(l, `Zapisy na ${m[1]} są teraz zamknięte`, `Sign-up for ${m[1]} is closed now`)],
  ];

  let lang = "ru";
  const club = {};          // extra phrases from club_info.json → i18n
  const idx = l => (l === "pl" ? 0 : 1);

  function tr(text) {
    if (lang === "ru" || !text) return null;
    if (club[text] && club[text][lang]) return club[text][lang];
    if (D[text]) return D[text][idx(lang)];
    for (const [re, fn] of P) { const m = text.match(re); if (m) { const out = fn(m, lang); if (out != null) return out; } }
    if (text.includes(" · ")) {
      const parts = text.split(" · ");
      const done = parts.map(p => tr(p));
      if (done.some(Boolean)) return parts.map((p, i) => done[i] ?? p).join(" · ");
    }
    return null;
  }

  // ── DOM layer: remember the Russian original of every text node / attribute ──
  const orig = new WeakMap();   // text node -> {src, out}
  const ATTRS = ["placeholder", "aria-label", "title"];
  let busy = false;

  function translateText(node) {
    const cur = node.nodeValue;
    let rec = orig.get(node);
    if (!rec || (cur !== rec.out && cur !== rec.src)) { rec = { src: cur, out: cur }; orig.set(node, rec); }
    const src = rec.src;
    const trimmed = src.trim();
    if (!trimmed || !/[А-Яа-яЁё]/.test(trimmed)) { rec.out = src; return; }
    const t = tr(trimmed);
    const next = t == null ? src : src.replace(trimmed, t);
    rec.out = next;
    if (node.nodeValue !== next) node.nodeValue = next;
  }
  function translateAttrs(el) {
    if (!el.hasAttribute) return;
    for (const a of ATTRS) {
      if (!el.hasAttribute(a)) continue;
      const key = `data-i18n-${a}`;
      const cur = el.getAttribute(a);
      let src = el.getAttribute(key);
      const lastOut = el.__i18nOut && el.__i18nOut[a];
      if (src == null || (cur !== lastOut && cur !== src)) { src = cur; el.setAttribute(key, src); }
      const t = tr(src.trim());
      const next = t == null ? src : t;
      (el.__i18nOut ||= {})[a] = next;
      if (cur !== next) el.setAttribute(a, next);
    }
  }
  function walk(root) {
    if (!root) return;
    if (root.nodeType === 3) { translateText(root); return; }
    if (root.nodeType !== 1 || root.closest?.("[data-no-i18n]")) return;
    if (root.tagName === "SCRIPT" || root.tagName === "STYLE") return;
    translateAttrs(root);
    const tw = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
    let n = tw.nextNode();
    while (n) {
      if (n.nodeType === 3) translateText(n);
      else if (n.tagName !== "SCRIPT" && n.tagName !== "STYLE") translateAttrs(n);
      n = tw.nextNode();
    }
  }
  function apply() { busy = true; try { walk(document.body); } finally { busy = false; } }

  const observer = new MutationObserver(list => {
    if (busy) return;
    busy = true;
    try {
      for (const m of list) {
        if (m.type === "characterData") translateText(m.target);
        else if (m.type === "attributes") translateAttrs(m.target);
        else m.addedNodes.forEach(walk);
      }
    } finally { busy = false; }
  });

  // ── Language choice ──
  function detect() {
    try { const saved = localStorage.getItem(STORE_KEY); if (LANGS.includes(saved)) return saved; } catch { /* private mode */ }
    const code = (window.Telegram?.WebApp?.initDataUnsafe?.user?.language_code || navigator.language || "").toLowerCase();
    if (code.startsWith("pl")) return "pl";
    if (/^(ru|uk|be|kk)/.test(code)) return "ru";
    return code ? "en" : "pl";
  }
  // Tell the bot which language to use in chat messages (manual = picked by the person).
  function syncChatLang(manual) {
    const initData = window.Telegram?.WebApp?.initData;
    if (!initData) return;
    fetch("/api/lang", {
      method: "POST",
      headers: { "X-Telegram-Init-Data": initData, "Content-Type": "application/json" },
      body: JSON.stringify({ lang, manual }),
    }).catch(() => { /* not critical */ });
  }
  function savedLang() {
    try { return LANGS.includes(localStorage.getItem(STORE_KEY)); } catch { return false; }
  }
  function renderSwitch() {
    document.querySelectorAll("#lang-switch button[data-lang]").forEach(b => {
      const on = b.dataset.lang === lang;
      b.classList.toggle("is-current", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }
  function setLang(next, save) {
    if (!LANGS.includes(next)) return;
    lang = next;
    document.documentElement.lang = lang;
    if (save) { try { localStorage.setItem(STORE_KEY, lang); } catch { /* ignore */ } }
    apply();
    renderSwitch();
    if (save) syncChatLang(true);
  }

  window.hpI18n = {
    get lang() { return lang; },
    set: l => setLang(l, true),
    t: text => tr(text) ?? text,
    addClubPhrases(map) {
      if (!map || typeof map !== "object") return;
      for (const [ru, v] of Object.entries(map)) if (v && typeof v === "object") club[ru] = v;
      apply();
    },
  };

  function start() {
    lang = detect();
    document.documentElement.lang = lang;
    document.querySelector("#lang-switch")?.addEventListener("click", e => {
      const b = e.target.closest("button[data-lang]");
      if (b) { setLang(b.dataset.lang, true); window.Telegram?.WebApp?.HapticFeedback?.selectionChanged(); }
    });
    apply();
    renderSwitch();
    syncChatLang(savedLang());
    observer.observe(document.body, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
