# Контекст

**[Весь код этой главы можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/context)**

Программы часто запускают долгие, ресурсоёмкие процессы (нередко в горутинах). Если действие, которое их вызвало, отменилось или почему-то упало, эти процессы нужно единообразно останавливать по всему приложению.

Если этим не заниматься, ваше шустрое Go-приложение, которым вы так гордитесь, может начать страдать от проблем с производительностью, которые трудно отладить.

В этой главе мы воспользуемся пакетом `context`, чтобы управлять долгими процессами.

Начнём с классического примера: веб-сервер, который при обращении запускает потенциально долгий процесс, чтобы получить данные и вернуть их в ответе.

Мы разыграем сценарий, в котором пользователь отменяет запрос раньше, чем данные успели получить, и убедимся, что процессу велят сдаться.

Для начала я подготовил код для счастливого пути (happy path). Вот код нашего сервера.

```go
func Server(store Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprint(w, store.Fetch())
	}
}
```

Функция `Server` принимает `Store` и возвращает `http.HandlerFunc`. Store объявлен так:

```go
type Store interface {
	Fetch() string
}
```

Возвращаемая функция вызывает метод `Fetch` у `store`, чтобы получить данные, и пишет их в ответ.

Для `Store` у нас есть шпион, которого мы используем в тесте.

```go
type SpyStore struct {
	response string
}

func (s *SpyStore) Fetch() string {
	return s.response
}

func TestServer(t *testing.T) {
	data := "hello, world"
	svr := Server(&SpyStore{data})

	request := httptest.NewRequest(http.MethodGet, "/", nil)
	response := httptest.NewRecorder()

	svr.ServeHTTP(response, request)

	if response.Body.String() != data {
		t.Errorf(`got "%s", want "%s"`, response.Body.String(), data)
	}
}
```

Счастливый путь есть. Теперь хотим сценарий пореалистичнее: `Store` не успевает закончить `Fetch`, прежде чем пользователь отменит запрос.

## Сначала пишем тест

Обработчику нужен способ сказать `Store`, чтобы тот отменил работу, так что обновим интерфейс.

```go
type Store interface {
	Fetch() string
	Cancel()
}
```

Шпиона придётся доработать: пусть он возвращает `data` не сразу, а через какое-то время, и пусть умеет понять, что его попросили отменить работу. Чтобы реализовать интерфейс `Store`, ему понадобится метод `Cancel`.

```go
type SpyStore struct {
	response  string
	cancelled bool
}

func (s *SpyStore) Fetch() string {
	time.Sleep(100 * time.Millisecond)
	return s.response
}

func (s *SpyStore) Cancel() {
	s.cancelled = true
}
```

Добавим новый тест: отменим запрос раньше, чем пройдут 100 миллисекунд, и проверим, получил ли store команду на отмену.

```go
t.Run("tells store to cancel work if request is cancelled", func(t *testing.T) {
	data := "hello, world"
	store := &SpyStore{response: data}
	svr := Server(store)

	request := httptest.NewRequest(http.MethodGet, "/", nil)

	cancellingCtx, cancel := context.WithCancel(request.Context())
	time.AfterFunc(5*time.Millisecond, cancel)
	request = request.WithContext(cancellingCtx)

	response := httptest.NewRecorder()

	svr.ServeHTTP(response, request)

	if !store.cancelled {
		t.Error("store was not told to cancel")
	}
})
```

Из [блога Go: Context](https://blog.golang.org/context)

> Пакет context предоставляет функции для создания новых значений Context на основе существующих. Эти значения образуют дерево: когда Context отменяется, отменяются и все производные от него Context.

Важно порождать контексты от уже существующих, чтобы отмена распространялась по всему стеку вызовов данного запроса.

Мы порождаем от нашего `request` новый `cancellingCtx`, и вместе с ним получаем функцию `cancel`. Затем с помощью `time.AfterFunc` планируем её вызов через 5 миллисекунд. И наконец, подставляем этот новый контекст в запрос, вызвав `request.WithContext`.

## Пробуем запустить тест

Тест падает, как и ожидалось.

```
--- FAIL: TestServer (0.00s)
    --- FAIL: TestServer/tells_store_to_cancel_work_if_request_is_cancelled (0.00s)
    	context_test.go:62: store was not told to cancel
```

## Пишем ровно столько кода, чтобы тест прошёл

Не забывайте о дисциплине TDD. Пишем _минимум_ кода, чтобы тест прошёл.

```go
func Server(store Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		store.Cancel()
		fmt.Fprint(w, store.Fetch())
	}
}
```

Тест проходит, но как-то это неправильно, да? Уж точно не стоит вызывать `Cancel()` перед получением данных _в каждом запросе_.

Дисциплина помогла найти изъян в наших тестах, и это хорошо!

Нужно обновить тест счастливого пути, чтобы он проверял, что отмены не было.

```go
t.Run("returns data from store", func(t *testing.T) {
	data := "hello, world"
	store := &SpyStore{response: data}
	svr := Server(store)

	request := httptest.NewRequest(http.MethodGet, "/", nil)
	response := httptest.NewRecorder()

	svr.ServeHTTP(response, request)

	if response.Body.String() != data {
		t.Errorf(`got "%s", want "%s"`, response.Body.String(), data)
	}

	if store.cancelled {
		t.Error("it should not have cancelled the store")
	}
})
```

Запустите оба теста: теперь должен упасть тест счастливого пути, и нам придётся написать более разумную реализацию.

```go
func Server(store Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		ctx := r.Context()

		data := make(chan string, 1)

		go func() {
			data <- store.Fetch()
		}()

		select {
		case d := <-data:
			fmt.Fprint(w, d)
		case <-ctx.Done():
			store.Cancel()
		}
	}
}
```

Что мы здесь сделали?

У `context` есть метод `Done()`. Он возвращает канал, в который приходит сигнал, когда контекст «завершён» или «отменён». Мы хотим слушать этот сигнал и, если он пришёл, вызывать `store.Cancel`. Но если `Store` успел выполнить `Fetch` раньше, сигнал нужно проигнорировать.

Для этого мы запускаем `Fetch` в горутине, и она пишет результат в новый канал `data`. Затем через `select` мы, по сути, устраиваем гонку между двумя асинхронными процессами и либо пишем ответ, либо вызываем `Cancel`.

## Рефакторинг

Тестовый код можно немного отрефакторить, добавив шпиону методы-проверки

```go
type SpyStore struct {
	response  string
	cancelled bool
	t         *testing.T
}

func (s *SpyStore) assertWasCancelled() {
	s.t.Helper()
	if !s.cancelled {
		s.t.Error("store was not told to cancel")
	}
}

func (s *SpyStore) assertWasNotCancelled() {
	s.t.Helper()
	if s.cancelled {
		s.t.Error("store was told to cancel")
	}
}
```

Не забудьте передать `*testing.T` при создании шпиона.

```go
func TestServer(t *testing.T) {
	data := "hello, world"

	t.Run("returns data from store", func(t *testing.T) {
		store := &SpyStore{response: data, t: t}
		svr := Server(store)

		request := httptest.NewRequest(http.MethodGet, "/", nil)
		response := httptest.NewRecorder()

		svr.ServeHTTP(response, request)

		if response.Body.String() != data {
			t.Errorf(`got "%s", want "%s"`, response.Body.String(), data)
		}

		store.assertWasNotCancelled()
	})

	t.Run("tells store to cancel work if request is cancelled", func(t *testing.T) {
		store := &SpyStore{response: data, t: t}
		svr := Server(store)

		request := httptest.NewRequest(http.MethodGet, "/", nil)

		cancellingCtx, cancel := context.WithCancel(request.Context())
		time.AfterFunc(5*time.Millisecond, cancel)
		request = request.WithContext(cancellingCtx)

		response := httptest.NewRecorder()

		svr.ServeHTTP(response, request)

		store.assertWasCancelled()
	})
}
```

Такой подход нормальный, но идиоматичный ли он?

Логично ли, что наш веб-сервер сам вручную отменяет `Store`? А если `Store` в свою очередь зависит от других медленных процессов? Тогда придётся следить, чтобы `Store.Cancel` правильно передавал отмену всем, кто от него зависит.

Одна из главных идей `context` в том, что он даёт единообразный способ отмены.

[Из документации Go](https://golang.org/pkg/context/)

> Входящие запросы к серверу должны создавать Context, а исходящие вызовы к серверам должны принимать Context. Цепочка вызовов функций между ними обязана передавать Context дальше, при необходимости заменяя его производным, созданным через WithCancel, WithDeadline, WithTimeout или WithValue. Когда Context отменяется, отменяются и все производные от него Context.

И снова из [блога Go: Context](https://blog.golang.org/context):

> В Google мы требуем, чтобы Go-программисты передавали параметр Context первым аргументом в каждую функцию на пути вызова между входящими и исходящими запросами. Это позволяет коду на Go, который пишут самые разные команды, хорошо работать вместе. Так получается простое управление таймаутами и отменой, а важные значения вроде учётных данных безопасности правильно проходят через Go-программы.

(Остановитесь на минутку и подумайте, к чему приводит то, что каждая функция обязана принимать контекст, и насколько это удобно.)

Немного не по себе? Хорошо. И всё же давайте попробуем следовать этому подходу: будем передавать `context` в наш `Store` и сделаем его ответственным за отмену. Тогда он сможет передать `context` дальше своим зависимостям, и те тоже сами будут отвечать за свою остановку.

## Сначала пишем тест

Существующие тесты придётся поменять, ведь их обязанности меняются. Теперь обработчик отвечает только за две вещи: передать контекст дальше в `Store` и обработать ошибку, которую `Store` вернёт при отмене.

Обновим интерфейс `Store`, чтобы он отражал новые обязанности.

```go
type Store interface {
	Fetch(ctx context.Context) (string, error)
}
```

Пока удалим код внутри обработчика

```go
func Server(store Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
	}
}
```

Обновим наш `SpyStore`

```go
type SpyStore struct {
	response string
	t        *testing.T
}

func (s *SpyStore) Fetch(ctx context.Context) (string, error) {
	data := make(chan string, 1)

	go func() {
		var result string
		for _, c := range s.response {
			select {
			case <-ctx.Done():
				log.Println("spy store got cancelled")
				return
			default:
				time.Sleep(10 * time.Millisecond)
				result += string(c)
			}
		}
		data <- result
	}()

	select {
	case <-ctx.Done():
		return "", ctx.Err()
	case res := <-data:
		return res, nil
	}
}
```

Наш шпион должен вести себя как настоящий метод, который работает с `context`.

Мы имитируем медленный процесс: собираем результат постепенно, добавляя к строке символ за символом в горутине. Закончив работу, горутина пишет строку в канал `data`. Горутина слушает `ctx.Done` и бросает работу, если в этот канал придёт сигнал.

Наконец, ещё один `select` ждёт, что случится раньше: горутина закончит работу или произойдёт отмена.

Это похоже на наш прежний подход: с помощью примитивов конкурентности Go мы устраиваем гонку двух асинхронных процессов и по её итогам решаем, что вернуть.

Вы будете поступать похожим образом, когда станете писать свои функции и методы, принимающие `context`, так что убедитесь, что понимаете, что здесь происходит.

Наконец можно обновить тесты. Закомментируйте тест на отмену, чтобы сначала починить тест счастливого пути.

```go
t.Run("returns data from store", func(t *testing.T) {
	data := "hello, world"
	store := &SpyStore{response: data, t: t}
	svr := Server(store)

	request := httptest.NewRequest(http.MethodGet, "/", nil)
	response := httptest.NewRecorder()

	svr.ServeHTTP(response, request)

	if response.Body.String() != data {
		t.Errorf(`got "%s", want "%s"`, response.Body.String(), data)
	}
})
```

## Пробуем запустить тест

```
=== RUN   TestServer/returns_data_from_store
--- FAIL: TestServer (0.00s)
    --- FAIL: TestServer/returns_data_from_store (0.00s)
    	context_test.go:22: got "", want "hello, world"
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
func Server(store Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		data, _ := store.Fetch(r.Context())
		fmt.Fprint(w, data)
	}
}
```

Наш счастливый путь теперь должен быть... счастлив. Можно чинить второй тест.

## Сначала пишем тест

Нужно проверить, что в случае ошибки мы вообще ничего не пишем в ответ. К сожалению, `httptest.ResponseRecorder` не умеет этого определять, так что придётся написать собственного шпиона.

```go
type SpyResponseWriter struct {
	written bool
}

func (s *SpyResponseWriter) Header() http.Header {
	s.written = true
	return nil
}

func (s *SpyResponseWriter) Write([]byte) (int, error) {
	s.written = true
	return 0, errors.New("not implemented")
}

func (s *SpyResponseWriter) WriteHeader(statusCode int) {
	s.written = true
}
```

Наш `SpyResponseWriter` реализует `http.ResponseWriter`, поэтому его можно использовать в тесте.

```go
t.Run("tells store to cancel work if request is cancelled", func(t *testing.T) {
	data := "hello, world"
	store := &SpyStore{response: data, t: t}
	svr := Server(store)

	request := httptest.NewRequest(http.MethodGet, "/", nil)

	cancellingCtx, cancel := context.WithCancel(request.Context())
	time.AfterFunc(5*time.Millisecond, cancel)
	request = request.WithContext(cancellingCtx)

	response := &SpyResponseWriter{}

	svr.ServeHTTP(response, request)

	if response.written {
		t.Error("a response should not have been written")
	}
})
```

## Пробуем запустить тест

```
=== RUN   TestServer
=== RUN   TestServer/tells_store_to_cancel_work_if_request_is_cancelled
--- FAIL: TestServer (0.01s)
    --- FAIL: TestServer/tells_store_to_cancel_work_if_request_is_cancelled (0.01s)
    	context_test.go:47: a response should not have been written
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
func Server(store Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		data, err := store.Fetch(r.Context())

		if err != nil {
			return // todo: log error however you like
		}

		fmt.Fprint(w, data)
	}
}
```

Как видите, код сервера стал проще: он больше не отвечает за отмену явно, а просто передаёт `context` дальше и полагается на то, что нижележащие функции учтут отмену, если она случится.

## Подводим итоги

### Что мы разобрали

- Как тестировать HTTP-обработчик, запрос к которому отменил клиент.
- Как управлять отменой с помощью контекста.
- Как написать функцию, которая принимает `context` и с помощью горутин, `select` и каналов отменяет себя.
- Как следовать рекомендациям Google по управлению отменой: передавать контекст запроса по всему стеку вызовов.
- Как при необходимости написать собственного шпиона для `http.ResponseWriter`.

### А что насчёт context.Value?

Мы с [Михалом Штрбой](https://faiface.github.io/post/context-should-go-away-go2/) думаем примерно одинаково.

> Если в моей (несуществующей) компании вы используете ctx.Value — вы уволены

Некоторые инженеры выступают за то, чтобы передавать значения через `context`, потому что это _кажется удобным_.

Удобство часто становится причиной плохого кода.

Проблема `context.Values` в том, что это просто нетипизированная мапа. Никакой типобезопасности, и приходится обрабатывать случай, когда нужного значения там на самом деле нет. Ключи мапы связывают один модуль с другим, и стоит кому-то что-то поменять — всё начинает ломаться.

Короче говоря, **если функции нужны какие-то значения, передавайте их типизированными параметрами, а не доставайте из `context.Value`**. Тогда всё проверяется статически и задокументировано у всех на виду.

#### Но...

С другой стороны, в контекст бывает полезно положить информацию, которая ортогональна запросу, например trace id. Скорее всего, она нужна далеко не каждой функции в стеке вызовов, а если передавать её параметром, сигнатуры функций сильно захламятся.

[Джек Линдамуд говорит: **Context.Value должен информировать, а не управлять**](https://medium.com/@cep21/how-to-correctly-use-context-context-in-go-1-7-8f2c0fafdf39)

> Содержимое context.Value предназначено для тех, кто сопровождает код, а не для тех, кто им пользуется. Оно никогда не должно быть обязательными входными данными для документированного или ожидаемого результата.

### Дополнительные материалы

- Я с большим удовольствием прочитал статью [Михала Штрбы «Context should go away for Go 2»](https://faiface.github.io/post/context-should-go-away-go2/). Он утверждает, что необходимость повсюду передавать `context` — это код с душком, который указывает на изъян языка в части отмены. По его мнению, лучше бы это как-то решалось на уровне языка, а не библиотеки. А пока этого не случилось, без `context` не обойтись, если нужно управлять долгими процессами.
- В [блоге Go подробнее рассказано, зачем нужен `context`, и есть несколько примеров](https://blog.golang.org/context)
