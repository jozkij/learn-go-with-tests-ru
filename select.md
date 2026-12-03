# Select

**[Весь код этой главы можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/select)**

Вас попросили написать функцию `WebsiteRacer`. Она принимает два URL и устраивает между ними «гонку»: отправляет на каждый HTTP GET и возвращает тот URL, который ответил первым. Если ни один не ответил за 10 секунд, функция должна вернуть `error`.

Для этого нам понадобятся:

- `net/http` — чтобы делать HTTP-запросы.
- `net/http/httptest` — чтобы их тестировать.
- горутины.
- `select` — чтобы синхронизировать процессы.

## Сначала пишем тест

Начнём с чего-нибудь наивного, просто чтобы сдвинуться с места.

```go
func TestRacer(t *testing.T) {
	slowURL := "http://www.facebook.com"
	fastURL := "http://www.quii.dev"

	want := fastURL
	got := Racer(slowURL, fastURL)

	if got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}
```

Мы знаем, что тест неидеален и с ним есть проблемы, но для начала сойдёт. Главное — не зацикливаться на том, чтобы всё получилось идеально с первого раза.

## Пробуем запустить тест

`./racer_test.go:14:9: undefined: Racer`

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

```go
func Racer(a, b string) (winner string) {
	return
}
```

`racer_test.go:25: got '', want 'http://www.quii.dev'`

## Пишем ровно столько кода, чтобы тест прошёл

```go
func Racer(a, b string) (winner string) {
	startA := time.Now()
	resp, err := http.Get(a)
	if err == nil {
		resp.Body.Close()
	}
	aDuration := time.Since(startA)

	startB := time.Now()
	resp, err = http.Get(b)
	if err == nil {
		resp.Body.Close()
	}
	bDuration := time.Since(startB)

	if aDuration < bDuration {
		return a
	}

	return b
}
```

Для каждого URL:

1. С помощью `time.Now()` запоминаем время прямо перед тем, как обратиться к `URL`.
1. Затем через [`http.Get`](https://golang.org/pkg/net/http/#Client.Get) пытаемся выполнить HTTP-запрос `GET` к `URL`. Функция возвращает [`http.Response`](https://golang.org/pkg/net/http/#Response) и `error`. Тело ответа мы закрываем, чтобы не допустить утечки файловых дескрипторов: если этого не делать, каждый запрос оставит после себя открытое соединение.
1. `time.Since` принимает время начала и возвращает разницу в виде `time.Duration`.

После этого остаётся просто сравнить длительности и выбрать самую короткую.

### Проблемы

У вас тест может пройти, а может и не пройти. Проблема в том, что для проверки собственной логики мы ходим на настоящие сайты.

Тестировать код, работающий с HTTP, приходится так часто, что в стандартной библиотеке Go есть для этого специальные инструменты.

В главах про моки и внедрение зависимостей мы говорили, что в идеале тесты не должны зависеть от внешних сервисов, потому что они могут быть

- Медленными
- Нестабильными
- Граничные случаи на них не проверишь

В стандартной библиотеке есть пакет [`net/http/httptest`](https://golang.org/pkg/net/http/httptest/), с которым легко поднять мок HTTP-сервера.

Давайте перепишем тесты на моки: тогда у нас будут надёжные серверы, которыми мы сами управляем.

```go
func TestRacer(t *testing.T) {

	slowServer := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		time.Sleep(20 * time.Millisecond)
		w.WriteHeader(http.StatusOK)
	}))

	fastServer := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
	}))

	slowURL := slowServer.URL
	fastURL := fastServer.URL

	want := fastURL
	got := Racer(slowURL, fastURL)

	if got != want {
		t.Errorf("got %q, want %q", got, want)
	}

	slowServer.Close()
	fastServer.Close()
}
```

Синтаксис может показаться перегруженным, но не торопитесь, разберитесь спокойно.

`httptest.NewServer` принимает `http.HandlerFunc`, который мы передаём в виде _анонимной функции_.

`http.HandlerFunc` — это тип, который выглядит так: `type HandlerFunc func(ResponseWriter, *Request)`.

По сути он говорит лишь одно: нужна функция, которая принимает `ResponseWriter` и `Request`. Для HTTP-сервера неудивительно.

Оказывается, никакой особой магии тут нет: **точно так же пишется и _настоящий_ HTTP-сервер на Go**. Разница лишь в том, что мы оборачиваем его в `httptest.NewServer`, а с ним удобнее работать в тестах: он сам находит свободный порт, а когда тест закончен, сервер можно закрыть.

Внутри медленного сервера мы при получении запроса делаем короткий `time.Sleep`, чтобы он отвечал медленнее второго. Потом оба сервера возвращают вызывающей стороне ответ `OK` через `w.WriteHeader(http.StatusOK)`.

Если перезапустить тест, теперь он точно пройдёт, да и работать будет быстрее. Поиграйте с задержками и сломайте тест нарочно.

## Рефакторинг

У нас есть дублирование и в продакшен-коде, и в тестах.

```go
func Racer(a, b string) (winner string) {
	aDuration := measureResponseTime(a)
	bDuration := measureResponseTime(b)

	if aDuration < bDuration {
		return a
	}

	return b
}

func measureResponseTime(url string) time.Duration {
	start := time.Now()
	resp, err := http.Get(url)
	if err == nil {
		resp.Body.Close()
	}
	return time.Since(start)
}
```

После такой чистки по принципу DRY код `Racer` читается гораздо легче.

```go
func TestRacer(t *testing.T) {

	slowServer := makeDelayedServer(20 * time.Millisecond)
	fastServer := makeDelayedServer(0 * time.Millisecond)

	defer slowServer.Close()
	defer fastServer.Close()

	slowURL := slowServer.URL
	fastURL := fastServer.URL

	want := fastURL
	got := Racer(slowURL, fastURL)

	if got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

func makeDelayedServer(delay time.Duration) *httptest.Server {
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		time.Sleep(delay)
		w.WriteHeader(http.StatusOK)
	}))
}
```

Создание фейковых серверов мы вынесли в функцию `makeDelayedServer`: неинтересный код уехал из теста, а повторов стало меньше.

### `defer`

Если поставить перед вызовом функции `defer`, она будет вызвана _в конце объемлющей функции_.

Иногда нужно освободить ресурсы — например, закрыть файл или, как у нас, закрыть сервер, чтобы он больше не слушал порт.

Хочется, чтобы это выполнилось в конце функции, но саму инструкцию держать рядом с созданием сервера — так будет удобнее тем, кто потом будет читать код.

Рефакторинг пошёл на пользу, и с учётом тех возможностей Go, что мы уже прошли, решение вполне разумное. Но его можно сделать проще.

### Синхронизация процессов

- Зачем проверять скорость сайтов по очереди, если Go отлично умеет в конкурентность? Мы вполне можем проверять оба сразу.
- Нас не особо волнует _точное время ответа_ на запросы — мы просто хотим знать, какой вернётся первым.

Для этого познакомимся с новой конструкцией — `select`. С ней синхронизировать процессы очень просто и наглядно.

```go
func Racer(a, b string) (winner string) {
	select {
	case <-ping(a):
		return a
	case <-ping(b):
		return b
	}
}

func ping(url string) chan struct{} {
	ch := make(chan struct{})
	go func() {
		resp, err := http.Get(url)
		if err == nil {
			resp.Body.Close()
		}
		close(ch)
	}()
	return ch
}
```

#### `ping`

Мы написали функцию `ping`, которая создаёт `chan struct{}` и возвращает его.

Нам _неважно_, значение какого типа уйдёт в канал, — _мы просто хотим сообщить, что закончили_, и для этого отлично подходит закрытие канала!

Почему `struct{}`, а не какой-нибудь другой тип вроде `bool`? Дело в том, что с точки зрения памяти `chan struct{}` — самый маленький тип данных, и в отличие от `bool` он не требует
никакого выделения памяти. Раз уж мы закрываем канал и ничего в него не отправляем, зачем что-то выделять?

В той же функции мы запускаем горутину, которая подаст сигнал в канал, как только `http.Get(url)` завершится. Тело ответа закрываем сразу же: нам важно лишь то, что запрос выполнился, а не его содержимое, а незакрытое тело приведёт к утечке файловых дескрипторов.

##### Всегда создавайте каналы через `make`

Обратите внимание: канал нужно создавать через `make`, а не писать, скажем, `var ch chan struct{}`. С `var` переменная получит «нулевое» значение своего типа. Для `string` это `""`, для `int` — 0 и так далее.

У каналов нулевое значение — `nil`, и если попытаться отправить в такой канал что-нибудь через `<-`, вы заблокируетесь навсегда: в `nil`-каналы отправлять нельзя

[Посмотреть, как это работает, можно в Go Playground](https://play.golang.org/p/IIbeAox5jKA)
#### `select`

Из главы про конкурентность вы помните, что дождаться значения из канала можно так: `myVar := <-ch`. Это _блокирующий_ вызов — мы ждём значения.

`select` позволяет ждать сразу _нескольких_ каналов. Кто первым пришлёт значение, тот и «победил»: выполняется код под его `case`.

Мы вызываем `ping` внутри `select` и получаем два канала — по одному на каждый `URL`. Чей канал сработает первым, тот код в `select` и выполнится: вернётся его `URL`, он и победитель.

После этих изменений замысел кода стал совершенно прозрачным, а реализация — даже проще.

### Таймауты

Последнее требование — вернуть ошибку, если `Racer` работает дольше 10 секунд.

## Сначала пишем тест

```go
func TestRacer(t *testing.T) {
	t.Run("compares speeds of servers, returning the url of the fastest one", func(t *testing.T) {
		slowServer := makeDelayedServer(20 * time.Millisecond)
		fastServer := makeDelayedServer(0 * time.Millisecond)

		defer slowServer.Close()
		defer fastServer.Close()

		slowURL := slowServer.URL
		fastURL := fastServer.URL

		want := fastURL
		got, _ := Racer(slowURL, fastURL)

		if got != want {
			t.Errorf("got %q, want %q", got, want)
		}
	})

	t.Run("returns an error if a server doesn't respond within 10s", func(t *testing.T) {
		serverA := makeDelayedServer(11 * time.Second)
		serverB := makeDelayedServer(12 * time.Second)

		defer serverA.Close()
		defer serverB.Close()

		_, err := Racer(serverA.URL, serverB.URL)

		if err == nil {
			t.Error("expected an error but didn't get one")
		}
	})
}
```

Мы заставили тестовые серверы отвечать дольше 10 секунд, чтобы проверить этот сценарий, и теперь ждём от `Racer` два значения: URL победителя (в этом тесте мы его игнорируем через `_`) и `error`.

Заметьте, что и в исходном тесте мы учли возвращаемую ошибку: пока ставим	`_`, чтобы тесты хотя бы запускались.

## Пробуем запустить тест

`./racer_test.go:37:10: assignment mismatch: 2 variables but Racer returns 1 value`

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

```go
func Racer(a, b string) (winner string, error error) {
	select {
	case <-ping(a):
		return a, nil
	case <-ping(b):
		return b, nil
	}
}
```

Меняем сигнатуру `Racer`, чтобы она возвращала победителя и `error`. Если всё прошло хорошо, возвращаем `nil`.

Если запустить тест сейчас, он упадёт через 11 секунд.

```
--- FAIL: TestRacer (12.00s)
    --- FAIL: TestRacer/returns_an_error_if_a_server_doesn't_respond_within_10s (12.00s)
        racer_test.go:40: expected an error but didn't get one
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
func Racer(a, b string) (winner string, error error) {
	select {
	case <-ping(a):
		return a, nil
	case <-ping(b):
		return b, nil
	case <-time.After(10 * time.Second):
		return "", fmt.Errorf("timed out waiting for %s and %s", a, b)
	}
}
```

`time.After` — очень удобная функция в паре с `select`. У нас такого не случилось, но вообще можно написать код, который заблокируется навсегда, если каналы, которые вы слушаете, так и не вернут значение. `time.After` возвращает `chan` (как и `ping`) и отправляет в него сигнал через заданное вами время.

Для нас это идеально: если `a` или `b` успеют ответить, они побеждают, а если дойдёт до 10 секунд, сигнал пришлёт `time.After`, и мы вернём `error`.

### Медленные тесты

Беда в том, что этот тест идёт 10 секунд. Для такой простой логики — так себе.

Можно сделать таймаут настраиваемым. Тогда в тесте поставим совсем короткий таймаут, а в реальной жизни код будет работать с 10 секундами.

```go
func Racer(a, b string, timeout time.Duration) (winner string, error error) {
	select {
	case <-ping(a):
		return a, nil
	case <-ping(b):
		return b, nil
	case <-time.After(timeout):
		return "", fmt.Errorf("timed out waiting for %s and %s", a, b)
	}
}
```

Теперь тесты не компилируются, потому что мы не передаём таймаут.

Прежде чем бросаться добавлять это значение по умолчанию в оба теста, давайте _прислушаемся к ним_.

- Важен ли нам таймаут в «счастливом» тесте?
- В требованиях про таймаут сказано явно.

Учитывая это, немного отрефакторим код, чтобы было удобно и нашим тестам, и пользователям нашего кода.

```go
var tenSecondTimeout = 10 * time.Second

func Racer(a, b string) (winner string, error error) {
	return ConfigurableRacer(a, b, tenSecondTimeout)
}

func ConfigurableRacer(a, b string, timeout time.Duration) (winner string, error error) {
	select {
	case <-ping(a):
		return a, nil
	case <-ping(b):
		return b, nil
	case <-time.After(timeout):
		return "", fmt.Errorf("timed out waiting for %s and %s", a, b)
	}
}
```

Пользователи и первый тест могут вызывать `Racer` (который под капотом использует `ConfigurableRacer`), а тест на неудачный сценарий — `ConfigurableRacer`.

```go
func TestRacer(t *testing.T) {

	t.Run("compares speeds of servers, returning the url of the fastest one", func(t *testing.T) {
		slowServer := makeDelayedServer(20 * time.Millisecond)
		fastServer := makeDelayedServer(0 * time.Millisecond)

		defer slowServer.Close()
		defer fastServer.Close()

		slowURL := slowServer.URL
		fastURL := fastServer.URL

		want := fastURL
		got, err := Racer(slowURL, fastURL)

		if err != nil {
			t.Fatalf("did not expect an error but got one %v", err)
		}

		if got != want {
			t.Errorf("got %q, want %q", got, want)
		}
	})

	t.Run("returns an error if a server doesn't respond within the specified time", func(t *testing.T) {
		server := makeDelayedServer(25 * time.Millisecond)

		defer server.Close()

		_, err := ConfigurableRacer(server.URL, server.URL, 20*time.Millisecond)

		if err == nil {
			t.Error("expected an error but didn't get one")
		}
	})
}
```

В первый тест я добавил ещё одну, последнюю проверку — что мы не получаем `error`.

## Подводим итоги

### `select`

- Помогает ждать сразу нескольких каналов.
- Иногда стоит добавить `time.After` в один из `cases`, чтобы система не заблокировалась навсегда.

### `httptest`

- Удобный способ поднимать тестовые серверы, чтобы тесты были надёжными и управляемыми.
- Использует те же интерфейсы, что и «настоящие» серверы `net/http`: всё единообразно, и учить меньше.
