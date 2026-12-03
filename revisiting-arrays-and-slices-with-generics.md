# Снова о массивах и слайсах, теперь с дженериками

**[Код этой главы продолжает главу «Массивы и слайсы», его можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/arrays)**

Взгляните на `SumAll` и `SumAllTails`, которые мы написали в главе [о массивах и слайсах](arrays-and-slices.md). Если своей версии у вас не осталось, скопируйте код из главы [о массивах и слайсах](arrays-and-slices.md) вместе с тестами.

```go
// Sum calculates the total from a slice of numbers.
func Sum(numbers []int) int {
	var sum int
	for _, number := range numbers {
		sum += number
	}
	return sum
}

// SumAllTails calculates the sums of all but the first number given a collection of slices.
func SumAllTails(numbersToSum ...[]int) []int {
	var sums []int
	for _, numbers := range numbersToSum {
		if len(numbers) == 0 {
			sums = append(sums, 0)
		} else {
			tail := numbers[1:]
			sums = append(sums, Sum(tail))
		}
	}

	return sums
}
```

Видите повторяющийся шаблон?

- Создаём какое-то «начальное» значение результата.
- Проходим по коллекции и применяем к результату и очередному элементу слайса какую-то операцию (или функцию), получая новое значение результата.
- Возвращаем результат.

Эта идея хорошо знакома любителям функционального программирования. Её часто называют reduce или [fold (свёртка)](https://en.wikipedia.org/wiki/Fold_(higher-order_function)).

> В функциональном программировании свёртка (fold; также reduce, accumulate, aggregate, compress или inject) — это семейство функций высшего порядка, которые обходят рекурсивную структуру данных и с помощью заданной комбинирующей операции заново объединяют результаты рекурсивной обработки её составных частей, формируя возвращаемое значение. Обычно свёртке передают комбинирующую функцию, корневой узел структуры данных и, возможно, значения по умолчанию на определённые случаи. Затем свёртка последовательно объединяет элементы иерархии структуры данных, систематически применяя эту функцию.

Функции высшего порядка в Go были всегда, а с версии 1.18 появились ещё и [дженерики](./generics.md). Так что теперь можно написать некоторые из функций, о которых давно говорят в нашей профессии. Прятать голову в песок нет смысла: за пределами экосистемы Go это очень распространённая абстракция, и разобраться в ней полезно.

Знаю, кто-то из вас сейчас наверняка поморщился.

> Go должен быть простым

**Не путайте лёгкость с простотой**. Писать циклы и копипастить код легко, но это не обязательно просто. Подробнее о разнице между простым и лёгким — в [великолепном докладе Рича Хики Simple Made Easy](https://www.youtube.com/watch?v=SxdOUGdseq4).

**Не путайте непривычность со сложностью**. Fold/reduce поначалу может звучать пугающе и слишком по-научному, но на самом деле это просто абстракция над очень частой операцией: взять коллекцию и свести её к одному значению. Если присмотреться, вы наверняка делаете это _постоянно_.

## Рефакторинг с дженериками

С блестящими новыми фичами языка люди часто ошибаются одинаково: начинают ими пользоваться, не имея конкретного сценария. И действуют по догадкам и наитию.

К счастью, наши «полезные» функции уже написаны и покрыты тестами. Так что на этапе рефакторинга мы можем спокойно экспериментировать: какую бы идею мы ни пробовали, юнит-тесты покажут, есть ли от неё толк.

Если использовать дженерики как инструмент упрощения кода на этапе рефакторинга, вы с куда большей вероятностью придёте к полезным улучшениям, а не к преждевременным абстракциям.

Мы можем безопасно пробовать разное и перезапускать тесты. Понравилось изменение — коммитим. Не понравилось — просто откатываем. Эта свобода экспериментировать — одно из по-настоящему огромных преимуществ TDD.

С синтаксисом дженериков вы уже знакомы [по предыдущей главе](generics.md), так что попробуйте написать собственную функцию `Reduce` и использовать её внутри `Sum` и `SumAllTails`.

### Подсказки

Если сначала подумать об аргументах функции, круг правильных решений сильно сузится
  - Массив, который нужно свернуть
  - Какая-то комбинирующая функция

Reduce — невероятно хорошо описанный шаблон, изобретать велосипед незачем. [Почитайте Википедию, особенно раздел про списки](https://en.wikipedia.org/wiki/Fold_(higher-order_function)): он подскажет, какой ещё аргумент вам понадобится.

> На практике удобно и естественно иметь начальное значение

### Мой первый вариант `Reduce`

```go
func Reduce[A any](collection []A, f func(A, A) A, initialValue A) A {
	var result = initialValue
	for _, x := range collection {
		result = f(result, x)
	}
	return result
}
```

Reduce ухватывает самую _суть_ шаблона: это функция, которая принимает коллекцию, накапливающую функцию и начальное значение и возвращает одно значение. Никаких отвлекающих деталей про конкретные типы.

Если вы понимаете синтаксис дженериков, разобраться, что делает эта функция, будет несложно. А благодаря общепринятому названию `Reduce` её назначение поймут и программисты, пришедшие из других языков.

### Применение

```go
// Sum calculates the total from a slice of numbers.
func Sum(numbers []int) int {
	add := func(acc, x int) int { return acc + x }
	return Reduce(numbers, add, 0)
}

// SumAllTails calculates the sums of all but the first number given a collection of slices.
func SumAllTails(numbers ...[]int) []int {
	sumTail := func(acc, x []int) []int {
		if len(x) == 0 {
			return append(acc, 0)
		} else {
			tail := x[1:]
			return append(acc, Sum(tail))
		}
	}

	return Reduce(numbers, sumTail, []int{})
}
```

Теперь `Sum` и `SumAllTails` описывают суть своих вычислений функциями, объявленными в первой строке каждой из них. А сам проход вычисления по коллекции спрятан внутри `Reduce`.

## Где ещё пригодится reduce

С помощью тестов можно поиграть с нашей функцией reduce и посмотреть, насколько она переиспользуемая. Я скопировал сюда обобщённые функции проверок из предыдущей главы.

```go
func TestReduce(t *testing.T) {
	t.Run("multiplication of all elements", func(t *testing.T) {
		multiply := func(x, y int) int {
			return x * y
		}

		AssertEqual(t, Reduce([]int{1, 2, 3}, multiply, 1), 6)
	})

	t.Run("concatenate strings", func(t *testing.T) {
		concatenate := func(x, y string) string {
			return x + y
		}

		AssertEqual(t, Reduce([]string{"a", "b", "c"}, concatenate, ""), "abc")
	})
}
```

### Нулевое значение

Пример с умножением показывает, зачем `Reduce` принимает значение по умолчанию аргументом. Если бы мы полагались на значение по умолчанию для `int` в Go, то есть на 0, то умножили бы начальное значение на 0, а потом и все следующие, и всегда получали бы 0. Если же задать 1, первый элемент слайса останется как есть, а дальше результат будет умножаться на следующие элементы.

Если хотите блеснуть перед друзьями-гиками, называйте это [нейтральным элементом](https://en.wikipedia.org/wiki/Identity_element).

> В математике нейтральный (или единичный) элемент бинарной операции на множестве — это такой элемент множества, который оставляет любой элемент множества неизменным при применении операции.

Для сложения нейтральный элемент — 0.

`1 + 0 = 1`

Для умножения — 1.

`1 * 1 = 1`

## А если нужно свернуть в тип, отличный от `A`?

Допустим, у нас есть список транзакций `Transaction`, и нам нужна функция, которая по ним и по имени человека посчитает его банковский баланс.

Пойдём по TDD.

## Сначала пишем тест

```go
func TestBadBank(t *testing.T) {
	transactions := []Transaction{
		{
			From: "Chris",
			To:   "Riya",
			Sum:  100,
		},
		{
			From: "Adil",
			To:   "Chris",
			Sum:  25,
		},
	}

	AssertEqual(t, BalanceFor(transactions, "Riya"), 100)
	AssertEqual(t, BalanceFor(transactions, "Chris"), -75)
	AssertEqual(t, BalanceFor(transactions, "Adil"), -25)
}
```

## Пробуем запустить тест
```
# github.com/quii/learn-go-with-tests/arrays/v8 [github.com/quii/learn-go-with-tests/arrays/v8.test]
./bad_bank_test.go:6:20: undefined: Transaction
./bad_bank_test.go:18:14: undefined: BalanceFor
```

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Ни типов, ни функций у нас пока нет — добавим их, чтобы тест запустился.

```go
type Transaction struct {
	From string
	To   string
	Sum  float64
}

func BalanceFor(transactions []Transaction, name string) float64 {
	return 0.0
}
```

Запустив тест, вы увидите:

```
=== RUN   TestBadBank
    bad_bank_test.go:19: got 0, want 100
    bad_bank_test.go:20: got 0, want -75
    bad_bank_test.go:21: got 0, want -25
--- FAIL: TestBadBank (0.00s)
```

## Пишем ровно столько кода, чтобы тест прошёл

Сначала напишем код так, будто функции `Reduce` у нас нет.

```go
func BalanceFor(transactions []Transaction, name string) float64 {
	var balance float64
	for _, t := range transactions {
		if t.From == name {
			balance -= t.Sum
		}
		if t.To == name {
			balance += t.Sum
		}
	}
	return balance
}
```

## Рефакторинг

Самое время проявить дисциплину и закоммитить работу. У нас есть работающий софт, готовый бросить вызов Monzo, Barclays и прочим.

Работа закоммичена, так что теперь можно с ней поиграть и попробовать на этапе рефакторинга разные идеи. Справедливости ради, код у нас и так неплохой, но ради упражнения я хочу показать тот же код с `Reduce`.

```go
func BalanceFor(transactions []Transaction, name string) float64 {
	adjustBalance := func(currentBalance float64, t Transaction) float64 {
		if t.From == name {
			return currentBalance - t.Sum
		}
		if t.To == name {
			return currentBalance + t.Sum
		}
		return currentBalance
	}
	return Reduce(transactions, adjustBalance, 0.0)
}
```

Но это не скомпилируется.

```
./bad_bank.go:19:35: type func(acc float64, t Transaction) float64 of adjustBalance does not match inferred type func(Transaction, Transaction) Transaction for func(A, A) A
```

Дело в том, что мы пытаемся свернуть коллекцию в _другой_ тип, не тот, что у её элементов. Звучит страшно, но на деле нужно всего лишь поправить сигнатуру `Reduce`. Тело функции менять не придётся, как и существующие вызовы.

```go
func Reduce[A, B any](collection []A, f func(B, A) B, initialValue B) B {
	var result = initialValue
	for _, x := range collection {
		result = f(result, x)
	}
	return result
}
```

Мы добавили второй параметр типа и тем самым ослабили ограничения `Reduce`. Теперь с помощью `Reduce` можно свернуть коллекцию `A` в `B`. В нашем случае — `Transaction` в `float64`.

`Reduce` стала универсальнее и переиспользуемее, но по-прежнему типобезопасна. Запустите тесты ещё раз: они должны скомпилироваться и пройти.

## Расширяем банк

Ради интереса я решил сделать код банка поудобнее. Процесс TDD для краткости опущу.

```go
func TestBadBank(t *testing.T) {
	var (
		riya  = Account{Name: "Riya", Balance: 100}
		chris = Account{Name: "Chris", Balance: 75}
		adil  = Account{Name: "Adil", Balance: 200}

		transactions = []Transaction{
			NewTransaction(chris, riya, 100),
			NewTransaction(adil, chris, 25),
		}
	)

	newBalanceFor := func(account Account) float64 {
		return NewBalanceFor(account, transactions).Balance
	}

	AssertEqual(t, newBalanceFor(riya), 200)
	AssertEqual(t, newBalanceFor(chris), 0)
	AssertEqual(t, newBalanceFor(adil), 175)
}
```

А вот обновлённый код

```go
package main

type Transaction struct {
	From string
	To   string
	Sum  float64
}

func NewTransaction(from, to Account, sum float64) Transaction {
	return Transaction{From: from.Name, To: to.Name, Sum: sum}
}

type Account struct {
	Name    string
	Balance float64
}

func NewBalanceFor(account Account, transactions []Transaction) Account {
	return Reduce(
		transactions,
		applyTransaction,
		account,
	)
}

func applyTransaction(a Account, transaction Transaction) Account {
	if transaction.From == a.Name {
		a.Balance -= transaction.Sum
	}
	if transaction.To == a.Name {
		a.Balance += transaction.Sum
	}
	return a
}
```

Мне кажется, это отлично показывает силу концепций вроде `Reduce`. `NewBalanceFor` выглядит более _декларативно_: она описывает, _что_ происходит, а не _как_. Читая код, мы часто прыгаем по куче файлов и пытаемся понять, _что_ происходит, а не _как_. Такой стиль кода в этом здорово помогает.

Если захочу вникнуть в детали — пожалуйста: я вижу _бизнес-логику_ `applyTransaction` и не отвлекаюсь на циклы и изменение состояния. Этим отдельно занимается `Reduce`.


### Fold/reduce — штука довольно универсальная

С `Reduce` (или `Fold`) возможности безграничны™️. Это распространённый шаблон не просто так, и он годится не только для арифметики или склеивания строк. Попробуйте применить его ещё где-нибудь.

- Почему бы не смешать несколько `color.RGBA` в один цвет?
- Подсчитайте число голосов в опросе или товаров в корзине.
- Да почти что угодно, где нужно обработать список.

## Find

Теперь в Go есть дженерики. Вместе с функциями высшего порядка они помогают избавиться от изрядной доли шаблонного кода, а наши системы становится проще понимать и поддерживать.

Больше не нужно писать отдельную функцию `Find` для каждого типа коллекции, в которой хочется что-то искать: достаточно переиспользовать или один раз написать функцию `Find`. Если вы разобрались с функцией `Reduce` выше, написать `Find` будет проще простого.

Вот тест

```go
func TestFind(t *testing.T) {
	t.Run("find first even number", func(t *testing.T) {
		numbers := []int{1, 2, 3, 4, 5, 6, 7, 8, 9, 10}

		firstEvenNumber, found := Find(numbers, func(x int) bool {
			return x%2 == 0
		})
		AssertTrue(t, found)
		AssertEqual(t, firstEvenNumber, 2)
	})
}
```

А вот реализация

```go
func Find[A any](items []A, predicate func(A) bool) (value A, found bool) {
	for _, v := range items {
		if predicate(v) {
			return v, true
		}
	}
	return
}
```

И снова: раз функция принимает обобщённый тип, её можно переиспользовать как угодно

```go
type Person struct {
	Name string
}

t.Run("Find the best programmer", func(t *testing.T) {
	people := []Person{
		Person{Name: "Kent Beck"},
		Person{Name: "Martin Fowler"},
		Person{Name: "Chris James"},
	}

	king, found := Find(people, func(p Person) bool {
		return strings.Contains(p.Name, "Chris")
	})

	AssertTrue(t, found)
	AssertEqual(t, king, Person{Name: "Chris James"})
})
```

Как видите, код безупречен.

## Подводим итоги

Если применять их со вкусом, такие функции высшего порядка сделают код проще для чтения и поддержки. Но помните простое правило:

С помощью TDD выводите реальное, конкретное поведение, которое вам действительно нужно. А уже на этапе рефакторинга вы, _возможно_, обнаружите полезные абстракции, которые помогут навести порядок в коде.

Приучайтесь сочетать TDD с хорошими привычками работы с системой контроля версий. Коммитьте, когда тест проходит, _до_ того как браться за рефакторинг. Тогда, если что-то пойдёт не так, вы легко вернётесь к рабочему состоянию.

### Названия важны

Не поленитесь заглянуть за пределы Go, чтобы не изобретать заново шаблоны, у которых уже есть устоявшееся название.

Пишете функцию, которая принимает коллекцию `A` и превращает её в `B`? Не называйте её `Convert`: это [`Map`](https://en.wikipedia.org/wiki/Map_(higher-order_function)). «Правильные» названия снижают когнитивную нагрузку на коллег, да и искать по ним дополнительные материалы проще.

### Это же не идиоматично?

Постарайтесь сохранять непредвзятость.

Идиомы Go не изменятся, да и не должны меняться _радикально_ из-за появления дженериков. Но меняться они _будут_ — потому что меняется сам язык! Тут спорить не о чем.

Фраза

> Это не идиоматично

без подробностей ничего не даёт: с ней нельзя ничего сделать, особенно когда речь о новых возможностях языка.

Обсуждайте с коллегами шаблоны и стиль кода по существу, а не по догме. Пока у вас есть хорошо спроектированные тесты, вы всегда сможете отрефакторить и поменять код, когда поймёте, что лучше подходит вам и вашей команде.

### Что почитать

Свёртка — одно из по-настоящему фундаментальных понятий computer science. Вот несколько интересных материалов, если хотите копнуть глубже:
- [Wikipedia: Fold](https://en.wikipedia.org/wiki/Fold)
- [A tutorial on the universality and expressiveness of fold](http://www.cs.nott.ac.uk/~pszgmh/fold.pdf)
