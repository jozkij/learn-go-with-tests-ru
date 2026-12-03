# Дженерики

**[Весь код этой главы можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/generics)**

Эта глава познакомит вас с дженериками, развеет сомнения, которые у вас могут быть на их счёт, и подскажет, как в будущем упростить часть вашего кода. Прочитав её, вы научитесь писать:

- Функцию, которая принимает обобщённые аргументы
- Обобщённую структуру данных


## Собственные хелперы для тестов (`AssertEqual`, `AssertNotEqual`)

Чтобы разобраться с дженериками, напишем несколько хелперов для тестов.

### Проверяем целые числа

Начнём с чего-нибудь простого и будем итерациями двигаться к цели

```go
import "testing"

func TestAssertFunctions(t *testing.T) {
	t.Run("asserting on integers", func(t *testing.T) {
		AssertEqual(t, 1, 1)
		AssertNotEqual(t, 1, 2)
	})
}

func AssertEqual(t *testing.T, got, want int) {
	t.Helper()
	if got != want {
		t.Errorf("got %d, want %d", got, want)
	}
}

func AssertNotEqual(t *testing.T, got, want int) {
	t.Helper()
	if got == want {
		t.Errorf("didn't want %d", got)
	}
}
```


### Проверяем строки

Проверять на равенство целые числа — это здорово, но что если мы хотим проверять `string`?

```go
t.Run("asserting on strings", func(t *testing.T) {
	AssertEqual(t, "hello", "hello")
	AssertNotEqual(t, "hello", "Grace")
})
```

Получим ошибку

```
# github.com/quii/learn-go-with-tests/generics [github.com/quii/learn-go-with-tests/generics.test]
./generics_test.go:12:18: cannot use "hello" (untyped string constant) as int value in argument to AssertEqual
./generics_test.go:13:21: cannot use "hello" (untyped string constant) as int value in argument to AssertNotEqual
./generics_test.go:13:30: cannot use "Grace" (untyped string constant) as int value in argument to AssertNotEqual
```

Если внимательно прочитать ошибку, станет видно, что компилятор жалуется: мы пытаемся передать `string` в функцию, которая ждёт `integer`.

#### Вспомним про типобезопасность

Если вы читали предыдущие главы книги или работали со статически типизированными языками, это не должно вас удивить. Компилятор Go ожидает, что, когда вы пишете функции, структуры и т. д., вы описываете, с какими типами хотите работать.

Нельзя передать `string` в функцию, которая ждёт `integer`.

Это может показаться лишними церемониями, но на деле очень помогает. Описывая эти ограничения, вы:

- Упрощаете реализацию функции. Сообщая компилятору, с какими типами вы работаете, вы **сужаете число возможных корректных реализаций**. Нельзя «сложить» `Person` и `BankAccount`. Нельзя перевести `integer` в верхний регистр. В разработке ограничения часто очень полезны.
- Не рискуете случайно передать в функцию не те данные.

Go позволяет абстрагироваться от конкретных типов с помощью [интерфейсов](./structs-methods-and-interfaces.md): можно проектировать функции, которые принимают не конкретные типы, а типы с нужным вам поведением. Это даёт некоторую гибкость и сохраняет типобезопасность.

### Функция, которая принимает строку или целое число? (Да и вообще что угодно)

Ещё один способ сделать функции гибче — объявить тип аргумента как `interface{}`, то есть «что угодно».

Попробуйте поменять сигнатуры на этот тип.

```go
func AssertEqual(got, want interface{})

func AssertNotEqual(got, want interface{})

```

Теперь тесты должны компилироваться и проходить. Если попробовать их сломать, вывод получится так себе: мы печатаем сообщения через целочисленный формат `%d`. Поменяйте его на универсальный `%+v`, чтобы любое значение выводилось нормально.

### Проблема с `interface{}`

Наши функции `AssertX` довольно наивны, но по идее не так уж сильно отличаются от того, как [эту возможность предлагают другие популярные библиотеки](https://github.com/matryer/is/blob/master/is.go#L160)

```go
func (is *I) Equal(a, b interface{})
```

Так в чём же проблема?

С `interface{}` компилятор не может помочь нам при написании кода: мы ничего полезного не сообщаем ему о типах того, что передаём в функцию. Попробуйте сравнить два разных типа.

```go
AssertEqual(1, "1")
```

Здесь нам это сходит с рук: тест компилируется и, как мы и рассчитывали, падает, хотя сообщение об ошибке `got 1, want 1` невнятное. Но хотим ли мы вообще уметь сравнивать строки с целыми числами? А `Person` с `Airport`?

Писать функции, которые принимают `interface{}`, бывает очень непросто, и в них легко наделать ошибок: мы _потеряли_ ограничения, и на этапе компиляции понятия не имеем, с какими данными имеем дело.

А значит, **компилятор нам не помощник**, и куда вероятнее появятся **ошибки во время выполнения**. Они могут задеть пользователей, привести к сбоям или к чему похуже.

Часто разработчикам приходится использовать рефлексию, чтобы реализовать такие, кхм, обобщённые функции. Такой код сложно читать и писать, и он может ударить по производительности программы.

## Собственные хелперы для тестов на дженериках

В идеале мы не хотим писать отдельную функцию `AssertX` для каждого типа, с которым сталкиваемся. Хочется иметь _одну_ функцию `AssertEqual`, которая работает с _любым_ типом, но не даёт сравнивать [яблоки с апельсинами](https://en.wikipedia.org/wiki/Apples_and_oranges).

Дженерики позволяют строить абстракции (как интерфейсы), **описывая ограничения**. С ними можно писать функции почти такие же гибкие, как с `interface{}`, но при этом сохранить типобезопасность и сделать их удобнее для вызывающего кода.

```go
func TestAssertFunctions(t *testing.T) {
	t.Run("asserting on integers", func(t *testing.T) {
		AssertEqual(t, 1, 1)
		AssertNotEqual(t, 1, 2)
	})

	t.Run("asserting on strings", func(t *testing.T) {
		AssertEqual(t, "hello", "hello")
		AssertNotEqual(t, "hello", "Grace")
	})

	// AssertEqual(t, 1, "1") // uncomment to see the error
}

func AssertEqual[T comparable](t *testing.T, got, want T) {
	t.Helper()
	if got != want {
		t.Errorf("got %v, want %v", got, want)
	}
}

func AssertNotEqual[T comparable](t *testing.T, got, want T) {
	t.Helper()
	if got == want {
		t.Errorf("didn't want %v", got)
	}
}
```

Чтобы написать обобщённую функцию в Go, нужно указать «параметры типа». Это просто мудрёный способ сказать «опиши свой обобщённый тип и дай ему имя».

У нас тип параметра типа — `comparable`, а имя ему мы дали `T`. Через это имя мы описываем типы аргументов функции (`got, want T`).

Мы используем `comparable`, потому что хотим сообщить компилятору: в функции мы будем применять операторы `==` и `!=` к значениям типа `T`, нам нужно сравнивать! Если поменять тип на `any`,

```go
func AssertNotEqual[T any](got, want T)
```

получим такую ошибку:

```
prog.go2:15:5: cannot compare got != want (operator != not defined for T)
```

И это вполне логично: эти операторы нельзя применять к каждому (или `any`) типу.

### Обобщённая функция с [`T any`](https://go.googlesource.com/proposal/+/refs/heads/master/design/go2draft-type-parameters.md#the-constraint) — то же самое, что `interface{}`?

Возьмём две функции

```go
func GenericFoo[T any](x, y T)
```

```go
func InterfaceyFoo(x, y interface{})
```

Какой здесь смысл в дженериках? Разве `any` не описывает... что угодно?

С точки зрения ограничений `any` действительно означает «что угодно», как и `interface{}`. Более того, `any` появился в 1.18 и _это просто псевдоним для `interface{}`_.

Разница в том, что в обобщённой версии _вы всё равно описываете конкретный тип_. А значит, мы всё ещё ограничили функцию: она работает только с _одним_ типом.

То есть `InterfaceyFoo` можно вызвать с любым сочетанием типов (например, `InterfaceyFoo(apple, orange)`). А вот `GenericFoo` по-прежнему кое-что ограничивает: мы сказали, что она работает только с _одним_ типом, `T`.

Можно:

- `GenericFoo(apple1, apple2)`
- `GenericFoo(orange1, orange2)`
- `GenericFoo(1, 2)`
- `GenericFoo("one", "two")`

Нельзя (не скомпилируется):

- `GenericFoo(apple1, orange1)`
- `GenericFoo("1", 1)`

Если функция возвращает обобщённый тип, вызывающий код может использовать значение как есть, без утверждения типа. Когда же функция возвращает `interface{}`, компилятор ничего не может гарантировать насчёт типа.

## Дальше: обобщённые типы данных

Сделаем тип данных [стек](https://en.wikipedia.org/wiki/Stack_(abstract_data_type)). С точки зрения требований стек понять несложно. Это набор элементов: вы кладёте их «наверх» через `Push`, а чтобы достать обратно, снимаете их сверху через `Pop` (LIFO — last in, first out, «последним пришёл — первым ушёл»).

Ради краткости я опустил процесс TDD, который привёл меня к следующему коду стека `int` и стека `string`.

```go
type StackOfInts struct {
	values []int
}

func (s *StackOfInts) Push(value int) {
	s.values = append(s.values, value)
}

func (s *StackOfInts) IsEmpty() bool {
	return len(s.values) == 0
}

func (s *StackOfInts) Pop() (int, bool) {
	if s.IsEmpty() {
		return 0, false
	}

	index := len(s.values) - 1
	el := s.values[index]
	s.values = s.values[:index]
	return el, true
}

type StackOfStrings struct {
	values []string
}

func (s *StackOfStrings) Push(value string) {
	s.values = append(s.values, value)
}

func (s *StackOfStrings) IsEmpty() bool {
	return len(s.values) == 0
}

func (s *StackOfStrings) Pop() (string, bool) {
	if s.IsEmpty() {
		return "", false
	}

	index := len(s.values) - 1
	el := s.values[index]
	s.values = s.values[:index]
	return el, true
}
```

Чтобы было проще, я добавил ещё пару функций-проверок

```go
func AssertTrue(t *testing.T, got bool) {
	t.Helper()
	if !got {
		t.Errorf("got %v, want true", got)
	}
}

func AssertFalse(t *testing.T, got bool) {
	t.Helper()
	if got {
		t.Errorf("got %v, want false", got)
	}
}
```

А вот и тесты

```go
func TestStack(t *testing.T) {
	t.Run("integer stack", func(t *testing.T) {
		myStackOfInts := new(StackOfInts)

		// check stack is empty
		AssertTrue(t, myStackOfInts.IsEmpty())

		// add a thing, then check it's not empty
		myStackOfInts.Push(123)
		AssertFalse(t, myStackOfInts.IsEmpty())

		// add another thing, pop it back again
		myStackOfInts.Push(456)
		value, _ := myStackOfInts.Pop()
		AssertEqual(t, value, 456)
		value, _ = myStackOfInts.Pop()
		AssertEqual(t, value, 123)
		AssertTrue(t, myStackOfInts.IsEmpty())
	})

	t.Run("string stack", func(t *testing.T) {
		myStackOfStrings := new(StackOfStrings)

		// check stack is empty
		AssertTrue(t, myStackOfStrings.IsEmpty())

		// add a thing, then check it's not empty
		myStackOfStrings.Push("123")
		AssertFalse(t, myStackOfStrings.IsEmpty())

		// add another thing, pop it back again
		myStackOfStrings.Push("456")
		value, _ := myStackOfStrings.Pop()
		AssertEqual(t, value, "456")
		value, _ = myStackOfStrings.Pop()
		AssertEqual(t, value, "123")
		AssertTrue(t, myStackOfStrings.IsEmpty())
	})
}
```

### Проблемы

- Код `StackOfStrings` и `StackOfInts` почти одинаковый. Дублирование — не всегда конец света, но это лишний код, который надо читать, писать и поддерживать.
- Раз логика дублируется в двух типах, пришлось дублировать и тесты.

На самом деле мы хотим выразить _идею_ стека в одном типе и иметь для него один набор тестов. Сейчас мы занимаемся рефакторингом, а значит, тесты менять нельзя: поведение должно остаться прежним.

Без дженериков мы _могли бы_ сделать так

```go
type StackOfInts = Stack
type StackOfStrings = Stack

type Stack struct {
	values []interface{}
}

func (s *Stack) Push(value interface{}) {
	s.values = append(s.values, value)
}

func (s *Stack) IsEmpty() bool {
	return len(s.values) == 0
}

func (s *Stack) Pop() (interface{}, bool) {
	if s.IsEmpty() {
		var zero interface{}
		return zero, false
	}

	index := len(s.values) - 1
	el := s.values[index]
	s.values = s.values[:index]
	return el, true
}
```

- Мы сделали прежние `StackOfInts` и `StackOfStrings` псевдонимами нового общего типа `Stack`
- Мы лишили `Stack` типобезопасности: теперь `values` — это [слайс](https://github.com/quii/learn-go-with-tests/blob/main/arrays-and-slices.md) `interface{}`

Чтобы попробовать этот код, придётся убрать ограничения типов из наших функций-проверок:

```go
func AssertEqual(t *testing.T, got, want interface{})
```

Если так сделать, тесты по-прежнему проходят. Кому нужны эти дженерики?

### Чем плохо выбрасывать типобезопасность

Первая проблема та же, что и с `AssertEquals`, — мы потеряли типобезопасность. Теперь я могу положить через `Push` яблоки в стек апельсинов.

Даже если нам хватит дисциплины так не делать, работать с таким кодом всё равно неприятно: **методы, которые возвращают `interface{}`, — это сущий кошмар**.

Добавьте такой тест:

```go
t.Run("interface stack DX is horrid", func(t *testing.T) {
	myStackOfInts := new(StackOfInts)

	myStackOfInts.Push(1)
	myStackOfInts.Push(2)
	firstNum, _ := myStackOfInts.Pop()
	secondNum, _ := myStackOfInts.Pop()
	AssertEqual(t, firstNum+secondNum, 3)
})
```

Получим ошибку компиляции, которая наглядно показывает, чем плоха потеря типобезопасности:

```
invalid operation: operator + not defined on firstNum (variable of type interface{})
```

Когда `Pop` возвращает `interface{}`, у компилятора нет никакой информации о данных, и это сильно ограничивает наши возможности. Он не знает, что там должно быть целое число, поэтому не даёт использовать оператор `+`.

Чтобы обойти это, вызывающему коду приходится делать [утверждение типа](https://golang.org/ref/spec#Type_assertions) для каждого значения.

```go
t.Run("interface stack dx is horrid", func(t *testing.T) {
	myStackOfInts := new(StackOfInts)

	myStackOfInts.Push(1)
	myStackOfInts.Push(2)
	firstNum, _ := myStackOfInts.Pop()
	secondNum, _ := myStackOfInts.Pop()

	// get our ints from out interface{}
	reallyFirstNum, ok := firstNum.(int)
	AssertTrue(t, ok) // need to check we definitely got an int out of the interface{}

	reallySecondNum, ok := secondNum.(int)
	AssertTrue(t, ok) // and again!

	AssertEqual(t, reallyFirstNum+reallySecondNum, 3)
})
```

И так мучиться пришлось бы каждому, кто будет пользоваться нашей реализацией `Stack`. Фу.

### Обобщённые структуры данных спешат на помощь

Как и аргументы функций, структуры данных тоже можно сделать обобщёнными.

Вот новая реализация `Stack` на обобщённом типе.

```go
type Stack[T any] struct {
	values []T
}

func (s *Stack[T]) Push(value T) {
	s.values = append(s.values, value)
}

func (s *Stack[T]) IsEmpty() bool {
	return len(s.values) == 0
}

func (s *Stack[T]) Pop() (T, bool) {
	if s.IsEmpty() {
		var zero T
		return zero, false
	}

	index := len(s.values) - 1
	el := s.values[index]
	s.values = s.values[:index]
	return el, true
}
```

А вот тесты: они работают так, как нам хотелось, и с полной типобезопасностью.

```go
func TestStack(t *testing.T) {
	t.Run("integer stack", func(t *testing.T) {
		myStackOfInts := new(Stack[int])

		// check stack is empty
		AssertTrue(t, myStackOfInts.IsEmpty())

		// add a thing, then check it's not empty
		myStackOfInts.Push(123)
		AssertFalse(t, myStackOfInts.IsEmpty())

		// add another thing, pop it back again
		myStackOfInts.Push(456)
		value, _ := myStackOfInts.Pop()
		AssertEqual(t, value, 456)
		value, _ = myStackOfInts.Pop()
		AssertEqual(t, value, 123)
		AssertTrue(t, myStackOfInts.IsEmpty())

		// can get the numbers we put in as numbers, not untyped interface{}
		myStackOfInts.Push(1)
		myStackOfInts.Push(2)
		firstNum, _ := myStackOfInts.Pop()
		secondNum, _ := myStackOfInts.Pop()
		AssertEqual(t, firstNum+secondNum, 3)
	})
}
```

Заметьте: синтаксис объявления обобщённых структур данных такой же, как у обобщённых аргументов функций.

```go
type Stack[T any] struct {
	values []T
}
```

Всё _почти_ как раньше, только теперь мы говорим, что **тип стека ограничивает, с какими значениями можно работать**.

Как только вы создали `Stack[Orange]` или `Stack[Apple]`, методы стека будут принимать и возвращать только тот тип, с которым работает этот стек:

```go
func (s *Stack[T]) Pop() (T, bool)
```

Можно представить, что реализации как будто генерируются за вас в зависимости от того, какой стек вы создаёте:

```go
func (s *Stack[Orange]) Pop() (Orange, bool)
```

```go
func (s *Stack[Apple]) Pop() (Apple, bool)
```

Раз мы провели этот рефакторинг, тест стека строк можно смело удалить: незачем снова и снова доказывать одну и ту же логику.

Обратите внимание: пока что, вызывая обобщённые функции, мы ни разу не указывали обобщённые типы. Например, при вызове `AssertEqual[T]` не нужно говорить, что такое `T`, — компилятор выводит его из аргументов. Если же вывести типы не получается, их нужно указать при вызове. Синтаксис тот же, что и при объявлении функции: типы пишутся в квадратных скобках перед аргументами.

Для конкретного примера сделаем конструктор для `Stack[T]`.
```go
func NewStack[T any]() *Stack[T] {
	return new(Stack[T])
}
```
Чтобы с его помощью создать, например, стек int и стек строк, вызываем его так:
```go
myStackOfInts := NewStack[int]()
myStackOfStrings := NewStack[string]()
```

Вот реализация `Stack` и тесты после добавления конструктора.

```go
type Stack[T any] struct {
	values []T
}

func NewStack[T any]() *Stack[T] {
	return new(Stack[T])
}

func (s *Stack[T]) Push(value T) {
	s.values = append(s.values, value)
}

func (s *Stack[T]) IsEmpty() bool {
	return len(s.values) == 0
}

func (s *Stack[T]) Pop() (T, bool) {
	if s.IsEmpty() {
		var zero T
		return zero, false
	}

	index := len(s.values) - 1
	el := s.values[index]
	s.values = s.values[:index]
	return el, true
}
```

```go
func TestStack(t *testing.T) {
	t.Run("integer stack", func(t *testing.T) {
		myStackOfInts := NewStack[int]()

		// check stack is empty
		AssertTrue(t, myStackOfInts.IsEmpty())

		// add a thing, then check it's not empty
		myStackOfInts.Push(123)
		AssertFalse(t, myStackOfInts.IsEmpty())

		// add another thing, pop it back again
		myStackOfInts.Push(456)
		value, _ := myStackOfInts.Pop()
		AssertEqual(t, value, 456)
		value, _ = myStackOfInts.Pop()
		AssertEqual(t, value, 123)
		AssertTrue(t, myStackOfInts.IsEmpty())

		// can get the numbers we put in as numbers, not untyped interface{}
		myStackOfInts.Push(1)
		myStackOfInts.Push(2)
		firstNum, _ := myStackOfInts.Pop()
		secondNum, _ := myStackOfInts.Pop()
		AssertEqual(t, firstNum+secondNum, 3)
	})
}
```


С обобщённым типом данных мы:

- Убрали дублирование важной логики.
- Сделали так, что `Pop` возвращает `T`: если создать `Stack[int]`, то из `Pop` на деле вернётся `int`. Теперь можно использовать `+` без акробатики с утверждениями типов.
- Защитились от неправильного использования на этапе компиляции. Через `Push` не получится положить апельсины в стек яблок.

## Подводим итоги

Эта глава должна была дать вам почувствовать синтаксис дженериков и понять, чем они могут быть полезны. Мы написали собственные функции `Assert`, которые можно смело переиспользовать в экспериментах с другими идеями вокруг дженериков. А ещё реализовали простую структуру данных, которая типобезопасно хранит данные любого нужного нам типа.

### В большинстве случаев дженерики проще, чем `interface{}`

Если у вас мало опыта со статически типизированными языками, смысл дженериков может быть не сразу очевиден. Но, надеюсь, примеры из этой главы показали, где Go не так выразителен, как хотелось бы. В частности, с `interface{}` ваш код:

- Менее безопасен (можно смешать яблоки с апельсинами) и требует больше обработки ошибок
- Менее выразителен: `interface{}` ничего не говорит о данных
- Чаще полагается на [рефлексию](https://github.com/quii/learn-go-with-tests/blob/main/reflection.md), утверждения типов и т. п. С таким кодом труднее работать, и в нём легче ошибиться: проверки переезжают с этапа компиляции на время выполнения

Писать на статически типизированном языке — значит описывать ограничения. Если делать это хорошо, код получается не только безопасным и простым в использовании, но и проще в написании, потому что пространство возможных решений меньше.

Дженерики дают нам новый способ выражать ограничения в коде. Как мы увидели, они позволяют объединять и упрощать код так, как до Go 1.18 было невозможно.

### Превратят ли дженерики Go в Java?

- Нет.

В Go-сообществе полно [FUD (fear, uncertainty and doubt — страха, неуверенности и сомнений)](https://en.wikipedia.org/wiki/Fear,_uncertainty,_and_doubt) насчёт того, что дженерики приведут к кошмарным абстракциям и непостижимым кодовым базам. Обычно к этому добавляют оговорку: «пользоваться ими нужно осторожно».

Это правда, но совет не особенно полезный: он верен для любой возможности языка.

Мало кто жалуется, что в Go можно объявлять интерфейсы, хотя они, как и дженерики, — способ описывать ограничения в коде. Описывая интерфейс, вы принимаете проектное решение, которое _может оказаться неудачным_. Дженерики не единственные, с чьей помощью можно написать запутанный и неудобный код.

### Вы уже пользуетесь дженериками

Если вы работали с массивами, слайсами или мапами, вы _уже пользовались обобщённым кодом_.

```
var myApples []Apple
// You can't do this!
append(myApples, Orange{})
```

### Абстракция — не ругательство

Посмеяться над [AbstractSingletonProxyFactoryBean](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/aop/framework/AbstractSingletonProxyFactoryBean.html) легко, но давайте не делать вид, что кодовая база совсем без абстракций — это хорошо. Ваша задача — там, где уместно, _собирать вместе_ связанные понятия, чтобы систему было проще понимать и менять, а не оставлять её грудой разрозненных функций и типов, в которых ничего не ясно.

### [Сначала пусть работает, потом — правильно, потом — быстро](https://wiki.c2.com/?MakeItWorkMakeItRightMakeItFast#:~:text=%22Make%20it%20work%2C%20make%20it,to%20DesignForPerformance%20ahead%20of%20time.)

Проблемы с дженериками начинаются, когда абстрагируются слишком рано, не имея достаточно информации для хороших проектных решений.

Цикл TDD «красный, зелёный, рефакторинг» лучше подсказывает, какой код вам _на самом деле нужен_ для нужного поведения, **вместо того чтобы придумывать абстракции заранее**. Но осторожность всё равно нужна.

Жёстких правил здесь нет, но не спешите делать код обобщённым, пока не увидите полезное обобщение. Создавая разные реализации `Stack`, мы, что важно, начали с _конкретного_ поведения — `StackOfStrings` и `StackOfInts`, — подкреплённого тестами. В _реальном_ коде мы начали замечать настоящие закономерности и, опираясь на тесты, смогли попробовать отрефакторить его в более универсальное решение.

Часто советуют обобщать, только когда видишь один и тот же код три раза. Для начала это кажется неплохим эмпирическим правилом.

В других языках программирования я обычно шёл таким путём:

- Один цикл TDD, чтобы реализовать какое-то поведение
- Ещё один цикл TDD, чтобы проверить другие связанные сценарии

> Хм, эти штуки похожи — но немного дублирования лучше, чем привязка к плохой абстракции

- Переспать с этой мыслью
- Ещё один цикл TDD

> Ладно, хочу попробовать обобщить эту штуку. Слава богу, я такой умный и красивый, потому что использую TDD: могу рефакторить, когда захочу, а сам процесс помог мне понять, какое поведение мне на самом деле нужно, прежде чем я слишком увлёкся проектированием.

- Эта абстракция приятная! Тесты по-прежнему проходят, а код стал проще
- Теперь можно удалить часть тестов: я ухватил _суть_ поведения и убрал лишние детали.
