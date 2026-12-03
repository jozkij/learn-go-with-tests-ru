# WebSockets

[**Весь код этой главы можно найти здесь**](https://github.com/quii/learn-go-with-tests/tree/main/websockets)

В этой главе мы научимся пользоваться WebSockets, чтобы улучшить наше приложение.

## Что у нас уже есть

В кодовой базе нашего покера два приложения

* _Консольное приложение_. Просит пользователя ввести число игроков в игре. Дальше оно сообщает игрокам текущий размер блайнда (обязательной ставки), который со временем растёт. В любой момент пользователь может ввести `"{Playername} wins"`, чтобы закончить игру и записать победителя в хранилище.
* _Веб-приложение_. Позволяет записывать победителей игр и показывает таблицу лиги. Пользуется тем же хранилищем, что и консольное приложение.

## Что дальше

Продакт-оунер в восторге от консольного приложения, но хочет перенести эту функциональность в браузер. Она представляет себе веб-страницу с текстовым полем, куда пользователь вводит число игроков. Когда он отправляет форму, страница показывает размер блайнда и сама обновляет его, когда приходит время. Как и в консольном приложении, пользователь может объявить победителя, и тот сохранится в базе данных.

На первый взгляд звучит довольно просто, но, как всегда, мы делаем упор на _итеративный_ подход к разработке.

Сначала нужно научиться отдавать HTML. До сих пор все наши HTTP-эндпоинты возвращали либо простой текст, либо JSON. _Можно_ было бы обойтись уже знакомыми приёмами (в конце концов, это всё строки), но для более чистого решения есть пакет [html/template](https://golang.org/pkg/html/template/).

Ещё нам нужно асинхронно отправлять пользователю сообщения вида `The blind is now *y*`, не перезагружая страницу. Для этого пригодятся [WebSockets](https://en.wikipedia.org/wiki/WebSocket).

> WebSocket — это протокол связи, который обеспечивает полнодуплексный канал обмена данными поверх одного TCP-соединения

Раз уж мы берёмся сразу за несколько технологий, тем важнее сначала сделать минимальный полезный кусок работы, а потом двигаться итерациями.

Поэтому первым делом мы сделаем веб-страницу с формой, через которую пользователь записывает победителя. Только вместо обычной отправки формы мы передадим данные на сервер через WebSocket, а сервер их сохранит.

После этого займёмся оповещениями о блайндах — к тому моменту у нас уже будет готова кое-какая инфраструктура.

### А как же тесты для JavaScript?

Для этого придётся написать немного JavaScript, но тесты к нему я писать не буду.

Конечно, это возможно, но чтобы не раздувать главу, объяснять я это не стану.

Извините, друзья. Уговорите O'Reilly заплатить мне за «Learn JavaScript with tests».

## Сначала пишем тест

Первым делом нужно отдавать пользователям HTML, когда они заходят на `/game`.

Напомню, как выглядит нужная часть кода нашего веб-сервера

```go
type PlayerServer struct {
	store PlayerStore
	http.Handler
}

const jsonContentType = "application/json"

func NewPlayerServer(store PlayerStore) *PlayerServer {
	p := new(PlayerServer)

	p.store = store

	router := http.NewServeMux()
	router.Handle("/league", http.HandlerFunc(p.leagueHandler))
	router.Handle("/players/", http.HandlerFunc(p.playersHandler))

	p.Handler = router

	return p
}
```

_Самое простое_, что можно сделать сейчас, — проверить, что на `GET /game` возвращается `200`.

```go
func TestGame(t *testing.T) {
	t.Run("GET /game returns 200", func(t *testing.T) {
		server := NewPlayerServer(&StubPlayerStore{})

		request, _ := http.NewRequest(http.MethodGet, "/game", nil)
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		assertStatus(t, response.Code, http.StatusOK)
	})
}
```

## Пробуем запустить тест

```
--- FAIL: TestGame (0.00s)
=== RUN   TestGame/GET_/game_returns_200
    --- FAIL: TestGame/GET_/game_returns_200 (0.00s)
    	server_test.go:109: did not get correct status, got 404, want 200
```

## Пишем ровно столько кода, чтобы тест прошёл

Роутер у сервера уже настроен, так что исправить это довольно легко.

Добавим в роутер

```go
router.Handle("/game", http.HandlerFunc(p.game))
```

А затем напишем метод `game`

```go
func (p *PlayerServer) game(w http.ResponseWriter, r *http.Request) {
	w.WriteHeader(http.StatusOK)
}
```

## Рефакторинг

Код сервера и так в порядке: новый код легко встал в уже хорошо структурированный.

Тест можно немного прибрать, добавив хелпер `newGameRequest`, который делает запрос к `/game`. Попробуйте написать его сами.

```go
func TestGame(t *testing.T) {
	t.Run("GET /game returns 200", func(t *testing.T) {
		server := NewPlayerServer(&StubPlayerStore{})

		request := newGameRequest()
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		assertStatus(t, response, http.StatusOK)
	})
}
```

Вы, наверное, заметили, что я поменял `assertStatus`: теперь он принимает `response`, а не `response.Code`. Мне кажется, так читается лучше.

Теперь эндпоинт должен возвращать HTML. Вот он

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Let's play poker</title>
</head>
<body>
<section id="game">
    <div id="declare-winner">
        <label for="winner">Winner</label>
        <input type="text" id="winner"/>
        <button id="winner-button">Declare winner</button>
    </div>
</section>
</body>
<script type="application/javascript">

    const submitWinnerButton = document.getElementById('winner-button')
    const winnerInput = document.getElementById('winner')

    if (window['WebSocket']) {
        const conn = new WebSocket('ws://' + document.location.host + '/ws')

        submitWinnerButton.onclick = event => {
            conn.send(winnerInput.value)
        }
    }
</script>
</html>
```

У нас очень простая веб-страница

* текстовое поле, куда пользователь вводит победителя;
* кнопка, которой он объявляет победителя;
* немного JavaScript, который открывает WebSocket-соединение с сервером и обрабатывает нажатие кнопки отправки.

`WebSocket` встроен в большинство современных браузеров, так что никакие библиотеки подключать не нужно. В старых браузерах страница работать не будет, но в нашем случае это нормально.

### Как проверить, что мы возвращаем правильную разметку?

Способов несколько. Как мы не раз повторяли в этой книге, важно, чтобы польза от тестов оправдывала их стоимость.

1. Написать браузерный тест, например на Selenium. Такие тесты самые «реалистичные»: они запускают настоящий браузер и имитируют действия пользователя. Они дают много уверенности, что система работает, но писать их сложнее, чем юнит-тесты, а работают они гораздо медленнее. Для нашего продукта это перебор.
2. Сравнивать строку целиком. Это _может_ сработать, но такие тесты получаются очень хрупкими. Стоит кому-нибудь поменять разметку — и тест падает, хотя на деле _ничего не сломалось_.
3. Проверять, что мы вызываем правильный шаблон. Для HTML мы возьмём библиотеку шаблонов из стандартной библиотеки (о ней чуть ниже). Можно внедрить _нечто_, что генерирует HTML, и шпионить за его вызовами, чтобы убедиться, что всё делаем правильно. Это повлияет на дизайн кода, а проверит не так уж много — разве что то, что мы передаём правильный файл шаблона. Шаблон в проекте будет всего один, так что вероятность ошибки здесь невелика.

Так что впервые в книге «Learn Go with Tests» мы не будем писать тест.

Положите разметку в файл `game.html`

Затем поменяйте только что написанный эндпоинт вот так

```go
func (p *PlayerServer) game(w http.ResponseWriter, r *http.Request) {
	tmpl, err := template.ParseFiles("game.html")

	if err != nil {
		http.Error(w, fmt.Sprintf("problem loading template %s", err.Error()), http.StatusInternalServerError)
		return
	}

	tmpl.Execute(w, nil)
}
```

[`html/template`](https://golang.org/pkg/html/template/) — это пакет Go для генерации HTML. Мы вызываем `template.ParseFiles` и передаём путь к html-файлу. Если ошибки нет, шаблон можно выполнить через `Execute` — он запишет результат в `io.Writer`. Мы хотим, чтобы он записал (`Write`) его в интернет, поэтому передаём наш `http.ResponseWriter`.

Раз теста мы не написали, разумно проверить веб-сервер вручную и убедиться, что всё работает, как задумано. Перейдите в `cmd/webserver` и запустите файл `main.go`. Откройте `http://localhost:5000/game`.

Вы _должны_ получить ошибку: шаблон не найден. Можно поменять путь, чтобы он был относительным для вашей папки, а можно положить копию `game.html` в директорию `cmd/webserver`. Я сделал симлинк (`ln -s ../../game.html game.html`) на файл в корне проекта: так мои правки сразу видны при запуске сервера.

Сделайте это, запустите снова — и увидите наш интерфейс.

Теперь нужно проверить, что когда сервер получает строку через WebSocket-соединение, он объявляет её победителем игры.

## Сначала пишем тест

Впервые мы подключим внешнюю библиотеку — чтобы работать с WebSockets.

Выполните `go get github.com/gorilla/websocket`

Эта команда скачает код отличной библиотеки [Gorilla WebSocket](https://github.com/gorilla/websocket). Теперь можно обновить тесты под новое требование.

```go
t.Run("when we get a message over a websocket it is a winner of a game", func(t *testing.T) {
	store := &StubPlayerStore{}
	winner := "Ruth"
	server := httptest.NewServer(NewPlayerServer(store))
	defer server.Close()

	wsURL := "ws" + strings.TrimPrefix(server.URL, "http") + "/ws"

	ws, _, err := websocket.DefaultDialer.Dial(wsURL, nil)
	if err != nil {
		t.Fatalf("could not open a ws connection on %s %v", wsURL, err)
	}
	defer ws.Close()

	if err := ws.WriteMessage(websocket.TextMessage, []byte(winner)); err != nil {
		t.Fatalf("could not send message over ws connection %v", err)
	}

	AssertPlayerWin(t, store, winner)
})
```

Не забудьте импортировать библиотеку `websocket`. Моя IDE сделала это сама, ваша тоже должна.

Чтобы проверить, что происходит со стороны браузера, нам нужно самим открыть WebSocket-соединение и что-нибудь в него записать.

Раньше тесты сервера просто вызывали его методы, а теперь нам нужно постоянное соединение с сервером. Для этого есть `httptest.NewServer`: он принимает `http.Handler`, запускает его и слушает входящие соединения.

Через `websocket.DefaultDialer.Dial` мы пытаемся подключиться к серверу, а затем отправить сообщение с нашим `winner`.

Наконец, проверяем хранилище игроков: записан ли победитель.

## Пробуем запустить тест

```
=== RUN   TestGame/when_we_get_a_message_over_a_websocket_it_is_a_winner_of_a_game
    --- FAIL: TestGame/when_we_get_a_message_over_a_websocket_it_is_a_winner_of_a_game (0.00s)
        server_test.go:124: could not open a ws connection on ws://127.0.0.1:55838/ws websocket: bad handshake
```

Мы ещё не научили сервер принимать WebSocket-соединения на `/ws`, так что рукопожатия не выходит.

## Пишем ровно столько кода, чтобы тест прошёл

Добавим в роутер ещё один маршрут

```go
router.Handle("/ws", http.HandlerFunc(p.webSocket))
```

Затем добавим новый обработчик `webSocket`

```go
func (p *PlayerServer) webSocket(w http.ResponseWriter, r *http.Request) {
	upgrader := websocket.Upgrader{
		ReadBufferSize:  1024,
		WriteBufferSize: 1024,
	}
	upgrader.Upgrade(w, r, nil)
}
```

Чтобы принять WebSocket-соединение, мы делаем `Upgrade` запроса. Если теперь перезапустить тест, получим следующую ошибку.

```
=== RUN   TestGame/when_we_get_a_message_over_a_websocket_it_is_a_winner_of_a_game
    --- FAIL: TestGame/when_we_get_a_message_over_a_websocket_it_is_a_winner_of_a_game (0.00s)
        server_test.go:132: got 0 calls to RecordWin want 1
```

Соединение открыто, теперь нужно дождаться сообщения и записать его как победителя.

```go
func (p *PlayerServer) webSocket(w http.ResponseWriter, r *http.Request) {
	upgrader := websocket.Upgrader{
		ReadBufferSize:  1024,
		WriteBufferSize: 1024,
	}
	conn, _ := upgrader.Upgrade(w, r, nil)
	_, winnerMsg, _ := conn.ReadMessage()
	p.store.RecordWin(string(winnerMsg))
}
```

(Да, сейчас мы игнорируем кучу ошибок!)

`conn.ReadMessage()` блокируется, пока в соединение не придёт сообщение. Как только оно пришло, передаём его в `RecordWin`. После этого WebSocket-соединение закроется.

Если запустить тест, он всё ещё падает.

Дело во времени. Между тем, как WebSocket-соединение прочитает сообщение, и тем, как запишется победа, проходит какое-то время, а тест заканчивается раньше. Это легко проверить, поставив короткий `time.Sleep` перед последней проверкой.

Пока так и оставим, но признаем: вставлять в тесты произвольные паузы — **очень плохая практика**.

```go
time.Sleep(10 * time.Millisecond)
AssertPlayerWin(t, store, winner)
```

## Рефакторинг

Чтобы тест заработал, мы нагрешили и в коде сервера, и в коде теста. Но помните: так нам проще всего работать.

У нас есть мерзкий, ужасный, но _работающий_ софт, прикрытый тестом. Теперь можно спокойно наводить красоту, зная, что мы случайно ничего не сломаем.

Начнём с кода сервера.

`upgrader` можно сделать неэкспортируемой переменной пакета: незачем заново объявлять его на каждый запрос WebSocket-соединения

```go
var wsUpgrader = websocket.Upgrader{
	ReadBufferSize:  1024,
	WriteBufferSize: 1024,
}

func (p *PlayerServer) webSocket(w http.ResponseWriter, r *http.Request) {
	conn, _ := wsUpgrader.Upgrade(w, r, nil)
	_, winnerMsg, _ := conn.ReadMessage()
	p.store.RecordWin(string(winnerMsg))
}
```

Вызов `template.ParseFiles("game.html")` выполняется на каждый `GET /game`, то есть на каждый запрос мы лезем в файловую систему, хотя заново разбирать шаблон незачем. Отрефакторим код, чтобы шаблон разбирался один раз в `NewPlayerServer`. Для этого функции придётся возвращать ошибку — на случай, если не получится прочитать шаблон с диска или разобрать его.

Вот нужные изменения в `PlayerServer`

```go
type PlayerServer struct {
	store PlayerStore
	http.Handler
	template *template.Template
}

const htmlTemplatePath = "game.html"

func NewPlayerServer(store PlayerStore) (*PlayerServer, error) {
	p := new(PlayerServer)

	tmpl, err := template.ParseFiles(htmlTemplatePath)

	if err != nil {
		return nil, fmt.Errorf("problem opening %s %v", htmlTemplatePath, err)
	}

	p.template = tmpl
	p.store = store

	router := http.NewServeMux()
	router.Handle("/league", http.HandlerFunc(p.leagueHandler))
	router.Handle("/players/", http.HandlerFunc(p.playersHandler))
	router.Handle("/game", http.HandlerFunc(p.game))
	router.Handle("/ws", http.HandlerFunc(p.webSocket))

	p.Handler = router

	return p, nil
}

func (p *PlayerServer) game(w http.ResponseWriter, r *http.Request) {
	p.template.Execute(w, nil)
}
```

Мы поменяли сигнатуру `NewPlayerServer`, и появились ошибки компиляции. Попробуйте исправить их сами, а если не выйдет — загляните в исходный код.

Для тестов я сделал хелпер `mustMakePlayerServer(t *testing.T, store PlayerStore) *PlayerServer`, чтобы спрятать из тестов шум обработки ошибок.

```go
func mustMakePlayerServer(t *testing.T, store PlayerStore) *PlayerServer {
	server, err := NewPlayerServer(store)
	if err != nil {
		t.Fatal("problem creating player server", err)
	}
	return server
}
```

Точно так же я сделал хелпер `mustDialWS`, чтобы спрятать неприятный шум ошибок при создании WebSocket-соединения.

```go
func mustDialWS(t *testing.T, url string) *websocket.Conn {
	ws, _, err := websocket.DefaultDialer.Dial(url, nil)

	if err != nil {
		t.Fatalf("could not open a ws connection on %s %v", url, err)
	}

	return ws
}
```

И наконец, в тестах можно сделать хелпер, который приберёт отправку сообщений

```go
func writeWSMessage(t testing.TB, conn *websocket.Conn, message string) {
	t.Helper()
	if err := conn.WriteMessage(websocket.TextMessage, []byte(message)); err != nil {
		t.Fatalf("could not send message over ws connection %v", err)
	}
}
```

Тесты проходят. Запустите сервер и объявите несколько победителей на `/game`. Они должны появиться на `/league`. Помните, что после каждого победителя мы _закрываем соединение_, поэтому, чтобы открыть его снова, страницу придётся обновить.

Мы сделали простенькую веб-форму, через которую можно записать победителя игры. Давайте доработаем её: пусть пользователь начинает игру, указывая число игроков, а сервер со временем присылает клиенту сообщения о текущем размере блайнда.

Сначала обновим клиентский код в `game.html` под новые требования

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Lets play poker</title>
</head>
<body>
<section id="game">
    <div id="game-start">
        <label for="player-count">Number of players</label>
        <input type="number" id="player-count"/>
        <button id="start-game">Start</button>
    </div>

    <div id="declare-winner">
        <label for="winner">Winner</label>
        <input type="text" id="winner"/>
        <button id="winner-button">Declare winner</button>
    </div>

    <div id="blind-value"/>
</section>

<section id="game-end">
    <h1>Another great game of poker everyone!</h1>
    <p><a href="/league">Go check the league table</a></p>
</section>

</body>
<script type="application/javascript">
    const startGame = document.getElementById('game-start')

    const declareWinner = document.getElementById('declare-winner')
    const submitWinnerButton = document.getElementById('winner-button')
    const winnerInput = document.getElementById('winner')

    const blindContainer = document.getElementById('blind-value')

    const gameContainer = document.getElementById('game')
    const gameEndContainer = document.getElementById('game-end')

    declareWinner.hidden = true
    gameEndContainer.hidden = true

    document.getElementById('start-game').addEventListener('click', event => {
        startGame.hidden = true
        declareWinner.hidden = false

        const numberOfPlayers = document.getElementById('player-count').value

        if (window['WebSocket']) {
            const conn = new WebSocket('ws://' + document.location.host + '/ws')

            submitWinnerButton.onclick = event => {
                conn.send(winnerInput.value)
                gameEndContainer.hidden = false
                gameContainer.hidden = true
            }

            conn.onclose = evt => {
                blindContainer.innerText = 'Connection closed'
            }

            conn.onmessage = evt => {
                blindContainer.innerText = evt.data
            }

            conn.onopen = function () {
                conn.send(numberOfPlayers)
            }
        }
    })
</script>
</html>
```

Главное изменение — появились блок для ввода числа игроков и блок, где показывается размер блайнда. Есть немного логики, которая показывает и прячет части интерфейса в зависимости от стадии игры.

Все сообщения, которые приходят через `conn.onmessage`, мы считаем оповещениями о блайндах и записываем в `blindContainer.innerText`.

Как отправлять оповещения о блайндах? В прошлой главе мы ввели понятие `Game`: консольный код вызывает `Game`, а всё остальное, включая планирование оповещений о блайндах, берёт на себя она. Такое разделение ответственности оказалось удачным.

```go
type Game interface {
	Start(numberOfPlayers int)
	Finish(winner string)
}
```

Когда консольное приложение спрашивало у пользователя число игроков, оно вызывало `Start`, и игра запускала оповещения о блайндах. А когда пользователь объявлял победителя, вызывалось `Finish`. Требования у нас сейчас те же, отличается только способ получения ввода. Так что по возможности стоит переиспользовать эту идею.

Наша «настоящая» реализация `Game` — это `TexasHoldem`

```go
type TexasHoldem struct {
	alerter BlindAlerter
	store   PlayerStore
}
```

Благодаря тому, что в `TexasHoldem` передаётся `BlindAlerter`, он может планировать отправку оповещений о блайндах _куда угодно_

```go
type BlindAlerter interface {
	ScheduleAlertAt(duration time.Duration, amount int)
}
```

Напомню, вот реализация `BlindAlerter`, которой мы пользуемся в консольном приложении.

```go
func StdOutAlerter(duration time.Duration, amount int) {
	time.AfterFunc(duration, func() {
		fmt.Fprintf(os.Stdout, "Blind is now %d\n", amount)
	})
}
```

В консоли это работает, потому что оповещения мы _всегда отправляем в `os.Stdout`_. Но для веб-сервера так не выйдет. На каждый запрос мы получаем новый `http.ResponseWriter` и превращаем его в `*websocket.Conn`. Так что, собирая зависимости, мы не можем знать, куда должны уходить оповещения.

Поэтому нужно поменять `BlindAlerter.ScheduleAlertAt`, чтобы он принимал место назначения для оповещений. Тогда его можно будет переиспользовать в веб-сервере.

Откройте `blind_alerter.go` и добавьте параметр типа `io.Writer`

```go
type BlindAlerter interface {
	ScheduleAlertAt(duration time.Duration, amount int, to io.Writer)
}

type BlindAlerterFunc func(duration time.Duration, amount int, to io.Writer)

func (a BlindAlerterFunc) ScheduleAlertAt(duration time.Duration, amount int, to io.Writer) {
	a(duration, amount, to)
}
```

Понятие `StdoutAlerter` в новую модель не вписывается, так что просто переименуем его в `Alerter`

```go
func Alerter(duration time.Duration, amount int, to io.Writer) {
	time.AfterFunc(duration, func() {
		fmt.Fprintf(to, "Blind is now %d\n", amount)
	})
}
```

Если попробовать скомпилировать, ошибка будет в `TexasHoldem`: он вызывает `ScheduleAlertAt` без места назначения. Чтобы всё снова компилировалось, _пока_ захардкодим там `os.Stdout`.

Запустите тесты — они упадут, потому что `SpyBlindAlerter` больше не реализует `BlindAlerter`. Исправьте сигнатуру `ScheduleAlertAt`, запустите тесты снова — всё должно остаться зелёным.

`TexasHoldem` незачем знать, куда отправлять оповещения о блайндах. Давайте поменяем `Game`, чтобы при старте игры вы сами указывали, _куда_ должны уходить оповещения.

```go
type Game interface {
	Start(numberOfPlayers int, alertsDestination io.Writer)
	Finish(winner string)
}
```

Пусть компилятор подскажет, что исправить. Изменения не такие уж страшные:

* обновите `TexasHoldem`, чтобы он правильно реализовывал `Game`;
* в `CLI` при старте игры передайте поле `out` (`cli.game.Start(numberOfPlayers, cli.out)`);
* в тесте `TexasHoldem` я использую `game.Start(5, io.Discard)`: это исправляет ошибку компиляции и отправляет вывод оповещений в никуда.

Если вы всё сделали правильно, всё будет зелёным! Теперь попробуем использовать `Game` внутри `Server`.

## Сначала пишем тест

Требования у `CLI` и `Server` одинаковые! Отличается только способ доставки.

Давайте вдохновимся тестом `CLI`.

```go
t.Run("start game with 3 players and finish game with 'Chris' as winner", func(t *testing.T) {
	game := &GameSpy{}

	out := &bytes.Buffer{}
	in := userSends("3", "Chris wins")

	poker.NewCLI(in, out, game).PlayPoker()

	assertMessagesSentToUser(t, out, poker.PlayerPrompt)
	assertGameStartedWith(t, game, 3)
	assertFinishCalledWith(t, game, "Chris")
})
```

Кажется, с помощью `GameSpy` можно через TDD прийти к похожему результату

Замените старый тест с WebSocket вот этим

```go
t.Run("start a game with 3 players and declare Ruth the winner", func(t *testing.T) {
	game := &poker.GameSpy{}
	winner := "Ruth"
	server := httptest.NewServer(mustMakePlayerServer(t, dummyPlayerStore, game))
	ws := mustDialWS(t, "ws"+strings.TrimPrefix(server.URL, "http")+"/ws")

	defer server.Close()
	defer ws.Close()

	writeWSMessage(t, ws, "3")
	writeWSMessage(t, ws, winner)

	time.Sleep(10 * time.Millisecond)
	assertGameStartedWith(t, game, 3)
	assertFinishCalledWith(t, game, winner)
})
```

* Как мы и говорили, создаём шпиона `Game` и передаём его в `mustMakePlayerServer` (не забудьте научить хелпер его принимать).
* Затем отправляем через WebSocket сообщения для игры.
* Наконец, проверяем, что игра началась и закончилась с ожидаемыми значениями.

## Пробуем запустить тест

В других тестах появится несколько ошибок компиляции вокруг `mustMakePlayerServer`. Заведите неэкспортируемую переменную `dummyGame` и используйте её во всех тестах, которые не компилируются

```go
var (
	dummyGame = &GameSpy{}
)
```

Последняя ошибка — там, где мы пытаемся передать `Game` в `NewPlayerServer`, а он этого пока не умеет

```
./server_test.go:21:38: too many arguments in call to "github.com/quii/learn-go-with-tests/WebSockets/v2".NewPlayerServer
	have ("github.com/quii/learn-go-with-tests/WebSockets/v2".PlayerStore, "github.com/quii/learn-go-with-tests/WebSockets/v2".Game)
	want ("github.com/quii/learn-go-with-tests/WebSockets/v2".PlayerStore)
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Пока просто добавим аргумент, чтобы тест запустился

```go
func NewPlayerServer(store PlayerStore, game Game) (*PlayerServer, error)
```

Наконец-то!

```
=== RUN   TestGame/start_a_game_with_3_players_and_declare_Ruth_the_winner
--- FAIL: TestGame (0.01s)
    --- FAIL: TestGame/start_a_game_with_3_players_and_declare_Ruth_the_winner (0.01s)
    	server_test.go:146: wanted Start called with 3 but got 0
    	server_test.go:147: expected finish called with 'Ruth' but got ''
FAIL
```

## Пишем ровно столько кода, чтобы тест прошёл

Добавим `Game` полем в `PlayerServer`, чтобы сервер мог пользоваться им при обработке запросов.

```go
type PlayerServer struct {
	store PlayerStore
	http.Handler
	template *template.Template
	game     Game
}
```

(Метод `game` у нас уже есть, так что переименуем его в `playGame`)

Теперь присвоим поле в конструкторе

```go
func NewPlayerServer(store PlayerStore, game Game) (*PlayerServer, error) {
	p := new(PlayerServer)

	tmpl, err := template.ParseFiles(htmlTemplatePath)

	if err != nil {
		return nil, fmt.Errorf("problem opening %s %v", htmlTemplatePath, err)
	}

	p.game = game

	// etc
}
```

Теперь можно пользоваться `Game` внутри `webSocket`.

```go
func (p *PlayerServer) webSocket(w http.ResponseWriter, r *http.Request) {
	conn, _ := wsUpgrader.Upgrade(w, r, nil)

	_, numberOfPlayersMsg, _ := conn.ReadMessage()
	numberOfPlayers, _ := strconv.Atoi(string(numberOfPlayersMsg))
	p.game.Start(numberOfPlayers, io.Discard) //todo: Don't discard the blinds messages!

	_, winner, _ := conn.ReadMessage()
	p.game.Finish(string(winner))
}
```

Ура! Тесты проходят.

Сообщения о блайндах мы _пока_ никуда не отправляем — над этим надо подумать. Вызывая `game.Start`, мы передаём `io.Discard`, который просто выбрасывает всё, что в него пишут.

А пока запустите веб-сервер. Придётся поменять `main.go`, чтобы он передавал `Game` в `PlayerServer`

```go
func main() {
	db, err := os.OpenFile(dbFileName, os.O_RDWR|os.O_CREATE, 0666)

	if err != nil {
		log.Fatalf("problem opening %s %v", dbFileName, err)
	}

	store, err := poker.NewFileSystemPlayerStore(db)

	if err != nil {
		log.Fatalf("problem creating file system player store, %v ", err)
	}

	game := poker.NewTexasHoldem(poker.BlindAlerterFunc(poker.Alerter), store)

	server, err := poker.NewPlayerServer(store, game)

	if err != nil {
		log.Fatalf("problem creating player server %v", err)
	}

	log.Fatal(http.ListenAndServe(":5000", server))
}
```

Если не считать того, что оповещений о блайндах пока нет, приложение работает! Мы переиспользовали `Game` в `PlayerServer`, и она взяла на себя все детали. Осталось придумать, как отправлять оповещения о блайндах в WebSocket, а не выбрасывать их, — и всё _должно_ заработать.

Но сначала приберём код.

## Рефакторинг

С WebSockets мы работаем довольно примитивно, а обработка ошибок совсем наивная. Поэтому я решил спрятать всё это в отдельный тип и убрать беспорядок из кода сервера. Возможно, позже мы к этому вернёмся, но пока так будет немного чище

```go
type playerServerWS struct {
	*websocket.Conn
}

func newPlayerServerWS(w http.ResponseWriter, r *http.Request) *playerServerWS {
	conn, err := wsUpgrader.Upgrade(w, r, nil)

	if err != nil {
		log.Printf("problem upgrading connection to WebSockets %v\n", err)
	}

	return &playerServerWS{conn}
}

func (w *playerServerWS) WaitForMsg() string {
	_, msg, err := w.ReadMessage()
	if err != nil {
		log.Printf("error reading from websocket %v\n", err)
	}
	return string(msg)
}
```

Теперь код сервера стал чуть проще

```go
func (p *PlayerServer) webSocket(w http.ResponseWriter, r *http.Request) {
	ws := newPlayerServerWS(w, r)

	numberOfPlayersMsg := ws.WaitForMsg()
	numberOfPlayers, _ := strconv.Atoi(numberOfPlayersMsg)
	p.game.Start(numberOfPlayers, io.Discard) //todo: Don't discard the blinds messages!

	winner := ws.WaitForMsg()
	p.game.Finish(winner)
}
```

Осталось придумать, как не выбрасывать сообщения о блайндах, — и готово.

### Давайте _не_ писать тест!

Иногда, когда непонятно, как что-то сделать, лучше просто поэкспериментировать и попробовать разные варианты! Только сначала закоммитьте свою работу: когда мы найдём решение, его нужно будет провести через тест.

Проблемная строка у нас такая

```go
p.game.Start(numberOfPlayers, io.Discard) //todo: Don't discard the blinds messages!
```

Нужно передать `io.Writer`, в который игра будет писать оповещения о блайндах.

Вот бы передать туда наш `playerServerWS`! Это же обёртка над WebSocket, так что _кажется_, будто её вполне можно отдать `Game`, чтобы та слала в неё сообщения.

Попробуем:

```go
func (p *PlayerServer) webSocket(w http.ResponseWriter, r *http.Request) {
	ws := newPlayerServerWS(w, r)

	numberOfPlayersMsg := ws.WaitForMsg()
	numberOfPlayers, _ := strconv.Atoi(numberOfPlayersMsg)
	p.game.Start(numberOfPlayers, ws)
	//etc...
}
```

Компилятор ругается

```
./server.go:71:14: cannot use ws (type *playerServerWS) as type io.Writer in argument to p.game.Start:
	*playerServerWS does not implement io.Writer (missing Write method)
```

Напрашивается очевидное: сделать так, чтобы `playerServerWS` _реализовал_ `io.Writer`. Для этого воспользуемся вложенным `*websocket.Conn` и отправим сообщение в WebSocket через `WriteMessage`

```go
func (w *playerServerWS) Write(p []byte) (n int, err error) {
	err = w.WriteMessage(websocket.TextMessage, p)

	if err != nil {
		return 0, err
	}

	return len(p), nil
}
```

Как-то слишком просто! Запустите приложение и посмотрите, работает ли оно.

Перед этим поправьте `TexasHoldem`, чтобы блайнды росли чаще и это можно было увидеть

```go
blindIncrement := time.Duration(5+numberOfPlayers) * time.Second // (rather than a minute)
```

Должно работать! Размер блайнда в браузере растёт как по волшебству.

Теперь откатим код и подумаем, как это протестировать. Чтобы это _реализовать_, мы всего лишь передали в `StartGame` наш `playerServerWS` вместо `io.Discard`. Поэтому может показаться, что стоит пошпионить за этим вызовом и проверить, что всё работает.

Шпионы — это здорово, они помогают проверять детали реализации. Но по возможности стоит тестировать _настоящее_ поведение. Когда вы решите что-то отрефакторить, первыми обычно падают как раз тесты со шпионами: они проверяют те самые детали реализации, которые вы пытаетесь поменять.

Сейчас наш тест открывает WebSocket-соединение с запущенным сервером и шлёт сообщения, чтобы тот что-то делал. Точно так же мы можем проверить и сообщения, которые сервер шлёт обратно через WebSocket-соединение.

## Сначала пишем тест

Будем править существующий тест.

Сейчас наш `GameSpy` ничего не отправляет в `out`, когда вызывают `Start`. Поменяем его так, чтобы ему можно было задать заготовленное сообщение для отправки. Тогда мы сможем проверить, что это сообщение уходит в WebSocket. Это даст уверенность, что всё настроено правильно, и при этом мы проверяем настоящее поведение, которое нам нужно.

```go
type GameSpy struct {
	StartCalled     bool
	StartCalledWith int
	BlindAlert      []byte

	FinishedCalled   bool
	FinishCalledWith string
}
```

Добавьте поле `BlindAlert`.

Обновите `Start` у `GameSpy`, чтобы он отправлял заготовленное сообщение в `out`.

```go
func (g *GameSpy) Start(numberOfPlayers int, out io.Writer) {
	g.StartCalled = true
	g.StartCalledWith = numberOfPlayers
	out.Write(g.BlindAlert)
}
```

Теперь, если всё работает правильно, при обращении к `PlayerServer` и попытке запустить игру через `Start` сообщения должны уйти через WebSocket.

Наконец, можно обновить тест

```go
t.Run("start a game with 3 players, send some blind alerts down WS and declare Ruth the winner", func(t *testing.T) {
	wantedBlindAlert := "Blind is 100"
	winner := "Ruth"

	game := &GameSpy{BlindAlert: []byte(wantedBlindAlert)}
	server := httptest.NewServer(mustMakePlayerServer(t, dummyPlayerStore, game))
	ws := mustDialWS(t, "ws"+strings.TrimPrefix(server.URL, "http")+"/ws")

	defer server.Close()
	defer ws.Close()

	writeWSMessage(t, ws, "3")
	writeWSMessage(t, ws, winner)

	time.Sleep(10 * time.Millisecond)
	assertGameStartedWith(t, game, 3)
	assertFinishCalledWith(t, game, winner)

	_, gotBlindAlert, _ := ws.ReadMessage()

	if string(gotBlindAlert) != wantedBlindAlert {
		t.Errorf("got blind alert %q, want %q", string(gotBlindAlert), wantedBlindAlert)
	}
})
```

* Мы добавили `wantedBlindAlert` и настроили `GameSpy`, чтобы он отправлял его в `out` при вызове `Start`.
* Мы рассчитываем, что сообщение уйдёт в WebSocket-соединение, поэтому добавили вызов `ws.ReadMessage()`: он дожидается сообщения, а потом мы проверяем, что оно то самое.

## Пробуем запустить тест

Тест зависнет навсегда. Всё потому, что `ws.ReadMessage()` блокируется, пока не получит сообщение, а оно так и не придёт.

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Зависающих тестов быть не должно, поэтому придумаем, как ограничивать код по времени.

```go
func within(t testing.TB, d time.Duration, assert func()) {
	t.Helper()

	done := make(chan struct{}, 1)

	go func() {
		assert()
		done <- struct{}{}
	}()

	select {
	case <-time.After(d):
		t.Error("timed out")
	case <-done:
	}
}
```

`within` принимает аргументом функцию `assert` и запускает её в горутине. Если (и когда) функция завершится, она сообщит об этом через канал `done`.

Тем временем мы ждём в операторе `select`, который позволяет дождаться сообщения из канала. Дальше начинается гонка между функцией `assert` и `time.After`, который пришлёт сигнал, когда истечёт заданное время.

Наконец, я сделал хелпер для нашей проверки, чтобы всё выглядело аккуратнее

```go
func assertWebsocketGotMsg(t *testing.T, ws *websocket.Conn, want string) {
	_, msg, _ := ws.ReadMessage()
	if string(msg) != want {
		t.Errorf(`got "%s", want "%s"`, string(msg), want)
	}
}
```

Вот как теперь читается тест

```go
t.Run("start a game with 3 players, send some blind alerts down WS and declare Ruth the winner", func(t *testing.T) {
	wantedBlindAlert := "Blind is 100"
	winner := "Ruth"

	game := &GameSpy{BlindAlert: []byte(wantedBlindAlert)}
	server := httptest.NewServer(mustMakePlayerServer(t, dummyPlayerStore, game))
	ws := mustDialWS(t, "ws"+strings.TrimPrefix(server.URL, "http")+"/ws")

	defer server.Close()
	defer ws.Close()

	writeWSMessage(t, ws, "3")
	writeWSMessage(t, ws, winner)

	time.Sleep(tenMS)

	assertGameStartedWith(t, game, 3)
	assertFinishCalledWith(t, game, winner)
	within(t, tenMS, func() { assertWebsocketGotMsg(t, ws, wantedBlindAlert) })
})
```

Если теперь запустить тест...

```
=== RUN   TestGame
=== RUN   TestGame/start_a_game_with_3_players,_send_some_blind_alerts_down_WS_and_declare_Ruth_the_winner
--- FAIL: TestGame (0.02s)
    --- FAIL: TestGame/start_a_game_with_3_players,_send_some_blind_alerts_down_WS_and_declare_Ruth_the_winner (0.02s)
    	server_test.go:143: timed out
    	server_test.go:150: got "", want "Blind is 100"
```

## Пишем ровно столько кода, чтобы тест прошёл

Наконец можно поменять код сервера, чтобы при старте игры он передавал ей наше WebSocket-соединение

```go
func (p *PlayerServer) webSocket(w http.ResponseWriter, r *http.Request) {
	ws := newPlayerServerWS(w, r)

	numberOfPlayersMsg := ws.WaitForMsg()
	numberOfPlayers, _ := strconv.Atoi(numberOfPlayersMsg)
	p.game.Start(numberOfPlayers, ws)

	winner := ws.WaitForMsg()
	p.game.Finish(winner)
}
```

## Рефакторинг

Изменение в коде сервера было совсем маленьким, так что менять тут особо нечего. А вот в тесте всё ещё есть вызов `time.Sleep`: приходится ждать, пока сервер асинхронно сделает свою работу.

Можно отрефакторить хелперы `assertGameStartedWith` и `assertFinishCalledWith`, чтобы они какое-то время повторяли проверку, прежде чем упасть.

Вот как это сделать для `assertFinishCalledWith`. Для второго хелпера подход тот же.

```go
func assertFinishCalledWith(t testing.TB, game *GameSpy, winner string) {
	t.Helper()

	passed := retryUntil(500*time.Millisecond, func() bool {
		return game.FinishCalledWith == winner
	})

	if !passed {
		t.Errorf("expected finish called with %q but got %q", winner, game.FinishCalledWith)
	}
}
```

А вот как устроен `retryUntil`

```go
func retryUntil(d time.Duration, f func() bool) bool {
	deadline := time.Now().Add(d)
	for time.Now().Before(deadline) {
		if f() {
			return true
		}
	}
	return false
}
```

## Подводим итоги

Наше приложение готово. Партию в покер можно начать из браузера, а пользователи со временем узнают через WebSockets текущий размер блайнда. Когда игра заканчивается, можно записать победителя — он сохраняется кодом, который мы написали несколько глав назад. Кто лучший (или самый везучий) игрок в покер, можно узнать на эндпоинте `/league`.

По ходу дела мы ошибались, но благодаря TDD ни разу не уходили далеко от работающего софта. Мы могли спокойно продолжать итерации и экспериментировать.

В последней главе мы оглянемся на наш подход и дизайн, к которому пришли, и подчистим хвосты.

Вот что мы разобрали в этой главе

### WebSockets

* Удобный способ обмениваться сообщениями между клиентом и сервером, при котором клиенту не нужно постоянно опрашивать сервер. Код и клиента, и сервера у нас получился очень простым.
* Тестировать легко, но нужно помнить об асинхронной природе таких тестов

### Код в тестах, который может задержаться или вообще не завершиться

* Делайте хелперы, которые повторяют проверки и ограничивают их по времени.
* Горутины помогают сделать так, чтобы проверки ничего не блокировали, а через каналы они могут сообщить, закончились или нет.
* В пакете `time` есть полезные функции, которые тоже шлют через каналы сигналы о событиях во времени, — с их помощью можно задавать таймауты
