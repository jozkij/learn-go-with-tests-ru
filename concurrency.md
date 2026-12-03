# Конкурентность

**[Весь код этой главы можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/concurrency)**

Ситуация такая: коллега написал функцию `CheckWebsites`, которая
проверяет статус списка URL-адресов.

```go
package concurrency

type WebsiteChecker func(string) bool

func CheckWebsites(wc WebsiteChecker, urls []string) map[string]bool {
	results := make(map[string]bool)

	for _, url := range urls {
		results[url] = wc(url)
	}

	return results
}
```

Она возвращает мапу, где каждому проверенному URL соответствует булево значение: `true` — если
ответ хороший, `false` — если плохой.

Ещё в неё нужно передать `WebsiteChecker` — функцию, которая принимает один URL и возвращает
булево значение. С её помощью функция и проверяет все сайты.

Благодаря [внедрению зависимостей][DI] коллега смог протестировать функцию, не
делая настоящих HTTP-запросов, — тесты получились надёжными и быстрыми.

Вот тест, который он написал:

```go
package concurrency

import (
	"reflect"
	"testing"
)

func mockWebsiteChecker(url string) bool {
	return url != "waat://furhurterwe.geds"
}

func TestCheckWebsites(t *testing.T) {
	websites := []string{
		"http://google.com",
		"http://blog.gypsydave5.com",
		"waat://furhurterwe.geds",
	}

	want := map[string]bool{
		"http://google.com":          true,
		"http://blog.gypsydave5.com": true,
		"waat://furhurterwe.geds":    false,
	}

	got := CheckWebsites(mockWebsiteChecker, websites)

	if !reflect.DeepEqual(want, got) {
		t.Fatalf("wanted %v, got %v", want, got)
	}
}
```

Функция уже работает в продакшене и проверяет сотни сайтов. Но
коллеге начали жаловаться, что она медленная, и он попросил
вас помочь её ускорить.

## Пишем тест

Измерим скорость `CheckWebsites` бенчмарком, чтобы видеть,
как на неё влияют наши изменения.

```go
package concurrency

import (
	"testing"
	"time"
)

func slowStubWebsiteChecker(_ string) bool {
	time.Sleep(20 * time.Millisecond)
	return true
}

func BenchmarkCheckWebsites(b *testing.B) {
	urls := make([]string, 100)
	for i := 0; i < len(urls); i++ {
		urls[i] = "a url"
	}

	for b.Loop() {
		CheckWebsites(slowStubWebsiteChecker, urls)
	}
}
```

Бенчмарк гоняет `CheckWebsites` на слайсе из ста URL и использует
новую фейковую реализацию `WebsiteChecker`. `slowStubWebsiteChecker`
нарочно медленная: она ждёт ровно двадцать миллисекунд с помощью `time.Sleep`,
а потом возвращает true.


Запускаем бенчмарк командой `go test -bench=.` (или `go test -bench="."`, если вы в Windows PowerShell):

```sh
pkg: github.com/gypsydave5/learn-go-with-tests/concurrency/v0
BenchmarkCheckWebsites-4               1        2249228637 ns/op
PASS
ok      github.com/gypsydave5/learn-go-with-tests/concurrency/v0        2.268s
```

Бенчмарк показал, что `CheckWebsites` работает 2249228637 наносекунд — примерно две
с четвертью секунды.

Давайте попробуем это ускорить.

### Пишем ровно столько кода, чтобы тест прошёл

Вот теперь наконец можно поговорить о конкурентности. Для наших целей
это значит «одновременно в работе больше одного дела». Мы каждый день
делаем так, даже не задумываясь.

Например, сегодня утром я заваривал чай. Я поставил чайник и,
пока ждал, когда он закипит, достал молоко из холодильника, достал
чай из шкафа, нашёл любимую кружку, положил в неё чайный пакетик,
а когда чайник вскипел, налил в кружку воду.

Я _не_ стал ставить чайник, чтобы потом стоять и тупо пялиться
на него, пока он не закипит, и только после этого браться за всё остальное.

Если вы понимаете, почему первым способом чай заваривается быстрее, то поймёте
и то, как мы ускорим `CheckWebsites`. Вместо того чтобы ждать ответа
от одного сайта, прежде чем отправить запрос следующему, мы скажем
компьютеру делать следующий запрос, пока он ждёт.

Обычно, когда мы в Go вызываем функцию `doSomething()`, мы ждём, пока она вернёт управление
(даже если возвращать ей нечего, мы всё равно ждём, пока она закончит). Про такую
операцию говорят, что она *блокирующая*: она заставляет нас ждать своего завершения. Неблокирующая
операция в Go выполняется в отдельном *процессе*, который называется *горутиной*.
Представьте себе процесс как чтение страницы кода на Go сверху вниз: при вызове
очередной функции читатель «заходит» в неё, чтобы прочитать, что она делает. Когда запускается
отдельный процесс, это как если бы внутри функции начал читать ещё один читатель,
а первый продолжил бы спускаться по странице дальше.

Чтобы попросить Go запустить новую горутину, мы превращаем вызов функции в инструкцию `go`,
поставив перед ним ключевое слово `go`: `go doSomething()`.

```go
package concurrency

type WebsiteChecker func(string) bool

func CheckWebsites(wc WebsiteChecker, urls []string) map[string]bool {
	results := make(map[string]bool)

	for _, url := range urls {
		go func() {
			results[url] = wc(url)
		}()
	}

	return results
}
```

Запустить горутину можно, только поставив `go` перед вызовом функции,
поэтому для запуска горутин часто используют *анонимные функции*.
Литерал анонимной функции выглядит точно так же, как обычное объявление функции,
только без имени (что неудивительно). Одну такую функцию вы видите выше, в теле
цикла `for`.

У анонимных функций есть несколько полезных особенностей, и две из них
мы используем выше. Во-первых, их можно выполнить прямо там же, где
они объявлены, — именно это делают `()` в конце анонимной функции.
Во-вторых, у них сохраняется доступ к лексической области видимости, в которой они
объявлены: все переменные, доступные в момент объявления
анонимной функции, доступны и в её теле.

Тело анонимной функции выше точно такое же, каким раньше было тело цикла.
Разница лишь в том, что каждая итерация цикла запускает новую
горутину, которая работает конкурентно с текущим процессом (функцией `WebsiteChecker`).
Каждая горутина записывает свой результат в мапу results.

Но когда мы запускаем `go test`:

```sh
--- FAIL: TestCheckWebsites (0.00s)
        CheckWebsites_test.go:31: Wanted map[http://google.com:true http://blog.gypsydave5.com:true waat://furhurterwe.geds:false], got map[]
FAIL
exit status 1
FAIL    github.com/gypsydave5/learn-go-with-tests/concurrency/v1        0.010s

```

### Небольшое отступление во вселенную конкурентности...

Возможно, у вас получится другой результат. Например, сообщение о панике,
о котором мы поговорим чуть позже. Если так вышло — не переживайте, просто
запускайте тест, пока _не_ получите результат как выше. Или сделайте вид, что получили.
Решать вам. Добро пожаловать в мир конкурентности: если с ней обращаться неправильно,
предсказать, что произойдёт, очень сложно. Не волнуйтесь — именно для этого мы и пишем тесты:
они подскажут, когда конкурентность у нас под контролем.

### ...и мы вернулись.

Нас поймал исходный тест `CheckWebsites`: теперь функция возвращает
пустую мапу. Что пошло не так?

Ни одна из горутин, запущенных в цикле `for`, не успела записать
свой результат в мапу `results`: функция `CheckWebsites` для них слишком быстрая,
и она возвращает мапу, которая всё ещё пуста.

Чтобы это исправить, можно просто подождать, пока все горутины сделают свою работу, и только потом
возвращать результат. Двух секунд ведь должно хватить, правда?

```go
package concurrency

import "time"

type WebsiteChecker func(string) bool

func CheckWebsites(wc WebsiteChecker, urls []string) map[string]bool {
	results := make(map[string]bool)

	for _, url := range urls {
		go func() {
			results[url] = wc(url)
		}()
	}

	time.Sleep(2 * time.Second)

	return results
}
```

Если повезёт, вы получите:

```sh
PASS
ok      github.com/gypsydave5/learn-go-with-tests/concurrency/v1        2.012s
```

А если не повезёт (а это вероятнее, если запускать тесты вместе с бенчмарком — попыток будет больше)

```sh
fatal error: concurrent map writes

goroutine 8 [running]:
runtime.throw(0x12c5895, 0x15)
        /usr/local/Cellar/go/1.9.3/libexec/src/runtime/panic.go:605 +0x95 fp=0xc420037700 sp=0xc4200376e0 pc=0x102d395
runtime.mapassign_faststr(0x1271d80, 0xc42007acf0, 0x12c6634, 0x17, 0x0)
        /usr/local/Cellar/go/1.9.3/libexec/src/runtime/hashmap_fast.go:783 +0x4f5 fp=0xc420037780 sp=0xc420037700 pc=0x100eb65
github.com/gypsydave5/learn-go-with-tests/concurrency/v3.WebsiteChecker.func1(0xc42007acf0, 0x12d3938, 0x12c6634, 0x17)
        /Users/gypsydave5/go/src/github.com/gypsydave5/learn-go-with-tests/concurrency/v3/websiteChecker.go:12 +0x71 fp=0xc4200377c0 sp=0xc420037780 pc=0x12308f1
runtime.goexit()
        /usr/local/Cellar/go/1.9.3/libexec/src/runtime/asm_amd64.s:2337 +0x1 fp=0xc4200377c8 sp=0xc4200377c0 pc=0x105cf01
created by github.com/gypsydave5/learn-go-with-tests/concurrency/v3.WebsiteChecker
        /Users/gypsydave5/go/src/github.com/gypsydave5/learn-go-with-tests/concurrency/v3/websiteChecker.go:11 +0xa1

        ... many more scary lines of text ...
```

Длинно и страшно, но нужно просто выдохнуть и прочитать
стектрейс: `fatal error: concurrent map writes`. Иногда при запуске
тестов две горутины пишут в мапу results в один и тот же момент.
Мапы в Go не любят, когда в них пишут сразу несколько желающих,
отсюда и `fatal error`.

Это _гонка данных_ — ошибка, которая возникает, когда две или более горутины конкурентно обращаются к одному и тому же участку памяти и хотя бы одно из обращений — запись. Мы не можем точно контролировать, когда выполняется каждая горутина, поэтому несколько горутин могут попытаться записать в мапу `results` в один и тот же момент. Мапы в Go не рассчитаны на конкурентную запись, поэтому среда выполнения аварийно завершает программу, чтобы не допустить повреждения памяти.

Находить состояния гонки Go помогает встроенный [_детектор гонок_][godoc_race_detector].
Чтобы его включить, запустите тесты с флагом `race`: `go test -race`.

Вывод будет примерно таким:

```sh
==================
WARNING: DATA RACE
Write at 0x00c420084d20 by goroutine 8:
  runtime.mapassign_faststr()
      /usr/local/Cellar/go/1.9.3/libexec/src/runtime/hashmap_fast.go:774 +0x0
  github.com/gypsydave5/learn-go-with-tests/concurrency/v3.WebsiteChecker.func1()
      /Users/gypsydave5/go/src/github.com/gypsydave5/learn-go-with-tests/concurrency/v3/websiteChecker.go:12 +0x82

Previous write at 0x00c420084d20 by goroutine 7:
  runtime.mapassign_faststr()
      /usr/local/Cellar/go/1.9.3/libexec/src/runtime/hashmap_fast.go:774 +0x0
  github.com/gypsydave5/learn-go-with-tests/concurrency/v3.WebsiteChecker.func1()
      /Users/gypsydave5/go/src/github.com/gypsydave5/learn-go-with-tests/concurrency/v3/websiteChecker.go:12 +0x82

Goroutine 8 (running) created at:
  github.com/gypsydave5/learn-go-with-tests/concurrency/v3.WebsiteChecker()
      /Users/gypsydave5/go/src/github.com/gypsydave5/learn-go-with-tests/concurrency/v3/websiteChecker.go:11 +0xc4
  github.com/gypsydave5/learn-go-with-tests/concurrency/v3.TestWebsiteChecker()
      /Users/gypsydave5/go/src/github.com/gypsydave5/learn-go-with-tests/concurrency/v3/websiteChecker_test.go:27 +0xad
  testing.tRunner()
      /usr/local/Cellar/go/1.9.3/libexec/src/testing/testing.go:746 +0x16c

Goroutine 7 (finished) created at:
  github.com/gypsydave5/learn-go-with-tests/concurrency/v3.WebsiteChecker()
      /Users/gypsydave5/go/src/github.com/gypsydave5/learn-go-with-tests/concurrency/v3/websiteChecker.go:11 +0xc4
  github.com/gypsydave5/learn-go-with-tests/concurrency/v3.TestWebsiteChecker()
      /Users/gypsydave5/go/src/github.com/gypsydave5/learn-go-with-tests/concurrency/v3/websiteChecker_test.go:27 +0xad
  testing.tRunner()
      /usr/local/Cellar/go/1.9.3/libexec/src/testing/testing.go:746 +0x16c
==================
```

Подробности опять читаются с трудом, но `WARNING: DATA RACE` говорит само за себя.
Вчитавшись в текст ошибки, мы увидим две разные
горутины, которые пишут в мапу:

`Write at 0x00c420084d20 by goroutine 8:`

пишет в тот же участок памяти, что и

`Previous write at 0x00c420084d20 by goroutine 7:`

Вдобавок видно строку кода, где происходит запись:

`/Users/gypsydave5/go/src/github.com/gypsydave5/learn-go-with-tests/concurrency/v3/websiteChecker.go:12`

и строку, где запускаются горутины 7 и 8:

`/Users/gypsydave5/go/src/github.com/gypsydave5/learn-go-with-tests/concurrency/v3/websiteChecker.go:11`

Всё, что нужно знать, выведено в терминал, — осталось только набраться
терпения и прочитать.

### Каналы

Эту гонку данных можно устранить, если согласовать работу горутин с помощью _каналов_.
Канал — это структура данных в Go, через которую можно и получать, и отправлять значения.
Эти операции со всеми их тонкостями позволяют разным процессам
общаться друг с другом.

В нашем случае нужно продумать общение между родительским процессом
и каждой горутиной, которую он запускает, чтобы вызвать
функцию `WebsiteChecker` с очередным URL.

```go
package concurrency

type WebsiteChecker func(string) bool
type result struct {
	string
	bool
}

func CheckWebsites(wc WebsiteChecker, urls []string) map[string]bool {
	results := make(map[string]bool)
	resultChannel := make(chan result)

	for _, url := range urls {
		go func() {
			resultChannel <- result{url, wc(url)}
		}()
	}

	for i := 0; i < len(urls); i++ {
		r := <-resultChannel
		results[r.string] = r.bool
	}

	return results
}
```

> **Об `url` внутри горутины.** Каждая итерация цикла запускает новую горутину, которая обращается к `url`, хотя мы явно его не передаём. Начиная с Go 1.22 это безопасно: в спецификацию языка внесли изменение, и теперь `url` — новая переменная на каждой итерации, так что каждая горутина захватывает свою копию.
>
> Но если запустить этот код в проекте, где в `go.mod` указана версия `go` *старше* `1.22`, вы получите старое поведение: `url` — одна переменная на все итерации, и к моменту запуска горутин все они, скорее всего, увидят одно и то же (вероятно, последнее) значение `url`. На этом многие спотыкаются: *тулчейн* Go у вас может быть свежим, а директива `go` в `go.mod` — старой, и тулчейн следует той семантике переменных цикла, которую подразумевает объявленная версия. Со старым `go.mod` проблема решается явной передачей `url` в горутину: `go func(url string) { ... }(url)`.

Рядом с мапой `results` у нас теперь есть `resultChannel`, который мы создаём через `make`
точно так же. `chan result` — это тип канала: канал значений `result`.
Новый тип `result` нужен, чтобы связать значение, которое вернула
`WebsiteChecker`, с проверяемым URL. Это структура из `string` и
`bool`. Имена полям не нужны, поэтому оба поля
в структуре анонимные. Это бывает удобно, когда непонятно, как назвать
значение.

Теперь, проходя по URL, мы не пишем в `map` напрямую,
а отправляем в `resultChannel` структуру `result` для каждого вызова `wc`
с помощью _инструкции отправки_. В ней используется оператор `<-`: слева
канал, справа значение:

```go
// Send statement
resultChannel <- result{url, wc(url)}
```

Следующий цикл `for` делает по одной итерации на каждый URL. Внутри мы используем
_выражение получения_, которое присваивает переменной значение, полученное из канала.
Здесь тоже используется оператор `<-`, но операнды поменялись местами:
теперь канал справа, а переменная, которой
мы присваиваем значение, — слева:

```go
// Receive expression
r := <-resultChannel
```

Затем полученным `result` мы обновляем мапу.

Отправляя результаты в канал, мы управляем тем, когда происходит каждая запись
в мапу results, и гарантируем, что записи идут по одной. Каждый
вызов `wc` и каждая отправка в канал результатов выполняются конкурентно,
в своём процессе, но результаты мы обрабатываем по одному, по мере того как
забираем значения из канала выражением получения.

Мы применили конкурентность к той части кода, которую хотели ускорить,
и при этом позаботились, чтобы то, что не может происходить одновременно, по-прежнему выполнялось последовательно.
А общаться между несколькими задействованными процессами нам помогли
каналы.

Запускаем бенчмарк:

```sh
pkg: github.com/gypsydave5/learn-go-with-tests/concurrency/v2
BenchmarkCheckWebsites-8             100          23406615 ns/op
PASS
ok      github.com/gypsydave5/learn-go-with-tests/concurrency/v2        2.377s
```
23406615 наносекунд — 0,023 секунды, примерно в сто раз быстрее
исходной функции. Оглушительный успех.

## Подводим итоги

TDD в этом упражнении было меньше, чем обычно. В каком-то смысле мы
занимались одним долгим рефакторингом функции `CheckWebsites`: входные
и выходные данные не менялись, она просто стала быстрее. Но уже готовые
тесты и написанный нами бенчмарк позволили отрефакторить `CheckWebsites`,
не теряя уверенности, что софт по-прежнему работает, и заодно
показать, что он действительно стал быстрее.

Ускоряя функцию, мы узнали о

- *горутинах* — базовой единице конкурентности в Go, которая позволила нам
  выполнять больше одного запроса на проверку сайта;
- *анонимных функциях*, с помощью которых мы запускали каждый из конкурентных процессов,
  проверяющих сайты;
- *каналах*, которые помогают организовать и контролировать общение между
  разными процессами и позволили нам избежать ошибки *состояния гонки*;
- *детекторе гонок*, который помог нам отладить проблемы в конкурентном коде.

### Сделайте это быстрым

Одна из формулировок гибкого подхода к разработке софта, которую часто ошибочно приписывают Кенту
Беку, звучит так:

> [Сделай, чтобы работало; сделай правильно; сделай быстро][wrf]

«Работало» — это когда тесты проходят, «правильно» — это рефакторинг кода, а
«быстро» — оптимизация кода, чтобы он, например, быстрее выполнялся. «Сделать
быстро» можно только после того, как код работает и написан правильно. Нам повезло: код,
который нам достался, уже работал, и это было доказано тестами, а рефакторить его было не нужно.
Никогда не пытайтесь «сделать быстро», пока не пройдены два других шага, потому что

> [Преждевременная оптимизация — корень всех зол][popt]
> -- Дональд Кнут

[DI]: dependency-injection.md
[wrf]: http://wiki.c2.com/?MakeItWorkMakeItRightMakeItFast
[godoc_race_detector]: https://blog.golang.org/race-detector
[popt]: http://wiki.c2.com/?PrematureOptimization
