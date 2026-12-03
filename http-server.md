# HTTP-сервер

**[Весь код этой главы можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/http-server)**

Вас попросили сделать веб-сервер, на котором пользователи смогут следить, сколько игр выиграл каждый игрок.

-   `GET /players/{name}` должен возвращать число — сколько всего побед у игрока
-   `POST /players/{name}` должен записывать игроку победу: каждый следующий `POST` увеличивает счёт

Работать будем по TDD: как можно быстрее получим работающий софт, а потом будем улучшать его маленькими итерациями, пока не придём к решению. При таком подходе мы

-   в каждый момент решаем небольшую задачу;
-   не проваливаемся в кроличьи норы;
-   если застряли или запутались, откат не уничтожит кучу работы.

## Красный, зелёный, рефакторинг

Через всю книгу проходит один и тот же цикл TDD: пишем тест и смотрим, как он падает (красный), пишем _минимум_ кода, чтобы он заработал (зелёный), и потом рефакторим.

Привычка писать минимум кода важна, потому что именно она даёт ту безопасность, ради которой мы и занимаемся TDD. Старайтесь выбираться из «красного» как можно быстрее.

Кент Бек говорит об этом так:

> Заставьте тест заработать как можно быстрее, совершая по пути любые необходимые грехи.

Грешить можно, потому что потом вы отрефакторите код, а тесты подстрахуют.

### А если так не делать?

Чем больше изменений вы вносите, пока тесты красные, тем выше шанс добавить новых проблем, которые тестами не покрыты.

Идея в том, чтобы писать полезный код маленькими шагами под управлением тестов и не проваливаться в кроличью нору на несколько часов.

### Курица и яйцо

Как строить это постепенно? Нельзя получить игрока через `GET`, ничего перед этим не сохранив. А понять, сработал ли `POST`, без готового эндпоинта `GET` тоже непросто.

Вот тут и пригодится _мокирование_.

-   `GET` понадобится _нечто_ под названием `PlayerStore`, чтобы получать счёт игрока. Пусть это будет интерфейс: тогда в тестах мы сделаем простую заглушку и проверим свой код, не написав ни строчки настоящего хранилища.
-   Для `POST` мы можем _шпионить_ за вызовами `PlayerStore` и убедиться, что игроки сохраняются правильно. Сохранение никак не будет завязано на чтение.
-   Чтобы побыстрее получить работающий софт, сделаем совсем простую реализацию в памяти, а позже — реализацию на том хранилище, какое нам больше нравится.

## Сначала пишем тест

Для начала напишем тест и заставим его пройти, просто вернув захардкоженное значение. Кент Бек называет это «подделкой» (Faking it). Когда тест заработает, мы напишем ещё тесты, которые помогут избавиться от этой константы.

Такой крошечный шаг позволяет сделать важное: наладить общую структуру проекта и пока не забивать голову логикой приложения.

Чтобы поднять веб-сервер на Go, обычно вызывают [ListenAndServe](https://golang.org/pkg/net/http/#ListenAndServe).

```go
func ListenAndServe(addr string, handler Handler) error
```

Она запускает веб-сервер, который слушает порт, создаёт горутину на каждый запрос и передаёт запрос в [`Handler`](https://golang.org/pkg/net/http/#Handler).

```go
type Handler interface {
	ServeHTTP(ResponseWriter, *Request)
}
```

Чтобы тип реализовал интерфейс Handler, у него должен быть метод `ServeHTTP` с двумя аргументами. Первый — то, куда мы _пишем ответ_, второй — HTTP-запрос, пришедший на сервер.

Создадим файл `server_test.go` и напишем тест для функции `PlayerServer`, которая принимает эти два аргумента. Запрос будет на получение счёта игрока, и мы ждём, что вернётся `"20"`.
```go
func TestGETPlayers(t *testing.T) {
	t.Run("returns Pepper's score", func(t *testing.T) {
		request, _ := http.NewRequest(http.MethodGet, "/players/Pepper", nil)
		response := httptest.NewRecorder()

		PlayerServer(response, request)

		got := response.Body.String()
		want := "20"

		if got != want {
			t.Errorf("got %q, want %q", got, want)
		}
	})
}
```

Чтобы протестировать сервер, нам нужен `Request`, который мы отправим, и мы хотим _шпионить_ за тем, что обработчик запишет в `ResponseWriter`.

-   Запрос создаём через `http.NewRequest`. Первый аргумент — метод запроса, второй — путь. Аргумент `nil` — это тело запроса, здесь оно нам не нужно.
-   В `net/http/httptest` уже есть готовый шпион `ResponseRecorder`, им и воспользуемся. У него много полезных методов, чтобы посмотреть, что было записано в ответ.

## Пробуем запустить тест

`./server_test.go:13:2: undefined: PlayerServer`

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Компилятор нам помогает — просто прислушайтесь к нему.

Создайте файл `server.go` и объявите `PlayerServer`

```go
func PlayerServer() {}
```

Пробуем снова

```
./server_test.go:13:14: too many arguments in call to PlayerServer
    have (*httptest.ResponseRecorder, *http.Request)
    want ()
```

Добавим функции аргументы

```go
import "net/http"

func PlayerServer(w http.ResponseWriter, r *http.Request) {

}
```

Теперь код компилируется, а тест падает

```
=== RUN   TestGETPlayers/returns_Pepper's_score
    --- FAIL: TestGETPlayers/returns_Pepper's_score (0.00s)
        server_test.go:20: got '', want '20'
```

## Пишем ровно столько кода, чтобы тест прошёл

В главе про внедрение зависимостей мы уже касались HTTP-серверов, когда писали функцию `Greet`. Мы выяснили, что `ResponseWriter` из net/http реализует ещё и `Writer` из io, поэтому строку в HTTP-ответ можно отправить через `fmt.Fprint`.

```go
func PlayerServer(w http.ResponseWriter, r *http.Request) {
	fmt.Fprint(w, "20")
}
```

Теперь тест должен проходить.

## Достраиваем каркас

Хочется собрать из этого приложение. Это важно, потому что

-   у нас будет _настоящий работающий софт_. Тесты ради тестов писать не хочется, а посмотреть на код в деле приятно;
-   по ходу рефакторинга структура программы наверняка поменяется. Мы хотим, чтобы эти изменения сразу отражались и в приложении — это тоже часть постепенного подхода.

Создайте для приложения файл `main.go` и положите туда этот код

```go
package main

import (
	"log"
	"net/http"
)

func main() {
	handler := http.HandlerFunc(PlayerServer)
	log.Fatal(http.ListenAndServe(":5000", handler))
}
```

Пока весь код приложения лежит в одном файле. Для больших проектов это не лучшая практика: там код лучше раскладывать по разным файлам.

Чтобы запустить программу, выполните `go build`: команда возьмёт все `.go`-файлы в директории и соберёт из них программу. Потом запустите её через `./myprogram`.

### `http.HandlerFunc`

Мы уже выяснили, что для сервера нужно реализовать интерфейс `Handler`. _Обычно_ для этого заводят `struct` и реализуют у неё метод ServeHTTP. Но структуры нужны, чтобы хранить данные, а состояния у нас _пока_ нет, так что создавать структуру как-то неправильно.

Обойтись без неё позволяет [HandlerFunc](https://golang.org/pkg/net/http/#HandlerFunc).

> Тип HandlerFunc — это адаптер, позволяющий использовать обычные функции как HTTP-обработчики. Если f — функция с подходящей сигнатурой, то HandlerFunc(f) — это Handler, который вызывает f.

```go
type HandlerFunc func(ResponseWriter, *Request)
```

Из документации видно, что у типа `HandlerFunc` уже есть метод `ServeHTTP`.
Приводя к нему нашу функцию `PlayerServer`, мы получаем нужный `Handler`.

### `http.ListenAndServe(":5000"...)`

`ListenAndServe` принимает порт, который надо слушать, и `Handler`. Если что-то пойдёт не так, веб-сервер вернёт ошибку — например, если порт уже кто-то слушает. Поэтому мы оборачиваем вызов в `log.Fatal`, чтобы показать ошибку пользователю.

Теперь напишем _ещё один_ тест, который заставит нас сделать шаг вперёд и уйти от захардкоженного значения.

## Сначала пишем тест

Добавим в набор ещё один подтест: он запрашивает счёт другого игрока, и наш захардкоженный ответ на нём сломается.

```go
t.Run("returns Floyd's score", func(t *testing.T) {
	request, _ := http.NewRequest(http.MethodGet, "/players/Floyd", nil)
	response := httptest.NewRecorder()

	PlayerServer(response, request)

	got := response.Body.String()
	want := "10"

	if got != want {
		t.Errorf("got %q, want %q", got, want)
	}
})
```

Возможно, вы подумали

> Нам ведь наверняка нужно какое-то хранилище, чтобы решать, у какого игрока какой счёт. Странно, что значения в тестах взяты с потолка.

Помните: мы стараемся делать настолько маленькие шаги, насколько это разумно. Поэтому сейчас просто ломаем константу.

## Пробуем запустить тест

```
=== RUN   TestGETPlayers/returns_Pepper's_score
    --- PASS: TestGETPlayers/returns_Pepper's_score (0.00s)
=== RUN   TestGETPlayers/returns_Floyd's_score
    --- FAIL: TestGETPlayers/returns_Floyd's_score (0.00s)
        server_test.go:34: got '20', want '10'
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
//server.go
func PlayerServer(w http.ResponseWriter, r *http.Request) {
	player := strings.TrimPrefix(r.URL.Path, "/players/")

	if player == "Pepper" {
		fmt.Fprint(w, "20")
		return
	}

	if player == "Floyd" {
		fmt.Fprint(w, "10")
		return
	}
}
```

Этот тест заставил нас по-настоящему посмотреть на URL запроса и принять решение. В голове мы, может, и думали про хранилища игроков и интерфейсы, но следующий логичный шаг, оказывается, касается _маршрутизации_.

Начни мы с кода хранилища, изменений было бы куда больше. **Этот шаг к цели меньше, и его подсказали тесты**.

Мы сдерживаемся и пока не тащим никаких библиотек маршрутизации — делаем самый маленький шаг, чтобы тест прошёл.

`r.URL.Path` возвращает путь запроса, а с помощью [`strings.TrimPrefix`](https://golang.org/pkg/strings/#TrimPrefix) мы отрезаем от него `/players/` и получаем имя игрока. Не очень надёжно, но пока сойдёт.

## Рефакторинг

`PlayerServer` можно упростить, если вынести получение счёта в отдельную функцию

```go
//server.go
func PlayerServer(w http.ResponseWriter, r *http.Request) {
	player := strings.TrimPrefix(r.URL.Path, "/players/")

	fmt.Fprint(w, GetPlayerScore(player))
}

func GetPlayerScore(name string) string {
	if name == "Pepper" {
		return "20"
	}

	if name == "Floyd" {
		return "10"
	}

	return ""
}
```

А часть повторяющегося кода в тестах уберём с помощью хелперов

```go
//server_test.go
func TestGETPlayers(t *testing.T) {
	t.Run("returns Pepper's score", func(t *testing.T) {
		request := newGetScoreRequest("Pepper")
		response := httptest.NewRecorder()

		PlayerServer(response, request)

		assertResponseBody(t, response.Body.String(), "20")
	})

	t.Run("returns Floyd's score", func(t *testing.T) {
		request := newGetScoreRequest("Floyd")
		response := httptest.NewRecorder()

		PlayerServer(response, request)

		assertResponseBody(t, response.Body.String(), "10")
	})
}

func newGetScoreRequest(name string) *http.Request {
	req, _ := http.NewRequest(http.MethodGet, fmt.Sprintf("/players/%s", name), nil)
	return req
}

func assertResponseBody(t testing.TB, got, want string) {
	t.Helper()
	if got != want {
		t.Errorf("response body is wrong, got %q want %q", got, want)
	}
}
```

Но радоваться рано. Как-то неправильно, что сервер сам знает счёт игроков.

Рефакторинг уже довольно ясно подсказал, что делать.

Мы вынесли вычисление счёта из тела обработчика в функцию `GetPlayerScore`. Похоже, именно здесь и стоит разделить ответственность с помощью интерфейсов.

Превратим вынесенную функцию в интерфейс

```go
type PlayerStore interface {
	GetPlayerScore(name string) int
}
```

Чтобы `PlayerServer` мог пользоваться `PlayerStore`, ему нужна ссылка на хранилище. Самое время поменять архитектуру и сделать `PlayerServer` структурой (`struct`).

```go
type PlayerServer struct {
	store PlayerStore
}
```

Наконец, реализуем интерфейс `Handler`: добавим новой структуре метод и перенесём в него код нашего обработчика.

```go
func (p *PlayerServer) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	player := strings.TrimPrefix(r.URL.Path, "/players/")
	fmt.Fprint(w, p.store.GetPlayerScore(player))
}
```

Единственное отличие: теперь за счётом мы обращаемся к `store.GetPlayerScore`, а не к локальной функции (её теперь можно удалить).

Вот полный код сервера

```go
//server.go
type PlayerStore interface {
	GetPlayerScore(name string) int
}

type PlayerServer struct {
	store PlayerStore
}

func (p *PlayerServer) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	player := strings.TrimPrefix(r.URL.Path, "/players/")
	fmt.Fprint(w, p.store.GetPlayerScore(player))
}
```

### Чиним поломки

Изменений получилось немало, и мы знаем, что тесты и приложение больше не компилируются. Расслабьтесь и пусть компилятор проведёт вас через это.

`./main.go:9:58: type PlayerServer is not an expression`

Поменяем тесты: пусть они создают экземпляр `PlayerServer` и вызывают его метод `ServeHTTP`.

```go
//server_test.go
func TestGETPlayers(t *testing.T) {
	server := &PlayerServer{}

	t.Run("returns Pepper's score", func(t *testing.T) {
		request := newGetScoreRequest("Pepper")
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		assertResponseBody(t, response.Body.String(), "20")
	})

	t.Run("returns Floyd's score", func(t *testing.T) {
		request := newGetScoreRequest("Floyd")
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		assertResponseBody(t, response.Body.String(), "10")
	})
}
```

Заметьте: о хранилищах мы _пока_ не думаем, нам нужно как можно скорее порадовать компилятор.

Возьмите в привычку сначала добиваться, чтобы код компилировался, а уже потом — чтобы проходили тесты.

Если добавлять новую функциональность (например, заглушки хранилища), пока код не компилируется, мы рискуем получить _ещё больше_ ошибок компиляции.

Теперь по той же причине не компилируется `main.go`.

```go
func main() {
	server := &PlayerServer{}
	log.Fatal(http.ListenAndServe(":5000", server))
}
```

Наконец всё компилируется, но тесты падают

```
=== RUN   TestGETPlayers/returns_the_Pepper's_score
panic: runtime error: invalid memory address or nil pointer dereference [recovered]
    panic: runtime error: invalid memory address or nil pointer dereference
```

Всё потому, что в тестах мы не передали `PlayerStore`. Придётся сделать заглушку.

```go
//server_test.go
type StubPlayerStore struct {
	scores map[string]int
}

func (s *StubPlayerStore) GetPlayerScore(name string) int {
	score := s.scores[name]
	return score
}
```

`map` — быстрый и простой способ сделать для тестов заглушку хранилища «ключ — значение». Создадим такое хранилище в тестах и передадим его в `PlayerServer`.

```go
//server_test.go
func TestGETPlayers(t *testing.T) {
	store := StubPlayerStore{
		map[string]int{
			"Pepper": 20,
			"Floyd":  10,
		},
	}
	server := &PlayerServer{&store}

	t.Run("returns Pepper's score", func(t *testing.T) {
		request := newGetScoreRequest("Pepper")
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		assertResponseBody(t, response.Body.String(), "20")
	})

	t.Run("returns Floyd's score", func(t *testing.T) {
		request := newGetScoreRequest("Floyd")
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		assertResponseBody(t, response.Body.String(), "10")
	})
}
```

Тесты проходят и выглядят лучше. С появлением хранилища _намерение_ кода стало понятнее. Мы говорим читателю: раз _в `PlayerStore` лежат такие данные_, то `PlayerServer` с этим хранилищем должен отдавать вот такие ответы.

### Запускаем приложение

Тесты проходят, и чтобы закончить рефакторинг, осталось проверить, что работает приложение. Программа запустится, но если обратиться к серверу по адресу `http://localhost:5000/players/Pepper`, ответ будет ужасным.

Причина в том, что мы не передали `PlayerStore`.

Придётся написать его реализацию. Сейчас это непросто: никаких осмысленных данных мы не храним, так что пока захардкодим.

```go
//main.go
type InMemoryPlayerStore struct{}

func (i *InMemoryPlayerStore) GetPlayerScore(name string) int {
	return 123
}

func main() {
	server := &PlayerServer{&InMemoryPlayerStore{}}
	log.Fatal(http.ListenAndServe(":5000", server))
}
```

Если снова выполнить `go build` и открыть тот же URL, получите `"123"`. Не бог весть что, но пока мы не храним данные, лучше не выйдет.
Неприятно и то, что приложение запускалось, но толком не работало. Проблему пришлось искать ручным тестированием.

Дальше у нас несколько вариантов

-   обработать случай, когда игрока нет;
-   обработать сценарий `POST /players/{name}`.

Сценарий с `POST` ближе к «счастливому пути», но, мне кажется, проще сначала разобраться с отсутствующим игроком: мы и так уже в этом контексте. До остального дойдём позже.

## Сначала пишем тест

Добавим в наш набор сценарий с отсутствующим игроком

```go
//server_test.go
t.Run("returns 404 on missing players", func(t *testing.T) {
	request := newGetScoreRequest("Apollo")
	response := httptest.NewRecorder()

	server.ServeHTTP(response, request)

	got := response.Code
	want := http.StatusNotFound

	if got != want {
		t.Errorf("got status %d want %d", got, want)
	}
})
```

## Пробуем запустить тест

```
=== RUN   TestGETPlayers/returns_404_on_missing_players
    --- FAIL: TestGETPlayers/returns_404_on_missing_players (0.00s)
        server_test.go:56: got status 200 want 404
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
//server.go
func (p *PlayerServer) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	player := strings.TrimPrefix(r.URL.Path, "/players/")

	w.WriteHeader(http.StatusNotFound)

	fmt.Fprint(w, p.store.GetPlayerScore(player))
}
```

Иногда я сильно закатываю глаза, когда сторонники TDD твердят: «Пишите ровно минимум кода, чтобы тест прошёл». Звучит занудно.

Но этот сценарий хорошо всё иллюстрирует. Я сделал самый минимум (зная, что это неправильно) — пишу `StatusNotFound` во **все ответы**, — и все тесты проходят!

**Когда делаешь ровно минимум, чтобы тесты прошли, вылезают дыры в самих тестах**. В нашем случае мы не проверяем, что получаем `StatusOK`, когда игрок в хранилище _есть_.

Обновите два других теста, чтобы они проверяли статус, и поправьте код.

Вот новые тесты

```go
//server_test.go
func TestGETPlayers(t *testing.T) {
	store := StubPlayerStore{
		map[string]int{
			"Pepper": 20,
			"Floyd":  10,
		},
	}
	server := &PlayerServer{&store}

	t.Run("returns Pepper's score", func(t *testing.T) {
		request := newGetScoreRequest("Pepper")
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		assertStatus(t, response.Code, http.StatusOK)
		assertResponseBody(t, response.Body.String(), "20")
	})

	t.Run("returns Floyd's score", func(t *testing.T) {
		request := newGetScoreRequest("Floyd")
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		assertStatus(t, response.Code, http.StatusOK)
		assertResponseBody(t, response.Body.String(), "10")
	})

	t.Run("returns 404 on missing players", func(t *testing.T) {
		request := newGetScoreRequest("Apollo")
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		assertStatus(t, response.Code, http.StatusNotFound)
	})
}

func assertStatus(t testing.TB, got, want int) {
	t.Helper()
	if got != want {
		t.Errorf("did not get correct status, got %d, want %d", got, want)
	}
}

func newGetScoreRequest(name string) *http.Request {
	req, _ := http.NewRequest(http.MethodGet, fmt.Sprintf("/players/%s", name), nil)
	return req
}

func assertResponseBody(t testing.TB, got, want string) {
	t.Helper()
	if got != want {
		t.Errorf("response body is wrong, got %q want %q", got, want)
	}
}
```

Теперь статус проверяется во всех тестах, поэтому я сделал для этого хелпер `assertStatus`.

Первые два теста теперь падают: они получают 404 вместо 200. Поправим `PlayerServer`, чтобы он возвращал «не найдено», только когда счёт равен 0.

```go
//server.go
func (p *PlayerServer) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	player := strings.TrimPrefix(r.URL.Path, "/players/")

	score := p.store.GetPlayerScore(player)

	if score == 0 {
		w.WriteHeader(http.StatusNotFound)
	}

	fmt.Fprint(w, score)
}
```

### Сохраняем счёт

Получать счёт из хранилища мы умеем, теперь логично научиться сохранять новый.

## Сначала пишем тест

```go
//server_test.go
func TestStoreWins(t *testing.T) {
	store := StubPlayerStore{
		map[string]int{},
	}
	server := &PlayerServer{&store}

	t.Run("it returns accepted on POST", func(t *testing.T) {
		request, _ := http.NewRequest(http.MethodPost, "/players/Pepper", nil)
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		assertStatus(t, response.Code, http.StatusAccepted)
	})
}
```

Для начала просто проверим, что при POST на этот маршрут возвращается правильный код статуса. Так мы добавим поддержку запросов другого вида и будем обрабатывать их иначе, чем `GET /players/{name}`. Когда это заработает, начнём проверять, как обработчик взаимодействует с хранилищем.

## Пробуем запустить тест

```
=== RUN   TestStoreWins/it_returns_accepted_on_POST
    --- FAIL: TestStoreWins/it_returns_accepted_on_POST (0.00s)
        server_test.go:70: did not get correct status, got 404, want 202
```

## Пишем ровно столько кода, чтобы тест прошёл

Помните, мы грешим сознательно, так что `if` по методу запроса вполне сгодится.

```go
//server.go
func (p *PlayerServer) ServeHTTP(w http.ResponseWriter, r *http.Request) {

	if r.Method == http.MethodPost {
		w.WriteHeader(http.StatusAccepted)
		return
	}

	player := strings.TrimPrefix(r.URL.Path, "/players/")

	score := p.store.GetPlayerScore(player)

	if score == 0 {
		w.WriteHeader(http.StatusNotFound)
	}

	fmt.Fprint(w, score)
}
```

## Рефакторинг

Обработчик стал запутанным. Разобьём код, чтобы его было проще читать, и вынесем разную функциональность в отдельные функции.

```go
//server.go
func (p *PlayerServer) ServeHTTP(w http.ResponseWriter, r *http.Request) {

	switch r.Method {
	case http.MethodPost:
		p.processWin(w)
	case http.MethodGet:
		p.showScore(w, r)
	}

}

func (p *PlayerServer) showScore(w http.ResponseWriter, r *http.Request) {
	player := strings.TrimPrefix(r.URL.Path, "/players/")

	score := p.store.GetPlayerScore(player)

	if score == 0 {
		w.WriteHeader(http.StatusNotFound)
	}

	fmt.Fprint(w, score)
}

func (p *PlayerServer) processWin(w http.ResponseWriter) {
	w.WriteHeader(http.StatusAccepted)
}
```

Теперь маршрутизация в `ServeHTTP` стала понятнее, а следующие итерации с сохранением можно делать прямо внутри `processWin`.

Дальше нужно проверить, что при `POST /players/{name}` наш `PlayerStore` получает команду записать победу.

## Сначала пишем тест

Для этого добавим в `StubPlayerStore` новый метод `RecordWin` и будем шпионить за его вызовами.

```go
//server_test.go
type StubPlayerStore struct {
	scores   map[string]int
	winCalls []string
}

func (s *StubPlayerStore) GetPlayerScore(name string) int {
	score := s.scores[name]
	return score
}

func (s *StubPlayerStore) RecordWin(name string) {
	s.winCalls = append(s.winCalls, name)
}
```

Для начала расширим тест, чтобы он проверял число вызовов

```go
//server_test.go
func TestStoreWins(t *testing.T) {
	store := StubPlayerStore{
		map[string]int{},
	}
	server := &PlayerServer{&store}

	t.Run("it records wins when POST", func(t *testing.T) {
		request := newPostWinRequest("Pepper")
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		assertStatus(t, response.Code, http.StatusAccepted)

		if len(store.winCalls) != 1 {
			t.Errorf("got %d calls to RecordWin want %d", len(store.winCalls), 1)
		}
	})
}

func newPostWinRequest(name string) *http.Request {
	req, _ := http.NewRequest(http.MethodPost, fmt.Sprintf("/players/%s", name), nil)
	return req
}
```

## Пробуем запустить тест

```
./server_test.go:26:20: too few values in struct initializer
./server_test.go:65:20: too few values in struct initializer
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Мы добавили новое поле, поэтому нужно поправить места, где создаётся `StubPlayerStore`

```go
//server_test.go
store := StubPlayerStore{
	map[string]int{},
	nil,
}
```

```
--- FAIL: TestStoreWins (0.00s)
    --- FAIL: TestStoreWins/it_records_wins_when_POST (0.00s)
        server_test.go:80: got 0 calls to RecordWin want 1
```

## Пишем ровно столько кода, чтобы тест прошёл

Мы проверяем только число вызовов, а не конкретные значения, так что первая итерация получается чуть меньше.

Чтобы вызывать `RecordWin`, нужно поменять представление `PlayerServer` о том, что такое `PlayerStore`, — то есть сам интерфейс.

```go
//server.go
type PlayerStore interface {
	GetPlayerScore(name string) int
	RecordWin(name string)
}
```

После этого перестаёт компилироваться `main`

```
./main.go:17:46: cannot use InMemoryPlayerStore literal (type *InMemoryPlayerStore) as type PlayerStore in field value:
    *InMemoryPlayerStore does not implement PlayerStore (missing RecordWin method)
```

Компилятор говорит, в чём дело. Добавим этот метод в `InMemoryPlayerStore`.

```go
//main.go
type InMemoryPlayerStore struct{}

func (i *InMemoryPlayerStore) RecordWin(name string) {}
```

Запустите тесты — код снова компилируется, но тест всё ещё падает.

Теперь, когда у `PlayerStore` есть `RecordWin`, можно вызвать его из `PlayerServer`

```go
//server.go
func (p *PlayerServer) processWin(w http.ResponseWriter) {
	p.store.RecordWin("Bob")
	w.WriteHeader(http.StatusAccepted)
}
```

Запустите тесты — они должны пройти! Понятно, что `"Bob"` — совсем не то, что мы хотим передавать в `RecordWin`, так что уточним тест.

## Сначала пишем тест

```go
//server_test.go
func TestStoreWins(t *testing.T) {
	store := StubPlayerStore{
		map[string]int{},
		nil,
	}
	server := &PlayerServer{&store}

	t.Run("it records wins on POST", func(t *testing.T) {
		player := "Pepper"

		request := newPostWinRequest(player)
		response := httptest.NewRecorder()

		server.ServeHTTP(response, request)

		assertStatus(t, response.Code, http.StatusAccepted)

		if len(store.winCalls) != 1 {
			t.Fatalf("got %d calls to RecordWin want %d", len(store.winCalls), 1)
		}

		if store.winCalls[0] != player {
			t.Errorf("did not store correct winner got %q want %q", store.winCalls[0], player)
		}
	})
}
```

Мы знаем, что в слайсе `winCalls` ровно один элемент, поэтому можем спокойно взять первый и проверить, что он равен `player`.

## Пробуем запустить тест

```
=== RUN   TestStoreWins/it_records_wins_on_POST
    --- FAIL: TestStoreWins/it_records_wins_on_POST (0.00s)
        server_test.go:86: did not store correct winner got 'Bob' want 'Pepper'
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
//server.go
func (p *PlayerServer) processWin(w http.ResponseWriter, r *http.Request) {
	player := strings.TrimPrefix(r.URL.Path, "/players/")
	p.store.RecordWin(player)
	w.WriteHeader(http.StatusAccepted)
}
```

Мы поменяли `processWin`, чтобы она принимала `http.Request`: так можно вытащить имя игрока из URL. А дальше вызываем `store` с правильным значением, и тест проходит.

## Рефакторинг

Имя игрока мы достаём одинаково в двух местах, так что можно немного убрать повторы

```go
//server.go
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

Тесты проходят, но работающего софта у нас по-прежнему нет. Если запустить `main` и попробовать им пользоваться, ничего не выйдет: мы так и не реализовали `PlayerStore` как следует. И это нормально: сосредоточившись на обработчике, мы нашли нужный нам интерфейс, а не стали проектировать его заранее.

_Можно было бы_ начать писать тесты для `InMemoryPlayerStore`, но оно здесь временно — пока мы не придумаем более надёжный способ хранить счёт игроков (например, базу данных).

Поэтому сейчас мы напишем _интеграционный тест_ для связки `PlayerServer` и `InMemoryPlayerStore` и доделаем функциональность. Так мы убедимся, что приложение работает, не тестируя `InMemoryPlayerStore` напрямую. Более того, когда дойдёт дело до реализации `PlayerStore` на базе данных, мы проверим её тем же интеграционным тестом.

### Интеграционные тесты

Интеграционные тесты помогают убедиться, что крупные части системы работают вместе, но помните:

-   их сложнее писать;
-   когда они падают, бывает трудно понять почему (обычно это баг внутри одного из компонентов теста), поэтому их сложнее чинить;
-   иногда они медленнее работают (их часто запускают с «настоящими» компонентами, например с базой данных).

Поэтому советую почитать про _пирамиду тестирования_ (The Test Pyramid).

## Сначала пишем тест

Чтобы не растягивать, покажу сразу итоговый, уже отрефакторенный интеграционный тест.

```go
// server_integration_test.go
package main

import (
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestRecordingWinsAndRetrievingThem(t *testing.T) {
	store := InMemoryPlayerStore{}
	server := PlayerServer{&store}
	player := "Pepper"

	server.ServeHTTP(httptest.NewRecorder(), newPostWinRequest(player))
	server.ServeHTTP(httptest.NewRecorder(), newPostWinRequest(player))
	server.ServeHTTP(httptest.NewRecorder(), newPostWinRequest(player))

	response := httptest.NewRecorder()
	server.ServeHTTP(response, newGetScoreRequest(player))
	assertStatus(t, response.Code, http.StatusOK)

	assertResponseBody(t, response.Body.String(), "3")
}
```

-   Создаём два компонента, которые хотим интегрировать: `InMemoryPlayerStore` и `PlayerServer`.
-   Затем отправляем 3 запроса, чтобы записать 3 победы для `player`. Коды статуса в этом тесте нас не особо волнуют: к тому, хорошо ли компоненты работают вместе, они отношения не имеют.
-   А вот следующий ответ нам важен (поэтому сохраняем его в переменную `response`): в нём мы попробуем получить счёт `player`.

## Пробуем запустить тест

```
--- FAIL: TestRecordingWinsAndRetrievingThem (0.00s)
    server_integration_test.go:24: response body is wrong, got '123' want '3'
```

## Пишем ровно столько кода, чтобы тест прошёл

Я позволю себе вольность и напишу без теста больше кода, чем вам, возможно, привычно.

_Так можно!_ У нас всё ещё есть тест, проверяющий, что всё работает правильно, просто он не про конкретный модуль, с которым мы работаем (`InMemoryPlayerStore`).

Если бы я тут застрял, я бы откатил изменения до падающего теста и написал более точечные юнит-тесты для `InMemoryPlayerStore`, чтобы они подсказали решение.

```go
//in_memory_player_store.go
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

-   Данные нужно где-то хранить, поэтому я добавил в структуру `InMemoryPlayerStore` поле `map[string]int`
-   Для удобства я написал `NewInMemoryPlayerStore`, которая инициализирует хранилище, и поменял интеграционный тест, чтобы он ею пользовался:
    ```go
    //server_integration_test.go
    store := NewInMemoryPlayerStore()
    server := PlayerServer{store}
    ```
-   Остальной код — просто обёртка над `map`

Интеграционный тест проходит, осталось поменять `main`, чтобы там использовался `NewInMemoryPlayerStore()`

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

Соберите, запустите и проверьте через `curl`.

-   Выполните несколько раз (имена игроков можно менять) `curl -X POST http://localhost:5000/players/Pepper`
-   Проверьте счёт: `curl http://localhost:5000/players/Pepper`

Отлично! У вас получился сервис почти в стиле REST. Чтобы двигаться дальше, нужно выбрать хранилище, где счёт переживёт перезапуск программы.

-   Выберите хранилище (Bolt? Mongo? Postgres? Файловая система?)
-   Сделайте так, чтобы `PostgresPlayerStore` реализовал `PlayerStore`
-   Напишите функциональность через TDD, чтобы быть уверенными, что она работает
-   Подключите его к интеграционному тесту и проверьте, что всё в порядке
-   И наконец подключите его в `main`

## Рефакторинг

Почти готово! Давайте немного постараемся и защитимся от ошибок конкурентности вроде такой

```
fatal error: concurrent map read and map write
```

Мьютексы делают код безопасным при конкурентном доступе — особенно счётчик в функции `RecordWin`. Подробнее о мьютексах — в главе про sync.

## Подводим итоги

### `http.Handler`

-   Реализуйте этот интерфейс, чтобы делать веб-серверы
-   С помощью `http.HandlerFunc` обычные функции превращаются в `http.Handler`
-   Передавайте `httptest.NewRecorder` в качестве `ResponseWriter`, чтобы шпионить за ответами обработчика
-   Через `http.NewRequest` создавайте запросы, которые ожидаете получать в своей системе

### Интерфейсы, мокирование и внедрение зависимостей

-   Позволяют строить систему постепенно, маленькими кусками
-   Позволяют написать обработчик, которому нужно хранилище, без настоящего хранилища
-   TDD помогает выявить нужные вам интерфейсы

### Грешите, потом рефакторьте (а потом коммитьте в систему контроля версий)

-   Если код не компилируется или тесты падают — это красная ситуация, из которой надо выбираться как можно скорее.
-   Пишите ровно столько кода, сколько нужно, чтобы оттуда выбраться. _Потом_ рефакторьте и наводите красоту.
-   Если пытаться сделать слишком много изменений, пока код не компилируется или тесты падают, проблемы будут только накапливаться.
-   Такой подход заставляет писать маленькие тесты, а значит, и маленькие изменения. Благодаря этому работать со сложными системами становится проще.
