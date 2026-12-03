# JSON, маршрутизация и встраивание

**[Весь код этой главы можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/json)**

[В прошлой главе](http-server.md) мы сделали веб-сервер, который хранит, сколько игр выиграли игроки.

У продакт-оунера новое требование: нужен эндпоинт `/league`, который возвращает список всех сохранённых игроков. И отдавать его она хочет в JSON.

## Вот код, который у нас уже есть

```go
// server.go
package main

import (
	"fmt"
	"net/http"
	"strings"
)

type PlayerStore interface {
	GetPlayerScore(name string) int
	RecordWin(name string)
}

type PlayerServer struct {
	store PlayerStore
}

func (p *PlayerServer) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	player := strings.TrimPrefix(r.URL.Path, "/players/")

	switch r.Method {
	case http.MethodPost:
		p.processWin(w, player)
	case http.MethodGet:
		p.showScore(w, player)
	}
}

func (p *PlayerServer) showScore(w http.ResponseWriter, player string) {
	score := p.store.GetPlayerScore(player)

	if score == 0 {
		w.WriteHeader(http.StatusNotFound)
	}

	fmt.Fprint(w, score)
}

func (p *PlayerServer) processWin(w http.ResponseWriter, player string) {
	p.store.RecordWin(player)
	w.WriteHeader(http.StatusAccepted)
}
```

```go
// in_memory_player_store.go
package main

func NewInMemoryPlayerStore() *InMemoryPlayerStore {
	return &InMemoryPlayerStore{map[string]int{}}
}

type InMemoryPlayerStore struct {
	store map[string]int
}

func (i *InMemoryPlayerStore) RecordWin(name string) {
	i.store[name]++
}

func (i *InMemoryPlayerStore) GetPlayerScore(name string) int {
	return i.store[name]
}

```

```go
// main.go
package main

import (
	"log"
	"net/http"
)

func main() {
	server := &PlayerServer{NewInMemoryPlayerStore()}
	log.Fatal(http.ListenAndServe(":5000", server))
}
```

Тесты к нему лежат по ссылке в начале главы.

Начнём с эндпоинта для таблицы лиги.

## Сначала пишем тест

Расширим существующий набор тестов: в нём уже есть полезные тестовые функции и фейковый `PlayerStore`.

```go
//server_test.go
func TestLeague(t *testing.T) {
	store := StubPlayerStore{}
	server := &PlayerServer{&store}

	t.Run("it returns 200 on /league", func(t *testing.T) {
		request, _ := http.NewRequest(http.MethodGet, "/league", nil)
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		assertStatus(t, response.Code, http.StatusOK)
	})
}
```

Пока не будем думать о настоящем счёте и JSON — постараемся вносить изменения маленькими шагами и итерациями двигаться к цели. Проще всего начать с проверки, что на запрос к `/league` возвращается `OK`.

## Пробуем запустить тест

```
    --- FAIL: TestLeague/it_returns_200_on_/league (0.00s)
        server_test.go:101: status code is wrong: got 404, want 200
FAIL
FAIL	playerstore	0.221s
FAIL
```

Наш `PlayerServer` возвращает `404 Not Found`, как будто мы запрашиваем победы неизвестного игрока. Если посмотреть, как `ServeHTTP` реализован в `server.go`, становится понятно: он всегда считает, что URL указывает на конкретного игрока:

```go
player := strings.TrimPrefix(r.URL.Path, "/players/")
```

В прошлой главе мы говорили, что такая маршрутизация довольно наивна. И тест справедливо подсказывает: нам нужно как-то различать разные пути запросов.

## Пишем ровно столько кода, чтобы тест прошёл

В Go есть встроенный механизм маршрутизации — [`ServeMux`](https://golang.org/pkg/net/http/#ServeMux) (мультиплексор запросов). Он позволяет привязывать `http.Handler` к конкретным путям запросов.

Давайте погрешим и заставим тесты пройти самым быстрым способом. Когда тесты будут зелёными, мы спокойно всё отрефакторим.

```go
//server.go
func (p *PlayerServer) ServeHTTP(w http.ResponseWriter, r *http.Request) {

	router := http.NewServeMux()

	router.Handle("/league", http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
	}))

	router.Handle("/players/", http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		player := strings.TrimPrefix(r.URL.Path, "/players/")

		switch r.Method {
		case http.MethodPost:
			p.processWin(w, player)
		case http.MethodGet:
			p.showScore(w, player)
		}
	}))

	router.ServeHTTP(w, r)
}
```

- Когда приходит запрос, мы создаём роутер и говорим ему: для пути `x` используй обработчик `y`.
- Для нового эндпоинта берём `http.HandlerFunc` и _анонимную функцию_, которая на запрос к `/league` делает `w.WriteHeader(http.StatusOK)` — этого хватит, чтобы новый тест прошёл.
- Для маршрута `/players/` просто переносим наш код в ещё один `http.HandlerFunc`.
- Наконец, обрабатываем пришедший запрос, вызывая `ServeHTTP` у нового роутера (заметили, что `ServeMux` — _тоже_ `http.Handler`?)

Теперь тесты должны пройти.

## Рефакторинг

`ServeHTTP` уже довольно большой. Можно немного разгрузить его, вынеся обработчики в отдельные методы.

```go
//server.go
func (p *PlayerServer) ServeHTTP(w http.ResponseWriter, r *http.Request) {

	router := http.NewServeMux()
	router.Handle("/league", http.HandlerFunc(p.leagueHandler))
	router.Handle("/players/", http.HandlerFunc(p.playersHandler))

	router.ServeHTTP(w, r)
}

func (p *PlayerServer) leagueHandler(w http.ResponseWriter, r *http.Request) {
	w.WriteHeader(http.StatusOK)
}

func (p *PlayerServer) playersHandler(w http.ResponseWriter, r *http.Request) {
	player := strings.TrimPrefix(r.URL.Path, "/players/")

	switch r.Method {
	case http.MethodPost:
		p.processWin(w, player)
	case http.MethodGet:
		p.showScore(w, player)
	}
}
```

Довольно странно (и неэффективно) создавать роутер на каждый входящий запрос и тут же его вызывать. В идеале нужна функция вроде `NewPlayerServer`, которая принимает зависимости и один раз создаёт роутер. Тогда каждый запрос будет пользоваться одним и тем же экземпляром роутера.

```go
//server.go
type PlayerServer struct {
	store  PlayerStore
	router *http.ServeMux
}

func NewPlayerServer(store PlayerStore) *PlayerServer {
	p := &PlayerServer{
		store,
		http.NewServeMux(),
	}

	p.router.Handle("/league", http.HandlerFunc(p.leagueHandler))
	p.router.Handle("/players/", http.HandlerFunc(p.playersHandler))

	return p
}

func (p *PlayerServer) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	p.router.ServeHTTP(w, r)
}
```

- Теперь `PlayerServer` должен хранить роутер.
- Мы перенесли создание маршрутов из `ServeHTTP` в `NewPlayerServer`, так что это делается один раз, а не на каждый запрос.
- Во всех тестах и в продакшен-коде, где раньше было `PlayerServer{&store}`, нужно написать `NewPlayerServer(&store)`.

### Последний рефакторинг

Попробуйте поменять код вот так.

```go
type PlayerServer struct {
	store PlayerStore
	http.Handler
}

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

Затем замените `server := &PlayerServer{&store}` на `server := NewPlayerServer(&store)` в `server_test.go`, `server_integration_test.go` и `main.go`.

И напоследок обязательно **удалите** `func (p *PlayerServer) ServeHTTP(w http.ResponseWriter, r *http.Request)` — он больше не нужен!

## Встраивание

Мы поменяли второе поле `PlayerServer`: убрали именованное поле `router http.ServeMux` и поставили вместо него `http.Handler`. Это называется _встраиванием_.

> В Go нет привычного наследования через подклассы, но можно «позаимствовать» части реализации, встроив типы в структуру или интерфейс.

[Effective Go — встраивание](https://golang.org/doc/effective_go.html#embedding)

Это значит, что у `PlayerServer` теперь есть все методы `http.Handler`, то есть один `ServeHTTP`.

Чтобы «заполнить» `http.Handler`, мы присваиваем ему `router`, созданный в `NewPlayerServer`. Так можно, потому что у `http.ServeMux` есть метод `ServeHTTP`.

Благодаря этому свой метод `ServeHTTP` можно убрать: он у нас уже есть через встроенный тип.

Встраивание — очень интересная возможность языка. С её помощью можно, например, собирать новые интерфейсы из существующих.

```go
type Animal interface {
	Eater
	Sleeper
}
```

Встраивать можно и конкретные типы, не только интерфейсы. Как и следовало ожидать, если встроить конкретный тип, вам станут доступны все его публичные методы и поля.

### Есть ли минусы?

Со встраиванием надо быть осторожнее: вы открываете наружу все публичные методы и поля встроенного типа. У нас всё в порядке — мы встроили ровно тот _интерфейс_, который и хотели открыть (`http.Handler`).

Если бы мы поленились и встроили `http.ServeMux` (конкретный тип), всё бы тоже работало, _но_ пользователи `PlayerServer` смогли бы добавлять на наш сервер новые маршруты: метод `Handle(path, handler)` был бы публичным.

**Встраивая типы, хорошенько подумайте, как это отразится на вашем публичном API.**

_Очень_ частая ошибка — использовать встраивание бездумно: API засоряется, а внутренности типа торчат наружу.

Мы перестроили приложение: теперь новые маршруты добавляются легко, и у нас есть зачаток эндпоинта `/league`. Осталось научить его возвращать что-то полезное.

Возвращать нужно примерно такой JSON.

```json
[
   {
      "Name":"Bill",
      "Wins":10
   },
   {
      "Name":"Alice",
      "Wins":15
   }
]
```

## Сначала пишем тест

Начнём с того, что попробуем разобрать ответ во что-то осмысленное.

```go
//server_test.go
func TestLeague(t *testing.T) {
	store := StubPlayerStore{}
	server := NewPlayerServer(&store)

	t.Run("it returns 200 on /league", func(t *testing.T) {
		request, _ := http.NewRequest(http.MethodGet, "/league", nil)
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		var got []Player

		err := json.NewDecoder(response.Body).Decode(&got)

		if err != nil {
			t.Fatalf("Unable to parse response from server %q into slice of Player, '%v'", response.Body, err)
		}

		assertStatus(t, response.Code, http.StatusOK)
	})
}
```

### Почему бы не проверять строку с JSON?

Можно возразить, что начать проще с проверки, что тело ответа — конкретная JSON-строка.

По моему опыту, у тестов, которые сравнивают JSON-строки, есть такие проблемы.

- *Хрупкость*. Поменяете модель данных — тесты упадут.
- *Сложно отлаживать*. Когда сравниваешь две JSON-строки, бывает непросто понять, в чём на самом деле проблема.
- *Неясное намерение*. Да, вывод должен быть в JSON, но по-настоящему важно, какие именно там данные, а не как они закодированы.
- *Повторное тестирование стандартной библиотеки*. Незачем проверять, как стандартная библиотека выводит JSON, — она уже протестирована. Не тестируйте чужой код.

Лучше разбирать JSON в структуры данных, с которыми удобно работать в тестах.

### Моделируем данные

Судя по модели данных JSON, нам нужен массив `Player` с несколькими полями, поэтому мы завели для этого новый тип.

```go
//server.go
type Player struct {
	Name string
	Wins int
}
```

### Декодируем JSON

```go
//server_test.go
var got []Player
err := json.NewDecoder(response.Body).Decode(&got)
```

Чтобы разобрать JSON в нашу модель данных, создаём `Decoder` из пакета `encoding/json` и вызываем его метод `Decode`. Для создания `Decoder` нужен `io.Reader`, из которого он будет читать, — у нас это `Body` нашего шпиона за ответом.

`Decode` принимает адрес того, во что мы декодируем, поэтому строкой выше мы объявляем пустой слайс `Player`.

Разбор JSON может не удаться, поэтому `Decode` может вернуть `error`. Если так случилось, продолжать тест нет смысла: проверяем ошибку и останавливаем тест через `t.Fatalf`. Заметьте, что вместе с ошибкой мы выводим тело ответа: тому, кто запускает тест, важно видеть, какую строку не удалось разобрать.

## Пробуем запустить тест

```
=== RUN   TestLeague/it_returns_200_on_/league
    --- FAIL: TestLeague/it_returns_200_on_/league (0.00s)
        server_test.go:107: Unable to parse response from server '' into slice of Player, 'unexpected end of JSON input'
```

Сейчас наш эндпоинт не возвращает тела, так что разбирать как JSON нечего.

## Пишем ровно столько кода, чтобы тест прошёл

```go
//server.go
func (p *PlayerServer) leagueHandler(w http.ResponseWriter, r *http.Request) {
	leagueTable := []Player{
		{"Chris", 20},
	}

	json.NewEncoder(w).Encode(leagueTable)

	w.WriteHeader(http.StatusOK)
}
```

Теперь тест проходит.

### Кодирование и декодирование

Обратите внимание на красивую симметрию в стандартной библиотеке.

- Чтобы создать `Encoder`, нужен `io.Writer`, а его реализует `http.ResponseWriter`.
- Чтобы создать `Decoder`, нужен `io.Reader`, а его реализует поле `Body` нашего шпиона за ответом.

Мы пользуемся `io.Writer` на протяжении всей книги, и это ещё одно доказательство того, как он распространён в стандартной библиотеке и как легко с ним работают многие библиотеки.

## Рефакторинг

Хорошо бы разделить ответственность между обработчиком и получением `leagueTable`: мы ведь знаем, что очень скоро перестанем её хардкодить.

```go
//server.go
func (p *PlayerServer) leagueHandler(w http.ResponseWriter, r *http.Request) {
	json.NewEncoder(w).Encode(p.getLeagueTable())
	w.WriteHeader(http.StatusOK)
}

func (p *PlayerServer) getLeagueTable() []Player {
	return []Player{
		{"Chris", 20},
	}
}
```

Дальше расширим тест, чтобы точно управлять тем, какие данные получим в ответ.

## Сначала пишем тест

Обновим тест: пусть он проверяет, что таблица лиги содержит игроков, которых мы подложим в заглушку хранилища.

Научим `StubPlayerStore` хранить лигу — это просто слайс `Player`. Туда и положим ожидаемые данные.

```go
//server_test.go
type StubPlayerStore struct {
	scores   map[string]int
	winCalls []string
	league   []Player
}
```

Теперь обновим текущий тест: положим игроков в поле league нашей заглушки и проверим, что сервер их возвращает.

```go
//server_test.go
func TestLeague(t *testing.T) {

	t.Run("it returns the league table as JSON", func(t *testing.T) {
		wantedLeague := []Player{
			{"Cleo", 32},
			{"Chris", 20},
			{"Tiest", 14},
		}

		store := StubPlayerStore{nil, nil, wantedLeague}
		server := NewPlayerServer(&store)

		request, _ := http.NewRequest(http.MethodGet, "/league", nil)
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		var got []Player

		err := json.NewDecoder(response.Body).Decode(&got)

		if err != nil {
			t.Fatalf("Unable to parse response from server %q into slice of Player, '%v'", response.Body, err)
		}

		assertStatus(t, response.Code, http.StatusOK)

		if !reflect.DeepEqual(got, wantedLeague) {
			t.Errorf("got %v want %v", got, wantedLeague)
		}
	})
}
```

## Пробуем запустить тест

```
./server_test.go:33:3: too few values in struct initializer
./server_test.go:70:3: too few values in struct initializer
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

В `StubPlayerStore` появилось новое поле, поэтому придётся обновить остальные тесты — в них поставьте его в nil.

Снова запустите тесты, и вы должны увидеть

```
=== RUN   TestLeague/it_returns_the_league_table_as_JSON
    --- FAIL: TestLeague/it_returns_the_league_table_as_JSON (0.00s)
        server_test.go:124: got [{Chris 20}] want [{Cleo 32} {Chris 20} {Tiest 14}]
```

## Пишем ровно столько кода, чтобы тест прошёл

Мы знаем, что данные лежат в нашем `StubPlayerStore`, а его мы спрятали за интерфейсом `PlayerStore`. Этот интерфейс нужно обновить, чтобы любой, кто передаёт нам `PlayerStore`, мог отдать и данные для лиги.

```go
//server.go
type PlayerStore interface {
	GetPlayerScore(name string) int
	RecordWin(name string)
	GetLeague() []Player
}
```

Теперь в обработчике можно вызывать этот метод вместо того, чтобы возвращать захардкоженный список. Удалите метод `getLeagueTable()` и поменяйте `leagueHandler`, чтобы он вызывал `GetLeague()`.

```go
//server.go
func (p *PlayerServer) leagueHandler(w http.ResponseWriter, r *http.Request) {
	json.NewEncoder(w).Encode(p.store.GetLeague())
	w.WriteHeader(http.StatusOK)
}
```

Пробуем запустить тесты.

```
# github.com/quii/learn-go-with-tests/json-and-io/v4
./main.go:9:50: cannot use NewInMemoryPlayerStore() (type *InMemoryPlayerStore) as type PlayerStore in argument to NewPlayerServer:
    *InMemoryPlayerStore does not implement PlayerStore (missing GetLeague method)
./server_integration_test.go:11:27: cannot use store (type *InMemoryPlayerStore) as type PlayerStore in argument to NewPlayerServer:
    *InMemoryPlayerStore does not implement PlayerStore (missing GetLeague method)
./server_test.go:36:28: cannot use &store (type *StubPlayerStore) as type PlayerStore in argument to NewPlayerServer:
    *StubPlayerStore does not implement PlayerStore (missing GetLeague method)
./server_test.go:74:28: cannot use &store (type *StubPlayerStore) as type PlayerStore in argument to NewPlayerServer:
    *StubPlayerStore does not implement PlayerStore (missing GetLeague method)
./server_test.go:106:29: cannot use &store (type *StubPlayerStore) as type PlayerStore in argument to NewPlayerServer:
    *StubPlayerStore does not implement PlayerStore (missing GetLeague method)
```

Компилятор ругается: у `InMemoryPlayerStore` и `StubPlayerStore` нет метода, который мы добавили в интерфейс.

Для `StubPlayerStore` это несложно — просто возвращаем поле `league`, которое добавили раньше.

```go
//server_test.go
func (s *StubPlayerStore) GetLeague() []Player {
	return s.league
}
```

Напомню, как реализован `InMemoryStore`.

```go
//in_memory_player_store.go
type InMemoryPlayerStore struct {
	store map[string]int
}
```

Реализовать `GetLeague` «как следует», пройдясь по мапе, было бы несложно. Но помните: мы стараемся _написать минимум кода, чтобы тесты прошли_.

Так что пока просто порадуем компилятор и смиримся с неприятным ощущением недоделанной реализации в `InMemoryStore`.

```go
//in_memory_player_store.go
func (i *InMemoryPlayerStore) GetLeague() []Player {
	return nil
}
```

По сути, это подсказывает нам, что _позже_ это надо будет протестировать. Но пока отложим.

Запустите тесты — компиляция должна пройти, а тесты стать зелёными!

## Рефакторинг

Тестовый код плохо передаёт наше намерение, и в нём много шаблонного кода, от которого можно избавиться.

```go
//server_test.go
t.Run("it returns the league table as JSON", func(t *testing.T) {
	wantedLeague := []Player{
		{"Cleo", 32},
		{"Chris", 20},
		{"Tiest", 14},
	}

	store := StubPlayerStore{nil, nil, wantedLeague}
	server := NewPlayerServer(&store)

	request := newLeagueRequest()
	response := httptest.NewRecorder()

	server.ServeHTTP(response, request)

	got := getLeagueFromResponse(t, response.Body)
	assertStatus(t, response.Code, http.StatusOK)
	assertLeague(t, got, wantedLeague)
})
```

Вот новые хелперы

```go
//server_test.go
func getLeagueFromResponse(t testing.TB, body io.Reader) (league []Player) {
	t.Helper()
	err := json.NewDecoder(body).Decode(&league)

	if err != nil {
		t.Fatalf("Unable to parse response from server %q into slice of Player, '%v'", body, err)
	}

	return
}

func assertLeague(t testing.TB, got, want []Player) {
	t.Helper()
	if !reflect.DeepEqual(got, want) {
		t.Errorf("got %v want %v", got, want)
	}
}

func newLeagueRequest() *http.Request {
	req, _ := http.NewRequest(http.MethodGet, "/league", nil)
	return req
}
```

Чтобы сервер заработал, осталась последняя мелочь: возвращать в ответе заголовок `content-type`, чтобы машины понимали, что мы отдаём `JSON`.

## Сначала пишем тест

Добавьте эту проверку в существующий тест

```go
//server_test.go
if response.Result().Header.Get("content-type") != "application/json" {
	t.Errorf("response did not have content-type of application/json, got %v", response.Result().Header)
}
```

## Пробуем запустить тест

```
=== RUN   TestLeague/it_returns_the_league_table_as_JSON
    --- FAIL: TestLeague/it_returns_the_league_table_as_JSON (0.00s)
        server_test.go:124: response did not have content-type of application/json, got map[Content-Type:[text/plain; charset=utf-8]]
```

## Пишем ровно столько кода, чтобы тест прошёл

Обновим `leagueHandler`

```go
//server.go
func (p *PlayerServer) leagueHandler(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("content-type", "application/json")
	json.NewEncoder(w).Encode(p.store.GetLeague())
}
```

Тест должен пройти.

## Рефакторинг

Заведите константу для "application/json" и используйте её в `leagueHandler`

```go
//server.go
const jsonContentType = "application/json"

func (p *PlayerServer) leagueHandler(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("content-type", jsonContentType)
	json.NewEncoder(w).Encode(p.store.GetLeague())
}
```

Затем добавьте хелпер `assertContentType`.

```go
//server_test.go
func assertContentType(t testing.TB, response *httptest.ResponseRecorder, want string) {
	t.Helper()
	if response.Result().Header.Get("content-type") != want {
		t.Errorf("response did not have content-type of %s, got %v", want, response.Result().Header)
	}
}
```

И используйте его в тесте.

```go
//server_test.go
assertContentType(t, response, jsonContentType)
```

С `PlayerServer` мы пока разобрались, и теперь можно заняться `InMemoryPlayerStore`: если сейчас показать приложение продакт-оунеру, `/league` работать не будет.

Быстрее всего обрести уверенность можно, дополнив интеграционный тест: обратимся к новому эндпоинту и проверим, что `/league` возвращает правильный ответ.

## Сначала пишем тест

Можно разбить тест на части через `t.Run` и переиспользовать хелперы из тестов сервера. Вот ещё одно подтверждение, что рефакторить тесты важно.

```go
//server_integration_test.go
func TestRecordingWinsAndRetrievingThem(t *testing.T) {
	store := NewInMemoryPlayerStore()
	server := NewPlayerServer(store)
	player := "Pepper"

	server.ServeHTTP(httptest.NewRecorder(), newPostWinRequest(player))
	server.ServeHTTP(httptest.NewRecorder(), newPostWinRequest(player))
	server.ServeHTTP(httptest.NewRecorder(), newPostWinRequest(player))

	t.Run("get score", func(t *testing.T) {
		response := httptest.NewRecorder()
		server.ServeHTTP(response, newGetScoreRequest(player))
		assertStatus(t, response.Code, http.StatusOK)

		assertResponseBody(t, response.Body.String(), "3")
	})

	t.Run("get league", func(t *testing.T) {
		response := httptest.NewRecorder()
		server.ServeHTTP(response, newLeagueRequest())
		assertStatus(t, response.Code, http.StatusOK)

		got := getLeagueFromResponse(t, response.Body)
		want := []Player{
			{"Pepper", 3},
		}
		assertLeague(t, got, want)
	})
}
```

## Пробуем запустить тест

```
=== RUN   TestRecordingWinsAndRetrievingThem/get_league
    --- FAIL: TestRecordingWinsAndRetrievingThem/get_league (0.00s)
        server_integration_test.go:35: got [] want [{Pepper 3}]
```

## Пишем ровно столько кода, чтобы тест прошёл

`InMemoryPlayerStore` возвращает `nil` при вызове `GetLeague()`, это и надо исправить.

```go
//in_memory_player_store.go
func (i *InMemoryPlayerStore) GetLeague() []Player {
	var league []Player
	for name, wins := range i.store {
		league = append(league, Player{name, wins})
	}
	return league
}
```

Нужно лишь пройтись по мапе и превратить каждую пару «ключ — значение» в `Player`.

Теперь тест должен пройти.

## Подводим итоги

Мы продолжили спокойно развивать программу итерациями по TDD. С помощью роутера она поддерживает новые эндпоинты так, что код остаётся поддерживаемым, и теперь умеет отдавать клиентам JSON. В следующей главе мы займёмся сохранением данных и сортировкой лиги.

Что мы разобрали:

- **Маршрутизация**. Стандартная библиотека даёт простой в использовании тип для маршрутизации. Он целиком построен на интерфейсе `http.Handler`: вы привязываете маршруты к `Handler`, а сам роутер — тоже `Handler`. Правда, некоторых привычных возможностей в нём нет, например переменных в пути (вроде `/users/{id}`). Такую информацию несложно разобрать самому, но если это начнёт мешать, присмотритесь к другим библиотекам маршрутизации. Большинство популярных следуют философии стандартной библиотеки и тоже реализуют `http.Handler`.
- **Встраивание типов**. Мы лишь немного затронули эту технику, но [подробнее о ней можно прочитать в Effective Go](https://golang.org/doc/effective_go.html#embedding). Если что и стоит отсюда вынести, так это то, что встраивание бывает чрезвычайно полезным, но _всегда думайте о своём публичном API и открывайте наружу только то, что уместно_.
- **Сериализация и десериализация JSON**. Со стандартной библиотекой сериализовать и десериализовать данные проще простого. При этом всё можно настроить и при необходимости поменять, как именно преобразуются данные.
