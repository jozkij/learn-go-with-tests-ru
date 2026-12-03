# Ввод-вывод и сортировка

**[Весь код этой главы можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/io)**

[В предыдущей главе](json.md) мы продолжили развивать наше приложение и добавили новый эндпоинт `/league`. По пути разобрались, как работать с JSON, встраиванием типов и маршрутизацией.

Нашего продакт-оунера слегка беспокоит, что программа теряет счёт после перезапуска сервера. Всё потому, что наше хранилище живёт в памяти. А ещё она недовольна, что мы не догадались: эндпоинт `/league` должен возвращать игроков, отсортированных по числу побед!

## Код, который у нас уже есть

```go
// server.go
package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"strings"
)

// PlayerStore stores score information about players
type PlayerStore interface {
	GetPlayerScore(name string) int
	RecordWin(name string)
	GetLeague() []Player
}

// Player stores a name with a number of wins
type Player struct {
	Name string
	Wins int
}

// PlayerServer is a HTTP interface for player information
type PlayerServer struct {
	store PlayerStore
	http.Handler
}

const jsonContentType = "application/json"

// NewPlayerServer creates a PlayerServer with routing configured
func NewPlayerServer(store PlayerStore) *PlayerServer {
	p := new(PlayerServer)

	p.store = store

	router := http.NewServeMux()
	router.Handle("/league", http.HandlerFunc(p.leagueHandler))
	router.Handle("/players/", http.HandlerFunc(p.playersHandler))

	p.Handler = router

	return p
}

func (p *PlayerServer) leagueHandler(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("content-type", jsonContentType)
	json.NewEncoder(w).Encode(p.store.GetLeague())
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

func (i *InMemoryPlayerStore) GetLeague() []Player {
	var league []Player
	for name, wins := range i.store {
		league = append(league, Player{name, wins})
	}
	return league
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
	server := NewPlayerServer(NewInMemoryPlayerStore())
	log.Fatal(http.ListenAndServe(":5000", server))
}
```

Соответствующие тесты лежат по ссылке в начале главы.

## Сохраняем данные

Для этого подошли бы десятки баз данных, но мы пойдём очень простым путём. Будем хранить данные приложения в файле в формате JSON.

Так данные легко переносить, а реализовать это относительно просто.

Масштабируется такое решение не особенно хорошо, но для прототипа пока сойдёт. Если обстоятельства изменятся и файл перестанет нас устраивать, его будет легко заменить чем-то другим — спасибо абстракции `PlayerStore`.

Пока оставим `InMemoryPlayerStore`, чтобы интеграционные тесты продолжали проходить, пока мы пишем новое хранилище. Когда убедимся, что новой реализации хватает для прохождения интеграционного теста, подставим её вместо старой, а `InMemoryPlayerStore` удалим.

## Сначала пишем тест

К этому моменту вы уже должны быть знакомы с интерфейсами стандартной библиотеки для чтения данных (`io.Reader`) и записи (`io.Writer`), а также с тем, как тестировать код на их основе без настоящих файлов.

Чтобы довести работу до конца, нам нужно реализовать `PlayerStore`. Значит, пишем тесты для хранилища, которые вызывают нужные методы. Начнём с `GetLeague`.

```go
//file_system_store_test.go
func TestFileSystemStore(t *testing.T) {

	t.Run("league from a reader", func(t *testing.T) {
		database := strings.NewReader(`[
			{"Name": "Cleo", "Wins": 10},
			{"Name": "Chris", "Wins": 33}]`)

		store := FileSystemPlayerStore{database}

		got := store.GetLeague()

		want := []Player{
			{"Cleo", 10},
			{"Chris", 33},
		}

		assertLeague(t, got, want)
	})
}
```

Мы используем `strings.NewReader`, который вернёт нам `Reader` — именно из него `FileSystemPlayerStore` и будет читать данные. В `main` мы откроем файл, а он тоже `Reader`.

## Пробуем запустить тест

```
# github.com/quii/learn-go-with-tests/io/v1
./file_system_store_test.go:15:12: undefined: FileSystemPlayerStore
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Объявим `FileSystemPlayerStore` в новом файле

```go
//file_system_store.go
type FileSystemPlayerStore struct{}
```

Пробуем ещё раз

```
# github.com/quii/learn-go-with-tests/io/v1
./file_system_store_test.go:15:28: too many values in struct initializer
./file_system_store_test.go:17:15: store.GetLeague undefined (type FileSystemPlayerStore has no field or method GetLeague)
```

Компилятор ругается: мы передаём `Reader`, а структура его не ждёт, да и `GetLeague` у неё пока нет.

```go
//file_system_store.go
type FileSystemPlayerStore struct {
	database io.Reader
}

func (f *FileSystemPlayerStore) GetLeague() []Player {
	return nil
}
```

Ещё одна попытка...

```
=== RUN   TestFileSystemStore//league_from_a_reader
    --- FAIL: TestFileSystemStore//league_from_a_reader (0.00s)
        file_system_store_test.go:24: got [] want [{Cleo 10} {Chris 33}]
```

## Пишем ровно столько кода, чтобы тест прошёл

Мы уже читали JSON из ридера

```go
//file_system_store.go
func (f *FileSystemPlayerStore) GetLeague() []Player {
	var league []Player
	json.NewDecoder(f.database).Decode(&league)
	return league
}
```

Тест должен пройти.

## Рефакторинг

Мы это _уже_ делали! Тестовый код сервера тоже декодировал JSON из ответа.

Давайте уберём дублирование и вынесем это в функцию.

Создайте новый файл `league.go` и положите туда вот что.

```go
//league.go
func NewLeague(rdr io.Reader) ([]Player, error) {
	var league []Player
	err := json.NewDecoder(rdr).Decode(&league)
	if err != nil {
		err = fmt.Errorf("problem parsing league, %v", err)
	}

	return league, err
}
```

Вызовем её в нашей реализации и в хелпере `getLeagueFromResponse` в `server_test.go`

```go
//file_system_store.go
func (f *FileSystemPlayerStore) GetLeague() []Player {
	league, _ := NewLeague(f.database)
	return league
}
```

Стратегии обработки ошибок парсинга у нас пока нет, но давайте двигаться дальше.

### Проблемы с перемоткой

В нашей реализации есть изъян. Для начала вспомним, как определён `io.Reader`.

```go
type Reader interface {
	Read(p []byte) (n int, err error)
}
```

Представьте, что ридер читает файл байт за байтом до самого конца. Что будет, если вызвать `Read` второй раз?

Добавьте в конец нашего текущего теста вот это.

```go
//file_system_store_test.go

// read again
got = store.GetLeague()
assertLeague(t, got, want)
```

Мы хотим, чтобы тест проходил, но если его запустить — он упадёт.

Проблема в том, что наш `Reader` дошёл до конца и читать больше нечего. Нужно как-то сказать ему вернуться в начало.

С этим поможет ещё один интерфейс из стандартной библиотеки — [ReadSeeker](https://golang.org/pkg/io/#ReadSeeker).

```go
type ReadSeeker interface {
	Reader
	Seeker
}
```

Помните встраивание? Этот интерфейс состоит из `Reader` и [`Seeker`](https://golang.org/pkg/io/#Seeker)

```go
type Seeker interface {
	Seek(offset int64, whence int) (int64, error)
}
```

Звучит неплохо. Может, пусть `FileSystemPlayerStore` принимает этот интерфейс?

```go
//file_system_store.go
type FileSystemPlayerStore struct {
	database io.ReadSeeker
}

func (f *FileSystemPlayerStore) GetLeague() []Player {
	f.database.Seek(0, io.SeekStart)
	league, _ := NewLeague(f.database)
	return league
}
```

Запускаем тест — теперь он проходит! К нашему счастью, `strings.NewReader` из теста тоже реализует `ReadSeeker`, так что больше ничего менять не пришлось.

Дальше реализуем `GetPlayerScore`.

## Сначала пишем тест

```go
//file_system_store_test.go
t.Run("get player score", func(t *testing.T) {
	database := strings.NewReader(`[
		{"Name": "Cleo", "Wins": 10},
		{"Name": "Chris", "Wins": 33}]`)

	store := FileSystemPlayerStore{database}

	got := store.GetPlayerScore("Chris")

	want := 33

	if got != want {
		t.Errorf("got %d want %d", got, want)
	}
})
```

## Пробуем запустить тест

```
./file_system_store_test.go:38:15: store.GetPlayerScore undefined (type FileSystemPlayerStore has no field or method GetPlayerScore)
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Чтобы тест скомпилировался, добавим метод нашему новому типу.

```go
//file_system_store.go
func (f *FileSystemPlayerStore) GetPlayerScore(name string) int {
	return 0
}
```

Теперь код компилируется, а тест падает

```
=== RUN   TestFileSystemStore/get_player_score
    --- FAIL: TestFileSystemStore//get_player_score (0.00s)
        file_system_store_test.go:43: got 0 want 33
```

## Пишем ровно столько кода, чтобы тест прошёл

Пройдёмся по лиге, найдём игрока и вернём его счёт

```go
//file_system_store.go
func (f *FileSystemPlayerStore) GetPlayerScore(name string) int {

	var wins int

	for _, player := range f.GetLeague() {
		if player.Name == name {
			wins = player.Wins
			break
		}
	}

	return wins
}
```

## Рефакторинг

Вы уже видели десятки рефакторингов хелперов, так что довести это до рабочего состояния предлагаю вам самим

```go
//file_system_store_test.go
t.Run("get player score", func(t *testing.T) {
	database := strings.NewReader(`[
		{"Name": "Cleo", "Wins": 10},
		{"Name": "Chris", "Wins": 33}]`)

	store := FileSystemPlayerStore{database}

	got := store.GetPlayerScore("Chris")
	want := 33
	assertScoreEquals(t, got, want)
})
```

Осталось научиться записывать результаты через `RecordWin`.

## Сначала пишем тест

С записью наш подход довольно недальновиден. Мы не можем (просто так) обновить одну «строку» JSON в файле. Придётся при каждой записи сохранять _целиком_ новое представление нашей базы данных.

Как писать? Обычно мы взяли бы `Writer`, но у нас уже есть `ReadSeeker`. Можно было бы завести две зависимости, но в стандартной библиотеке уже есть подходящий интерфейс — `ReadWriteSeeker`. Он умеет всё, что нам нужно делать с файлом.

Обновим наш тип

```go
//file_system_store.go
type FileSystemPlayerStore struct {
	database io.ReadWriteSeeker
}
```

Проверим, компилируется ли

```
./file_system_store_test.go:15:34: cannot use database (type *strings.Reader) as type io.ReadWriteSeeker in field value:
    *strings.Reader does not implement io.ReadWriteSeeker (missing Write method)
./file_system_store_test.go:36:34: cannot use database (type *strings.Reader) as type io.ReadWriteSeeker in field value:
    *strings.Reader does not implement io.ReadWriteSeeker (missing Write method)
```

Неудивительно, что `strings.Reader` не реализует `ReadWriteSeeker`. Что же делать?

Вариантов два

- Создавать временный файл для каждого теста. `*os.File` реализует `ReadWriteSeeker`. Плюс в том, что тест становится ближе к интеграционному: мы по-настоящему читаем и пишем в файловую систему, а это даёт очень высокую уверенность. Минус — мы предпочитаем юнит-тесты, потому что они быстрее и, как правило, проще. Кроме того, придётся повозиться с созданием временных файлов и следить, чтобы после теста они удалялись.
- Взять стороннюю библиотеку. [Mattetti](https://github.com/mattetti) написал библиотеку [filebuffer](https://github.com/mattetti/filebuffer): она реализует нужный нам интерфейс и не трогает файловую систему.

Не думаю, что тут есть заведомо неправильный ответ. Но если выбрать стороннюю библиотеку, мне придётся объяснять управление зависимостями! Так что возьмём файлы.

Прежде чем добавлять тест, нужно, чтобы скомпилировались остальные тесты: заменим в них `strings.Reader` на `os.File`.

Напишем пару вспомогательных функций: одна создаёт временный файл с данными внутри, другая проверяет счёт

```go
//file_system_store_test.go
func createTempFile(t testing.TB, initialData string) (io.ReadWriteSeeker, func()) {
	t.Helper()

	tmpfile, err := os.CreateTemp("", "db")

	if err != nil {
		t.Fatalf("could not create temp file %v", err)
	}

	tmpfile.Write([]byte(initialData))

	removeFile := func() {
		tmpfile.Close()
		os.Remove(tmpfile.Name())
	}

	return tmpfile, removeFile
}

func assertScoreEquals(t testing.TB, got, want int) {
	t.Helper()
	if got != want {
		t.Errorf("got %d want %d", got, want)
	}
}
```

[CreateTemp](https://pkg.go.dev/os#CreateTemp) создаёт для нас временный файл. Переданное значение `"db"` — это префикс к случайному имени файла, которое она сгенерирует. Так файл точно не столкнётся случайно с другими файлами.

Обратите внимание: мы возвращаем не только `ReadWriteSeeker` (файл), но и функцию. Нам нужно, чтобы файл удалялся после окончания теста. Протаскивать детали работы с файлами в сам тест не хочется: в них легко ошибиться, а читателю они неинтересны. Возвращая функцию `removeFile`, мы прячем все детали в хелпер, а вызывающему коду остаётся только написать `defer removeFile()`.

```go
//file_system_store_test.go
func TestFileSystemStore(t *testing.T) {

	t.Run("league from a reader", func(t *testing.T) {
		database, removeFile := createTempFile(t, `[
			{"Name": "Cleo", "Wins": 10},
			{"Name": "Chris", "Wins": 33}]`)
		defer removeFile()

		store := FileSystemPlayerStore{database}

		got := store.GetLeague()

		want := []Player{
			{"Cleo", 10},
			{"Chris", 33},
		}

		assertLeague(t, got, want)

		// read again
		got = store.GetLeague()
		assertLeague(t, got, want)
	})

	t.Run("get player score", func(t *testing.T) {
		database, removeFile := createTempFile(t, `[
			{"Name": "Cleo", "Wins": 10},
			{"Name": "Chris", "Wins": 33}]`)
		defer removeFile()

		store := FileSystemPlayerStore{database}

		got := store.GetPlayerScore("Chris")
		want := 33
		assertScoreEquals(t, got, want)
	})
}
```

Запустите тесты — они должны проходить! Изменений было немало, но теперь кажется, что определение интерфейса у нас готово и добавлять новые тесты дальше будет совсем просто.

Сделаем первую итерацию записи победы для существующего игрока

```go
//file_system_store_test.go
t.Run("store wins for existing players", func(t *testing.T) {
	database, removeFile := createTempFile(t, `[
		{"Name": "Cleo", "Wins": 10},
		{"Name": "Chris", "Wins": 33}]`)
	defer removeFile()

	store := FileSystemPlayerStore{database}

	store.RecordWin("Chris")

	got := store.GetPlayerScore("Chris")
	want := 34
	assertScoreEquals(t, got, want)
})
```

## Пробуем запустить тест

`./file_system_store_test.go:67:8: store.RecordWin undefined (type FileSystemPlayerStore has no field or method RecordWin)`

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Добавим новый метод

```go
//file_system_store.go
func (f *FileSystemPlayerStore) RecordWin(name string) {

}
```

```
=== RUN   TestFileSystemStore/store_wins_for_existing_players
    --- FAIL: TestFileSystemStore/store_wins_for_existing_players (0.00s)
        file_system_store_test.go:71: got 33 want 34
```

Реализация пустая, поэтому возвращается старый счёт.

## Пишем ровно столько кода, чтобы тест прошёл

```go
//file_system_store.go
func (f *FileSystemPlayerStore) RecordWin(name string) {
	league := f.GetLeague()

	for i, player := range league {
		if player.Name == name {
			league[i].Wins++
		}
	}

	f.database.Seek(0, io.SeekStart)
	json.NewEncoder(f.database).Encode(league)
}
```

Возможно, вы спросите, почему я пишу `league[i].Wins++`, а не `player.Wins++`.

Когда вы проходите по слайсу через `range`, вы получаете текущий индекс (у нас это `i`) и _копию_ элемента по этому индексу. Если поменять поле `Wins` у копии, слайс `league`, по которому мы итерируемся, никак не изменится. Поэтому нужно обратиться к самому значению через `league[i]` и менять уже его.

Запустите тесты — теперь они должны проходить.

## Рефакторинг

И в `GetPlayerScore`, и в `RecordWin` мы перебираем `[]Player`, чтобы найти игрока по имени.

Можно было бы вынести этот общий код во внутренности `FileSystemStore`, но мне кажется, что он пригодится и в другом месте и его стоит поднять в новый тип. До сих пор «лига» у нас всегда была просто `[]Player`, но мы можем создать новый тип `League`. Другим разработчикам так будет проще разобраться в коде, а ещё к этому типу можно прикрепить полезные методы.

Добавьте в `league.go` следующее

```go
//league.go
type League []Player

func (l League) Find(name string) *Player {
	for i, p := range l {
		if p.Name == name {
			return &l[i]
		}
	}
	return nil
}
```

Теперь любой, у кого есть `League`, легко найдёт нужного игрока.

Пусть интерфейс `PlayerStore` возвращает `League` вместо `[]Player`. Запустите тесты ещё раз — получите ошибку компиляции, потому что мы поменяли интерфейс. Но починить её очень просто: замените возвращаемый тип `[]Player` на `League`.

Это позволяет упростить наши методы в `file_system_store`.

```go
//file_system_store.go
func (f *FileSystemPlayerStore) GetPlayerScore(name string) int {

	player := f.GetLeague().Find(name)

	if player != nil {
		return player.Wins
	}

	return 0
}

func (f *FileSystemPlayerStore) RecordWin(name string) {
	league := f.GetLeague()
	player := league.Find(name)

	if player != nil {
		player.Wins++
	}

	f.database.Seek(0, io.SeekStart)
	json.NewEncoder(f.database).Encode(league)
}
```

Выглядит гораздо лучше. И уже видно, какую ещё полезную функциональность вокруг `League` можно будет вынести при рефакторинге.

Теперь нужно обработать сценарий, когда побеждает новый игрок.

## Сначала пишем тест

```go
//file_system_store_test.go
t.Run("store wins for new players", func(t *testing.T) {
	database, removeFile := createTempFile(t, `[
		{"Name": "Cleo", "Wins": 10},
		{"Name": "Chris", "Wins": 33}]`)
	defer removeFile()

	store := FileSystemPlayerStore{database}

	store.RecordWin("Pepper")

	got := store.GetPlayerScore("Pepper")
	want := 1
	assertScoreEquals(t, got, want)
})
```

## Пробуем запустить тест

```
=== RUN   TestFileSystemStore/store_wins_for_new_players#01
    --- FAIL: TestFileSystemStore/store_wins_for_new_players#01 (0.00s)
        file_system_store_test.go:86: got 0 want 1
```

## Пишем ровно столько кода, чтобы тест прошёл

Нужно лишь обработать случай, когда `Find` возвращает `nil`, потому что игрок не найден.

```go
//file_system_store.go
func (f *FileSystemPlayerStore) RecordWin(name string) {
	league := f.GetLeague()
	player := league.Find(name)

	if player != nil {
		player.Wins++
	} else {
		league = append(league, Player{name, 1})
	}

	f.database.Seek(0, io.SeekStart)
	json.NewEncoder(f.database).Encode(league)
}
```

Основной сценарий выглядит нормально, так что можно попробовать подключить новый `Store` в интеграционном тесте. Это даст нам больше уверенности, что программа работает, и тогда можно будет удалить ненужный теперь `InMemoryPlayerStore`.

В `TestRecordingWinsAndRetrievingThem` замените старое хранилище.

```go
//server_integration_test.go
database, removeFile := createTempFile(t, "")
defer removeFile()
store := &FileSystemPlayerStore{database}
```

Запустите тест — он должен пройти, и теперь можно удалить `InMemoryPlayerStore`. В `main.go` появятся ошибки компиляции, и это хороший повод начать использовать новое хранилище в «настоящем» коде.

```go
// main.go
package main

import (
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

	store := &FileSystemPlayerStore{db}
	server := NewPlayerServer(store)

	if err := http.ListenAndServe(":5000", server); err != nil {
		log.Fatalf("could not listen on port 5000 %v", err)
	}
}
```

- Мы создаём файл для нашей базы данных.
- Второй аргумент `os.OpenFile` задаёт режим открытия файла. У нас `O_RDWR` означает, что мы хотим читать и писать, _а_ `os.O_CREATE` — создать файл, если его нет.
- Третий аргумент задаёт права доступа к файлу: в нашем случае читать и писать его могут все пользователи. [(Подробнее — на superuser.com)](https://superuser.com/questions/295591/what-is-the-meaning-of-chmod-666).

Теперь программа сохраняет данные в файле между перезапусками, ура!

## Ещё рефакторинг и вопросы производительности

Каждый раз, когда кто-то вызывает `GetLeague()` или `GetPlayerScore()`, мы читаем весь файл и разбираем JSON. Это лишнее: `FileSystemStore` целиком отвечает за состояние лиги, поэтому читать файл нужно только при старте программы, а обновлять — только когда меняются данные.

Можно написать конструктор, который возьмёт на себя часть инициализации и сохранит лигу в поле `FileSystemStore`, чтобы при чтении брать её оттуда.

```go
//file_system_store.go
type FileSystemPlayerStore struct {
	database io.ReadWriteSeeker
	league   League
}

func NewFileSystemPlayerStore(database io.ReadWriteSeeker) *FileSystemPlayerStore {
	database.Seek(0, io.SeekStart)
	league, _ := NewLeague(database)
	return &FileSystemPlayerStore{
		database: database,
		league:   league,
	}
}
```

Так мы читаем с диска всего один раз. Теперь все прежние обращения за лигой к диску можно заменить на `f.league`.

```go
//file_system_store.go
func (f *FileSystemPlayerStore) GetLeague() League {
	return f.league
}

func (f *FileSystemPlayerStore) GetPlayerScore(name string) int {

	player := f.league.Find(name)

	if player != nil {
		return player.Wins
	}

	return 0
}

func (f *FileSystemPlayerStore) RecordWin(name string) {
	player := f.league.Find(name)

	if player != nil {
		player.Wins++
	} else {
		f.league = append(f.league, Player{name, 1})
	}

	f.database.Seek(0, io.SeekStart)
	json.NewEncoder(f.database).Encode(f.league)
}
```

Если запустить тесты, они пожалуются на инициализацию `FileSystemPlayerStore` — просто почините их, вызвав наш новый конструктор.

### Ещё одна проблема

В том, как мы работаем с файлами, есть ещё одна наивность, которая в будущем _может_ обернуться очень неприятным багом.

В `RecordWin` мы делаем `Seek` к началу файла и записываем новые данные. А что, если новые данные окажутся короче тех, что были там раньше?

Сейчас это невозможно. Мы никогда не редактируем и не удаляем результаты, так что данных может только прибавляться. Но оставлять код в таком виде было бы безответственно: вполне может появиться сценарий с удалением.

Только как это протестировать? Сначала нужно отрефакторить код и отделить то, _какие данные мы пишем, от того, как мы их пишем_. Тогда это можно будет проверить отдельно и убедиться, что всё работает как надо.

Заведём новый тип, который инкапсулирует поведение «при записи начинаем с начала». Я назову его `Tape`. Создайте новый файл с таким содержимым:

```go
// tape.go
package main

import "io"

type tape struct {
	file io.ReadWriteSeeker
}

func (t *tape) Write(p []byte) (n int, err error) {
	t.file.Seek(0, io.SeekStart)
	return t.file.Write(p)
}
```

Заметьте, что теперь мы реализуем только `Write`, потому что он берёт на себя `Seek`. Значит, `FileSystemStore` может хранить просто ссылку на `Writer`.

```go
//file_system_store.go
type FileSystemPlayerStore struct {
	database io.Writer
	league   League
}
```

Обновим конструктор, чтобы он использовал `Tape`

```go
//file_system_store.go
func NewFileSystemPlayerStore(database io.ReadWriteSeeker) *FileSystemPlayerStore {
	database.Seek(0, io.SeekStart)
	league, _ := NewLeague(database)

	return &FileSystemPlayerStore{
		database: &tape{database},
		league:   league,
	}
}
```

Наконец, получаем ту самую награду, ради которой всё затевалось: убираем вызов `Seek` из `RecordWin`. Да, на первый взгляд немного, но зато при любой другой записи мы можем рассчитывать, что `Write` поведёт себя как нужно. К тому же теперь потенциально проблемный код можно протестировать отдельно и исправить.

Напишем тест, в котором заменяем всё содержимое файла чем-то короче исходного.

## Сначала пишем тест

Тест создаст файл с каким-то содержимым, запишет в него через `tape` и снова прочитает всё целиком, чтобы посмотреть, что в файле. В `tape_test.go`:

```go
//tape_test.go
func TestTape_Write(t *testing.T) {
	file, clean := createTempFile(t, "12345")
	defer clean()

	tape := &tape{file}

	tape.Write([]byte("abc"))

	file.Seek(0, io.SeekStart)
	newFileContents, _ := io.ReadAll(file)

	got := string(newFileContents)
	want := "abc"

	if got != want {
		t.Errorf("got %q want %q", got, want)
	}
}
```

## Пробуем запустить тест

```
=== RUN   TestTape_Write
--- FAIL: TestTape_Write (0.00s)
    tape_test.go:23: got 'abc45' want 'abc'
```

Как мы и думали! Нужные данные записались, но хвост исходных данных остался на месте.

## Пишем ровно столько кода, чтобы тест прошёл

У `os.File` есть функция truncate, которая позволяет фактически очистить файл. Достаточно её вызвать — и мы получим то, что нужно.

Поменяйте `tape` вот так:

```go
//tape.go
type tape struct {
	file *os.File
}

func (t *tape) Write(p []byte) (n int, err error) {
	t.file.Truncate(0)
	t.file.Seek(0, io.SeekStart)
	return t.file.Write(p)
}
```

Компилятор упадёт в нескольких местах, где мы ожидаем `io.ReadWriteSeeker`, а передаём `*os.File`. К этому моменту вы и сами справитесь с такими ошибками, а если застрянете — загляните в исходный код.

Когда закончите рефакторинг, тест `TestTape_Write` должен проходить!

### Ещё один небольшой рефакторинг

В `RecordWin` есть строка `json.NewEncoder(f.database).Encode(f.league)`.

Создавать новый энкодер при каждой записи незачем: можно один раз инициализировать его в конструкторе и дальше пользоваться им.

Сохраним ссылку на `Encoder` в нашем типе и инициализируем её в конструкторе:

```go
//file_system_store.go
type FileSystemPlayerStore struct {
	database *json.Encoder
	league   League
}

func NewFileSystemPlayerStore(file *os.File) *FileSystemPlayerStore {
	file.Seek(0, io.SeekStart)
	league, _ := NewLeague(file)

	return &FileSystemPlayerStore{
		database: json.NewEncoder(&tape{file}),
		league:   league,
	}
}
```

`tape.Write` переходит к началу файла при _каждом_ вызове, поэтому стоит остановиться и убедиться, что такая связка действительно безопасна. Если бы `Encode` вызывал `Write` несколько раз за один вызов, каждая следующая запись возвращалась бы к началу и затирала предыдущую — и результат был бы испорчен. Но этого не происходит: `Encoder.Encode` всегда сначала сериализует всё значение в память и отдаёт его нижележащему `Writer` одним вызовом `Write`. Так что `tape` переходит к началу ровно один раз за `Encode` — и это именно то поведение «всегда перезаписываем с начала», которое нам нужно.

Используем его в `RecordWin`.

```go
func (f *FileSystemPlayerStore) RecordWin(name string) {
	player := f.league.Find(name)

	if player != nil {
		player.Wins++
	} else {
		f.league = append(f.league, Player{name, 1})
	}

	f.database.Encode(f.league)
}
```

## Мы что, только что нарушили правила? Тестируем приватное? Без интерфейсов?

### О тестировании приватных типов

Действительно, _как правило_ лучше не тестировать приватные вещи: иначе тесты бывают слишком сильно привязаны к реализации, а это мешает рефакторингу в будущем.

Но нельзя забывать, что тесты должны давать нам _уверенность_.

Мы не были уверены, что наша реализация заработает, если добавить какое-нибудь редактирование или удаление. Оставлять код в таком виде не хотелось — особенно если над ним работает больше одного человека и кто-то может не знать о недостатках нашего первоначального подхода.

И наконец, это всего один тест! Если решим поменять устройство кода, удалить его будет совсем не катастрофой. Зато мы как минимум зафиксировали требование для тех, кто будет сопровождать код после нас.

### Интерфейсы

Мы начали с `io.Reader`, потому что так проще всего было покрыть юнит-тестами новый `PlayerStore`. По ходу разработки мы перешли на `io.ReadWriter`, а потом на `io.ReadWriteSeeker`. И выяснили, что в стандартной библиотеке его, кроме `*os.File`, толком ничего не реализует. Можно было написать свою реализацию или взять готовую с открытым исходным кодом, но прагматичнее показалось просто создавать временные файлы для тестов.

Под конец нам понадобился `Truncate`, который тоже есть у `*os.File`. Можно было бы создать собственный интерфейс под эти требования.

```go
type ReadWriteSeekTruncate interface {
	io.ReadWriteSeeker
	Truncate(size int64) error
}
```

Но что он нам на самом деле даёт? Помните: мы _не мокаем_, и нереалистично, чтобы хранилище на **файловой системе** принимало что-то кроме `*os.File`. Так что полиморфизм, который дают интерфейсы, нам здесь не нужен.

Не бойтесь перекраивать типы и экспериментировать, как мы сделали здесь. Главное преимущество статически типизированного языка в том, что компилятор поможет вам при каждом изменении.

## Обработка ошибок

Прежде чем браться за сортировку, стоит убедиться, что нынешний код нас устраивает, и разобраться с накопившимся техническим долгом. Важный принцип — как можно быстрее получить работающий софт (не задерживаться в красном состоянии), но это не значит, что ошибки можно игнорировать!

Вернёмся к `file_system_store.go`: в конструкторе у нас есть `league, _ := NewLeague(file)`.

`NewLeague` может вернуть ошибку, если не сможет разобрать лигу из переданного `*os.File`.

Тогда было прагматично её проигнорировать: у нас и так были падающие тесты. Возьмись мы за неё одновременно с ними — пришлось бы жонглировать двумя задачами сразу.

Научим конструктор возвращать ошибку.

```go
//file_system_store.go
func NewFileSystemPlayerStore(file *os.File) (*FileSystemPlayerStore, error) {
	file.Seek(0, io.SeekStart)
	league, err := NewLeague(file)

	if err != nil {
		return nil, fmt.Errorf("problem loading player store from file %s, %v", file.Name(), err)
	}

	return &FileSystemPlayerStore{
		database: json.NewEncoder(&tape{file}),
		league:   league,
	}, nil
}
```

Помните: очень важно писать полезные сообщения об ошибках (как и в тестах). В интернете шутят, что большая часть кода на Go выглядит так:

```go
if err != nil {
	return err
}
```

**Это на 100% неидиоматично.** Если добавлять в сообщения об ошибках контекст (то есть что вы делали, когда возникла ошибка), сопровождать софт станет гораздо проще.

Если попробовать скомпилировать, получим несколько ошибок.

```
./main.go:18:35: multiple-value NewFileSystemPlayerStore() in single-value context
./file_system_store_test.go:35:36: multiple-value NewFileSystemPlayerStore() in single-value context
./file_system_store_test.go:57:36: multiple-value NewFileSystemPlayerStore() in single-value context
./file_system_store_test.go:70:36: multiple-value NewFileSystemPlayerStore() in single-value context
./file_system_store_test.go:85:36: multiple-value NewFileSystemPlayerStore() in single-value context
./server_integration_test.go:12:35: multiple-value NewFileSystemPlayerStore() in single-value context
```

В main мы хотим завершить программу и вывести ошибку.

```go
//main.go
store, err := NewFileSystemPlayerStore(db)

if err != nil {
	log.Fatalf("problem creating file system player store, %v ", err)
}
```

В тестах нужно проверить, что ошибки нет. Для этого можно написать хелпер.

```go
//file_system_store_test.go
func assertNoError(t testing.TB, err error) {
	t.Helper()
	if err != nil {
		t.Fatalf("didn't expect an error but got one, %v", err)
	}
}
```

Разберитесь с остальными ошибками компиляции с помощью этого хелпера. В итоге у вас должен остаться падающий тест:

```
=== RUN   TestRecordingWinsAndRetrievingThem
--- FAIL: TestRecordingWinsAndRetrievingThem (0.00s)
    server_integration_test.go:14: didn't expect an error but got one, problem loading player store from file /var/folders/nj/r_ccbj5d7flds0sf63yy4vb80000gn/T/db841037437, problem parsing league, EOF
```

Мы не можем разобрать лигу, потому что файл пустой. Раньше ошибок не было, потому что мы их попросту игнорировали.

Починим наш большой интеграционный тест, положив в файл валидный JSON:

```go
//server_integration_test.go
func TestRecordingWinsAndRetrievingThem(t *testing.T) {
	database, removeFile := createTempFile(t, `[]`)
	//etc...
}
```

Теперь, когда все тесты проходят, нужно обработать случай пустого файла.

## Сначала пишем тест

```go
//file_system_store_test.go
t.Run("works with an empty file", func(t *testing.T) {
	database, removeFile := createTempFile(t, "")
	defer removeFile()

	_, err := NewFileSystemPlayerStore(database)

	assertNoError(t, err)
})
```

## Пробуем запустить тест

```
=== RUN   TestFileSystemStore/works_with_an_empty_file
    --- FAIL: TestFileSystemStore/works_with_an_empty_file (0.00s)
        file_system_store_test.go:108: didn't expect an error but got one, problem loading player store from file /var/folders/nj/r_ccbj5d7flds0sf63yy4vb80000gn/T/db019548018, problem parsing league, EOF
```

## Пишем ровно столько кода, чтобы тест прошёл

Поменяем конструктор вот так

```go
//file_system_store.go
func NewFileSystemPlayerStore(file *os.File) (*FileSystemPlayerStore, error) {

	file.Seek(0, io.SeekStart)

	info, err := file.Stat()

	if err != nil {
		return nil, fmt.Errorf("problem getting file info from file %s, %v", file.Name(), err)
	}

	if info.Size() == 0 {
		file.Write([]byte("[]"))
		file.Seek(0, io.SeekStart)
	}

	league, err := NewLeague(file)

	if err != nil {
		return nil, fmt.Errorf("problem loading player store from file %s, %v", file.Name(), err)
	}

	return &FileSystemPlayerStore{
		database: json.NewEncoder(&tape{file}),
		league:   league,
	}, nil
}
```

`file.Stat` возвращает сведения о файле, в том числе его размер. Если файл пустой, мы записываем в него (`Write`) пустой JSON-массив и делаем `Seek` обратно в начало — всё готово для остального кода.

## Рефакторинг

Конструктор стал немного запутанным, так что вынесем код инициализации в отдельную функцию:

```go
//file_system_store.go
func initialisePlayerDBFile(file *os.File) error {
	file.Seek(0, io.SeekStart)

	info, err := file.Stat()

	if err != nil {
		return fmt.Errorf("problem getting file info from file %s, %v", file.Name(), err)
	}

	if info.Size() == 0 {
		file.Write([]byte("[]"))
		file.Seek(0, io.SeekStart)
	}

	return nil
}
```

```go
//file_system_store.go
func NewFileSystemPlayerStore(file *os.File) (*FileSystemPlayerStore, error) {

	err := initialisePlayerDBFile(file)

	if err != nil {
		return nil, fmt.Errorf("problem initialising player db file, %v", err)
	}

	league, err := NewLeague(file)

	if err != nil {
		return nil, fmt.Errorf("problem loading player store from file %s, %v", file.Name(), err)
	}

	return &FileSystemPlayerStore{
		database: json.NewEncoder(&tape{file}),
		league:   league,
	}, nil
}
```

## Сортировка

Наш продакт-оунер хочет, чтобы `/league` возвращал игроков, отсортированных по счёту — от большего к меньшему.

Главное, что тут нужно решить, — в каком месте программы это делать. Будь у нас «настоящая» база данных, мы бы использовали что-нибудь вроде `ORDER BY`, и сортировка была бы очень быстрой. Поэтому кажется, что отвечать за неё должны реализации `PlayerStore`.

## Сначала пишем тест

Можно обновить проверку в первом тесте `TestFileSystemStore`:

```go
//file_system_store_test.go
t.Run("league sorted", func(t *testing.T) {
	database, removeFile := createTempFile(t, `[
		{"Name": "Cleo", "Wins": 10},
		{"Name": "Chris", "Wins": 33}]`)
	defer removeFile()

	store, err := NewFileSystemPlayerStore(database)

	assertNoError(t, err)

	got := store.GetLeague()

	want := League{
		{"Chris", 33},
		{"Cleo", 10},
	}

	assertLeague(t, got, want)

	// read again
	got = store.GetLeague()
	assertLeague(t, got, want)
})
```

JSON на входе идёт в неправильном порядке, а наш `want` проверит, что вызывающий код получит игроков в правильном.

## Пробуем запустить тест

```
=== RUN   TestFileSystemStore/league_from_a_reader,_sorted
    --- FAIL: TestFileSystemStore/league_from_a_reader,_sorted (0.00s)
        file_system_store_test.go:46: got [{Cleo 10} {Chris 33}] want [{Chris 33} {Cleo 10}]
        file_system_store_test.go:51: got [{Cleo 10} {Chris 33}] want [{Chris 33} {Cleo 10}]
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
func (f *FileSystemPlayerStore) GetLeague() League {
	sort.Slice(f.league, func(i, j int) bool {
		return f.league[i].Wins > f.league[j].Wins
	})
	return f.league
}
```

[`sort.Slice`](https://golang.org/pkg/sort/#Slice)

> Slice сортирует переданный слайс с помощью переданной функции less.

Проще простого!

## Подводим итоги

### Что мы изучили

- Интерфейс `Seeker` и его связь с `Reader` и `Writer`.
- Работу с файлами.
- Удобный хелпер для тестов с файлами, который прячет всю возню.
- `sort.Slice` для сортировки слайсов.
- Как компилятор помогает безопасно вносить структурные изменения в приложение.

### Нарушаем правила

- Большинство правил в разработке софта — на самом деле не правила, а лучшие практики, которые работают в 80% случаев.
- Мы нашли ситуацию, в которой одно из наших прежних «правил» — не тестировать внутренние функции — нам не помогало, и нарушили его.
- Нарушая правила, важно понимать, на какой компромисс вы идёте. Нас он устроил: это всего один тест, а проверить этот сценарий иначе было бы очень сложно.
- Чтобы нарушать правила, **их сначала нужно понять**. Это как учиться играть на гитаре: неважно, насколько творческим человеком вы себя считаете, основы нужно понимать и отрабатывать.

### Что умеет наш софт

- У нас есть HTTP API, через который можно создавать игроков и увеличивать их счёт.
- Мы умеем возвращать лигу со счётом всех игроков в виде JSON.
- Данные сохраняются в JSON-файл.
