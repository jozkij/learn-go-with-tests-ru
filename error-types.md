# Типы ошибок

**[Весь код можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/q-and-a/error-types)**

**Собственные типы ошибок — элегантный способ навести порядок в коде: им становится проще пользоваться и его проще тестировать.**

Педро спрашивает в Slack-сообществе гоферов:

> Если я создаю ошибку вроде `fmt.Errorf("%s must be foo, got %s", bar, baz)`, можно ли проверить её на равенство, не сравнивая строки?

Давайте придумаем функцию, на которой разберёмся с этим вопросом.

```go
// DumbGetter will get the string body of url if it gets a 200
func DumbGetter(url string) (string, error) {
	res, err := http.Get(url)

	if err != nil {
		return "", fmt.Errorf("problem fetching from %s, %v", url, err)
	}

	if res.StatusCode != http.StatusOK {
		return "", fmt.Errorf("did not get 200 from %s, got %d", url, res.StatusCode)
	}

	defer res.Body.Close()
	body, _ := io.ReadAll(res.Body) // ignoring err for brevity

	return string(body), nil
}
```

Функции, которые могут упасть по разным причинам, — дело обычное, и мы хотим убедиться, что каждый сценарий обрабатывается правильно.

Как говорит Педро, тест на ошибку статуса _можно_ написать вот так.

```go
t.Run("when you don't get a 200 you get a status error", func(t *testing.T) {

	svr := httptest.NewServer(http.HandlerFunc(func(res http.ResponseWriter, req *http.Request) {
		res.WriteHeader(http.StatusTeapot)
	}))
	defer svr.Close()

	_, err := DumbGetter(svr.URL)

	if err == nil {
		t.Fatal("expected an error")
	}

	want := fmt.Sprintf("did not get 200 from %s, got %d", svr.URL, http.StatusTeapot)
	got := err.Error()

	if got != want {
		t.Errorf(`got "%v", want "%v"`, got, want)
	}
})
```

Тест поднимает сервер, который всегда возвращает `StatusTeapot`, и передаёт его URL в `DumbGetter`. Так мы проверяем, что функция правильно обрабатывает ответы, отличные от `200`.

## Что не так с таким тестом

Эта книга постоянно призывает _прислушиваться к тестам_, а от этого теста _ощущения_ так себе:

- Чтобы проверить код, мы собираем ту же самую строку, что и продакшен-код
- Его неприятно и читать, и писать
- Нас _действительно_ волнует точный текст сообщения об ошибке?

О чём это говорит? Насколько неудобно пользоваться нашим кодом в тесте, настолько же неудобно будет и любому другому коду, который захочет им воспользоваться.

Как пользователю нашего кода отреагировать на конкретный вид ошибки, которую мы вернули? В лучшем случае — разобрать строку ошибки, а это очень ненадёжно и писать такое — сплошное мучение.

## Как надо

TDD помогает настроиться на правильный лад и спросить себя:

> Как _я_ хотел бы пользоваться этим кодом?

Для `DumbGetter` мы можем дать пользователям возможность понять, что за ошибка случилась, с помощью системы типов.

Что, если бы `DumbGetter` возвращала нам что-то вроде

```go
type BadStatusError struct {
	URL    string
	Status int
}
```

Вместо магической строки у нас появляются настоящие _данные_, с которыми можно работать.

Поменяем существующий тест под эту потребность

```go
t.Run("when you don't get a 200 you get a status error", func(t *testing.T) {

	svr := httptest.NewServer(http.HandlerFunc(func(res http.ResponseWriter, req *http.Request) {
		res.WriteHeader(http.StatusTeapot)
	}))
	defer svr.Close()

	_, err := DumbGetter(svr.URL)

	if err == nil {
		t.Fatal("expected an error")
	}

	got, isStatusErr := err.(BadStatusError)

	if !isStatusErr {
		t.Fatalf("was not a BadStatusError, got %T", err)
	}

	want := BadStatusError{URL: svr.URL, Status: http.StatusTeapot}

	if got != want {
		t.Errorf("got %v, want %v", got, want)
	}
})
```

Чтобы всё заработало, `BadStatusError` должна реализовать интерфейс error.

```go
func (b BadStatusError) Error() string {
	return fmt.Sprintf("did not get 200 from %s, got %d", b.URL, b.Status)
}
```

### Что делает тест?

Вместо того чтобы сверять точный текст ошибки, мы делаем [утверждение типа](https://tour.golang.org/methods/15) (type assertion) и проверяем, что ошибка — это `BadStatusError`. Так яснее видно, что нам важен именно _вид_ ошибки. Если утверждение прошло, проверяем, что поля ошибки правильные.

Запускаем тест — он сообщает, что мы вернули ошибку не того вида

```
--- FAIL: TestDumbGetter (0.00s)
    --- FAIL: TestDumbGetter/when_you_dont_get_a_200_you_get_a_status_error (0.00s)
    	error-types_test.go:56: was not a BadStatusError, got *errors.errorString
```

Исправим `DumbGetter`: пусть код обработки ошибок использует наш тип

```go
if res.StatusCode != http.StatusOK {
	return "", BadStatusError{URL: url, Status: res.StatusCode}
}
```

У этого изменения есть _вполне реальные плюсы_

- Функция `DumbGetter` стала проще. Её больше не заботят тонкости строки ошибки — она просто создаёт `BadStatusError`.
- Тесты теперь показывают (и документируют), что _может_ сделать пользователь нашего кода, если захочет обрабатывать ошибки как-то хитрее, чем просто писать их в лог. Достаточно сделать утверждение типа — и все поля ошибки под рукой.
- Это по-прежнему «просто» `error`, поэтому при желании её можно передать выше по стеку вызовов или записать в лог, как любую другую `error`.

## Подводим итоги

Если вы проверяете в тестах несколько вариантов ошибок, не попадайтесь в ловушку сравнения сообщений об ошибках.

Такие тесты получаются хрупкими, их трудно читать и писать. К тому же они отражают трудности, с которыми столкнутся пользователи вашего кода, если им тоже понадобится вести себя по-разному в зависимости от вида ошибки.

Следите, чтобы тесты показывали, как _вы сами_ хотели бы пользоваться своим кодом. В этом смысле стоит подумать о собственных типах ошибок, которые инкапсулируют разные виды ошибок. Пользователям вашего кода будет проще обрабатывать разные ошибки, а ваш собственный код обработки ошибок станет проще и понятнее.

## Дополнение

Начиная с Go 1.13 в стандартной библиотеке появились новые способы работы с ошибками — о них рассказано в [блоге Go](https://blog.golang.org/go1.13-errors)

```go
t.Run("when you don't get a 200 you get a status error", func(t *testing.T) {

	svr := httptest.NewServer(http.HandlerFunc(func(res http.ResponseWriter, req *http.Request) {
		res.WriteHeader(http.StatusTeapot)
	}))
	defer svr.Close()

	_, err := DumbGetter(svr.URL)

	if err == nil {
		t.Fatal("expected an error")
	}

	var got BadStatusError
	isBadStatusError := errors.As(err, &got)
	want := BadStatusError{URL: svr.URL, Status: http.StatusTeapot}

	if !isBadStatusError {
		t.Fatalf("was not a BadStatusError, got %T", err)
	}

	if got != want {
		t.Errorf("got %v, want %v", got, want)
	}
})
```

Здесь мы с помощью [`errors.As`](https://pkg.go.dev/errors#example-As) пытаемся извлечь ошибку в наш собственный тип. Функция возвращает `bool`, который сообщает об успехе, и заодно записывает ошибку в `got`.
