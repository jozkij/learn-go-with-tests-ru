# Командная строка и структура проекта

**[Весь код этой главы можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/command-line)**

Наш продакт-оунер решил сделать _пивот_ и завести второе приложение — консольное.

Пока ему нужно уметь только одно: записывать победу игрока, когда пользователь вводит `Ruth wins`. В будущем это должен стать инструмент, который помогает играть в покер.

Продакт-оунер хочет, чтобы оба приложения работали с одной базой данных и лига обновлялась с учётом побед, записанных в новом приложении.

## Вспомним код

У нас есть приложение с файлом `main.go`, который запускает HTTP-сервер. Сам HTTP-сервер в этом упражнении нам неинтересен, а вот абстракция, которую он использует, — очень даже. Он зависит от `PlayerStore`.

```go
type PlayerStore interface {
	GetPlayerScore(name string) int
	RecordWin(name string)
	GetLeague() League
}
```

В предыдущей главе мы написали `FileSystemPlayerStore`, который реализует этот интерфейс. Часть этого кода наверняка пригодится и в новом приложении.

## Сначала немного перестроим проект

Теперь наш проект должен собирать два бинарника: уже существующий веб-сервер и консольное приложение.

Прежде чем браться за новую работу, нужно перестроить проект под это.

До сих пор весь код жил в одной папке по такому пути

`$GOPATH/src/github.com/your-name/my-app`

Чтобы сделать приложение на Go, нужна функция `main` внутри `package main`. Пока весь наш «доменный» код жил в `package main`, и `func main` могла обращаться к чему угодно.

До сих пор нас это устраивало, и вообще не стоит перебарщивать со структурой пакетов. Если полистать стандартную библиотеку, вы увидите там совсем немного вложенных папок и сложной структуры.

К счастью, добавить структуру _когда она понадобится_ довольно просто.

Внутри существующего проекта создайте каталог `cmd`, а в нём — каталог `webserver` (например, `mkdir -p cmd/webserver`).

`cmd` — распространённое в Go соглашение: там лежат пакеты `main` приложений, которые собирает проект. Так они отделены от импортируемого библиотечного кода в корне проекта.

Перенесите туда `main.go`.

Если у вас установлен `tree`, запустите его — структура должна выглядеть так

```
.
|-- file_system_store.go
|-- file_system_store_test.go
|-- cmd
|   |-- webserver
|       |-- main.go
|-- league.go
|-- server.go
|-- server_integration_test.go
|-- server_test.go
|-- tape.go
|-- tape_test.go
```

Теперь приложение и библиотечный код у нас фактически разделены, но придётся поменять имена некоторых пакетов. Помните: когда вы собираете приложение на Go, его пакет _обязан_ называться `main`.

Весь остальной код переведите в пакет `poker`.

Наконец, нужно импортировать этот пакет в `main.go`, чтобы создать с его помощью веб-сервер. Тогда библиотечным кодом можно пользоваться через `poker.FunctionName`.

На вашем компьютере пути будут другими, но выглядеть это должно примерно так:

```go
// cmd/webserver/main.go
package main

import (
	"github.com/quii/learn-go-with-tests/command-line/v1"
	"log"
	"net/http"
	"os"
)

const dbFileName = "game.db.json"

func main() {
	db, err := os.OpenFile(dbFileName, os.O_RDWR|os.O_CREATE, 0666)

	if err != nil {
		log.Fatalf("problem opening %s %v", dbFileName, err)
	}

	store, err := poker.NewFileSystemPlayerStore(db)

	if err != nil {
		log.Fatalf("problem creating file system player store, %v ", err)
	}

	server := poker.NewPlayerServer(store)

	log.Fatal(http.ListenAndServe(":5000", server))
}
```

`dbFileName` — относительный путь, поэтому `game.db.json` создаётся (или читается) относительно каталога, _из_ которого вы запускаете собранный бинарник, а не каталога, где этот бинарник лежит. Продакт-оунер хочет, чтобы консольное приложение и веб-сервер делили одну базу, так что это важно: если запускать их из разных каталогов, каждый молча получит свой отдельный `game.db.json`. Мы вернёмся к этому ниже, в разделе «Последние проверки».

Полный путь может немного смутить, но именно так в свой код импортируется _любая_ общедоступная библиотека.

Если вынести доменный код в отдельный пакет и закоммитить его в публичный репозиторий вроде GitHub, любой Go-разработчик сможет импортировать этот пакет в свой код и пользоваться написанными нами фичами. При первом запуске Go пожалуется, что пакета нет, но достаточно выполнить `go get`.

Кроме того, пользователи могут посмотреть [документацию на pkg.go.dev](https://pkg.go.dev/github.com/quii/learn-go-with-tests/command-line/v1).

### Последние проверки

- В корне проекта выполните `go test` и убедитесь, что тесты по-прежнему проходят
- Перейдите в `cmd/webserver` и выполните `go run main.go`
  - Откройте `http://localhost:5000/league` — всё должно по-прежнему работать

Дальше в этой главе мы соберём второе приложение, `cmd/cli`, которое должно делить с веб-сервером один и тот же `game.db.json`. Поскольку `dbFileName` считается относительно текущего рабочего каталога, оба бинарника нужно запускать _из одного каталога_, иначе они не увидят изменений друг друга. Например, сначала соберите их и запускайте бинарники из корня проекта (`go build -o webserver ./cmd/webserver && go build -o cli ./cmd/cli`, затем `./webserver` и `./cli`), а не через `go run main.go` из каждой подпапки `cmd`.

### Ходячий скелет

Прежде чем садиться за тесты, добавим новое приложение, которое будет собирать наш проект. Создайте внутри `cmd` ещё один каталог — `cli` (command line interface, интерфейс командной строки) — и положите в него `main.go` со следующим содержимым

```go
// cmd/cli/main.go
package main

import "fmt"

func main() {
	fmt.Println("Let's play poker")
}
```

Первое требование, за которое мы возьмёмся, — записывать победу, когда пользователь вводит `{PlayerName} wins`.

## Сначала пишем тест

Мы знаем, что нам понадобится `CLI` — штука, через которую можно играть (`Play`) в покер. Она будет читать ввод пользователя и записывать победы в `PlayerStore`.

Но не будем забегать слишком далеко вперёд. Для начала напишем тест, который проверит, что она взаимодействует с `PlayerStore` так, как мы хотим.

В `CLI_test.go` (в корне проекта, а не в `cmd`)

```go
// CLI_test.go
package poker

import "testing"

func TestCLI(t *testing.T) {
	playerStore := &StubPlayerStore{}
	cli := &CLI{playerStore}
	cli.PlayPoker()

	if len(playerStore.winCalls) != 1 {
		t.Fatal("expected a win call but didn't get any")
	}
}
```

- Мы можем взять `StubPlayerStore` из других тестов
- Передаём зависимость в ещё не существующий тип `CLI`
- Запускаем игру ещё не написанным методом `PlayPoker`
- Проверяем, что победа записана

## Пробуем запустить тест

```
# github.com/quii/learn-go-with-tests/command-line/v2
./cli_test.go:25:10: undefined: CLI
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

К этому моменту вы уже без труда создадите новую структуру `CLI` с полем для зависимости и добавите ей метод.

Должен получиться примерно такой код

```go
// CLI.go
package poker

type CLI struct {
	playerStore PlayerStore
}

func (cli *CLI) PlayPoker() {}
```

Помните: мы просто хотим, чтобы тест запустился и упал так, как мы ожидаем

```
--- FAIL: TestCLI (0.00s)
    cli_test.go:30: expected a win call but didn't get any
FAIL
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
//CLI.go
func (cli *CLI) PlayPoker() {
	cli.playerStore.RecordWin("Cleo")
}
```

Этого хватит, чтобы тест прошёл.

Дальше нужно сымитировать чтение из `Stdin` (ввода пользователя), чтобы записывать победы конкретных игроков.

Расширим тест, чтобы это проверить.

## Сначала пишем тест

```go
//CLI_test.go
func TestCLI(t *testing.T) {
	in := strings.NewReader("Chris wins\n")
	playerStore := &StubPlayerStore{}

	cli := &CLI{playerStore, in}
	cli.PlayPoker()

	if len(playerStore.winCalls) != 1 {
		t.Fatal("expected a win call but didn't get any")
	}

	got := playerStore.winCalls[0]
	want := "Chris"

	if got != want {
		t.Errorf("didn't record correct winner, got %q, want %q", got, want)
	}
}
```

`os.Stdin` — то, через что мы в `main` будем получать ввод пользователя. Под капотом это `*File`, а значит, он реализует `io.Reader`, а это, как мы уже знаем, удобный способ получать текст.

В тесте мы создаём `io.Reader` с помощью удобного `strings.NewReader` и кладём в него то, что, по нашим ожиданиям, введёт пользователь.

## Пробуем запустить тест

`./CLI_test.go:12:32: too many values in struct initializer`

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Нужно добавить в `CLI` новую зависимость.

```go
//CLI.go
type CLI struct {
	playerStore PlayerStore
	in          io.Reader
}
```

```
--- FAIL: TestCLI (0.00s)
    CLI_test.go:23: didn't record the correct winner, got 'Cleo', want 'Chris'
FAIL
```

## Пишем ровно столько кода, чтобы тест прошёл

Не забываем: сначала делаем самое простое, что только можно

```go
func (cli *CLI) PlayPoker() {
	cli.playerStore.RecordWin("Chris")
}
```

Тест проходит. Следующим тестом мы заставим себя написать настоящий код, но сначала — рефакторинг.

## Рефакторинг

В `server_test` мы уже проверяли, что победы записываются, — точно так же, как здесь. Уберём дублирование и вынесем эту проверку в хелпер

```go
//server_test.go
func assertPlayerWin(t testing.TB, store *StubPlayerStore, winner string) {
	t.Helper()

	if len(store.winCalls) != 1 {
		t.Fatalf("got %d calls to RecordWin want %d", len(store.winCalls), 1)
	}

	if store.winCalls[0] != winner {
		t.Errorf("did not store correct winner got %q want %q", store.winCalls[0], winner)
	}
}
```

Теперь замените проверки и в `server_test.go`, и в `CLI_test.go`.

Тест теперь должен выглядеть так

```go
//CLI_test.go
func TestCLI(t *testing.T) {
	in := strings.NewReader("Chris wins\n")
	playerStore := &StubPlayerStore{}

	cli := &CLI{playerStore, in}
	cli.PlayPoker()

	assertPlayerWin(t, playerStore, "Chris")
}
```

Теперь напишем _ещё один_ тест с другим вводом пользователя, чтобы пришлось действительно его читать.

## Сначала пишем тест

```go
//CLI_test.go
func TestCLI(t *testing.T) {

	t.Run("record chris win from user input", func(t *testing.T) {
		in := strings.NewReader("Chris wins\n")
		playerStore := &StubPlayerStore{}

		cli := &CLI{playerStore, in}
		cli.PlayPoker()

		assertPlayerWin(t, playerStore, "Chris")
	})

	t.Run("record cleo win from user input", func(t *testing.T) {
		in := strings.NewReader("Cleo wins\n")
		playerStore := &StubPlayerStore{}

		cli := &CLI{playerStore, in}
		cli.PlayPoker()

		assertPlayerWin(t, playerStore, "Cleo")
	})

}
```

## Пробуем запустить тест

```
=== RUN   TestCLI
--- FAIL: TestCLI (0.00s)
=== RUN   TestCLI/record_chris_win_from_user_input
    --- PASS: TestCLI/record_chris_win_from_user_input (0.00s)
=== RUN   TestCLI/record_cleo_win_from_user_input
    --- FAIL: TestCLI/record_cleo_win_from_user_input (0.00s)
        CLI_test.go:27: did not store correct winner got 'Chris' want 'Cleo'
FAIL
```

## Пишем ровно столько кода, чтобы тест прошёл

Чтобы читать ввод из `io.Reader`, возьмём [`bufio.Scanner`](https://golang.org/pkg/bufio/).

> Пакет bufio реализует буферизованный ввод-вывод. Он оборачивает объект io.Reader или io.Writer и создаёт другой объект (Reader или Writer), который тоже реализует этот интерфейс, но добавляет буферизацию и кое-какую помощь при текстовом вводе-выводе.

Обновите код вот так

```go
//CLI.go
type CLI struct {
	playerStore PlayerStore
	in          io.Reader
}

func (cli *CLI) PlayPoker() {
	reader := bufio.NewScanner(cli.in)
	reader.Scan()
	cli.playerStore.RecordWin(extractWinner(reader.Text()))
}

func extractWinner(userInput string) string {
	return strings.Replace(userInput, " wins", "", 1)
}
```

Теперь тесты проходят.

- `Scanner.Scan()` читает до символа новой строки.
- Затем через `Scanner.Text()` получаем `string`, которую прочитал сканер.

Раз у нас есть проходящие тесты, пора подключить всё это в `main`. Помните: всегда стоит как можно быстрее получить полностью интегрированный работающий софт.

Добавьте в `main.go` следующее и запустите. (Возможно, путь ко второй зависимости придётся подправить под ваш компьютер.)

```go
package main

import (
	"fmt"
	"github.com/quii/learn-go-with-tests/command-line/v3"
	"log"
	"os"
)

const dbFileName = "game.db.json"

func main() {
	fmt.Println("Let's play poker")
	fmt.Println("Type {Name} wins to record a win")

	db, err := os.OpenFile(dbFileName, os.O_RDWR|os.O_CREATE, 0666)

	if err != nil {
		log.Fatalf("problem opening %s %v", dbFileName, err)
	}

	store, err := poker.NewFileSystemPlayerStore(db)

	if err != nil {
		log.Fatalf("problem creating file system player store, %v ", err)
	}

	game := poker.CLI{store, os.Stdin}
	game.PlayPoker()
}
```

Вы должны получить ошибку

```
command-line/v3/cmd/cli/main.go:32:25: implicit assignment of unexported field 'playerStore' in poker.CLI literal
command-line/v3/cmd/cli/main.go:32:34: implicit assignment of unexported field 'in' in poker.CLI literal
```

Дело в том, что мы пытаемся присвоить значения полям `playerStore` и `in` в `CLI`. Это неэкспортируемые (приватные) поля. В тестовом коде мы _могли_ так делать, потому что тест лежит в том же пакете, что и `CLI` (`poker`). Но наш `main` находится в пакете `main`, поэтому доступа к ним у него нет.

Вот почему так важно _интегрировать свою работу_. Мы совершенно правильно сделали зависимости `CLI` приватными (не хотим показывать их тем, кто пользуется `CLI`), но не дали пользователям способа его создать.

Можно ли было поймать эту проблему раньше?

### `package mypackage_test`

До сих пор во всех примерах, создавая тестовый файл, мы объявляли его в том же пакете, который тестируем.

Это нормально: в тех редких случаях, когда хочется протестировать что-то внутреннее, у нас есть доступ к неэкспортируемым типам.

Но раз уж мы выступаем за то, чтобы _как правило_ _не_ тестировать внутренности, может ли Go помочь нам придерживаться этого? Что, если тестировать код, имея доступ только к экспортируемым типам (как наш `main`)?

Если в проекте несколько пакетов, я настоятельно рекомендую добавлять к имени тестового пакета суффикс `_test`. Тогда вам будут доступны только публичные типы вашего пакета. Это помогло бы в нашем конкретном случае, а заодно приучает к дисциплине — тестировать только публичный API. Если всё же хочется протестировать внутренности, можно написать отдельный тест в том пакете, который вы тестируете.

В TDD есть поговорка: если ваш код трудно протестировать, то и пользователям, скорее всего, будет трудно с ним интегрироваться. `package foo_test` помогает с этим: он заставляет тестировать код так, будто вы импортируете его, как это будут делать пользователи вашего пакета.

Прежде чем чинить `main`, поменяем пакет нашего теста в `CLI_test.go` на `poker_test`.

Если ваша IDE хорошо настроена, вы вдруг увидите море красного! Если запустить компилятор, получим такие ошибки

```
./CLI_test.go:12:19: undefined: StubPlayerStore
./CLI_test.go:17:3: undefined: assertPlayerWin
./CLI_test.go:22:19: undefined: StubPlayerStore
./CLI_test.go:27:3: undefined: assertPlayerWin
```

Мы наткнулись на новые вопросы о дизайне пакетов. Чтобы тестировать софт, мы написали неэкспортируемые заглушки и хелперы. В `CLI_test` они больше недоступны, потому что объявлены в файлах `_test.go` пакета `poker`.

#### Хотим ли мы сделать заглушки и хелперы «публичными»?

Вопрос субъективный. Можно возразить, что не стоит засорять API пакета кодом, который нужен только для тестов.

В докладе Митчелла Хашимото ["Advanced Testing with Go"](https://speakerdeck.com/mitchellh/advanced-testing-with-go?slide=53) рассказывается, что в HashiCorp как раз советуют так делать: тогда пользователи пакета могут писать тесты, не изобретая велосипед с заглушками. В нашем случае это значит, что тем, кто использует пакет `poker`, не придётся писать собственную заглушку `PlayerStore`, если они захотят работать с нашим кодом.

По личному опыту: я применял этот приём в других общих пакетах, и он оказался крайне полезен — пользователи экономили немало времени при интеграции с нашими пакетами.

Так что создадим файл `testing.go` и положим туда заглушку и хелперы.

```go
// testing.go
package poker

import "testing"

type StubPlayerStore struct {
	scores   map[string]int
	winCalls []string
	league   []Player
}

func (s *StubPlayerStore) GetPlayerScore(name string) int {
	score := s.scores[name]
	return score
}

func (s *StubPlayerStore) RecordWin(name string) {
	s.winCalls = append(s.winCalls, name)
}

func (s *StubPlayerStore) GetLeague() League {
	return s.league
}

func AssertPlayerWin(t testing.TB, store *StubPlayerStore, winner string) {
	t.Helper()

	if len(store.winCalls) != 1 {
		t.Fatalf("got %d calls to RecordWin want %d", len(store.winCalls), 1)
	}

	if store.winCalls[0] != winner {
		t.Errorf("did not store correct winner got %q want %q", store.winCalls[0], winner)
	}
}

// todo for you - the rest of the helpers
```

Если хотите, чтобы хелперы были доступны тем, кто импортирует наш пакет, их нужно сделать публичными (помните: экспорт в Go — это заглавная буква в начале имени).

В тесте `CLI` придётся вызывать код так, будто вы используете его из другого пакета.

```go
//CLI_test.go
func TestCLI(t *testing.T) {

	t.Run("record chris win from user input", func(t *testing.T) {
		in := strings.NewReader("Chris wins\n")
		playerStore := &poker.StubPlayerStore{}

		cli := &poker.CLI{playerStore, in}
		cli.PlayPoker()

		poker.AssertPlayerWin(t, playerStore, "Chris")
	})

	t.Run("record cleo win from user input", func(t *testing.T) {
		in := strings.NewReader("Cleo wins\n")
		playerStore := &poker.StubPlayerStore{}

		cli := &poker.CLI{playerStore, in}
		cli.PlayPoker()

		poker.AssertPlayerWin(t, playerStore, "Cleo")
	})

}
```

Теперь вы увидите те же проблемы, что и в `main`

```
./CLI_test.go:15:26: implicit assignment of unexported field 'playerStore' in poker.CLI literal
./CLI_test.go:15:39: implicit assignment of unexported field 'in' in poker.CLI literal
./CLI_test.go:25:26: implicit assignment of unexported field 'playerStore' in poker.CLI literal
./CLI_test.go:25:39: implicit assignment of unexported field 'in' in poker.CLI literal
```

Проще всего обойти это, написав конструктор, как мы делали для других типов. Заодно изменим `CLI`, чтобы он хранил `bufio.Scanner` вместо ридера: теперь ридер оборачивается автоматически при создании.

```go
//CLI.go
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
```

Благодаря этому можно упростить и отрефакторить код чтения

```go
//CLI.go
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

Перепишите тест на использование конструктора — и тесты снова должны проходить.

Наконец, вернёмся к новому `main.go` и воспользуемся только что написанным конструктором

```go
//cmd/cli/main.go
game := poker.NewCLI(store, os.Stdin)
```

Запустите и введите "Bob wins".

### Рефакторинг

В наших приложениях есть повторяющийся код: оба открывают файл и создают из его содержимого `file_system_store`. Это похоже на небольшую слабость в дизайне пакета, так что стоит добавить в него функцию, которая откроет файл по пути и вернёт `PlayerStore`.

```go
//file_system_store.go
func FileSystemPlayerStoreFromFile(path string) (*FileSystemPlayerStore, func(), error) {
	db, err := os.OpenFile(path, os.O_RDWR|os.O_CREATE, 0666)

	if err != nil {
		return nil, nil, fmt.Errorf("problem opening %s %v", path, err)
	}

	closeFunc := func() {
		db.Close()
	}

	store, err := NewFileSystemPlayerStore(db)

	if err != nil {
		return nil, nil, fmt.Errorf("problem creating file system player store, %v ", err)
	}

	return store, closeFunc, nil
}
```

Теперь перепишите оба приложения так, чтобы они создавали хранилище через эту функцию.

#### Код консольного приложения

```go
// cmd/cli/main.go
package main

import (
	"fmt"
	"github.com/quii/learn-go-with-tests/command-line/v3"
	"log"
	"os"
)

const dbFileName = "game.db.json"

func main() {
	store, close, err := poker.FileSystemPlayerStoreFromFile(dbFileName)

	if err != nil {
		log.Fatal(err)
	}
	defer close()

	fmt.Println("Let's play poker")
	fmt.Println("Type {Name} wins to record a win")
	poker.NewCLI(store, os.Stdin).PlayPoker()
}
```

#### Код веб-сервера

```go
// cmd/webserver/main.go
package main

import (
	"github.com/quii/learn-go-with-tests/command-line/v3"
	"log"
	"net/http"
)

const dbFileName = "game.db.json"

func main() {
	store, close, err := poker.FileSystemPlayerStoreFromFile(dbFileName)

	if err != nil {
		log.Fatal(err)
	}
	defer close()

	server := poker.NewPlayerServer(store)

	if err := http.ListenAndServe(":5000", server); err != nil {
		log.Fatalf("could not listen on port 5000 %v", err)
	}
}
```

Заметьте симметрию: хотя пользовательские интерфейсы разные, настройка почти одинаковая. Похоже, это хорошее подтверждение того, что наш дизайн пока на верном пути.
И ещё заметьте: `FileSystemPlayerStoreFromFile` возвращает функцию закрытия, так что, закончив работу с хранилищем, мы можем закрыть файл, который за ним стоит.

## Подводим итоги

### Структура пакетов

В этой главе мы захотели сделать два приложения и переиспользовать уже написанный доменный код. Для этого пришлось перестроить структуру пакетов, чтобы у каждого `main` была своя папка.

По ходу мы упёрлись в проблемы интеграции из-за неэкспортируемых значений. Это лишний раз показывает, как важно работать маленькими «кусочками» и почаще интегрироваться.

Мы узнали, как `mypackage_test` помогает создать тестовое окружение, в котором ваш код видится так же, как другим пакетам, которые с ним интегрируются. Это помогает ловить проблемы интеграции и видеть, насколько легко (или нет!) работать с вашим кодом.

### Читаем ввод пользователя

Мы увидели, что читать из `os.Stdin` очень просто, потому что он реализует `io.Reader`. С помощью `bufio.Scanner` мы легко читали ввод пользователя построчно.

### Простые абстракции упрощают переиспользование кода

Подключить `PlayerStore` к новому приложению почти ничего не стоило (после того как мы поправили структуру пакетов). И тестировать тоже было очень легко, потому что мы решили открыть доступ и к нашей заглушке.
