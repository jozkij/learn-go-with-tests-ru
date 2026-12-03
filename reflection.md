# Рефлексия

**[Весь код этой главы можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/reflection)**

[Из X](https://x.com/peterbourgon/status/1011403901419937792?s=09)

> Задачка на golang: напишите функцию `walk(x interface{}, fn func(string))`, которая принимает структуру `x` и вызывает `fn` для всех строковых полей внутри неё. Уровень сложности: рекурсивно.

Для этого нам понадобится _рефлексия_.

> Рефлексия в программировании — это способность программы исследовать собственную структуру, прежде всего через типы; это одна из форм метапрограммирования. А ещё это неиссякаемый источник путаницы.

Из [блога Go: Reflection](https://blog.golang.org/laws-of-reflection)

## Что такое `interface{}`?

До сих пор мы наслаждались типобезопасностью Go: наши функции работали с известными типами — `string`, `int` или нашими собственными, вроде `BankAccount`.

Это значит, что часть документации мы получаем бесплатно, а компилятор возмутится, если попытаться передать в функцию значение не того типа.

Но бывают ситуации, когда нужно написать функцию, а тип на этапе компиляции неизвестен.

Go позволяет обойти это с помощью типа `interface{}` — считайте, что это просто _любой_ тип (кстати, в Go `any` — это [псевдоним](https://cs.opensource.google/go/go/+/master:src/builtin/builtin.go;drc=master;l=95) для `interface{}`).

Так что `walk(x interface{}, fn func(string))` примет в `x` любое значение.

### Так почему бы не использовать `interface{}` везде и не писать по-настоящему гибкие функции?

- Тот, кто вызывает функцию с `interface{}`, теряет типобезопасность. Что, если вы хотели передать в функцию `Herd.species` типа `string`, а передали `Herd.count` типа `int`? Компилятор не сможет сообщить об ошибке. К тому же непонятно, _что_ вообще можно передавать в функцию. А знать, например, что функция принимает `UserService`, очень полезно.
- Тому, кто пишет такую функцию, приходится разбираться с _чем угодно_, что ему передали: выяснять, какой это тип и что с ним можно делать. Делается это с помощью _рефлексии_. Код получается довольно неуклюжим, его трудно читать, и обычно он работает медленнее (ведь все проверки делаются во время выполнения).

Короче говоря, используйте рефлексию, только если без неё действительно никак.

Если нужны полиморфные функции, подумайте, нельзя ли построить их вокруг интерфейса (не `interface{}`, как ни странно). Тогда пользователи смогут вызывать вашу функцию с разными типами — лишь бы те реализовывали нужные ей методы.

Нашей функции придётся работать с множеством самых разных вещей. Как обычно, будем двигаться итерациями: для каждой новой возможности пишем тест и по ходу рефакторим, пока не закончим.

## Сначала пишем тест

Вызовем функцию со структурой, в которой есть строковое поле (`x`). А за переданной функцией (`fn`) будем шпионить, чтобы узнать, вызывается ли она.

```go
func TestWalk(t *testing.T) {

	expected := "Chris"
	var got []string

	x := struct {
		Name string
	}{expected}

	walk(x, func(input string) {
		got = append(got, input)
	})

	if len(got) != 1 {
		t.Errorf("wrong number of function calls, got %d want %d", len(got), 1)
	}
}
```

- Мы храним слайс строк (`got`) — в него попадают строки, которые `walk` передала в `fn`. В прошлых главах для слежки за вызовами функций и методов мы часто заводили отдельные типы, но здесь достаточно передать в качестве `fn` анонимную функцию, которая замыкает `got`.
- Чтобы начать с самого простого «счастливого» сценария, берём анонимную `struct` с полем `Name` строкового типа.
- Наконец, вызываем `walk` с `x` и шпионом и пока проверяем только длину `got`. Проверки сделаем точнее, когда заработает что-то совсем простое.

## Пробуем запустить тест

```
./reflection_test.go:21:2: undefined: walk
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Нужно объявить `walk`

```go
func walk(x interface{}, fn func(input string)) {

}
```

Пробуем запустить тест ещё раз

```
=== RUN   TestWalk
--- FAIL: TestWalk (0.00s)
    reflection_test.go:19: wrong number of function calls, got 0 want 1
FAIL
```

## Пишем ровно столько кода, чтобы тест прошёл

Чтобы тест прошёл, можно вызвать шпиона с любой строкой.

```go
func walk(x interface{}, fn func(input string)) {
	fn("I still can't believe South Korea beat Germany 2-0 to put them last in their group")
}
```

Теперь тест должен проходить. Дальше нужна более точная проверка того, с чем вызывается `fn`.

## Сначала пишем тест

Добавьте в существующий тест проверку, что в `fn` передаётся правильная строка

```go
if got[0] != expected {
	t.Errorf("got %q, want %q", got[0], expected)
}
```

## Пробуем запустить тест

```
=== RUN   TestWalk
--- FAIL: TestWalk (0.00s)
    reflection_test.go:23: got 'I still can't believe South Korea beat Germany 2-0 to put them last in their group', want 'Chris'
FAIL
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
func walk(x interface{}, fn func(input string)) {
	val := reflect.ValueOf(x)
	field := val.Field(0)
	fn(field.String())
}
```

Этот код _очень небезопасный и очень наивный_, но помните: пока мы «в красной зоне» (тесты падают), наша цель — написать как можно меньше кода. А потом мы пишем новые тесты, которые закрывают наши опасения.

Нам нужна рефлексия, чтобы заглянуть внутрь `x` и посмотреть на его свойства.

В [пакете reflect](https://pkg.go.dev/reflect) есть функция `ValueOf`, которая возвращает `Value` переданной переменной. У него есть способы исследовать значение, в том числе его поля — их мы и используем в следующей строке.

Дальше мы делаем очень оптимистичные предположения о переданном значении:

- Мы смотрим на первое и единственное поле. Но полей может не оказаться вовсе — тогда будет паника.
- Затем вызываем `String()`, который возвращает внутреннее значение в виде строки. Но если поле окажется не строкой, результат будет неверным.

## Рефакторинг

Простой случай код проходит, но мы знаем, что недостатков у него полно.

Нам предстоит написать несколько тестов, где мы передаём разные значения и проверяем массив строк, с которыми вызывалась `fn`.

Чтобы было проще проверять новые сценарии, переделаем тест в табличный.

```go
func TestWalk(t *testing.T) {

	cases := []struct {
		Name          string
		Input         interface{}
		ExpectedCalls []string
	}{
		{
			"struct with one string field",
			struct {
				Name string
			}{"Chris"},
			[]string{"Chris"},
		},
	}

	for _, test := range cases {
		t.Run(test.Name, func(t *testing.T) {
			var got []string
			walk(test.Input, func(input string) {
				got = append(got, input)
			})

			if !reflect.DeepEqual(got, test.ExpectedCalls) {
				t.Errorf("got %v, want %v", got, test.ExpectedCalls)
			}
		})
	}
}
```

Теперь легко добавить сценарий и посмотреть, что будет, если строковых полей больше одного.

## Сначала пишем тест

Добавьте в `cases` такой сценарий.

```
{
    "struct with two string fields",
    struct {
        Name string
        City string
    }{"Chris", "London"},
    []string{"Chris", "London"},
},
```

## Пробуем запустить тест

```
=== RUN   TestWalk/struct_with_two_string_fields
    --- FAIL: TestWalk/struct_with_two_string_fields (0.00s)
        reflection_test.go:40: got [Chris], want [Chris London]
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
func walk(x interface{}, fn func(input string)) {
	val := reflect.ValueOf(x)

	for i := 0; i < val.NumField(); i++ {
		field := val.Field(i)
		fn(field.String())
	}
}
```

У `val` есть метод `NumField`, который возвращает количество полей в значении. С ним можно пройтись по всем полям и вызвать для каждого `fn` — и тест пройдёт.

## Рефакторинг

Очевидных улучшений тут не видно, так что идём дальше.

Следующий недостаток `walk` — она считает, что каждое поле имеет тип `string`. Напишем тест на этот сценарий.

## Сначала пишем тест

Добавьте такой случай

```
{
    "struct with non string field",
    struct {
        Name string
        Age  int
    }{"Chris", 33},
    []string{"Chris"},
},
```

## Пробуем запустить тест

```
=== RUN   TestWalk/struct_with_non_string_field
    --- FAIL: TestWalk/struct_with_non_string_field (0.00s)
        reflection_test.go:46: got [Chris <int Value>], want [Chris]
```

## Пишем ровно столько кода, чтобы тест прошёл

Нужно проверить, что поле имеет тип `string`.

```go
func walk(x interface{}, fn func(input string)) {
	val := reflect.ValueOf(x)

	for i := 0; i < val.NumField(); i++ {
		field := val.Field(i)

		if field.Kind() == reflect.String {
			fn(field.String())
		}
	}
}
```

Сделать это можно, проверив его [`Kind`](https://pkg.go.dev/reflect#Kind).

## Рефакторинг

И снова код выглядит вполне прилично — пока что.

Следующий сценарий: что, если `struct` не «плоская»? Другими словами, что будет, если в `struct` есть вложенные поля?

## Сначала пишем тест

Для тестов мы объявляли типы на ходу с помощью анонимных структур, так что могли бы продолжить в том же духе

```
{
    "nested fields",
    struct {
        Name string
        Profile struct {
            Age  int
            City string
        }
    }{"Chris", struct {
        Age  int
        City string
    }{33, "London"}},
    []string{"Chris", "London"},
},
```

Но, как видите, с вложенными анонимными структурами синтаксис становится запутанным. [Есть предложение сделать его поприятнее](https://github.com/golang/go/issues/12854).

Давайте просто отрефакторим: объявим для этого сценария именованный тип и сошлёмся на него в тесте. Появляется небольшая косвенность — часть кода теста оказывается за его пределами, — но читатель всё равно сможет понять устройство `struct` по её инициализации.

Добавьте куда-нибудь в тестовый файл такие объявления типов

```go
type Person struct {
	Name    string
	Profile Profile
}

type Profile struct {
	Age  int
	City string
}
```

Теперь можно добавить в наши случаи вот это — читается куда понятнее, чем раньше

```
{
    "nested fields",
    Person{
        "Chris",
        Profile{33, "London"},
    },
    []string{"Chris", "London"},
},
```

## Пробуем запустить тест

```
=== RUN   TestWalk/Nested_fields
    --- FAIL: TestWalk/nested_fields (0.00s)
        reflection_test.go:54: got [Chris], want [Chris London]
```

Проблема в том, что мы проходим только по полям первого уровня иерархии типа.

## Пишем ровно столько кода, чтобы тест прошёл

```go
func walk(x interface{}, fn func(input string)) {
	val := reflect.ValueOf(x)

	for i := 0; i < val.NumField(); i++ {
		field := val.Field(i)

		if field.Kind() == reflect.String {
			fn(field.String())
		}

		if field.Kind() == reflect.Struct {
			walk(field.Interface(), fn)
		}
	}
}
```

Решение довольно простое: снова смотрим на `Kind`, и если это `struct`, то просто вызываем `walk` ещё раз — уже для вложенной `struct`.

## Рефакторинг

```go
func walk(x interface{}, fn func(input string)) {
	val := reflect.ValueOf(x)

	for i := 0; i < val.NumField(); i++ {
		field := val.Field(i)

		switch field.Kind() {
		case reflect.String:
			fn(field.String())
		case reflect.Struct:
			walk(field.Interface(), fn)
		}
	}
}
```

Когда одно и то же значение сравнивается несколько раз, переписать код на `switch` — _как правило_, хорошая идея: читать его станет проще, а расширять — легче.

А что, если переданное значение структуры — указатель?

## Сначала пишем тест

Добавьте такой случай

```
{
    "pointers to things",
    &Person{
        "Chris",
        Profile{33, "London"},
    },
    []string{"Chris", "London"},
},
```

## Пробуем запустить тест

```
=== RUN   TestWalk/pointers_to_things
panic: reflect: call of reflect.Value.NumField on ptr Value [recovered]
    panic: reflect: call of reflect.Value.NumField on ptr Value
```

## Пишем ровно столько кода, чтобы тест прошёл

```go
func walk(x interface{}, fn func(input string)) {
	val := reflect.ValueOf(x)

	if val.Kind() == reflect.Pointer {
		val = val.Elem()
	}

	for i := 0; i < val.NumField(); i++ {
		field := val.Field(i)

		switch field.Kind() {
		case reflect.String:
			fn(field.String())
		case reflect.Struct:
			walk(field.Interface(), fn)
		}
	}
}
```

Вызвать `NumField` у `Value`-указателя нельзя. Сначала нужно достать значение, на которое он указывает, с помощью `Elem()`.

## Рефакторинг

Вынесем в отдельную функцию обязанность получать `reflect.Value` из переданного `interface{}`.

```go
func walk(x interface{}, fn func(input string)) {
	val := getValue(x)

	for i := 0; i < val.NumField(); i++ {
		field := val.Field(i)

		switch field.Kind() {
		case reflect.String:
			fn(field.String())
		case reflect.Struct:
			walk(field.Interface(), fn)
		}
	}
}

func getValue(x interface{}) reflect.Value {
	val := reflect.ValueOf(x)

	if val.Kind() == reflect.Pointer {
		val = val.Elem()
	}

	return val
}
```

Кода на самом деле стало _больше_, но мне кажется, уровень абстракции теперь правильный.

- Получить `reflect.Value` для `x`, чтобы его исследовать, — неважно как.
- Пройтись по полям и сделать с каждым то, что нужно, в зависимости от его типа.

Дальше нужно разобраться со слайсами.

## Сначала пишем тест

```
{
    "slices",
    []Profile {
        {33, "London"},
        {34, "Reykjavík"},
    },
    []string{"London", "Reykjavík"},
},
```

## Пробуем запустить тест

```
=== RUN   TestWalk/slices
panic: reflect: call of reflect.Value.NumField on slice Value [recovered]
    panic: reflect: call of reflect.Value.NumField on slice Value
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Ситуация похожа на случай с указателем: мы пытаемся вызвать `NumField` у `reflect.Value`, но для него это не работает — это же не структура.

## Пишем ровно столько кода, чтобы тест прошёл

```go
func walk(x interface{}, fn func(input string)) {
	val := getValue(x)

	if val.Kind() == reflect.Slice {
		for i := 0; i < val.Len(); i++ {
			walk(val.Index(i).Interface(), fn)
		}
		return
	}

	for i := 0; i < val.NumField(); i++ {
		field := val.Field(i)

		switch field.Kind() {
		case reflect.String:
			fn(field.String())
		case reflect.Struct:
			walk(field.Interface(), fn)
		}
	}
}
```

## Рефакторинг

Работает, но выглядит мерзко. Ничего страшного: у нас есть рабочий код, покрытый тестами, так что можно возиться с ним сколько угодно.

Если немного абстрагироваться, то мы хотим вызывать `walk` либо

- для каждого поля структуры,
- либо для каждого _элемента_ слайса.

Сейчас код именно это и делает, но плохо это отражает. В начале у нас просто проверка, не слайс ли это (с `return`, чтобы остальной код не выполнялся), а если нет — мы просто считаем, что это структура.

Переделаем код так, чтобы _сначала_ проверять тип, а потом уже делать работу.

```go
func walk(x interface{}, fn func(input string)) {
	val := getValue(x)

	switch val.Kind() {
	case reflect.Struct:
		for i := 0; i < val.NumField(); i++ {
			walk(val.Field(i).Interface(), fn)
		}
	case reflect.Slice:
		for i := 0; i < val.Len(); i++ {
			walk(val.Index(i).Interface(), fn)
		}
	case reflect.String:
		fn(val.String())
	}
}
```

Гораздо лучше! Если это структура или слайс, проходим по их значениям и для каждого вызываем `walk`. Если же это `reflect.String`, можно вызвать `fn`.

И всё-таки, мне кажется, можно ещё лучше. Проход по полям или значениям с вызовом `walk` повторяется, хотя по сути это одно и то же.

```go
func walk(x interface{}, fn func(input string)) {
	val := getValue(x)

	numberOfValues := 0
	var getField func(int) reflect.Value

	switch val.Kind() {
	case reflect.String:
		fn(val.String())
	case reflect.Struct:
		numberOfValues = val.NumField()
		getField = val.Field
	case reflect.Slice:
		numberOfValues = val.Len()
		getField = val.Index
	}

	for i := 0; i < numberOfValues; i++ {
		walk(getField(i).Interface(), fn)
	}
}
```

Если `value` — это `reflect.String`, просто вызываем `fn`, как обычно.

В остальных случаях `switch` в зависимости от типа определяет две вещи

- Сколько всего полей
- Как достать `Value` (`Field` или `Index`)

Разобравшись с этим, проходим по `numberOfValues` и вызываем `walk` с результатом функции `getField`.

Теперь поддержать массивы — пара пустяков.

## Сначала пишем тест

Добавьте в наши случаи

```
{
    "arrays",
    [2]Profile {
        {33, "London"},
        {34, "Reykjavík"},
    },
    []string{"London", "Reykjavík"},
},
```

## Пробуем запустить тест

```
=== RUN   TestWalk/arrays
    --- FAIL: TestWalk/arrays (0.00s)
        reflection_test.go:78: got [], want [London Reykjavík]
```

## Пишем ровно столько кода, чтобы тест прошёл

Массивы обрабатываются так же, как слайсы, поэтому просто добавьте их в тот же case через запятую

```go
func walk(x interface{}, fn func(input string)) {
	val := getValue(x)

	numberOfValues := 0
	var getField func(int) reflect.Value

	switch val.Kind() {
	case reflect.String:
		fn(val.String())
	case reflect.Struct:
		numberOfValues = val.NumField()
		getField = val.Field
	case reflect.Slice, reflect.Array:
		numberOfValues = val.Len()
		getField = val.Index
	}

	for i := 0; i < numberOfValues; i++ {
		walk(getField(i).Interface(), fn)
	}
}
```

Следующий тип, который нужно поддержать, — `map`.

## Сначала пишем тест

```
{
    "maps",
    map[string]string{
        "Cow": "Moo",
        "Sheep": "Baa",
    },
    []string{"Moo", "Baa"},
},
```

## Пробуем запустить тест

```
=== RUN   TestWalk/maps
    --- FAIL: TestWalk/maps (0.00s)
        reflection_test.go:86: got [], want [Moo Baa]
```

## Пишем ровно столько кода, чтобы тест прошёл

Если опять немного абстрагироваться, видно, что `map` очень похожа на `struct`, только ключи неизвестны на этапе компиляции.

```go
func walk(x interface{}, fn func(input string)) {
	val := getValue(x)

	numberOfValues := 0
	var getField func(int) reflect.Value

	switch val.Kind() {
	case reflect.String:
		fn(val.String())
	case reflect.Struct:
		numberOfValues = val.NumField()
		getField = val.Field
	case reflect.Slice, reflect.Array:
		numberOfValues = val.Len()
		getField = val.Index
	case reflect.Map:
		for _, key := range val.MapKeys() {
			walk(val.MapIndex(key).Interface(), fn)
		}
	}

	for i := 0; i < numberOfValues; i++ {
		walk(getField(i).Interface(), fn)
	}
}
```

Вот только достать значения из мапы по индексу нельзя — так она устроена. Только по _ключу_. А это ломает нашу абстракцию. Вот досада.

## Рефакторинг

Как ощущения? Тогда абстракция казалась удачной, а теперь код выглядит каким-то кривоватым.

_И это нормально!_ Рефакторинг — это путь, и иногда мы ошибаемся. Одно из главных преимуществ TDD как раз в том, что оно даёт свободу пробовать.

Мы двигаемся маленькими шагами, и за нами стоят тесты, так что ничего непоправимого не случилось. Просто вернём всё как было до рефакторинга.

```go
func walk(x interface{}, fn func(input string)) {
	val := getValue(x)

	walkValue := func(value reflect.Value) {
		walk(value.Interface(), fn)
	}

	switch val.Kind() {
	case reflect.String:
		fn(val.String())
	case reflect.Struct:
		for i := 0; i < val.NumField(); i++ {
			walkValue(val.Field(i))
		}
	case reflect.Slice, reflect.Array:
		for i := 0; i < val.Len(); i++ {
			walkValue(val.Index(i))
		}
	case reflect.Map:
		for _, key := range val.MapKeys() {
			walkValue(val.MapIndex(key))
		}
	}
}
```

Мы добавили `walkValue`, которая убирает дублирование (DRY) вызовов `walk` внутри `switch`: теперь в каждой ветке нужно только достать `reflect.Value` из `val`.

### Последняя проблема

Помните, что мапы в Go не гарантируют порядок. Поэтому тесты иногда будут падать: мы ведь проверяем, что `fn` вызывается в определённом порядке.

Чтобы это исправить, перенесём проверку с мапами в отдельный тест, где порядок нам не важен.

```go
t.Run("with maps", func(t *testing.T) {
	aMap := map[string]string{
		"Cow":   "Moo",
		"Sheep": "Baa",
	}

	var got []string
	walk(aMap, func(input string) {
		got = append(got, input)
	})

	assertContains(t, got, "Moo")
	assertContains(t, got, "Baa")
})
```

Вот как устроена `assertContains`

```go
func assertContains(t testing.TB, haystack []string, needle string) {
	t.Helper()
	contains := false
	for _, x := range haystack {
		if x == needle {
			contains = true
		}
	}
	if !contains {
		t.Errorf("expected %v to contain %q but it didn't", haystack, needle)
	}
}
```

Раз мы вынесли мапы в новый тест, сообщения о падении мы ещё не видели. Специально сломайте тест `with maps`, чтобы посмотреть на сообщение об ошибке, а потом почините его, чтобы все тесты снова проходили.

Мы отказались проверять _порядок_ в `got`, потому что мапы его не гарантируют. Но это не значит, что нужно отказываться от проверки всего остального. Одна только `assertContains` пройдёт, даже если `walk` посетит какую-то запись мапы дважды или пропустит одну, а проверены будут только оставшиеся, — лишь бы искомые значения где-нибудь нашлись, сколько бы раз они ни встречались. В отличие от порядка, _длина_ `got` вполне предсказуема, в каком бы порядке ни обходилась мапа. Так что проверим и её.

```go
func assertLength(t testing.TB, got []string, want int) {
	t.Helper()
	if len(got) != want {
		t.Errorf("got %d values but expected %d", len(got), want)
	}
}
```

Добавьте её вызов в начало теста `with maps`.

```go
t.Run("with maps", func(t *testing.T) {
	aMap := map[string]string{
		"Cow":   "Moo",
		"Sheep": "Baa",
	}

	var got []string
	walk(aMap, func(input string) {
		got = append(got, input)
	})

	assertLength(t, got, len(aMap))
	assertContains(t, got, "Moo")
	assertContains(t, got, "Baa")
})
```

Следующий тип, который нужно поддержать, — `chan`.

## Сначала пишем тест

```go
t.Run("with channels", func(t *testing.T) {
	aChannel := make(chan Profile)

	go func() {
		aChannel <- Profile{33, "Berlin"}
		aChannel <- Profile{34, "Katowice"}
		close(aChannel)
	}()

	var got []string
	want := []string{"Berlin", "Katowice"}

	walk(aChannel, func(input string) {
		got = append(got, input)
	})

	if !reflect.DeepEqual(got, want) {
		t.Errorf("got %v, want %v", got, want)
	}
})
```

## Пробуем запустить тест

```
--- FAIL: TestWalk (0.00s)
    --- FAIL: TestWalk/with_channels (0.00s)
        reflection_test.go:115: got [], want [Berlin Katowice]
```

## Пишем ровно столько кода, чтобы тест прошёл

Можно перебрать все значения, отправленные в канал, вызывая Recv(), пока канал не закроют

```go
func walk(x interface{}, fn func(input string)) {
	val := getValue(x)

	walkValue := func(value reflect.Value) {
		walk(value.Interface(), fn)
	}

	switch val.Kind() {
	case reflect.String:
		fn(val.String())
	case reflect.Struct:
		for i := 0; i < val.NumField(); i++ {
			walkValue(val.Field(i))
		}
	case reflect.Slice, reflect.Array:
		for i := 0; i < val.Len(); i++ {
			walkValue(val.Index(i))
		}
	case reflect.Map:
		for _, key := range val.MapKeys() {
			walkValue(val.MapIndex(key))
		}
	case reflect.Chan:
		for {
			if v, ok := val.Recv(); ok {
				walkValue(v)
			} else {
				break
			}
		}
	}
}
```
Следующий тип, который нужно поддержать, — `func`.

## Сначала пишем тест

```go
t.Run("with function", func(t *testing.T) {
	aFunction := func() (Profile, Profile) {
		return Profile{33, "Berlin"}, Profile{34, "Katowice"}
	}

	var got []string
	want := []string{"Berlin", "Katowice"}

	walk(aFunction, func(input string) {
		got = append(got, input)
	})

	if !reflect.DeepEqual(got, want) {
		t.Errorf("got %v, want %v", got, want)
	}
})
```

## Пробуем запустить тест

```
--- FAIL: TestWalk (0.00s)
    --- FAIL: TestWalk/with_function (0.00s)
        reflection_test.go:132: got [], want [Berlin Katowice]
```

## Пишем ровно столько кода, чтобы тест прошёл

Функции с аргументами в этом сценарии, похоже, не имеют особого смысла. Но произвольные возвращаемые значения мы поддержать должны.

```go
func walk(x interface{}, fn func(input string)) {
	val := getValue(x)

	walkValue := func(value reflect.Value) {
		walk(value.Interface(), fn)
	}

	switch val.Kind() {
	case reflect.String:
		fn(val.String())
	case reflect.Struct:
		for i := 0; i < val.NumField(); i++ {
			walkValue(val.Field(i))
		}
	case reflect.Slice, reflect.Array:
		for i := 0; i < val.Len(); i++ {
			walkValue(val.Index(i))
		}
	case reflect.Map:
		for _, key := range val.MapKeys() {
			walkValue(val.MapIndex(key))
		}
	case reflect.Chan:
		for v, ok := val.Recv(); ok; v, ok = val.Recv() {
			walkValue(v)
		}
	case reflect.Func:
		valFnResult := val.Call(nil)
		for _, res := range valFnResult {
			walkValue(res)
		}
	}
}
```

## Подводим итоги

- Познакомились с некоторыми понятиями пакета `reflect`.
- С помощью рекурсии обходили произвольные структуры данных.
- Сделали рефакторинг, который задним числом оказался неудачным, но не слишком из-за этого расстроились. Когда работаешь итерациями и с тестами, это не так уж страшно.
- Мы затронули лишь малую часть рефлексии. [В блоге Go есть отличная статья с подробностями](https://blog.golang.org/laws-of-reflection).
- Теперь, когда вы знаете о рефлексии, старайтесь изо всех сил её не использовать.

### Известное ограничение: циклические ссылки

Наша `walk` упадёт с переполнением стека, если передать ей структуру, которая содержит указатель на саму себя (или любой цикл из указателей). Например:

```go
type Person struct {
    Name   string
    Friend *Person
}
p := Person{Name: "Alice"}
p.Friend = &p  // cycle!
walk(p, fn)  // fatal error: stack overflow
```

Исправить это оставляем вам в качестве упражнения. Стандартный подход — запоминать адреса указателей, которые уже посещены, и пропускать их при повторном заходе. Понадобится `map[uintptr]bool` — `uintptr` это числовой адрес указателя; для значений-указателей его можно получить через `reflect.Value.Pointer()`. Мапа должна жить на протяжении всего обхода, так что понадобится внутренний хелпер, который принимает её параметром, а публичная `walk` будет создавать мапу и вызывать его.
