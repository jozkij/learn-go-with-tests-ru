# Чтение файлов

* [**Весь код этой главы можно найти здесь**](https://github.com/quii/learn-go-with-tests/tree/main/reading-files)
* [А здесь — видео, где я решаю эту задачу и отвечаю на вопросы на стриме в Twitch](https://www.youtube.com/watch?v=nXts4dEJnkU)

В этой главе мы научимся читать файлы, доставать из них данные и делать с ними что-нибудь полезное.

Представьте, что вы с другом пишете движок для блога. Задумка такая: автор пишет посты в markdown, а в начале файла указывает метаданные. При запуске веб-сервер читает папку и создаёт из файлов набор `Post`, а отдельная функция `NewHandler` берёт эти `Post` как источник данных для сервера блога.

Нас попросили написать пакет, который превращает папку с файлами постов в коллекцию `Post`.

### Пример данных

hello world.md

```markdown
Title: Hello, TDD world!
Description: First post on our wonderful blog
Tags: tdd, go
---
Hello world!

The body of posts starts after the `---`
```

### Что хотим получить

```go
type Post struct {
	Title, Description, Body string
	Tags                     []string
}
```

## Итеративная разработка через тестирование

Будем двигаться итеративно: каждый раз делаем простой и безопасный шаг к цели.

Для этого работу придётся разбить на части. Но тут важно не угодить в ловушку подхода [«снизу вверх»](https://en.wikipedia.org/wiki/Top-down_and_bottom-up_design).

Не стоит доверять своему разыгравшемуся воображению в самом начале работы. Велик соблазн сочинить какую-нибудь абстракцию вроде `BlogPostFileParser`, правильность которой проверится, только когда мы соберём всё вместе.

Это _не_ итеративный подход. Он лишает нас коротких циклов обратной связи, ради которых TDD и затевается.

Как говорит Кент Бек:

> Оптимизм — профессиональная болезнь программистов. Обратная связь — лекарство от неё.

Вместо этого нужно как можно быстрее прийти к чему-то, что приносит пользователю _настоящую_ пользу (это часто называют «счастливым путём»). Когда небольшой кусочек пользы уже работает от начала до конца, дальше дописывать остальные требования обычно несложно.

## Думаем, какой тест мы хотим видеть

Напомним себе, с каким настроем и с какими целями мы начинаем:

* **Пишем тот тест, который хотим видеть**. Думаем, как нам хотелось бы пользоваться будущим кодом, если смотреть глазами его потребителя.
* Сосредотачиваемся на том, _что_ и _зачем_, и не отвлекаемся на _как_.

Нашему пакету нужна функция, которой можно указать на папку и получить обратно посты.

```go
var posts []blogposts.Post
posts = blogposts.NewPostsFromFS("some-folder")
```

Чтобы написать на это тест, понадобится какая-нибудь тестовая папка с примерами постов. _Ничего ужасного в этом нет_, но придётся пойти на некоторые компромиссы:

* для каждого теста, возможно, придётся создавать новые файлы, чтобы проверить конкретное поведение
* некоторое поведение будет сложно протестировать — например, ошибку при загрузке файлов
* тесты будут работать чуть медленнее, потому что им придётся ходить в файловую систему

Кроме того, мы без всякой нужды привязываемся к конкретной реализации файловой системы.

### Абстракции файловой системы в Go 1.16

В Go 1.16 появилась абстракция файловой системы — пакет [io/fs](https://golang.org/pkg/io/fs/).

> Пакет fs определяет базовые интерфейсы файловой системы. Файловую систему может предоставлять операционная система хоста, а могут и другие пакеты.

Так мы ослабляем связанность с конкретной файловой системой и сможем подставлять разные реализации — смотря что нужно.

> [Со стороны тех, кто реализует интерфейс: новый тип embed.FS реализует fs.FS, как и zip.Reader. Новая функция os.DirFS даёт реализацию fs.FS поверх дерева файлов операционной системы.](https://golang.org/doc/go1.16#fs)

Если мы примем этот интерфейс, у пользователей нашего пакета сразу будет несколько готовых вариантов прямо из стандартной библиотеки. Умение опираться на интерфейсы из стандартной библиотеки Go (например, `io.fs`, [`io.Reader`](https://golang.org/pkg/io/#Reader), [`io.Writer`](https://golang.org/pkg/io/#Writer)) — ключ к пакетам со слабой связанностью. Такие пакеты потом можно использовать там, где вы и не предполагали, и потребителям не придётся ничего городить.

Скажем, вдруг наш потребитель захочет встроить посты прямо в бинарник Go, а не хранить их файлами в «настоящей» файловой системе? Как бы то ни было, _нашему коду это неважно_.

Для тестов пакет [testing/fstest](https://golang.org/pkg/testing/fstest/) даёт нам готовую реализацию [io/FS](https://golang.org/pkg/io/fs/#FS) — примерно как знакомые нам инструменты из [net/http/httptest](https://golang.org/pkg/net/http/httptest/).

С учётом всего этого такой вариант кажется удачнее:

```go
var posts []blogposts.Post
posts = blogposts.NewPostsFromFS(someFS)
```

## Сначала пишем тест

Объём работы стоит держать как можно меньше, но полезным. Если мы докажем, что умеем читать все файлы в папке, — это хорошее начало. Так у нас появится уверенность в том, что мы пишем. Проверим, что в возвращённом `[]Post` столько же элементов, сколько файлов в нашей фейковой файловой системе.

Создайте для этой главы новый проект.

* `mkdir blogposts`
* `cd blogposts`
* `go mod init github.com/{your-name}/blogposts`
* `touch blogposts_test.go`

```go
package blogposts_test

import (
	"testing"
	"testing/fstest"
)

func TestNewBlogPosts(t *testing.T) {
	fs := fstest.MapFS{
		"hello world.md":  {Data: []byte("hi")},
		"hello-world2.md": {Data: []byte("hola")},
	}

	posts := blogposts.NewPostsFromFS(fs)

	if len(posts) != len(fs) {
		t.Errorf("got %d posts, wanted %d posts", len(posts), len(fs))
	}
}
```

Заметьте, что тест лежит в пакете `blogposts_test`. Напомню: когда TDD делается как следует, мы идём _от потребителя_. Внутренние детали тестировать не хочется, потому что _потребителям_ до них нет дела. Добавив `_test` к имени пакета, мы получаем доступ только к экспортированным членам пакета — в точности как настоящий пользователь.

Мы импортировали [`testing/fstest`](https://golang.org/pkg/testing/fstest/), а с ним и тип [`fstest.MapFS`](https://golang.org/pkg/testing/fstest/#MapFS). Именно `fstest.MapFS` мы и передадим в наш пакет в качестве фейковой файловой системы.

> MapFS — простая файловая система в памяти для использования в тестах. Это мапа, где ключи — пути (аргументы Open), а значения — информация о файлах или каталогах, которые эти пути обозначают.

Кажется, это проще, чем поддерживать папку с тестовыми файлами, да и работает быстрее.

Итак, мы зафиксировали, как нашим API пользуется потребитель, и проверили, что он создаёт правильное число постов.

## Пробуем запустить тест

```
./blogpost_test.go:15:12: undefined: blogposts
```

## Пишем минимум кода, чтобы тест запустился, и _смотрим, как он падает_

Пакета ещё нет. Создайте файл `blogposts.go` и напишите в нём `package blogposts`. Потом этот пакет нужно импортировать в тесты. У меня импорты теперь выглядят так:

```go
import (
	blogposts "github.com/quii/learn-go-with-tests/reading-files"
	"testing"
	"testing/fstest"
)
```

Теперь тесты не скомпилируются: в новом пакете нет функции `NewPostsFromFS`, которая возвращала бы какую-нибудь коллекцию.

```
./blogpost_test.go:16:12: undefined: blogposts.NewPostsFromFS
```

Компилятор вынуждает нас набросать каркас функции, чтобы тест запустился. Не усложняйте код на этом этапе: мы просто хотим получить работающий тест и убедиться, что он падает так, как мы ожидаем. Если пропустить этот шаг, можно проскочить мимо собственных допущений и написать бесполезный тест.

```go
package blogposts

import "testing/fstest"

type Post struct {
}

func NewPostsFromFS(fileSystem fstest.MapFS) []Post {
	return nil
}
```

Теперь тест падает как надо

```
=== RUN   TestNewBlogPosts
    blogposts_test.go:48: got 0 posts, wanted 2 posts
```

## Пишем ровно столько кода, чтобы тест прошёл

Чтобы тест прошёл, можно было бы просто [захардкодить ответ](https://deniseyu.github.io/leveling-up-tdd/) — Дениз Ю называет это sliming:

```go
func NewPostsFromFS(fileSystem fstest.MapFS) []Post {
	return []Post{{}, {}}
}
```

Но, как писала Дениз Ю:

> Sliming помогает дать объекту «скелет». Спроектировать интерфейс и реализовать логику — две разные задачи, и если с умом подставлять в тестах захардкоженные ответы, можно заниматься ими по очереди.

Структура у нас уже есть. Так что же делать вместо этого?

Раз мы урезали объём задачи, нужно всего лишь прочитать папку и создать по посту на каждый найденный файл. Открывать и разбирать файлы пока не надо.

```go
func NewPostsFromFS(fileSystem fstest.MapFS) []Post {
	dir, _ := fs.ReadDir(fileSystem, ".")
	var posts []Post
	for range dir {
		posts = append(posts, Post{})
	}
	return posts
}
```

[`fs.ReadDir`](https://golang.org/pkg/io/fs/#ReadDir) читает каталог внутри переданной `fs.FS` и возвращает [`[]DirEntry`](https://golang.org/pkg/io/fs/#DirEntry).

Наша идеальная картина мира уже дала трещину: ошибки-то случаются. Но помните: сейчас наша цель — _чтобы тест прошёл_, а не менять дизайн. Так что пока ошибку проигнорируем.

Остальной код простой: перебираем записи, создаём на каждую `Post` и возвращаем слайс.

## Рефакторинг

Тесты проходят, но использовать новый пакет за пределами этого контекста нельзя: он привязан к конкретной реализации `fstest.MapFS`. А так быть не обязано. Пусть `NewPostsFromFS` принимает интерфейс из стандартной библиотеки.

```go
func NewPostsFromFS(fileSystem fs.FS) []Post {
	dir, _ := fs.ReadDir(fileSystem, ".")
	var posts []Post
	for range dir {
		posts = append(posts, Post{})
	}
	return posts
}
```

Перезапустите тесты — всё должно работать.

### Обработка ошибок

Раньше, пока мы налаживали «счастливый путь», обработку ошибок мы отложили. Прежде чем развивать функциональность дальше, признаем: при работе с файлами ошибки случаются. Проблемы бывают не только при чтении каталога, но и при открытии отдельных файлов. Давайте изменим API (конечно, начиная с тестов), чтобы он мог вернуть `error`.

```go
func TestNewBlogPosts(t *testing.T) {
	fs := fstest.MapFS{
		"hello world.md":  {Data: []byte("hi")},
		"hello-world2.md": {Data: []byte("hola")},
	}

	posts, err := blogposts.NewPostsFromFS(fs)

	if err != nil {
		t.Fatal(err)
	}

	if len(posts) != len(fs) {
		t.Errorf("got %d posts, wanted %d posts", len(posts), len(fs))
	}
}
```

Запустите тест: он пожалуется на неправильное число возвращаемых значений. Исправить код несложно.

```go
func NewPostsFromFS(fileSystem fs.FS) ([]Post, error) {
	dir, err := fs.ReadDir(fileSystem, ".")
	if err != nil {
		return nil, err
	}
	var posts []Post
	for range dir {
		posts = append(posts, Post{})
	}
	return posts, nil
}
```

Тест проходит. Внутренний TDD-практик в вас, возможно, недоволен: мы не увидели падающий тест до того, как написали код, который пробрасывает ошибку из `fs.ReadDir`. Чтобы сделать всё «по правилам», понадобился бы новый тест, в который мы подставим падающий тестовый дублёр `fs.FS`, чтобы `fs.ReadDir` вернул `error`.

```go
type StubFailingFS struct {
}

func (s StubFailingFS) Open(name string) (fs.File, error) {
	return nil, errors.New("oh no, i always fail")
}
```

```go
// later
_, err := blogposts.NewPostsFromFS(StubFailingFS{})
```

Это должно добавить вам уверенности в нашем подходе. У интерфейса, который мы используем, всего один метод, поэтому сделать тестовых дублёров для разных сценариев — проще простого.

Иногда протестировать обработку ошибок — как раз прагматичное решение. Но у нас с ошибкой не происходит ничего _интересного_: мы её просто пробрасываем дальше. Писать ради этого новый тест — себе дороже.

Логично, что следующие итерации будут про расширение типа `Post`, чтобы в нём появились полезные данные.

## Сначала пишем тест

Начнём с первой строки предложенной схемы поста — с поля заголовка.

Нужно поменять содержимое тестовых файлов, чтобы оно соответствовало формату, а потом проверить, что заголовок разобран правильно.

```go
func TestNewBlogPosts(t *testing.T) {
	fs := fstest.MapFS{
		"hello world.md":  {Data: []byte("Title: Post 1")},
		"hello-world2.md": {Data: []byte("Title: Post 2")},
	}

	// rest of test code cut for brevity
	got := posts[0]
	want := blogposts.Post{Title: "Post 1"}

	if !reflect.DeepEqual(got, want) {
		t.Errorf("got %+v, want %+v", got, want)
	}
}
```

## Пробуем запустить тест

```
./blogpost_test.go:58:26: unknown field 'Title' in struct literal of type blogposts.Post
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Добавим в тип `Post` новое поле, чтобы тест запустился

```go
type Post struct {
	Title string
}
```

Перезапустите тест — он должен упасть внятно и понятно

```
=== RUN   TestNewBlogPosts
=== RUN   TestNewBlogPosts/parses_the_post
    blogpost_test.go:61: got {Title:}, want {Title:Post 1}
```

## Пишем ровно столько кода, чтобы тест прошёл

Нужно открыть каждый файл и достать из него заголовок

```go
func NewPostsFromFS(fileSystem fs.FS) ([]Post, error) {
	dir, err := fs.ReadDir(fileSystem, ".")
	if err != nil {
		return nil, err
	}
	var posts []Post
	for _, f := range dir {
		post, err := getPost(fileSystem, f)
		if err != nil {
			return nil, err //todo: needs clarification, should we totally fail if one file fails? or just ignore?
		}
		posts = append(posts, post)
	}
	return posts, nil
}

func getPost(fileSystem fs.FS, f fs.DirEntry) (Post, error) {
	postFile, err := fileSystem.Open(f.Name())
	if err != nil {
		return Post{}, err
	}
	defer postFile.Close()

	postData, err := io.ReadAll(postFile)
	if err != nil {
		return Post{}, err
	}

	post := Post{Title: string(postData)[7:]}
	return post, nil
}
```

Помните: сейчас наша цель — не элегантный код, а просто рабочий софт.

Шаг вроде бы небольшой, но кода пришлось написать порядочно, да ещё и сделать допущения насчёт обработки ошибок. В такой момент стоит поговорить с коллегами и выбрать лучший подход.

Итеративный подход быстро показал нам, что мы не до конца понимаем требования.

`fs.FS` позволяет открыть файл по имени методом `Open`. Дальше читаем данные из файла. Сложный разбор пока не нужен — достаточно отрезать текст `Title:`, взяв срез строки.

## Рефакторинг

Если отделить «код открытия файла» от «кода разбора содержимого», его будет проще понимать и с ним будет проще работать.

```go
func getPost(fileSystem fs.FS, f fs.DirEntry) (Post, error) {
	postFile, err := fileSystem.Open(f.Name())
	if err != nil {
		return Post{}, err
	}
	defer postFile.Close()
	return newPost(postFile)
}

func newPost(postFile fs.File) (Post, error) {
	postData, err := io.ReadAll(postFile)
	if err != nil {
		return Post{}, err
	}

	post := Post{Title: string(postData)[7:]}
	return post, nil
}
```

Выделяя новые функции или методы, внимательно продумывайте аргументы. Здесь вы занимаетесь проектированием, и тесты проходят, так что можно спокойно и глубоко подумать, что уместно. Думайте о связанности и связности. В нашем случае стоит спросить себя:

> Обязательно ли `newPost` привязывать к `fs.File`? Используем ли мы все методы и данные этого типа? Что нам _на самом деле_ нужно?

Мы используем его только как аргумент для `io.ReadAll`, а той нужен `io.Reader`. Значит, стоит ослабить связанность и принимать `io.Reader`.

```go
func newPost(postFile io.Reader) (Post, error) {
	postData, err := io.ReadAll(postFile)
	if err != nil {
		return Post{}, err
	}

	post := Post{Title: string(postData)[7:]}
	return post, nil
}
```

То же самое можно сказать и про функцию `getPost`: она принимает аргумент `fs.DirEntry`, но лишь вызывает `Name()`, чтобы узнать имя файла. Всё остальное нам не нужно — отвяжемся от этого типа и будем передавать имя файла строкой. Вот полностью отрефакторенный код:

```go
func NewPostsFromFS(fileSystem fs.FS) ([]Post, error) {
	dir, err := fs.ReadDir(fileSystem, ".")
	if err != nil {
		return nil, err
	}
	var posts []Post
	for _, f := range dir {
		post, err := getPost(fileSystem, f.Name())
		if err != nil {
			return nil, err //todo: needs clarification, should we totally fail if one file fails? or just ignore?
		}
		posts = append(posts, post)
	}
	return posts, nil
}

func getPost(fileSystem fs.FS, fileName string) (Post, error) {
	postFile, err := fileSystem.Open(fileName)
	if err != nil {
		return Post{}, err
	}
	defer postFile.Close()
	return newPost(postFile)
}

func newPost(postFile io.Reader) (Post, error) {
	postData, err := io.ReadAll(postFile)
	if err != nil {
		return Post{}, err
	}

	post := Post{Title: string(postData)[7:]}
	return post, nil
}
```

Дальше почти вся работа будет аккуратно сосредоточена внутри `newPost`. С открытием файлов и их перебором мы закончили, теперь можно заняться извлечением данных для типа `Post`. Технически это необязательно, но файлы — удобный способ логически сгруппировать связанные вещи, поэтому я перенёс тип `Post` и `newPost` в новый файл `post.go`.

### Хелпер для тестов

О тестах тоже стоит позаботиться. Проверять `Posts` нам предстоит часто, так что напишем код, который в этом поможет

```go
func assertPost(t *testing.T, got blogposts.Post, want blogposts.Post) {
	t.Helper()
	if !reflect.DeepEqual(got, want) {
		t.Errorf("got %+v, want %+v", got, want)
	}
}
```

```go
assertPost(t, posts[0], blogposts.Post{Title: "Post 1"})
```

## Сначала пишем тест

Расширим тест: теперь достаём из файла следующую строку — описание. Весь путь до прохождения теста должен уже казаться привычным и знакомым.

```go
func TestNewBlogPosts(t *testing.T) {
	const (
		firstBody = `Title: Post 1
Description: Description 1`
		secondBody = `Title: Post 2
Description: Description 2`
	)

	fs := fstest.MapFS{
		"hello world.md":  {Data: []byte(firstBody)},
		"hello-world2.md": {Data: []byte(secondBody)},
	}

	// rest of test code cut for brevity
	assertPost(t, posts[0], blogposts.Post{
		Title:       "Post 1",
		Description: "Description 1",
	})

}
```

## Пробуем запустить тест

```
./blogpost_test.go:47:58: unknown field 'Description' in struct literal of type blogposts.Post
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Добавим в `Post` новое поле.

```go
type Post struct {
	Title       string
	Description string
}
```

Теперь тесты должны скомпилироваться и упасть.

```
=== RUN   TestNewBlogPosts
    blogpost_test.go:47: got {Title:Post 1
        Description: Description 1 Description:}, want {Title:Post 1 Description:Description 1}
```

## Пишем ровно столько кода, чтобы тест прошёл

В стандартной библиотеке есть удобный инструмент, чтобы проходить по данным строка за строкой, — [`bufio.Scanner`](https://golang.org/pkg/bufio/#Scanner)

> Scanner предоставляет удобный интерфейс для чтения данных — например, файла, состоящего из строк текста, разделённых переводом строки.

```go
func newPost(postFile io.Reader) (Post, error) {
	scanner := bufio.NewScanner(postFile)

	scanner.Scan()
	titleLine := scanner.Text()

	scanner.Scan()
	descriptionLine := scanner.Text()

	return Post{Title: titleLine[7:], Description: descriptionLine[13:]}, nil
}
```

Удобно, что он тоже читает из `io.Reader` (спасибо ещё раз, слабая связанность!), так что аргументы функции менять не нужно.

Вызываем `Scan`, чтобы прочитать строку, а потом достаём данные через `Text`.

Эта функция никогда не вернёт `error`. Так и тянет убрать ошибку из возвращаемых значений, но мы знаем, что позже придётся обрабатывать файлы неправильной структуры, так что пусть остаётся.

## Рефакторинг

У нас повторяется пара «просканировать строку и прочитать текст». Мы знаем, что сделаем это ещё как минимум раз, а убрать повторение — простой рефакторинг, так что с него и начнём.

```go
func newPost(postFile io.Reader) (Post, error) {
	scanner := bufio.NewScanner(postFile)

	readLine := func() string {
		scanner.Scan()
		return scanner.Text()
	}

	title := readLine()[7:]
	description := readLine()[13:]

	return Post{Title: title, Description: description}, nil
}
```

Строк кода почти не убавилось, но рефакторинг редко ради этого и затевается. Я просто хочу отделить _что_ мы делаем от того, _как_ читаются строки, чтобы код читался чуть декларативнее.

Магические числа 7 и 13 свою работу делают, но говорят они не слишком много.

```go
const (
	titleSeparator       = "Title: "
	descriptionSeparator = "Description: "
)

func newPost(postFile io.Reader) (Post, error) {
	scanner := bufio.NewScanner(postFile)

	readLine := func() string {
		scanner.Scan()
		return scanner.Text()
	}

	title := readLine()[len(titleSeparator):]
	description := readLine()[len(descriptionSeparator):]

	return Post{Title: title, Description: description}, nil
}
```

Теперь, когда я разглядываю код в творческом рефакторинговом настроении, хочется попробовать, чтобы функция readLine сама убирала метку. Кроме того, отрезать префикс у строки можно понятнее — функцией `strings.TrimPrefix`.

```go
func newPost(postBody io.Reader) (Post, error) {
	scanner := bufio.NewScanner(postBody)

	readMetaLine := func(tagName string) string {
		scanner.Scan()
		return strings.TrimPrefix(scanner.Text(), tagName)
	}

	return Post{
		Title:       readMetaLine(titleSeparator),
		Description: readMetaLine(descriptionSeparator),
	}, nil
}
```

Вам эта идея может понравиться, а может и нет. Мне нравится. Суть в том, что на этапе рефакторинга мы вольны играть с внутренними деталями, а тесты можно запускать снова и снова, чтобы убедиться, что всё по-прежнему работает. Если результат не понравится, всегда можно откатиться назад. TDD даёт нам право почаще экспериментировать с идеями, а значит, и больше шансов написать отличный код.

Следующее требование — достать теги поста. Если вы повторяете за мной, советую сначала попробовать реализовать это самостоятельно и только потом читать дальше. У вас уже должен сложиться хороший итеративный ритм, и достать следующую строку с данными вы наверняка сможете уверенно.

Для краткости я не буду расписывать шаги TDD, но вот тест с добавленными тегами.

```go
func TestNewBlogPosts(t *testing.T) {
	const (
		firstBody = `Title: Post 1
Description: Description 1
Tags: tdd, go`
		secondBody = `Title: Post 2
Description: Description 2
Tags: rust, borrow-checker`
	)

	// rest of test code cut for brevity
	assertPost(t, posts[0], blogposts.Post{
		Title:       "Post 1",
		Description: "Description 1",
		Tags:        []string{"tdd", "go"},
	})
}
```

Если вы просто копируете мой код, вы обманываете только себя. Чтобы мы с вами были на одной волне, вот мой код вместе с извлечением тегов.

```go
const (
	titleSeparator       = "Title: "
	descriptionSeparator = "Description: "
	tagsSeparator        = "Tags: "
)

func newPost(postBody io.Reader) (Post, error) {
	scanner := bufio.NewScanner(postBody)

	readMetaLine := func(tagName string) string {
		scanner.Scan()
		return strings.TrimPrefix(scanner.Text(), tagName)
	}

	return Post{
		Title:       readMetaLine(titleSeparator),
		Description: readMetaLine(descriptionSeparator),
		Tags:        strings.Split(readMetaLine(tagsSeparator), ", "),
	}, nil
}
```

Надеюсь, сюрпризов тут нет. Мы снова воспользовались `readMetaLine`, чтобы получить следующую строку с тегами, а потом разбили её с помощью `strings.Split`.

Последняя итерация на нашем «счастливом пути» — достать тело поста.

Напомню предложенный формат файла.

```markdown
Title: Hello, TDD world!
Description: First post on our wonderful blog
Tags: tdd, go
---
Hello world!

The body of posts starts after the `---`
```

Первые 3 строки мы уже прочитали. Дальше нужно прочитать ещё одну строку и выбросить её, а всё оставшееся в файле — это тело поста.

## Сначала пишем тест

Поменяем тестовые данные: добавим разделитель и тело из нескольких строк, чтобы проверить, что мы забираем всё содержимое.

```go
	const (
		firstBody = `Title: Post 1
Description: Description 1
Tags: tdd, go
---
Hello
World`
		secondBody = `Title: Post 2
Description: Description 2
Tags: rust, borrow-checker
---
B
L
M`
	)
```

Добавим проверку так же, как остальные

```go
	assertPost(t, posts[0], blogposts.Post{
		Title:       "Post 1",
		Description: "Description 1",
		Tags:        []string{"tdd", "go"},
		Body: `Hello
World`,
	})
```

## Пробуем запустить тест

```
./blogpost_test.go:60:3: unknown field 'Body' in struct literal of type blogposts.Post
```

Как и ожидалось.

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Добавим `Body` в `Post`, и тест должен упасть.

```
=== RUN   TestNewBlogPosts
    blogposts_test.go:38: got {Title:Post 1 Description:Description 1 Tags:[tdd go] Body:}, want {Title:Post 1 Description:Description 1 Tags:[tdd go] Body:Hello
        World}
```

## Пишем ровно столько кода, чтобы тест прошёл

1. Сканируем следующую строку, чтобы пропустить разделитель `---`.
2. Продолжаем сканировать, пока есть что сканировать.

```go
func newPost(postBody io.Reader) (Post, error) {
	scanner := bufio.NewScanner(postBody)

	readMetaLine := func(tagName string) string {
		scanner.Scan()
		return strings.TrimPrefix(scanner.Text(), tagName)
	}

	title := readMetaLine(titleSeparator)
	description := readMetaLine(descriptionSeparator)
	tags := strings.Split(readMetaLine(tagsSeparator), ", ")

	scanner.Scan() // ignore a line

	var b strings.Builder
	for scanner.Scan() {
		fmt.Fprintln(&b, scanner.Text())
	}
	body := strings.TrimSuffix(b.String(), "\n")

	return Post{
		Title:       title,
		Description: description,
		Tags:        tags,
		Body:        body,
	}, nil
}
```

* `scanner.Scan()` возвращает `bool`, который говорит, остались ли ещё данные. Поэтому его можно использовать в цикле `for` и читать данные до самого конца.
* После каждого `Scan()` записываем данные в буфер через `fmt.Fprintln`. Берём вариант, который добавляет перевод строки: сканер срезает переводы строк, а нам их нужно сохранить.
* Из-за этого в конце нужно обрезать последний перевод строки, чтобы не остался лишний.

## Рефакторинг

Если вынести получение остатка данных в отдельную функцию, будущие читатели быстро поймут, _что_ происходит в `newPost`, и им не придётся вникать в детали реализации.

```go
func newPost(postBody io.Reader) (Post, error) {
	scanner := bufio.NewScanner(postBody)

	readMetaLine := func(tagName string) string {
		scanner.Scan()
		return strings.TrimPrefix(scanner.Text(), tagName)
	}

	return Post{
		Title:       readMetaLine(titleSeparator),
		Description: readMetaLine(descriptionSeparator),
		Tags:        strings.Split(readMetaLine(tagsSeparator), ", "),
		Body:        readBody(scanner),
	}, nil
}

func readBody(scanner *bufio.Scanner) string {
	scanner.Scan() // ignore a line
	var b strings.Builder
	for scanner.Scan() {
		fmt.Fprintln(&b, scanner.Text())
	}
	return strings.TrimSuffix(b.String(), "\n")
}
```

## Развиваем дальше

Мы протянули «стальную нить» функциональности — кратчайшим путём дошли до «счастливого пути». Но до готовности к продакшену, очевидно, ещё далеко.

Мы не обработали случаи, когда:

* формат файла неправильный
* файл — не `.md`
* поля метаданных идут в другом порядке. Это допустимо? Должны ли мы это поддерживать?

Но главное — у нас есть работающий софт и определён интерфейс. Всё перечисленное — просто следующие итерации: новые тесты, которые будут направлять поведение. Чтобы поддержать любой из этих пунктов, нам не придётся менять _дизайн_ — только детали реализации.

Мы не теряли из виду цель, поэтому приняли важные решения и проверили их на нужном поведении, а не увязли в вопросах, которые на общий дизайн не влияют.

## Подводим итоги

`fs.FS` и другие изменения в Go 1.16 дают нам изящные способы читать данные из файловых систем и просто их тестировать.

Если хотите попробовать код «по-настоящему»:

* Создайте в проекте папку `cmd` и добавьте в неё файл `main.go`
* Добавьте туда этот код

```go
import (
	blogposts "github.com/quii/fstest-spike"
	"log"
	"os"
)

func main() {
	posts, err := blogposts.NewPostsFromFS(os.DirFS("posts"))
	if err != nil {
		log.Fatal(err)
	}
	log.Println(posts)
}
```

* Положите несколько markdown-файлов в папку `posts` и запустите программу!

Обратите внимание на симметрию между продакшен-кодом

```go
posts, err := blogposts.NewPostsFromFS(os.DirFS("posts"))
```

и тестами

```go
posts, err := blogposts.NewPostsFromFS(fs)
```

Вот в такие моменты TDD сверху вниз, от потребителя, _ощущается правильным_.

Пользователь нашего пакета может заглянуть в тесты и быстро разобраться, что пакет должен делать и как им пользоваться. А мы как мейнтейнеры можем быть _уверены, что тесты полезны, потому что они написаны с точки зрения потребителя_. Мы не тестируем детали реализации и прочие случайные подробности, поэтому можно не сомневаться: при рефакторинге тесты будут помогать, а не мешать.

Благодаря хорошим инженерным практикам вроде [**внедрения зависимостей**](dependency-injection.md) наш код легко тестировать и переиспользовать.

Когда пишете пакеты — даже если они нужны только внутри вашего проекта, — выбирайте подход сверху вниз, от потребителя. Так вы не станете фантазировать лишнего и городить абстракции, которые, возможно, вообще не понадобятся, а тесты получатся полезными.

Итеративный подход позволил делать маленькие шаги, а постоянная обратная связь помогла обнаружить неясные требования, возможно, раньше, чем при других, более стихийных подходах.

### А запись?

Важно помнить: в этих новых возможностях есть операции только для _чтения_ файлов. Если вам нужна запись, придётся поискать в другом месте. Не забывайте держать в голове, что уже есть в стандартной библиотеке. Если вы записываете данные, вероятно, стоит опереться на существующие интерфейсы вроде `io.Writer` — так код останется слабосвязанным и переиспользуемым.

### Что почитать

* Это было лёгкое введение в `io/fs`. [Бен Конгдон написал отличный разбор](https://benjamincongdon.me/blog/2021/01/21/A-Tour-of-Go-116s-iofs-package/), который мне очень помог при работе над этой главой.
* [Обсуждение интерфейсов файловой системы](https://github.com/golang/go/issues/41190)
