# Время

[**Весь код этой главы можно найти здесь**](https://github.com/quii/learn-go-with-tests/tree/main/time)

Продакт-оунер хочет расширить возможности нашего консольного приложения: теперь оно должно помогать компании друзей играть в техасский холдем.

## Ровно столько о покере, сколько нужно

Разбираться в покере вам почти не придётся. Достаточно знать, что через определённые промежутки времени всем игрокам нужно сообщать новое значение «блайнда», которое постепенно растёт.

Наше приложение будет следить за тем, когда блайнд должен подняться и каким он должен стать.

* При запуске приложение спрашивает, сколько человек играет. От этого зависит, через сколько времени поднимется ставка «блайнда».
  * Базовое время — 5 минут.
  * За каждого игрока добавляется 1 минута.
  * Например, при 6 игроках блайнд держится 11 минут.
* Когда время блайнда истекает, игра должна сообщить игрокам новую ставку блайнда.
* Блайнд начинается со 100 фишек, затем 200, 400, 600, 1000, 2000 и дальше удваивается до конца игры (наша прежняя функциональность «Ruth wins» по-прежнему должна завершать игру).

## Напомним, что у нас есть

В прошлой главе мы начали делать консольное приложение, которое уже понимает команду `{name} wins`. Вот как сейчас выглядит код `CLI`, но перед тем как начать, обязательно освежите в памяти и остальной код.

```go
type CLI struct {
	playerStore PlayerStore
	in          *bufio.Scanner
}

func NewCLI(store PlayerStore, in io.Reader) *CLI {
	return &CLI{
		playerStore: store,
		in:          bufio.NewScanner(in),
	}
}

func (cli *CLI) PlayPoker() {
	userInput := cli.readLine()
	cli.playerStore.RecordWin(extractWinner(userInput))
}

func extractWinner(userInput string) string {
	return strings.Replace(userInput, " wins", "", 1)
}

func (cli *CLI) readLine() string {
	cli.in.Scan()
	return cli.in.Text()
}
```

### `time.AfterFunc`

Мы хотим, чтобы программа печатала ставку блайнда через определённые промежутки времени, которые зависят от количества игроков.

Чтобы не браться за всё сразу, пока забудем про количество игроков и просто предположим, что их 5. Значит, будем проверять, что _каждые 10 минут печатается новое значение ставки блайнда_.

Как обычно, в стандартной библиотеке уже всё есть: [`func AfterFunc(d Duration, f func()) *Timer`](https://golang.org/pkg/time/#AfterFunc)

> `AfterFunc` ждёт, пока истечёт заданный промежуток времени, а затем вызывает f в отдельной горутине. Она возвращает `Timer`, с помощью которого вызов можно отменить методом Stop.

### [`time.Duration`](https://golang.org/pkg/time/#Duration)

> Duration — это промежуток времени между двумя моментами, выраженный количеством наносекунд в int64.

В пакете time есть набор констант, на которые можно умножать эти наносекунды, чтобы запись была понятнее для таких сценариев, как наш

```
5 * time.Second
```

Когда мы вызываем `PlayPoker`, мы планируем все оповещения о блайндах.

Правда, протестировать это может быть непросто. Мы хотим проверить, что на каждый промежуток времени запланирована правильная ставка блайнда. Но посмотрите на сигнатуру `time.AfterFunc`: второй её аргумент — функция, которую она запустит. Функции в Go сравнивать нельзя, так что проверить, какую функцию туда передали, у нас не выйдет. Поэтому придётся написать какую-нибудь обёртку над `time.AfterFunc`, которая принимает время запуска и сумму для печати. За ней-то мы и сможем шпионить.

## Сначала пишем тест

Добавим в наш набор новый тест

```go
t.Run("it schedules printing of blind values", func(t *testing.T) {
	in := strings.NewReader("Chris wins\n")
	playerStore := &poker.StubPlayerStore{}
	blindAlerter := &SpyBlindAlerter{}

	cli := poker.NewCLI(playerStore, in, blindAlerter)
	cli.PlayPoker()

	if len(blindAlerter.alerts) != 1 {
		t.Fatal("expected a blind alert to be scheduled")
	}
})
```

Как видите, мы завели `SpyBlindAlerter`, который пытаемся внедрить в наш `CLI`, а после вызова `PlayPoker` проверяем, что оповещение запланировано.

(Помните: сначала мы берём самый простой сценарий, а потом развиваем его итерациями.)

Вот определение `SpyBlindAlerter`

```go
type SpyBlindAlerter struct {
	alerts []struct {
		scheduledAt time.Duration
		amount      int
	}
}

func (s *SpyBlindAlerter) ScheduleAlertAt(duration time.Duration, amount int) {
	s.alerts = append(s.alerts, struct {
		scheduledAt time.Duration
		amount      int
	}{duration, amount})
}
```

## Пробуем запустить тест

```
./CLI_test.go:32:27: too many arguments in call to poker.NewCLI
	have (*poker.StubPlayerStore, *strings.Reader, *SpyBlindAlerter)
	want (poker.PlayerStore, io.Reader)
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Мы добавили новый аргумент, и компилятор ругается. _Строго говоря_, минимум кода — это научить `NewCLI` принимать `*SpyBlindAlerter`. Но давайте немного схитрим и сразу объявим зависимость как интерфейс.

```go
type BlindAlerter interface {
	ScheduleAlertAt(duration time.Duration, amount int)
}
```

А затем добавим её в конструктор

```go
func NewCLI(store PlayerStore, in io.Reader, alerter BlindAlerter) *CLI
```

Теперь упадут остальные тесты: они не передают `BlindAlerter` в `NewCLI`.

Шпионить за BlindAlerter в остальных тестах незачем, поэтому добавим в тестовый файл

```go
var dummySpyAlerter = &SpyBlindAlerter{}
```

И используем его в остальных тестах, чтобы исправить ошибки компиляции. Назвав его «пустышкой» (dummy), мы ясно даём понять читателю теста, что он здесь неважен.

[> Объекты-пустышки передаются туда-сюда, но на самом деле никогда не используются. Обычно ими просто заполняют списки параметров.](https://martinfowler.com/articles/mocksArentStubs.html)

Теперь тесты должны скомпилироваться, а наш новый тест — упасть.

```
=== RUN   TestCLI
=== RUN   TestCLI/it_schedules_printing_of_blind_values
--- FAIL: TestCLI (0.00s)
    --- FAIL: TestCLI/it_schedules_printing_of_blind_values (0.00s)
    	CLI_test.go:38: expected a blind alert to be scheduled
```

## Пишем ровно столько кода, чтобы тест прошёл

Добавим `BlindAlerter` полем в наш `CLI`, чтобы обращаться к нему из метода `PlayPoker`.

```go
type CLI struct {
	playerStore PlayerStore
	in          *bufio.Scanner
	alerter     BlindAlerter
}

func NewCLI(store PlayerStore, in io.Reader, alerter BlindAlerter) *CLI {
	return &CLI{
		playerStore: store,
		in:          bufio.NewScanner(in),
		alerter:     alerter,
	}
}
```

Чтобы тест прошёл, можно вызвать наш `BlindAlerter` с чем угодно

```go
func (cli *CLI) PlayPoker() {
	cli.alerter.ScheduleAlertAt(5*time.Second, 100)
	userInput := cli.readLine()
	cli.playerStore.RecordWin(extractWinner(userInput))
}
```

Дальше нужно проверить, что для 5 игроков он планирует все оповещения, которые мы ожидаем

## Сначала пишем тест

```go
	t.Run("it schedules printing of blind values", func(t *testing.T) {
		in := strings.NewReader("Chris wins\n")
		playerStore := &poker.StubPlayerStore{}
		blindAlerter := &SpyBlindAlerter{}

		cli := poker.NewCLI(playerStore, in, blindAlerter)
		cli.PlayPoker()

		cases := []struct {
			expectedScheduleTime time.Duration
			expectedAmount       int
		}{
			{0 * time.Second, 100},
			{10 * time.Minute, 200},
			{20 * time.Minute, 300},
			{30 * time.Minute, 400},
			{40 * time.Minute, 500},
			{50 * time.Minute, 600},
			{60 * time.Minute, 800},
			{70 * time.Minute, 1000},
			{80 * time.Minute, 2000},
			{90 * time.Minute, 4000},
			{100 * time.Minute, 8000},
		}

		for i, c := range cases {
			t.Run(fmt.Sprintf("%d scheduled for %v", c.expectedAmount, c.expectedScheduleTime), func(t *testing.T) {

				if len(blindAlerter.alerts) <= i {
					t.Fatalf("alert %d was not scheduled %v", i, blindAlerter.alerts)
				}

				alert := blindAlerter.alerts[i]

				amountGot := alert.amount
				if amountGot != c.expectedAmount {
					t.Errorf("got amount %d, want %d", amountGot, c.expectedAmount)
				}

				gotScheduledTime := alert.scheduledAt
				if gotScheduledTime != c.expectedScheduleTime {
					t.Errorf("got scheduled time of %v, want %v", gotScheduledTime, c.expectedScheduleTime)
				}
			})
		}
	})
```

Табличный тест здесь отлично подходит и наглядно показывает наши требования. Мы проходим по таблице и смотрим в `SpyBlindAlerter`, запланировано ли оповещение с правильными значениями.

## Пробуем запустить тест

Вы должны увидеть кучу падений вроде таких

```
=== RUN   TestCLI
--- FAIL: TestCLI (0.00s)
=== RUN   TestCLI/it_schedules_printing_of_blind_values
    --- FAIL: TestCLI/it_schedules_printing_of_blind_values (0.00s)
=== RUN   TestCLI/it_schedules_printing_of_blind_values/100_scheduled_for_0s
        --- FAIL: TestCLI/it_schedules_printing_of_blind_values/100_scheduled_for_0s (0.00s)
        	CLI_test.go:71: got scheduled time of 5s, want 0s
=== RUN   TestCLI/it_schedules_printing_of_blind_values/200_scheduled_for_10m0s
        --- FAIL: TestCLI/it_schedules_printing_of_blind_values/200_scheduled_for_10m0s (0.00s)
        	CLI_test.go:59: alert 1 was not scheduled [{5000000000 100}]
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
func (cli *CLI) PlayPoker() {

	blinds := []int{100, 200, 300, 400, 500, 600, 800, 1000, 2000, 4000, 8000}
	blindTime := 0 * time.Second
	for _, blind := range blinds {
		cli.alerter.ScheduleAlertAt(blindTime, blind)
		blindTime = blindTime + 10*time.Minute
	}

	userInput := cli.readLine()
	cli.playerStore.RecordWin(extractWinner(userInput))
}
```

Получилось ненамного сложнее, чем было. Теперь мы просто проходим по массиву `blinds` и вызываем планировщик с растущим `blindTime`

## Рефакторинг

Можно вынести планирование оповещений в отдельный метод, чтобы `PlayPoker` читался чуть понятнее.

```go
func (cli *CLI) PlayPoker() {
	cli.scheduleBlindAlerts()
	userInput := cli.readLine()
	cli.playerStore.RecordWin(extractWinner(userInput))
}

func (cli *CLI) scheduleBlindAlerts() {
	blinds := []int{100, 200, 300, 400, 500, 600, 800, 1000, 2000, 4000, 8000}
	blindTime := 0 * time.Second
	for _, blind := range blinds {
		cli.alerter.ScheduleAlertAt(blindTime, blind)
		blindTime = blindTime + 10*time.Minute
	}
}
```

Наконец, тесты у нас выглядят немного неуклюже. Две анонимные структуры описывают одно и то же — `ScheduledAlert`. Давайте вынесем это в новый тип и напишем хелперы для сравнения.

```go
type scheduledAlert struct {
	at     time.Duration
	amount int
}

func (s scheduledAlert) String() string {
	return fmt.Sprintf("%d chips at %v", s.amount, s.at)
}

type SpyBlindAlerter struct {
	alerts []scheduledAlert
}

func (s *SpyBlindAlerter) ScheduleAlertAt(at time.Duration, amount int) {
	s.alerts = append(s.alerts, scheduledAlert{at, amount})
}
```

Мы добавили нашему типу метод `String()`, чтобы при падении теста он красиво печатался

Обновим тест под новый тип

```go
t.Run("it schedules printing of blind values", func(t *testing.T) {
	in := strings.NewReader("Chris wins\n")
	playerStore := &poker.StubPlayerStore{}
	blindAlerter := &SpyBlindAlerter{}

	cli := poker.NewCLI(playerStore, in, blindAlerter)
	cli.PlayPoker()

	cases := []scheduledAlert{
		{0 * time.Second, 100},
		{10 * time.Minute, 200},
		{20 * time.Minute, 300},
		{30 * time.Minute, 400},
		{40 * time.Minute, 500},
		{50 * time.Minute, 600},
		{60 * time.Minute, 800},
		{70 * time.Minute, 1000},
		{80 * time.Minute, 2000},
		{90 * time.Minute, 4000},
		{100 * time.Minute, 8000},
	}

	for i, want := range cases {
		t.Run(fmt.Sprint(want), func(t *testing.T) {

			if len(blindAlerter.alerts) <= i {
				t.Fatalf("alert %d was not scheduled %v", i, blindAlerter.alerts)
			}

			got := blindAlerter.alerts[i]
			assertScheduledAlert(t, got, want)
		})
	}
})
```

Напишите `assertScheduledAlert` сами.

Мы уже довольно долго пишем тесты и, честно говоря, нехорошо поступили, не подключив всё это к приложению. Давайте исправим это, прежде чем наваливать новые требования.

Попробуйте запустить приложение — оно не скомпилируется: `NewCLI` не хватает аргументов.

Давайте сделаем реализацию `BlindAlerter`, которую можно использовать в приложении.

Создайте `blind_alerter.go`, перенесите туда интерфейс `BlindAlerter` и добавьте то, что ниже

```go
package poker

import (
	"fmt"
	"os"
	"time"
)

type BlindAlerter interface {
	ScheduleAlertAt(duration time.Duration, amount int)
}

type BlindAlerterFunc func(duration time.Duration, amount int)

func (a BlindAlerterFunc) ScheduleAlertAt(duration time.Duration, amount int) {
	a(duration, amount)
}

func StdOutAlerter(duration time.Duration, amount int) {
	time.AfterFunc(duration, func() {
		fmt.Fprintf(os.Stdout, "Blind is now %d\n", amount)
	})
}
```

Помните, что интерфейс может реализовать любой _тип_, а не только `structs`. Если вы пишете библиотеку, которая экспортирует интерфейс с одной функцией, то общепринятая идиома — экспортировать заодно и тип `MyInterfaceFunc`.

Этот тип будет `func`, который тоже реализует ваш интерфейс. Так пользователи вашего интерфейса смогут реализовать его обычной функцией, а не заводить пустой тип `struct`.

Затем мы пишем функцию `StdOutAlerter` с той же сигнатурой, что и у функции, и просто планируем через `time.AfterFunc` печать в `os.Stdout`.

Обновите `main` там, где создаётся `NewCLI`, чтобы увидеть всё это в деле

```go
poker.NewCLI(store, os.Stdin, poker.BlindAlerterFunc(poker.StdOutAlerter)).PlayPoker()
```

Перед запуском можно поменять шаг `blindTime` в `CLI` с 10 минут на 10 секунд — так будет видно, как всё работает.

Вы должны увидеть, как каждые 10 секунд печатаются ожидаемые значения блайнда. Заметьте, что в CLI по-прежнему можно ввести `Shaun wins`, и программа остановится, как и должна.

Играть не всегда будут впятером, поэтому перед началом игры нужно попросить пользователя ввести количество игроков.

## Сначала пишем тест

Чтобы проверить, что мы спрашиваем количество игроков, нужно записывать то, что выводится в StdOut. Мы уже делали это несколько раз: `os.Stdout` — это `io.Writer`, а значит, можно через внедрение зависимостей передать в тесте `bytes.Buffer` и посмотреть, что туда запишет наш код.

Остальные участники в этом тесте нас пока не интересуют, поэтому мы завели в тестовом файле несколько пустышек.

Стоит насторожиться: у `CLI` теперь 4 зависимости. Похоже, на него начинает ложиться слишком много обязанностей. Пока смиримся с этим и посмотрим, не напросится ли рефакторинг по мере добавления новой функциональности.

```go
var dummyBlindAlerter = &SpyBlindAlerter{}
var dummyPlayerStore = &poker.StubPlayerStore{}
var dummyStdIn = &bytes.Buffer{}
var dummyStdOut = &bytes.Buffer{}
```

Вот наш новый тест

```go
t.Run("it prompts the user to enter the number of players", func(t *testing.T) {
	stdout := &bytes.Buffer{}
	cli := poker.NewCLI(dummyPlayerStore, dummyStdIn, stdout, dummyBlindAlerter)
	cli.PlayPoker()

	got := stdout.String()
	want := "Please enter the number of players: "

	if got != want {
		t.Errorf("got %q, want %q", got, want)
	}
})
```

Мы передаём то, что в `main` будет `os.Stdout`, и смотрим, что туда записано.

## Пробуем запустить тест

```
./CLI_test.go:38:27: too many arguments in call to poker.NewCLI
	have (*poker.StubPlayerStore, *bytes.Buffer, *bytes.Buffer, *SpyBlindAlerter)
	want (poker.PlayerStore, io.Reader, poker.BlindAlerter)
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Появилась новая зависимость, так что нужно обновить `NewCLI`

```go
func NewCLI(store PlayerStore, in io.Reader, out io.Writer, alerter BlindAlerter) *CLI
```

Теперь не скомпилируются _другие_ тесты: они не передают в `NewCLI` никакой `io.Writer`.

Добавьте в остальные тесты `dummyStdOut`.

Новый тест должен упасть вот так

```
=== RUN   TestCLI
--- FAIL: TestCLI (0.00s)
=== RUN   TestCLI/it_prompts_the_user_to_enter_the_number_of_players
    --- FAIL: TestCLI/it_prompts_the_user_to_enter_the_number_of_players (0.00s)
    	CLI_test.go:46: got '', want 'Please enter the number of players: '
FAIL
```

## Пишем ровно столько кода, чтобы тест прошёл

Добавим новую зависимость в `CLI`, чтобы обращаться к ней из `PlayPoker`

```go
type CLI struct {
	playerStore PlayerStore
	in          *bufio.Scanner
	out         io.Writer
	alerter     BlindAlerter
}

func NewCLI(store PlayerStore, in io.Reader, out io.Writer, alerter BlindAlerter) *CLI {
	return &CLI{
		playerStore: store,
		in:          bufio.NewScanner(in),
		out:         out,
		alerter:     alerter,
	}
}
```

И наконец можно вывести приглашение в начале игры

```go
func (cli *CLI) PlayPoker() {
	fmt.Fprint(cli.out, "Please enter the number of players: ")
	cli.scheduleBlindAlerts()
	userInput := cli.readLine()
	cli.playerStore.RecordWin(extractWinner(userInput))
}
```

## Рефакторинг

Строка приглашения у нас дублируется — вынесем её в константу

```go
const PlayerPrompt = "Please enter the number of players: "
```

Используйте её и в тестах, и в `CLI`.

Теперь нужно передать число и извлечь его. Понять, сработало ли это как надо, мы сможем только по тому, какие оповещения о блайндах запланированы.

## Сначала пишем тест

```go
t.Run("it prompts the user to enter the number of players", func(t *testing.T) {
	stdout := &bytes.Buffer{}
	in := strings.NewReader("7\n")
	blindAlerter := &SpyBlindAlerter{}

	cli := poker.NewCLI(dummyPlayerStore, in, stdout, blindAlerter)
	cli.PlayPoker()

	got := stdout.String()
	want := poker.PlayerPrompt

	if got != want {
		t.Errorf("got %q, want %q", got, want)
	}

	cases := []scheduledAlert{
		{0 * time.Second, 100},
		{12 * time.Minute, 200},
		{24 * time.Minute, 300},
		{36 * time.Minute, 400},
	}

	for i, want := range cases {
		t.Run(fmt.Sprint(want), func(t *testing.T) {

			if len(blindAlerter.alerts) <= i {
				t.Fatalf("alert %d was not scheduled %v", i, blindAlerter.alerts)
			}

			got := blindAlerter.alerts[i]
			assertScheduledAlert(t, got, want)
		})
	}
})
```

Ой! Изменений многовато.

* Мы убрали пустышку для StdIn и вместо неё передаём мок, изображающий пользователя, который ввёл 7
* Ещё мы убрали пустышку для оповещателя о блайндах, чтобы видеть, как количество игроков повлияло на расписание
* Мы проверяем, какие оповещения запланированы

## Пробуем запустить тест

Тест по-прежнему должен компилироваться и падать с сообщением, что время в расписании неверное: мы ведь жёстко зашили в код игру на 5 игроков

```
=== RUN   TestCLI
--- FAIL: TestCLI (0.00s)
=== RUN   TestCLI/it_prompts_the_user_to_enter_the_number_of_players
    --- FAIL: TestCLI/it_prompts_the_user_to_enter_the_number_of_players (0.00s)
=== RUN   TestCLI/it_prompts_the_user_to_enter_the_number_of_players/100_chips_at_0s
        --- PASS: TestCLI/it_prompts_the_user_to_enter_the_number_of_players/100_chips_at_0s (0.00s)
=== RUN   TestCLI/it_prompts_the_user_to_enter_the_number_of_players/200_chips_at_12m0s
```

## Пишем ровно столько кода, чтобы тест прошёл

Помните: чтобы всё заработало, нам позволено грешить как угодно. Когда у нас будет работающий софт, мы займёмся рефакторингом того бардака, который сейчас устроим!

```go
func (cli *CLI) PlayPoker() {
	fmt.Fprint(cli.out, PlayerPrompt)

	numberOfPlayers, _ := strconv.Atoi(cli.readLine())

	cli.scheduleBlindAlerts(numberOfPlayers)

	userInput := cli.readLine()
	cli.playerStore.RecordWin(extractWinner(userInput))
}

func (cli *CLI) scheduleBlindAlerts(numberOfPlayers int) {
	blindIncrement := time.Duration(5+numberOfPlayers) * time.Minute

	blinds := []int{100, 200, 300, 400, 500, 600, 800, 1000, 2000, 4000, 8000}
	blindTime := 0 * time.Second
	for _, blind := range blinds {
		cli.alerter.ScheduleAlertAt(blindTime, blind)
		blindTime = blindTime + blindIncrement
	}
}
```

* Мы считываем `numberOfPlayersInput` в строку
* Мы получаем ввод пользователя через `cli.readLine()` и вызываем `Atoi`, чтобы превратить его в целое число, — ошибки пока игнорируем. Позже для этого сценария понадобится отдельный тест.
* Затем мы меняем `scheduleBlindAlerts`, чтобы она принимала количество игроков. По нему мы вычисляем `blindIncrement` — шаг, который прибавляем к `blindTime`, проходя по ставкам блайнда

Новый тест починился, зато упала куча других: теперь система работает, только если игра начинается с того, что пользователь вводит число. Почините тесты, поменяв пользовательский ввод так, чтобы в начале шло число и перевод строки (это лишний раз подсвечивает недостатки нашего текущего подхода).

## Рефакторинг

Как-то всё это ужасно, правда? Давайте **прислушаемся к тестам**.

* Чтобы проверить, что мы планируем оповещения, мы настраиваем 4 разные зависимости. Когда у какой-то _штуки_ в системе много зависимостей, это значит, что она делает слишком много. Это видно даже на глаз — по тому, как захламлён наш тест.
* Мне кажется, **нужна более чёткая граница между чтением пользовательского ввода и бизнес-логикой, которую мы хотим выполнить**
* Тест получше звучал бы так: _при таком пользовательском вводе вызываем ли мы новый тип `Game` с правильным количеством игроков_.
* А проверку расписания мы бы вынесли в тесты нового `Game`.

Сначала можно отрефакторить код в сторону `Game`, и тест при этом должен продолжать проходить. Когда мы внесём нужные структурные изменения, подумаем, как отрефакторить тесты, чтобы они отражали новое разделение ответственности

Помните: при рефакторинге делайте изменения как можно мельче и постоянно перезапускайте тесты.

Сначала попробуйте сами. Подумайте, где граница между тем, что должен предоставлять `Game`, и тем, чем должен заниматься наш `CLI`.

Пока **не** меняйте внешний интерфейс `NewCLI`: мы не хотим одновременно менять и тесты, и клиентский код. Жонглировать сразу всем слишком сложно, и можно что-нибудь сломать.

Вот что получилось у меня:

```go
// game.go
type Game struct {
	alerter BlindAlerter
	store   PlayerStore
}

func (p *Game) Start(numberOfPlayers int) {
	blindIncrement := time.Duration(5+numberOfPlayers) * time.Minute

	blinds := []int{100, 200, 300, 400, 500, 600, 800, 1000, 2000, 4000, 8000}
	blindTime := 0 * time.Second
	for _, blind := range blinds {
		p.alerter.ScheduleAlertAt(blindTime, blind)
		blindTime = blindTime + blindIncrement
	}
}

func (p *Game) Finish(winner string) {
	p.store.RecordWin(winner)
}

// cli.go
type CLI struct {
	in   *bufio.Scanner
	out  io.Writer
	game *Game
}

func NewCLI(store PlayerStore, in io.Reader, out io.Writer, alerter BlindAlerter) *CLI {
	return &CLI{
		in:  bufio.NewScanner(in),
		out: out,
		game: &Game{
			alerter: alerter,
			store:   store,
		},
	}
}

const PlayerPrompt = "Please enter the number of players: "

func (cli *CLI) PlayPoker() {
	fmt.Fprint(cli.out, PlayerPrompt)

	numberOfPlayersInput := cli.readLine()
	numberOfPlayers, _ := strconv.Atoi(strings.Trim(numberOfPlayersInput, "\n"))

	cli.game.Start(numberOfPlayers)

	winnerInput := cli.readLine()
	winner := extractWinner(winnerInput)

	cli.game.Finish(winner)
}

func extractWinner(userInput string) string {
	return strings.Replace(userInput, " wins\n", "", 1)
}

func (cli *CLI) readLine() string {
	cli.in.Scan()
	return cli.in.Text()
}
```

С точки зрения «предметной области»:

* Мы хотим начать (`Start`) игру (`Game`), указав, сколько человек играет
* Мы хотим закончить (`Finish`) игру (`Game`), объявив победителя

Новый тип `Game` инкапсулирует это за нас.

В результате мы передали `BlindAlerter` и `PlayerStore` в `Game`: теперь он отвечает за оповещения и сохранение результатов.

Теперь наш `CLI` занят только тем, что:

* Собирает `Game` с его текущими зависимостями (это мы отрефакторим дальше)
* Превращает пользовательский ввод в вызовы методов `Game`

Мы стараемся избегать «больших» рефакторингов, после которых тесты надолго остаются красными: так растёт шанс ошибиться. (Если вы работаете в большой или распределённой команде, это особенно важно.)

Первым делом отрефакторим код так, чтобы `Game` внедрялся в `CLI`. Внесём в тесты минимальные изменения, которые для этого нужны, а потом посмотрим, как разбить тесты на две темы: разбор пользовательского ввода и управление игрой.

Сейчас нужно лишь поменять `NewCLI`

```go
func NewCLI(in io.Reader, out io.Writer, game *Game) *CLI {
	return &CLI{
		in:   bufio.NewScanner(in),
		out:  out,
		game: game,
	}
}
```

Уже чувствуется, что стало лучше. Зависимостей меньше, и _список зависимостей отражает общую цель нашего дизайна_: CLI занимается вводом-выводом, а всё, что касается самой игры, делегирует `Game`.

Если попробовать скомпилировать, будут ошибки. С ними вы должны справиться сами. Не возитесь пока с моками для `Game` — просто создавайте _настоящие_ `Game`, чтобы всё скомпилировалось и тесты позеленели.

Для этого понадобится конструктор

```go
func NewGame(alerter BlindAlerter, store PlayerStore) *Game {
	return &Game{
		alerter: alerter,
		store:   store,
	}
}
```

Вот пример того, как выглядит подготовка одного из починенных тестов

```go
stdout := &bytes.Buffer{}
in := strings.NewReader("7\n")
blindAlerter := &SpyBlindAlerter{}
game := poker.NewGame(blindAlerter, dummyPlayerStore)

cli := poker.NewCLI(in, stdout, game)
cli.PlayPoker()
```

Починить тесты и снова вернуться к зелёному не должно составить большого труда (в этом и смысл!), но перед следующим этапом не забудьте поправить и `main.go`.

```go
// main.go
game := poker.NewGame(poker.BlindAlerterFunc(poker.StdOutAlerter), store)
cli := poker.NewCLI(os.Stdin, os.Stdout, game)
cli.PlayPoker()
```

Раз мы выделили `Game`, перенесём проверки, относящиеся к игре, в отдельные от CLI тесты.

По сути, это просто копирование тестов `CLI`, только с меньшим числом зависимостей

```go
func TestGame_Start(t *testing.T) {
	t.Run("schedules alerts on game start for 5 players", func(t *testing.T) {
		blindAlerter := &poker.SpyBlindAlerter{}
		game := poker.NewGame(blindAlerter, dummyPlayerStore)

		game.Start(5)

		cases := []poker.ScheduledAlert{
			{At: 0 * time.Second, Amount: 100},
			{At: 10 * time.Minute, Amount: 200},
			{At: 20 * time.Minute, Amount: 300},
			{At: 30 * time.Minute, Amount: 400},
			{At: 40 * time.Minute, Amount: 500},
			{At: 50 * time.Minute, Amount: 600},
			{At: 60 * time.Minute, Amount: 800},
			{At: 70 * time.Minute, Amount: 1000},
			{At: 80 * time.Minute, Amount: 2000},
			{At: 90 * time.Minute, Amount: 4000},
			{At: 100 * time.Minute, Amount: 8000},
		}

		checkSchedulingCases(cases, t, blindAlerter)
	})

	t.Run("schedules alerts on game start for 7 players", func(t *testing.T) {
		blindAlerter := &poker.SpyBlindAlerter{}
		game := poker.NewGame(blindAlerter, dummyPlayerStore)

		game.Start(7)

		cases := []poker.ScheduledAlert{
			{At: 0 * time.Second, Amount: 100},
			{At: 12 * time.Minute, Amount: 200},
			{At: 24 * time.Minute, Amount: 300},
			{At: 36 * time.Minute, Amount: 400},
		}

		checkSchedulingCases(cases, t, blindAlerter)
	})

}

func TestGame_Finish(t *testing.T) {
	store := &poker.StubPlayerStore{}
	game := poker.NewGame(dummyBlindAlerter, store)
	winner := "Ruth"

	game.Finish(winner)
	poker.AssertPlayerWin(t, store, winner)
}
```

Теперь намного понятнее, что происходит, когда начинается партия в покер.

Не забудьте перенести и тест на окончание игры.

Когда мы довольны тем, что тесты игровой логики переехали, можно упростить тесты CLI, чтобы они яснее отражали его обязанности

* Обрабатывать пользовательский ввод и вызывать методы `Game`, когда нужно
* Отправлять вывод
* И, что очень важно, ничего не знать о том, как на самом деле устроены игры

Для этого `CLI` должен перестать зависеть от конкретного типа `Game` и вместо него принимать интерфейс с методами `Start(numberOfPlayers)` и `Finish(winner)`. Тогда мы сможем сделать шпиона этого типа и проверять, что вызываются нужные методы.

Тут-то мы и понимаем, что с именами порой бывает неловко. Переименуем `Game` в `TexasHoldem` (это ведь _разновидность_ игры, в которую мы играем), а новый интерфейс назовём `Game`. Так мы остаёмся верны идее, что наш CLI ничего не знает о том, в какую игру мы играем и что происходит при `Start` и `Finish`.

```go
type Game interface {
	Start(numberOfPlayers int)
	Finish(winner string)
}
```

Замените все упоминания `*Game` внутри `CLI` на `Game` (наш новый интерфейс). Как всегда, во время рефакторинга постоянно перезапускайте тесты и следите, чтобы всё было зелёным.

Теперь, когда `CLI` отвязан от `TexasHoldem`, можно с помощью шпионов проверить, что `Start` и `Finish` вызываются тогда, когда мы ожидаем, и с правильными аргументами.

Создайте шпиона, который реализует `Game`

```go
type GameSpy struct {
	StartedWith  int
	FinishedWith string
}

func (g *GameSpy) Start(numberOfPlayers int) {
	g.StartedWith = numberOfPlayers
}

func (g *GameSpy) Finish(winner string) {
	g.FinishedWith = winner
}
```

Замените в тестах `CLI` все проверки игровой логики проверками того, как вызывается наш `GameSpy`. Тогда тесты будут ясно отражать обязанности CLI.

Вот пример одного исправленного теста. Остальные попробуйте поправить сами, а если застрянете — загляните в исходный код.

```go
	t.Run("it prompts the user to enter the number of players and starts the game", func(t *testing.T) {
		stdout := &bytes.Buffer{}
		in := strings.NewReader("7\n")
		game := &GameSpy{}

		cli := poker.NewCLI(in, stdout, game)
		cli.PlayPoker()

		gotPrompt := stdout.String()
		wantPrompt := poker.PlayerPrompt

		if gotPrompt != wantPrompt {
			t.Errorf("got %q, want %q", gotPrompt, wantPrompt)
		}

		if game.StartedWith != 7 {
			t.Errorf("wanted Start called with 7 but got %d", game.StartedWith)
		}
	})
```

Теперь, когда ответственность чётко разделена, проверять граничные случаи ввода-вывода в `CLI` должно быть проще.

Нужно разобраться со сценарием, когда на вопрос о количестве игроков пользователь вводит не число:

Наш код не должен начинать игру. Он должен вывести пользователю понятную ошибку и завершиться.

## Сначала пишем тест

Начнём с того, что убедимся: игра не начинается

```go
t.Run("it prints an error when a non numeric value is entered and does not start the game", func(t *testing.T) {
	stdout := &bytes.Buffer{}
	in := strings.NewReader("Pies\n")
	game := &GameSpy{}

	cli := poker.NewCLI(in, stdout, game)
	cli.PlayPoker()

	if game.StartCalled {
		t.Errorf("game should not have started")
	}
})
```

Добавьте в наш `GameSpy` поле `StartCalled`, которое выставляется, только если вызван `Start`

## Пробуем запустить тест

```
=== RUN   TestCLI/it_prints_an_error_when_a_non_numeric_value_is_entered_and_does_not_start_the_game
    --- FAIL: TestCLI/it_prints_an_error_when_a_non_numeric_value_is_entered_and_does_not_start_the_game (0.00s)
        CLI_test.go:62: game should not have started
```

## Пишем ровно столько кода, чтобы тест прошёл

Там, где мы вызываем `Atoi`, нужно просто проверить ошибку

```go
numberOfPlayers, err := strconv.Atoi(cli.readLine())

if err != nil {
	return
}
```

Дальше нужно сообщить пользователю, что он сделал не так, поэтому проверим, что печатается в `stdout`.

## Сначала пишем тест

Мы уже проверяли, что печатается в `stdout`, так что пока можно скопировать тот код

```go
gotPrompt := stdout.String()

wantPrompt := poker.PlayerPrompt + "you're so silly"

if gotPrompt != wantPrompt {
	t.Errorf("got %q, want %q", gotPrompt, wantPrompt)
}
```

Мы сохраняем _всё_, что пишется в stdout, поэтому по-прежнему ожидаем `poker.PlayerPrompt`. А дальше просто проверяем, что напечаталось что-то ещё. Точная формулировка нас пока не особо волнует — займёмся ею при рефакторинге.

## Пробуем запустить тест

```
=== RUN   TestCLI/it_prints_an_error_when_a_non_numeric_value_is_entered_and_does_not_start_the_game
    --- FAIL: TestCLI/it_prints_an_error_when_a_non_numeric_value_is_entered_and_does_not_start_the_game (0.00s)
        CLI_test.go:70: got 'Please enter the number of players: ', want 'Please enter the number of players: you're so silly'
```

## Пишем ровно столько кода, чтобы тест прошёл

Поменяем код обработки ошибки

```go
if err != nil {
	fmt.Fprint(cli.out, "you're so silly")
	return
}
```

## Рефакторинг

Теперь вынесем сообщение в константу, как `PlayerPrompt`

```go
wantPrompt := poker.PlayerPrompt + poker.BadPlayerInputErrMsg
```

и напишем сообщение поуместнее

```go
const BadPlayerInputErrMsg = "Bad value received for number of players, please try again with a number"
```

Наконец, проверки того, что отправлено в `stdout`, у нас довольно многословные. Напишем функцию-проверку, чтобы навести порядок.

```go
func assertMessagesSentToUser(t testing.TB, stdout *bytes.Buffer, messages ...string) {
	t.Helper()
	want := strings.Join(messages, "")
	got := stdout.String()
	if got != want {
		t.Errorf("got %q sent to stdout but expected %+v", got, messages)
	}
}
```

Синтаксис вариативных аргументов (`...string`) здесь очень кстати: проверять приходится разное количество сообщений.

Используйте этот хелпер в обоих тестах, где мы проверяем сообщения пользователю.

Есть ещё несколько тестов, которым пошли бы на пользу функции `assertX`. Потренируйтесь в рефакторинге: приведите тесты в порядок, чтобы они хорошо читались.

Потратьте немного времени и подумайте, какую ценность несут тесты, которые мы написали. Помните: лишние тесты нам не нужны. Можно ли какие-то из них отрефакторить или удалить _и при этом остаться уверенными, что всё работает_?

Вот что получилось у меня

```go
func TestCLI(t *testing.T) {

	t.Run("start game with 3 players and finish game with 'Chris' as winner", func(t *testing.T) {
		game := &GameSpy{}
		stdout := &bytes.Buffer{}

		in := userSends("3", "Chris wins")
		cli := poker.NewCLI(in, stdout, game)

		cli.PlayPoker()

		assertMessagesSentToUser(t, stdout, poker.PlayerPrompt)
		assertGameStartedWith(t, game, 3)
		assertFinishCalledWith(t, game, "Chris")
	})

	t.Run("start game with 8 players and record 'Cleo' as winner", func(t *testing.T) {
		game := &GameSpy{}

		in := userSends("8", "Cleo wins")
		cli := poker.NewCLI(in, dummyStdOut, game)

		cli.PlayPoker()

		assertGameStartedWith(t, game, 8)
		assertFinishCalledWith(t, game, "Cleo")
	})

	t.Run("it prints an error when a non numeric value is entered and does not start the game", func(t *testing.T) {
		game := &GameSpy{}

		stdout := &bytes.Buffer{}
		in := userSends("pies")

		cli := poker.NewCLI(in, stdout, game)
		cli.PlayPoker()

		assertGameNotStarted(t, game)
		assertMessagesSentToUser(t, stdout, poker.PlayerPrompt, poker.BadPlayerInputErrMsg)
	})
}
```

Теперь тесты отражают основные возможности CLI: он умеет читать пользовательский ввод — сколько человек играет и кто победил — и справляется с неправильным значением количества игроков. Читателю сразу понятно, что `CLI` делает, а заодно и чего он не делает.

Что будет, если вместо `Ruth wins` пользователь введёт `Lloyd is a killer`?

Закончите эту главу: напишите тест для этого сценария и добейтесь, чтобы он проходил.

## Подводим итоги

### Коротко о проекте

За последние 5 глав мы, шаг за шагом и через TDD, написали изрядное количество кода

* У нас два приложения: консольное и веб-сервер.
* Оба используют `PlayerStore` для записи победителей
* Веб-сервер ещё и показывает турнирную таблицу — кто выигрывает чаще всех
* Консольное приложение помогает игрокам вести партию в покер, отслеживая текущее значение блайнда.

### time.Afterfunc

Очень удобный способ запланировать вызов функции через заданный промежуток времени. Определённо стоит потратить время и [изучить документацию по `time`](https://golang.org/pkg/time/): там много функций и методов, которые сэкономят вам время.

Мои любимые:

* `time.After(duration)` возвращает `chan Time`, в который приходит значение, когда истекает промежуток времени. Так что если нужно сделать что-то _через_ определённое время, это может пригодиться.
* `time.NewTicker(duration)` возвращает `Ticker`. Он похож на предыдущий тем, что возвращает канал, но этот канал «тикает» каждый промежуток времени, а не один раз. Очень удобно, если нужно выполнять какой-то код каждые `N duration`.

### Ещё примеры хорошего разделения ответственности

_Как правило_, обработку пользовательского ввода и ответов лучше отделять от кода предметной области. Это видно и в нашем консольном приложении, и в веб-сервере.

Наши тесты стали неряшливыми. В них было слишком много проверок (проверить этот ввод, запланировать эти оповещения и т. д.) и слишком много зависимостей. Захламлённость было видно невооружённым глазом. **Прислушиваться к тестам очень важно**.

* Если тесты выглядят неряшливо, попробуйте их отрефакторить.
* Если вы это сделали, а они всё ещё в беспорядке, скорее всего, это указывает на изъян в дизайне
* В этом одна из настоящих сильных сторон тестов.

Хотя и тесты, и продакшен-код были немного захламлены, мы могли спокойно рефакторить, опираясь на тесты.

Помните: попав в такую ситуацию, всегда делайте маленькие шаги и перезапускайте тесты после каждого изменения.

Рефакторить одновременно и тесты, _и_ продакшен-код было бы опасно. Поэтому сначала мы отрефакторили продакшен-код (в тогдашнем состоянии тесты особо не улучшить), не меняя его интерфейс, — так мы могли по максимуму опираться на тесты, пока всё меняли. _А уже потом_, когда дизайн стал лучше, отрефакторили тесты.

После рефакторинга список зависимостей стал отражать цель нашего дизайна. Это ещё один плюс внедрения зависимостей: оно часто документирует намерения. Когда же вы полагаетесь на глобальные переменные, обязанности размываются.

## Пример функции, реализующей интерфейс

Если вы объявляете интерфейс с одним методом, подумайте о том, чтобы дополнить его типом `MyInterfaceFunc`: тогда пользователи смогут реализовать ваш интерфейс обычной функцией.

```go
type BlindAlerter interface {
	ScheduleAlertAt(duration time.Duration, amount int)
}

// BlindAlerterFunc allows you to implement BlindAlerter with a function
type BlindAlerterFunc func(duration time.Duration, amount int)

// ScheduleAlertAt is BlindAlerterFunc implementation of BlindAlerter
func (a BlindAlerterFunc) ScheduleAlertAt(duration time.Duration, amount int) {
	a(duration, amount)
}
```

Так пользователи вашей библиотеки смогут реализовать ваш интерфейс одной функцией. С помощью [преобразования типов](https://go.dev/tour/basics/13) они превращают свою функцию в `BlindAlerterFunc` и затем используют её как BlindAlerter (ведь `BlindAlerterFunc` реализует `BlindAlerter`).

```go
game := poker.NewTexasHoldem(poker.BlindAlerterFunc(poker.StdOutAlerter), store)
```

Мысль тут шире: в Go методы можно добавлять к любым _типам_, а не только к структурам. Это очень мощная возможность, и с её помощью можно реализовывать интерфейсы удобнее.

Причём объявлять можно не только типы-функции, но и типы поверх других типов, чтобы добавлять к ним методы.

```go
type Blog map[string]string

func (b Blog) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	fmt.Fprintln(w, b[r.URL.Path])
}
```

Здесь мы сделали HTTP-обработчик, который реализует совсем простой «блог»: пути URL служат ключами к постам, хранящимся в мапе.
