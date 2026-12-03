# Мапы

**[Весь код этой главы можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/maps)**

В главе [о массивах и слайсах](arrays-and-slices.md) мы научились хранить значения по порядку. Теперь разберёмся, как хранить элементы по ключу (`key`) и быстро их находить.

Мапы (`map`) позволяют хранить элементы примерно как в словаре. Ключ (`key`) — это слово, а значение (`value`) — его определение. И как лучше всего изучить мапы? Конечно, написать собственный словарь!

Для начала допустим, что в словаре уже есть несколько слов с определениями. Если мы ищем слово, словарь должен вернуть его определение.

## Сначала пишем тест

В `dictionary_test.go`

```go
package main

import "testing"

func TestSearch(t *testing.T) {
	dictionary := map[string]string{"test": "this is just a test"}

	got := Search(dictionary, "test")
	want := "this is just a test"

	if got != want {
		t.Errorf("got %q want %q given, %q", got, want, "test")
	}
}
```

Мапа объявляется почти как массив. Только начинается объявление с ключевого слова `map`, и типов нужно два. Первый — тип ключа, он пишется внутри `[]`. Второй — тип значения, он идёт сразу после `[]`.

С типом ключа есть особенность. Он может быть только сравнимым типом: если нельзя понять, равны ли 2 ключа, то и убедиться, что мы получили правильное значение, никак не выйдет. Сравнимые типы подробно описаны в [спецификации языка](https://golang.org/ref/spec#Comparison_operators).

А вот тип значения может быть каким угодно. Хоть другой мапой.

Всё остальное в этом тесте должно быть вам знакомо.

## Пробуем запустить тест

`go test` упадёт на компиляции с ошибкой `./dictionary_test.go:8:9: undefined: Search`.

## Пишем минимум кода, чтобы тест запустился, и смотрим на вывод

В `dictionary.go`

```go
package main

func Search(dictionary map[string]string, word string) string {
	return ""
}
```

Теперь тест должен упасть с *понятным сообщением об ошибке*

`dictionary_test.go:12: got '' want 'this is just a test' given, 'test'`.

## Пишем ровно столько кода, чтобы тест прошёл

```go
func Search(dictionary map[string]string, word string) string {
	return dictionary[word]
}
```

Значение из мапы достаётся так же, как из массива: `map[key]`.

## Рефакторинг

```go
func TestSearch(t *testing.T) {
	dictionary := map[string]string{"test": "this is just a test"}

	got := Search(dictionary, "test")
	want := "this is just a test"

	assertStrings(t, got, want)
}

func assertStrings(t testing.TB, got, want string) {
	t.Helper()

	if got != want {
		t.Errorf("got %q want %q", got, want)
	}
}
```

Я решил завести хелпер `assertStrings`, чтобы сделать реализацию более универсальной.

### Свой тип

Пользоваться словарём станет удобнее, если обернуть мапу в новый тип и сделать `Search` методом.

В `dictionary_test.go`:

```go
func TestSearch(t *testing.T) {
	dictionary := Dictionary{"test": "this is just a test"}

	got := dictionary.Search("test")
	want := "this is just a test"

	assertStrings(t, got, want)
}
```

Мы начали пользоваться типом `Dictionary`, который ещё не объявили, и вызвали `Search` у экземпляра `Dictionary`.

`assertStrings` менять не пришлось.

В `dictionary.go`:

```go
type Dictionary map[string]string

func (d Dictionary) Search(word string) string {
	return d[word]
}
```

Здесь мы создали тип `Dictionary` — тонкую обёртку над `map`. Когда свой тип объявлен, можно написать метод `Search`.

## Сначала пишем тест

Простой поиск реализовать было очень легко. А что будет, если передать слово, которого в словаре нет?

На самом деле мы просто ничего не получим. Это неплохо: программа продолжит работать. Но есть подход получше. Функция может сообщить, что такого слова в словаре нет. Тогда пользователю не придётся гадать, то ли слова не существует, то ли у него просто нет определения (для словаря это, может, и не самая полезная вещь, но в других сценариях она может оказаться ключевой).

```go
func TestSearch(t *testing.T) {
	dictionary := Dictionary{"test": "this is just a test"}

	t.Run("known word", func(t *testing.T) {
		got, _ := dictionary.Search("test")
		want := "this is just a test"

		assertStrings(t, got, want)
	})

	t.Run("unknown word", func(t *testing.T) {
		_, err := dictionary.Search("unknown")
		want := "could not find the word you were looking for"

		if err == nil {
			t.Fatal("expected to get an error.")
		}

		assertStrings(t, err.Error(), want)
	})
}
```

В Go такой сценарий обрабатывают, возвращая второе значение типа `Error`.

Обратите внимание: как мы уже видели в [главе об указателях и ошибках](./pointers-and-errors.md), чтобы проверить сообщение об ошибке,
мы сначала убеждаемся, что ошибка не `nil`, а потом методом `.Error()` получаем строку, которую и передаём в проверку.

## Пробуем запустить тест

Не компилируется

```
./dictionary_test.go:18:10: assignment mismatch: 2 variables but 1 values
```

## Пишем минимум кода, чтобы тест запустился, и смотрим на вывод

```go
func (d Dictionary) Search(word string) (string, error) {
	return d[word], nil
}
```

Теперь тест должен упасть с куда более понятным сообщением.

`dictionary_test.go:22: expected to get an error.`

## Пишем ровно столько кода, чтобы тест прошёл

```go
func (d Dictionary) Search(word string) (string, error) {
	definition, ok := d[word]
	if !ok {
		return "", errors.New("could not find the word you were looking for")
	}

	return definition, nil
}
```

Чтобы тест прошёл, мы пользуемся интересным свойством поиска по мапе: он может вернуть 2 значения. Второе — булево, оно показывает, нашёлся ли ключ.

Благодаря этому можно отличить слово, которого нет, от слова, у которого просто нет определения.

## Рефакторинг

```go
var ErrNotFound = errors.New("could not find the word you were looking for")

func (d Dictionary) Search(word string) (string, error) {
	definition, ok := d[word]
	if !ok {
		return "", ErrNotFound
	}

	return definition, nil
}
```

От «магической» ошибки в функции `Search` можно избавиться, вынеся её в переменную. Заодно и тест станет лучше.

```go
t.Run("unknown word", func(t *testing.T) {
	_, got := dictionary.Search("unknown")
	if got == nil {
		t.Fatal("expected to get an error.")
	}
	assertError(t, got, ErrNotFound)
})
```
```go
func assertError(t testing.TB, got, want error) {
	t.Helper()

	if !errors.Is(got, want) {
		t.Errorf("got error %q want %q", got, want)
	}
}
```

Новый хелпер упростил тест, а благодаря переменной `ErrNotFound` тест не упадёт, если мы когда-нибудь поменяем текст ошибки.

## Сначала пишем тест

Искать по словарю мы уже умеем отлично. А вот добавлять в него новые слова — пока никак.

```go
func TestAdd(t *testing.T) {
	dictionary := Dictionary{}
	dictionary.Add("test", "this is just a test")

	want := "this is just a test"
	got, err := dictionary.Search("test")
	if err != nil {
		t.Fatal("should find added word:", err)
	}

	assertStrings(t, got, want)
}
```

В этом тесте мы пользуемся функцией `Search`, чтобы проверять словарь было чуть проще.

## Пишем минимум кода, чтобы тест запустился, и смотрим на вывод

В `dictionary.go`

```go
func (d Dictionary) Add(word, definition string) {
}
```

Теперь тест должен упасть

```
dictionary_test.go:31: should find added word: could not find the word you were looking for
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
func (d Dictionary) Add(word, definition string) {
	d[word] = definition
}
```

Добавление в мапу тоже похоже на работу с массивом. Достаточно указать ключ и присвоить ему значение.

### Указатели, копии и всё такое

У мап есть интересное свойство: их можно изменять, не передавая адрес (например, `&myMap`).

Из-за этого может _показаться_, что мапа — это «ссылочный тип», [но, как объясняет Дейв Чейни](https://dave.cheney.net/2017/04/30/if-a-map-isnt-a-reference-variable-what-is-it), это не так.

> Значение мапы — это указатель на структуру runtime.hmap.

Поэтому, когда вы передаёте мапу в функцию или метод, она действительно копируется, но копируется только указатель, а не лежащая под ним структура с данными.

Подвох в том, что мапа может быть `nil`. При чтении `nil`-мапа ведёт себя как пустая, но попытка записать что-нибудь в `nil`-мапу приведёт к панике во время выполнения. Подробнее о мапах можно почитать [здесь](https://blog.golang.org/go-maps-in-action).

Поэтому никогда не объявляйте мапу так, чтобы она осталась nil:

```go
var m map[string]string
```

Вместо этого инициализируйте пустую мапу или создайте её с помощью `make`:

```go
var dictionary = map[string]string{}

// OR

var dictionary = make(map[string]string)
```

Оба способа создают пустую хеш-таблицу (`hash map`), и `dictionary` указывает на неё. Так паники во время выполнения точно не будет.

## Рефакторинг

В реализации рефакторить особо нечего, а вот тест можно немного упростить.

```go
func TestAdd(t *testing.T) {
	dictionary := Dictionary{}
	word := "test"
	definition := "this is just a test"

	dictionary.Add(word, definition)

	assertDefinition(t, dictionary, word, definition)
}

func assertDefinition(t testing.TB, dictionary Dictionary, word, definition string) {
	t.Helper()

	got, err := dictionary.Search(word)
	if err != nil {
		t.Fatal("should find added word:", err)
	}
	assertStrings(t, got, definition)
}
```

Мы завели переменные для слова и определения и вынесли проверку определения в отдельный хелпер.

`Add` выглядит хорошо. Вот только мы не подумали, что будет, если добавляемое значение уже есть!

Если значение уже существует, мапа не вернёт ошибку. Она просто перезапишет его новым. На практике это бывает удобно, но тогда название нашей функции не совсем точное. `Add` не должна менять существующие значения. Она должна только добавлять в словарь новые слова.

## Сначала пишем тест

```go
func TestAdd(t *testing.T) {
	t.Run("new word", func(t *testing.T) {
		dictionary := Dictionary{}
		word := "test"
		definition := "this is just a test"

		err := dictionary.Add(word, definition)

		assertError(t, err, nil)
		assertDefinition(t, dictionary, word, definition)
	})

	t.Run("existing word", func(t *testing.T) {
		word := "test"
		definition := "this is just a test"
		dictionary := Dictionary{word: definition}
		err := dictionary.Add(word, "new test")

		assertError(t, err, ErrWordExists)
		assertDefinition(t, dictionary, word, definition)
	})
}
```

В этом тесте `Add` возвращает ошибку, и мы сравниваем её с новой переменной `ErrWordExists`. Предыдущий тест мы тоже поправили: теперь он проверяет, что ошибка равна `nil`.

## Пробуем запустить тест

Компилятор выдаст ошибку, потому что `Add` ничего не возвращает.

```
./dictionary_test.go:30:13: dictionary.Add(word, definition) used as value
./dictionary_test.go:41:13: dictionary.Add(word, "new test") used as value
```

## Пишем минимум кода, чтобы тест запустился, и смотрим на вывод

В `dictionary.go`

```go
var (
	ErrNotFound   = errors.New("could not find the word you were looking for")
	ErrWordExists = errors.New("cannot add word because it already exists")
)

func (d Dictionary) Add(word, definition string) error {
	d[word] = definition
	return nil
}
```

Теперь у нас ещё две ошибки: мы по-прежнему меняем значение и возвращаем ошибку `nil`.

```
dictionary_test.go:43: got error '%!q(<nil>)' want 'cannot add word because it already exists'
dictionary_test.go:44: got 'new test' want 'this is just a test'
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
func (d Dictionary) Add(word, definition string) error {
	_, err := d.Search(word)

	switch err {
	case ErrNotFound:
		d[word] = definition
	case nil:
		return ErrWordExists
	default:
		return err
	}

	return nil
}
```

Здесь мы разбираем ошибку с помощью `switch`. Такой `switch` — дополнительная страховка на случай, если `Search` вернёт какую-то другую ошибку, а не `ErrNotFound`.

## Рефакторинг

Рефакторить почти нечего, но раз ошибок становится всё больше, кое-что можно поменять.

```go
const (
	ErrNotFound   = DictionaryErr("could not find the word you were looking for")
	ErrWordExists = DictionaryErr("cannot add word because it already exists")
)

type DictionaryErr string

func (e DictionaryErr) Error() string {
	return string(e)
}
```

Мы сделали ошибки константами. Для этого пришлось создать свой тип `DictionaryErr`, который реализует интерфейс `error`. Подробности — в [отличной статье Дейва Чейни](https://dave.cheney.net/2016/04/07/constant-errors). Если коротко, такие ошибки проще переиспользовать, и изменить их нельзя.

Дальше напишем функцию `Update`, которая обновляет определение слова.

## Сначала пишем тест

```go
func TestUpdate(t *testing.T) {
	word := "test"
	definition := "this is just a test"
	dictionary := Dictionary{word: definition}
	newDefinition := "new definition"

	dictionary.Update(word, newDefinition)

	assertDefinition(t, dictionary, word, newDefinition)
}
```

`Update` очень похожа на `Add`, её мы и реализуем следующей.

## Пробуем запустить тест

```
./dictionary_test.go:53:2: dictionary.Update undefined (type Dictionary has no field or method Update)
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

С такой ошибкой мы уже умеем справляться: нужно объявить функцию.

```go
func (d Dictionary) Update(word, definition string) {}
```

Теперь видно, что нам нужно поменять определение слова.

```
dictionary_test.go:55: got 'this is just a test' want 'new definition'
```

## Пишем ровно столько кода, чтобы тест прошёл

Как это сделать, мы уже видели, когда исправляли проблему с `Add`. Так что напишем что-то очень похожее на `Add`.

```go
func (d Dictionary) Update(word, definition string) {
	d[word] = definition
}
```

Изменение простое, рефакторить тут нечего. Но теперь у нас та же проблема, что была с `Add`: если передать новое слово, `Update` добавит его в словарь.

## Сначала пишем тест

```go
t.Run("existing word", func(t *testing.T) {
	word := "test"
	definition := "this is just a test"
	dictionary := Dictionary{word: definition}
	newDefinition := "new definition"

	err := dictionary.Update(word, newDefinition)

	assertError(t, err, nil)
	assertDefinition(t, dictionary, word, newDefinition)
})

t.Run("new word", func(t *testing.T) {
	word := "test"
	definition := "this is just a test"
	dictionary := Dictionary{}

	err := dictionary.Update(word, definition)

	assertError(t, err, ErrWordDoesNotExist)
})
```

Мы добавили ещё одну ошибку — на случай, когда слова нет. А `Update` теперь возвращает значение типа `error`.

## Пробуем запустить тест

```
./dictionary_test.go:53:16: dictionary.Update(word, newDefinition) used as value
./dictionary_test.go:64:16: dictionary.Update(word, definition) used as value
./dictionary_test.go:66:23: undefined: ErrWordDoesNotExist
```

На этот раз ошибки целых 3, но мы знаем, что с ними делать.

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

```go
const (
	ErrNotFound         = DictionaryErr("could not find the word you were looking for")
	ErrWordExists       = DictionaryErr("cannot add word because it already exists")
	ErrWordDoesNotExist = DictionaryErr("cannot perform operation on word because it does not exist")
)

func (d Dictionary) Update(word, definition string) error {
	d[word] = definition
	return nil
}
```

Мы добавили свою ошибку и возвращаем `nil`.

После этих изменений ошибка теперь очень понятная:

```
dictionary_test.go:66: got error '%!q(<nil>)' want 'cannot perform operation on word because it does not exist'
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
func (d Dictionary) Update(word, definition string) error {
	_, err := d.Search(word)

	switch err {
	case ErrNotFound:
		return ErrWordDoesNotExist
	case nil:
		d[word] = definition
	default:
		return err
	}

	return nil
}
```

Функция почти такая же, как `Add`, только мы поменяли местами, когда обновляем `dictionary`, а когда возвращаем ошибку.

### Зачем для Update отдельная ошибка

Можно было бы переиспользовать `ErrNotFound` и не добавлять новую ошибку. Но часто лучше, когда для неудачного обновления есть своя, точная ошибка.

Конкретные ошибки дают больше информации о том, что пошло не так. Вот пример из веб-приложения:

> При `ErrNotFound` можно перенаправить пользователя на другую страницу, а при `ErrWordDoesNotExist` — показать сообщение об ошибке.

Дальше напишем функцию `Delete`, которая удаляет слово из словаря.

## Сначала пишем тест

```go
func TestDelete(t *testing.T) {
	word := "test"
	dictionary := Dictionary{word: "test definition"}

	dictionary.Delete(word)

	_, err := dictionary.Search(word)
	assertError(t, err, ErrNotFound)
}
```

Тест создаёт `Dictionary` со словом, а потом проверяет, что слово удалилось.

## Пробуем запустить тест

`go test` выдаёт:

```
./dictionary_test.go:74:6: dictionary.Delete undefined (type Dictionary has no field or method Delete)
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

```go
func (d Dictionary) Delete(word string) {

}
```

После этого тест сообщает, что слово мы не удаляем.

```
dictionary_test.go:78: got error '%!q(<nil>)' want 'could not find the word you were looking for'
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
func (d Dictionary) Delete(word string) {
	delete(d, word)
}
```

В Go есть встроенная функция `delete` для работы с мапами. Она принимает два аргумента и ничего не возвращает. Первый аргумент — мапа, второй — ключ, который нужно удалить.

## Рефакторинг
Рефакторить особо нечего, но можно применить ту же логику, что и в `Update`, чтобы обработать случай, когда слова нет.

```go
func TestDelete(t *testing.T) {
	t.Run("existing word", func(t *testing.T) {
		word := "test"
		dictionary := Dictionary{word: "test definition"}

		err := dictionary.Delete(word)

		assertError(t, err, nil)

		_, err = dictionary.Search(word)

		assertError(t, err, ErrNotFound)
	})

	t.Run("non-existing word", func(t *testing.T) {
		word := "test"
		dictionary := Dictionary{}

		err := dictionary.Delete(word)

		assertError(t, err, ErrWordDoesNotExist)
	})
}
```

## Пробуем запустить тест

Компилятор выдаст ошибку, потому что `Delete` ничего не возвращает.

```
./dictionary_test.go:77:10: dictionary.Delete(word) (no value) used as value
./dictionary_test.go:90:10: dictionary.Delete(word) (no value) used as value
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
func (d Dictionary) Delete(word string) error {
	_, err := d.Search(word)

	switch err {
	case ErrNotFound:
		return ErrWordDoesNotExist
	case nil:
		delete(d, word)
	default:
		return err
	}

	return nil
}
```

И снова мы разбираем ошибку с помощью switch — на случай, если пытаемся удалить слово, которого нет.

## Подводим итоги

В этой главе мы разобрали немало. Мы сделали для словаря полноценный CRUD API (Create, Read, Update и Delete — создание, чтение, обновление и удаление). По ходу дела мы научились:

* Создавать мапы
* Искать элементы в мапах
* Добавлять в мапы новые элементы
* Обновлять элементы в мапах
* Удалять элементы из мапы
* Узнали больше об ошибках
  * Как создавать ошибки-константы
  * Как писать обёртки для ошибок
