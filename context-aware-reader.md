# Ридеры с поддержкой контекста

**[Весь код можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/q-and-a/context-aware-reader)**

В этой главе мы через TDD напишем `io.Reader` с поддержкой контекста — такой, какой описали Мэт Райер и Дэвид Эрнандес в [блоге Pace Dev](https://pace.dev/blog/2020/02/03/context-aware-ioreader-for-golang-by-mat-ryer).

## Ридер с поддержкой контекста?

Для начала — коротко об `io.Reader`.

Если вы читали другие главы книги, то уже встречали `io.Reader`, когда мы открывали файлы, кодировали JSON и решали прочие типовые задачи. Это простая абстракция над чтением данных из _чего-нибудь_

```go
type Reader interface {
	Read(p []byte) (n int, err error)
}
```

С `io.Reader` можно многое переиспользовать из стандартной библиотеки — это очень популярная абстракция (как и её напарник `io.Writer`)

### С поддержкой контекста?

[В одной из прошлых глав](context.md) мы обсуждали, как с помощью `context` реализовать отмену. Это особенно полезно, когда вы выполняете задачи, которые могут быть вычислительно дорогими, и хотите иметь возможность их остановить.

Когда вы работаете с `io.Reader`, никаких гарантий скорости нет: чтение может занять и наносекунду, и сотни часов. Возможно, в своём приложении вам захочется уметь отменять такие задачи — об этом и писали Мэт и Дэвид.

Чтобы решить эту проблему, они объединили две простые абстракции (`context.Context` и `io.Reader`).

Давайте через TDD напишем функциональность, которая оборачивает `io.Reader` так, чтобы его можно было отменить.

Тестировать это интересно. Обычно `io.Reader` вы просто передаёте в какую-то другую функцию, вроде `json.NewDecoder` или `io.ReadAll`, и в детали особо не вникаете.

Мы же хотим показать примерно следующее

> Дан `io.Reader` с "ABCDEF". Если на полпути я отправлю сигнал отмены, то при попытке читать дальше больше ничего не получу, так что в итоге у меня будет только "ABC"

Ещё раз посмотрим на интерфейс.

```go
type Reader interface {
	Read(p []byte) (n int, err error)
}
```

Метод `Read` у `Reader` читает своё содержимое в `[]byte`, который мы передаём.

Так что вместо того чтобы читать всё сразу, можно:

 - Передать байтовый массив фиксированного размера, в который всё содержимое не влезет
 - Отправить сигнал отмены
 - Попробовать прочитать ещё раз — это должно вернуть ошибку и 0 прочитанных байт

Пока просто напишем тест «счастливого пути», без всякой отмены, — чтобы освоиться с задачей, ещё не написав ни строчки продакшен-кода.

```go
func TestContextAwareReader(t *testing.T) {
	t.Run("lets just see how a normal reader works", func(t *testing.T) {
		rdr := strings.NewReader("123456")
		got := make([]byte, 3)
		_, err := rdr.Read(got)

		if err != nil {
			t.Fatal(err)
		}

		assertBufferHas(t, got, "123")

		_, err = rdr.Read(got)

		if err != nil {
			t.Fatal(err)
		}

		assertBufferHas(t, got, "456")
	})
}

func assertBufferHas(t testing.TB, buf []byte, want string) {
	t.Helper()
	got := string(buf)
	if got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}
```

- Делаем `io.Reader` из строки с данными
- Берём байтовый массив для чтения, который меньше, чем содержимое ридера
- Вызываем read, проверяем содержимое, повторяем.

Теперь легко представить, как перед вторым чтением мы отправляем какой-нибудь сигнал отмены, чтобы изменить поведение.

Раз мы увидели, как это работает, остальную функциональность напишем через TDD.

## Сначала пишем тест

Мы хотим уметь объединять `io.Reader` с `context.Context`.

В TDD лучше всего начинать с того, что представляешь себе желаемый API и пишешь на него тест.

А дальше пусть компилятор и вывод падающего теста ведут нас к решению

```go
t.Run("behaves like a normal reader", func(t *testing.T) {
	rdr := NewCancellableReader(strings.NewReader("123456"))
	got := make([]byte, 3)
	_, err := rdr.Read(got)

	if err != nil {
		t.Fatal(err)
	}

	assertBufferHas(t, got, "123")

	_, err = rdr.Read(got)

	if err != nil {
		t.Fatal(err)
	}

	assertBufferHas(t, got, "456")
})
```

## Пробуем запустить тест

```
./cancel_readers_test.go:12:10: undefined: NewCancellableReader
```
## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Нужно объявить эту функцию, и она должна возвращать `io.Reader`

```go
func NewCancellableReader(rdr io.Reader) io.Reader {
	return nil
}
```

Если попробовать запустить

```
=== RUN   TestCancelReaders
=== RUN   TestCancelReaders/behaves_like_a_normal_reader
panic: runtime error: invalid memory address or nil pointer dereference [recovered]
	panic: runtime error: invalid memory address or nil pointer dereference
[signal SIGSEGV: segmentation violation code=0x1 addr=0x0 pc=0x10f8fb5]
```

Как и ожидалось

## Пишем ровно столько кода, чтобы тест прошёл

Пока просто вернём `io.Reader`, который нам передали

```go
func NewCancellableReader(rdr io.Reader) io.Reader {
	return rdr
}
```

Теперь тест должен пройти.

Знаю, знаю, выглядит глупо и занудно. Но прежде чем бросаться в интересную работу, важно иметь _хоть какую-то_ проверку, что мы не сломали «обычное» поведение `io.Reader`. Этот тест придаст нам уверенности на следующих шагах.

## Сначала пишем тест

Теперь нужно попробовать отменить чтение.

```go
t.Run("stops reading when cancelled", func(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	rdr := NewCancellableReader(ctx, strings.NewReader("123456"))
	got := make([]byte, 3)
	_, err := rdr.Read(got)

	if err != nil {
		t.Fatal(err)
	}

	assertBufferHas(t, got, "123")

	cancel()

	n, err := rdr.Read(got)

	if err == nil {
		t.Error("expected an error after cancellation but didn't get one")
	}

	if n > 0 {
		t.Errorf("expected 0 bytes to be read after cancellation but %d were read", n)
	}
})
```

Первый тест можно более-менее скопировать, но теперь мы:
- Создаём `context.Context` с отменой, чтобы вызвать `cancel` после первого чтения
- Чтобы код заработал, передаём `ctx` в нашу функцию
- Затем проверяем, что после `cancel` ничего не прочитано

## Пробуем запустить тест

```
./cancel_readers_test.go:33:30: too many arguments in call to NewCancellableReader
	have (context.Context, *strings.Reader)
	want (io.Reader)
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Компилятор подсказывает, что делать: обновим сигнатуру, чтобы она принимала контекст

```go
func NewCancellableReader(ctx context.Context, rdr io.Reader) io.Reader {
	return rdr
}
```

(В первом тесте теперь тоже нужно передавать `context.Background`)

Теперь вы должны увидеть очень понятный вывод падающего теста

```
=== RUN   TestCancelReaders
=== RUN   TestCancelReaders/stops_reading_when_cancelled
--- FAIL: TestCancelReaders (0.00s)
    --- FAIL: TestCancelReaders/stops_reading_when_cancelled (0.00s)
        cancel_readers_test.go:48: expected an error but didn't get one
        cancel_readers_test.go:52: expected 0 bytes to be read after cancellation but 3 were read
```

## Пишем ровно столько кода, чтобы тест прошёл

Дальше, по сути, копипаста из исходной статьи Мэта и Дэвида, но мы всё равно будем двигаться медленно, маленькими итерациями.

Мы знаем, что нам нужен тип, который инкапсулирует `io.Reader`, из которого мы читаем, и `context.Context`. Создадим его и попробуем возвращать из функции вместо исходного `io.Reader`

```go
func NewCancellableReader(ctx context.Context, rdr io.Reader) io.Reader {
	return &readerCtx{
		ctx:      ctx,
		delegate: rdr,
	}
}

type readerCtx struct {
	ctx      context.Context
	delegate io.Reader
}
```

Как я не раз подчёркивал в этой книге, двигайтесь медленно и позвольте компилятору вам помогать

```
./cancel_readers_test.go:60:3: cannot use &readerCtx literal (type *readerCtx) as type io.Reader in return argument:
	*readerCtx does not implement io.Reader (missing Read method)
```

Абстракция кажется правильной, но она не реализует нужный нам интерфейс (`io.Reader`), так что добавим метод.

```go
func (r *readerCtx) Read(p []byte) (n int, err error) {
	panic("implement me")
}
```

Запустите тесты: они должны _скомпилироваться_, но упасть с паникой. И это всё равно прогресс.

Сделаем так, чтобы первый тест прошёл, — просто _делегируем_ вызов нижележащему `io.Reader`

```go
func (r readerCtx) Read(p []byte) (n int, err error) {
	return r.delegate.Read(p)
}
```

Тест счастливого пути снова проходит, и кажется, что абстракции у нас выстроены неплохо

Чтобы прошёл второй тест, нужно проверить `context.Context`: не отменён ли он.

```go
func (r readerCtx) Read(p []byte) (n int, err error) {
	if err := r.ctx.Err(); err != nil {
		return 0, err
	}
	return r.delegate.Read(p)
}
```

Теперь все тесты должны проходить. Заметьте, что мы возвращаем ошибку из `context.Context`. Так вызывающий код может разобраться, по какой причине произошла отмена. Подробнее об этом — в исходной статье.

## Подводим итоги

- Маленькие интерфейсы — это хорошо, и их легко комбинировать
- Когда вы пытаетесь дополнить одну вещь (например, `io.Reader`) другой, обычно стоит взять [паттерн «делегирование»](https://en.wikipedia.org/wiki/Delegation_pattern)

> В программной инженерии паттерн «делегирование» — это объектно-ориентированный паттерн проектирования, который позволяет с помощью композиции объектов добиться того же переиспользования кода, что и с помощью наследования.

- Такую работу удобно начинать так: оберните делегата и напишите тест, который проверяет, что обёртка ведёт себя так же, как обычно ведёт себя делегат, — и только потом добавляйте другие части, меняющие поведение. Это поможет сохранить всё в рабочем состоянии, пока вы движетесь к цели
