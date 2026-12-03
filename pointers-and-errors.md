# Указатели и ошибки

[**Весь код этой главы можно найти здесь**](https://github.com/quii/learn-go-with-tests/tree/main/pointers)

В прошлой главе мы познакомились со структурами: они позволяют собрать вместе несколько значений, связанных одним понятием.

Рано или поздно вам захочется хранить в структурах состояние и дать пользователям методы, которые меняют это состояние так, как это контролируете вы.

**Финтех любит Go** и, эм-м, биткоины? Так что давайте покажем, какую потрясающую банковскую систему мы умеем делать.

Сделаем структуру `Wallet`, в которую можно класть `Bitcoin`.

## Сначала пишем тест

```go
func TestWallet(t *testing.T) {

	wallet := Wallet{}

	wallet.Deposit(10)

	got := wallet.Balance()
	want := 10

	if got != want {
		t.Errorf("got %d want %d", got, want)
	}
}
```

В [прошлом примере](structs-methods-and-interfaces.md) мы обращались к полям напрямую, по имени. Но в нашем _очень надёжном кошельке_ мы не хотим выставлять внутреннее состояние напоказ. Доступ к нему пусть идёт через методы.

## Пробуем запустить тест

`./wallet_test.go:7:12: undefined: Wallet`

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Компилятор не знает, что такое `Wallet`, — давайте ему расскажем.

```go
type Wallet struct{}
```

Кошелёк готов, попробуйте снова запустить тест

```
./wallet_test.go:9:8: wallet.Deposit undefined (type Wallet has no field or method Deposit)
./wallet_test.go:11:15: wallet.Balance undefined (type Wallet has no field or method Balance)
```

Нужно объявить эти методы.

Помните: делаем ровно столько, чтобы тесты запустились. Нам важно, чтобы тест падал правильно и с понятным сообщением об ошибке.

```go
func (w Wallet) Deposit(amount int) {

}

func (w Wallet) Balance() int {
	return 0
}
```

Если синтаксис незнаком, вернитесь к главе про структуры.

Теперь тесты должны скомпилироваться и запуститься

`wallet_test.go:15: got 0 want 10`

## Пишем ровно столько кода, чтобы тест прошёл

Чтобы хранить состояние, нам понадобится в структуре какая-нибудь переменная _balance_

```go
type Wallet struct {
	balance int
}
```

В Go, если идентификатор (переменная, тип, функция и т. д.) начинается со строчной буквы, он приватный _за пределами пакета, где объявлен_.

Мы хотим, чтобы это значение могли менять наши методы — и больше никто.

Вспомните: к внутреннему полю `balance` можно обратиться через переменную-«получатель».

```go
func (w Wallet) Deposit(amount int) {
	w.balance += amount
}

func (w Wallet) Balance() int {
	return w.balance
}
```

Карьера в финтехе обеспечена! Запускаем тесты и наслаждаемся зелёным результатом

`wallet_test.go:15: got 0 want 10`

### Что-то не то

Странно: код выглядит так, будто должен работать. Мы прибавляем сумму к балансу, а метод баланса должен вернуть его текущее значение.

В Go **при вызове функции или метода аргументы** _**копируются**_.

Когда мы вызываем `func (w Wallet) Deposit(amount int)`, `w` — это копия того значения, у которого мы вызвали метод.

Если не углубляться в теорию: когда вы создаёте значение — например, кошелёк, — оно хранится где-то в памяти. Узнать _адрес_ этого кусочка памяти можно через `&myVal`.

Поэкспериментируйте: добавьте в код пару отладочных печатей

```go
func TestWallet(t *testing.T) {

	wallet := Wallet{}

	wallet.Deposit(10)

	got := wallet.Balance()

	fmt.Printf("address of balance in test is %p \n", &wallet.balance)

	want := 10

	if got != want {
		t.Errorf("got %d want %d", got, want)
	}
}
```

```go
func (w Wallet) Deposit(amount int) {
	fmt.Printf("address of balance in Deposit is %p \n", &w.balance)
	w.balance += amount
}
```

Плейсхолдер `%p` печатает адрес в памяти в шестнадцатеричной записи с ведущим `0x`, а управляющая последовательность переводит строку. Обратите внимание: указатель (адрес в памяти) на что-то мы получаем, поставив перед именем символ `&`.

Теперь перезапустите тест

```
address of balance in Deposit is 0xc420012268
address of balance in test is 0xc420012260
```

Адреса двух балансов разные. Значит, когда мы меняем баланс внутри кода, мы работаем с копией того, что пришло из теста. Поэтому баланс в тесте и не меняется.

Это можно исправить с помощью _указателей_. [Указатели](https://gobyexample.com/pointers) позволяют _указывать_ на значения и менять их. Так что вместо копии всего кошелька мы возьмём указатель на него — и сможем менять значения в оригинале.

```go
func (w *Wallet) Deposit(amount int) {
	w.balance += amount
}

func (w *Wallet) Balance() int {
	return w.balance
}
```

Разница в том, что тип получателя теперь `*Wallet`, а не `Wallet`. Читается это как «указатель на кошелёк».

Перезапустите тесты — теперь они должны пройти.

Вы можете спросить: а почему они прошли? Мы ведь не разыменовали указатель в функции, вот так:

```go
func (w *Wallet) Balance() int {
	return (*w).balance
}
```

а вроде как обратились к объекту напрямую. На самом деле код выше с `(*w)` абсолютно корректен. Но создатели Go сочли такую запись громоздкой, поэтому язык разрешает писать `w.balance` без явного разыменования. У таких указателей на структуры даже есть своё название — _struct pointers_, и они [разыменовываются автоматически](https://golang.org/ref/spec#Method_values).

Строго говоря, `Balance` можно было не переводить на получатель-указатель: копия баланса тут никому не мешает. Но по соглашению для единообразия у всех методов типа получатели должны быть одинаковыми.

## Рефакторинг

Мы обещали биткоин-кошелёк, а про биткоины пока ни слова. Мы использовали `int` — для подсчёта чего-либо это хороший тип!

Заводить ради этого `struct` — перебор. С точки зрения работы `int` нас устраивает, но он ничего не говорит о смысле значения.

Go позволяет создавать новые типы на основе существующих.

Синтаксис такой: `type MyName OriginalType`

```go
type Bitcoin int

type Wallet struct {
	balance Bitcoin
}

func (w *Wallet) Deposit(amount Bitcoin) {
	w.balance += amount
}

func (w *Wallet) Balance() Bitcoin {
	return w.balance
}
```

```go
func TestWallet(t *testing.T) {

	wallet := Wallet{}

	wallet.Deposit(Bitcoin(10))

	got := wallet.Balance()

	want := Bitcoin(10)

	if got != want {
		t.Errorf("got %d want %d", got, want)
	}
}
```

Чтобы получить `Bitcoin`, достаточно написать `Bitcoin(999)`.

Так мы создаём новый тип и можем объявлять у него _методы_. Это очень удобно, когда нужно добавить к существующим типам поведение из предметной области.

Давайте реализуем для Bitcoin интерфейс [Stringer](https://golang.org/pkg/fmt/#Stringer)

```go
type Stringer interface {
	String() string
}
```

Этот интерфейс объявлен в пакете `fmt`. Он позволяет задать, как ваш тип печатается со строкой формата `%s`.

```go
func (b Bitcoin) String() string {
	return fmt.Sprintf("%d BTC", b)
}
```

Как видите, метод у объявленного типа создаётся так же, как у структуры.

Тут мы дали слабину: добавили метод, не написав сначала тест. Ничего страшного, мы не всегда святые, но и спускать такое не стоит. Команда `go test -cover` показала бы, что `String` не покрыт тестами, — хороший повод вернуться и спросить себя, стоит ли протестировать его задним числом. Гнаться за 100% покрытием ради самих 100% не нужно, но у `String` есть своя логика (`fmt.Sprintf`), которую стоит зафиксировать. Так что добавим тест.

```go
t.Run("Bitcoin String", func(t *testing.T) {
	btc := Bitcoin(10)
	got := btc.String()
	want := "10 BTC"

	if got != want {
		t.Errorf("got %s want %s", got, want)
	}
})
```

Дальше нужно поменять строки формата в тестах, чтобы они использовали `String()`.

```go
if got != want {
	t.Errorf("got %s want %s", got, want)
}
```

Чтобы увидеть это в деле, нарочно сломайте тест

`wallet_test.go:18: got 10 BTC want 20 BTC`

Так понятнее, что происходит в тесте.

Следующее требование — функция `Withdraw`.

## Сначала пишем тест

По сути, это противоположность `Deposit()`

```go
func TestWallet(t *testing.T) {

	t.Run("deposit", func(t *testing.T) {
		wallet := Wallet{}

		wallet.Deposit(Bitcoin(10))

		got := wallet.Balance()

		want := Bitcoin(10)

		if got != want {
			t.Errorf("got %s want %s", got, want)
		}
	})

	t.Run("withdraw", func(t *testing.T) {
		wallet := Wallet{balance: Bitcoin(20)}

		wallet.Withdraw(Bitcoin(10))

		got := wallet.Balance()

		want := Bitcoin(10)

		if got != want {
			t.Errorf("got %s want %s", got, want)
		}
	})
}
```

## Пробуем запустить тест

`./wallet_test.go:26:9: wallet.Withdraw undefined (type Wallet has no field or method Withdraw)`

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

```go
func (w *Wallet) Withdraw(amount Bitcoin) {

}
```

`wallet_test.go:33: got 20 BTC want 10 BTC`

## Пишем ровно столько кода, чтобы тест прошёл

```go
func (w *Wallet) Withdraw(amount Bitcoin) {
	w.balance -= amount
}
```

## Рефакторинг

В тестах есть дублирование — давайте от него избавимся.

```go
func TestWallet(t *testing.T) {

	assertBalance := func(t testing.TB, wallet Wallet, want Bitcoin) {
		t.Helper()
		got := wallet.Balance()

		if got != want {
			t.Errorf("got %s want %s", got, want)
		}
	}

	t.Run("deposit", func(t *testing.T) {
		wallet := Wallet{}
		wallet.Deposit(Bitcoin(10))
		assertBalance(t, wallet, Bitcoin(10))
	})

	t.Run("withdraw", func(t *testing.T) {
		wallet := Wallet{balance: Bitcoin(20)}
		wallet.Withdraw(Bitcoin(10))
		assertBalance(t, wallet, Bitcoin(10))
	})

}
```

А что должно произойти, если попытаться снять через `Withdraw` больше, чем есть на счёте? Пока будем считать, что овердрафта у нас нет.

Как сообщить о проблеме при вызове `Withdraw`?

В Go, чтобы сообщить об ошибке, идиоматично вернуть из функции `err` — пусть вызывающий код его проверит и решит, что делать.

Попробуем это в тесте.

## Сначала пишем тест

```go
t.Run("withdraw insufficient funds", func(t *testing.T) {
	startingBalance := Bitcoin(20)
	wallet := Wallet{startingBalance}
	err := wallet.Withdraw(Bitcoin(100))

	assertBalance(t, wallet, startingBalance)

	if err == nil {
		t.Error("wanted an error but didn't get one")
	}
})
```

Мы хотим, чтобы `Withdraw` возвращал ошибку, _если_ пытаются снять больше, чем есть, а баланс при этом оставался прежним.

Потом мы проверяем, что ошибка вернулась: если она `nil`, тест падает.

`nil` — это то же, что `null` в других языках программирования. Ошибка может быть `nil`, потому что `Withdraw` будет возвращать `error`, а это интерфейс. Если функция принимает или возвращает интерфейсы, эти значения могут быть nil.

Как и с `null`, если обратиться к значению, которое равно `nil`, программа упадёт с **паникой во время выполнения**. Это плохо! Не забывайте проверять на nil.

## Пробуем запустить тест

`./wallet_test.go:31:25: wallet.Withdraw(Bitcoin(100)) used as value`

Формулировка, пожалуй, не самая ясная. Но раньше мы задумывали `Withdraw` так, чтобы его просто вызывать: значения он не возвращает. Чтобы код скомпилировался, нужно добавить ему возвращаемый тип.

## Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

```go
func (w *Wallet) Withdraw(amount Bitcoin) error {
	w.balance -= amount
	return nil
}
```

Повторим: очень важно писать ровно столько кода, чтобы угодить компилятору. Мы меняем `Withdraw`, чтобы он возвращал `error`, а вернуть пока нужно хоть _что-то_ — так что вернём `nil`.

## Пишем ровно столько кода, чтобы тест прошёл

```go
func (w *Wallet) Withdraw(amount Bitcoin) error {

	if amount > w.balance {
		return errors.New("oh no")
	}

	w.balance -= amount
	return nil
}
```

Не забудьте импортировать `errors`.

`errors.New` создаёт новый `error` с сообщением, которое вы выберете.

## Рефакторинг

Сделаем небольшой хелпер для проверки ошибки, чтобы тест читался легче

```go
assertError := func(t testing.TB, err error) {
	t.Helper()
	if err == nil {
		t.Error("wanted an error but didn't get one")
	}
}
```

И в тесте

```go
t.Run("withdraw insufficient funds", func(t *testing.T) {
	startingBalance := Bitcoin(20)
	wallet := Wallet{startingBalance}
	err := wallet.Withdraw(Bitcoin(100))

	assertError(t, err)
	assertBalance(t, wallet, startingBalance)
})
```

Надеюсь, когда мы возвращали ошибку "oh no", вы подумали, что к ней _наверняка_ ещё вернёмся: толку от такого сообщения немного.

Если считать, что в итоге ошибка дойдёт до пользователя, давайте проверять в тесте текст сообщения, а не просто наличие ошибки.

## Сначала пишем тест

Пусть хелпер принимает ещё и `string` — строку, с которой будем сравнивать.

```go
assertError := func(t testing.TB, got error, want string) {
	t.Helper()

	if got == nil {
		t.Fatal("didn't get an error but wanted one")
	}

	if got.Error() != want {
		t.Errorf("got %q, want %q", got, want)
	}
}
```

Как видите, `Error` можно превратить в строку методом `.Error()` — так мы и делаем, чтобы сравнить её с нужной строкой. А ещё мы проверяем, что ошибка не `nil`, чтобы случайно не вызвать `.Error()` у `nil`.

Теперь поправим вызов

```go
t.Run("withdraw insufficient funds", func(t *testing.T) {
	startingBalance := Bitcoin(20)
	wallet := Wallet{startingBalance}
	err := wallet.Withdraw(Bitcoin(100))

	assertError(t, err, "cannot withdraw, insufficient funds")
	assertBalance(t, wallet, startingBalance)
})
```

Здесь появился `t.Fatal`: он останавливает тест, если его вызвали. Если ошибки нет, проверять у неё больше нечего. Без этого тест пошёл бы дальше и упал бы с паникой из-за nil-указателя.

## Пробуем запустить тест

`wallet_test.go:61: got err 'oh no' want 'cannot withdraw, insufficient funds'`

## Пишем ровно столько кода, чтобы тест прошёл

```go
func (w *Wallet) Withdraw(amount Bitcoin) error {

	if amount > w.balance {
		return errors.New("cannot withdraw, insufficient funds")
	}

	w.balance -= amount
	return nil
}
```

## Рефакторинг

Сообщение об ошибке теперь продублировано и в тесте, и в `Withdraw`.

Будет очень обидно, если тест упадёт только потому, что кто-то переформулировал текст ошибки. Да и вообще это слишком мелкая подробность для теста. Точная формулировка нас _на самом деле_ не волнует. Важно лишь, что при определённом условии возвращается осмысленная ошибка про снятие денег.

В Go ошибки — это значения, поэтому можно вынести ошибку в переменную и получить единый источник истины.

```go
var ErrInsufficientFunds = errors.New("cannot withdraw, insufficient funds")

func (w *Wallet) Withdraw(amount Bitcoin) error {

	if amount > w.balance {
		return ErrInsufficientFunds
	}

	w.balance -= amount
	return nil
}
```

Ключевое слово `var` позволяет объявлять значения, глобальные для пакета.

Это изменение полезно уже само по себе: функция `Withdraw` теперь читается очень ясно.

Дальше отрефакторим тесты, чтобы они использовали это значение, а не конкретные строки.

```go
func TestWallet(t *testing.T) {

	t.Run("deposit", func(t *testing.T) {
		wallet := Wallet{}
		wallet.Deposit(Bitcoin(10))
		assertBalance(t, wallet, Bitcoin(10))
	})

	t.Run("withdraw with funds", func(t *testing.T) {
		wallet := Wallet{Bitcoin(20)}
		wallet.Withdraw(Bitcoin(10))
		assertBalance(t, wallet, Bitcoin(10))
	})

	t.Run("withdraw insufficient funds", func(t *testing.T) {
		wallet := Wallet{Bitcoin(20)}
		err := wallet.Withdraw(Bitcoin(100))

		assertError(t, err, ErrInsufficientFunds)
		assertBalance(t, wallet, Bitcoin(20))
	})
}

func assertBalance(t testing.TB, wallet Wallet, want Bitcoin) {
	t.Helper()
	got := wallet.Balance()

	if got != want {
		t.Errorf("got %q want %q", got, want)
	}
}

func assertError(t testing.TB, got, want error) {
	t.Helper()
	if got == nil {
		t.Fatal("didn't get an error but wanted one")
	}

	if got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}
```

Теперь и тест читать легче.

Я вынес хелперы из основной тестовой функции, чтобы тот, кто откроет файл, сначала читал наши проверки, а не хелперы.

Ещё одно полезное свойство тестов: они показывают, как наш код используется _на самом деле_, и помогают сделать его удобным. Здесь видно, что разработчик может просто вызвать наш код, сравнить результат с `ErrInsufficientFunds` и действовать по ситуации.

### Непроверенные ошибки

Компилятор Go здорово помогает, но кое-что всё равно можно упустить, а обработка ошибок порой бывает коварной.

Есть один сценарий, который мы не протестировали. Чтобы его найти, выполните в терминале команду ниже — она установит `errcheck`, один из множества линтеров для Go.

`go install github.com/kisielk/errcheck@latest`

Затем в папке с кодом запустите `errcheck .`

Вы получите что-то вроде

`wallet_test.go:17:18: wallet.Withdraw(Bitcoin(10))`

Это значит, что в этой строке мы не проверили возвращённую ошибку. На моём компьютере эта строка относится к обычному сценарию снятия денег: мы не проверили, что при успешном `Withdraw` ошибка _не_ возвращается.

Вот итоговый код теста, который это учитывает.

```go
func TestWallet(t *testing.T) {

	t.Run("deposit", func(t *testing.T) {
		wallet := Wallet{}
		wallet.Deposit(Bitcoin(10))

		assertBalance(t, wallet, Bitcoin(10))
	})

	t.Run("withdraw with funds", func(t *testing.T) {
		wallet := Wallet{Bitcoin(20)}
		err := wallet.Withdraw(Bitcoin(10))

		assertNoError(t, err)
		assertBalance(t, wallet, Bitcoin(10))
	})

	t.Run("withdraw insufficient funds", func(t *testing.T) {
		wallet := Wallet{Bitcoin(20)}
		err := wallet.Withdraw(Bitcoin(100))

		assertError(t, err, ErrInsufficientFunds)
		assertBalance(t, wallet, Bitcoin(20))
	})
}

func assertBalance(t testing.TB, wallet Wallet, want Bitcoin) {
	t.Helper()
	got := wallet.Balance()

	if got != want {
		t.Errorf("got %s want %s", got, want)
	}
}

func assertNoError(t testing.TB, got error) {
	t.Helper()
	if got != nil {
		t.Fatal("got an error but didn't want one")
	}
}

func assertError(t testing.TB, got error, want error) {
	t.Helper()
	if got == nil {
		t.Fatal("didn't get an error but wanted one")
	}

	if got != want {
		t.Errorf("got %s, want %s", got, want)
	}
}
```

## Добавляем контекст: оборачивание ошибок

Сравнивать `err` с `ErrInsufficientFunds` здесь удобно, потому что вернуть её может только `Withdraw`. Но в настоящих программах есть слои: `Wallet` может использовать `Bank`, а его — HTTP-обработчик и так далее. Если каждый слой просто возвращает полученную ошибку как есть, код на несколько слоёв выше увидит только `insufficient funds` и понятия не будет иметь, на каком счёте или в какой операции что-то пошло не так.

Допустим, у нас есть функция, которая проводит снятие денег с указанного счёта:

```go
func ProcessWithdrawal(wallet *Wallet, accountID string, amount Bitcoin) error {
	if err := wallet.Withdraw(amount); err != nil {
		return fmt.Errorf("processing withdrawal for account %s: %w", accountID, err)
	}
	return nil
}
```

Глагол `%w` (появился в Go 1.13) похож на `%v`: он тоже подставляет строку из `err`. Но умеет и то, чего не умеет `%v`: он _оборачивает_ `err` в новую ошибку, которую возвращает `fmt.Errorf`, а не просто копирует её текст в новую, никак не связанную строку. Попробуйте:

```go
wallet := Wallet{Bitcoin(10)}
err := ProcessWithdrawal(&wallet, "acc-123", Bitcoin(100))
fmt.Println(err)
// processing withdrawal for account acc-123: cannot withdraw, insufficient funds
```

Мы сохранили полезный контекст («какой счёт, какая операция») и не потеряли подробности того, что на самом деле сломалось внизу.

### Проверяем обёрнутые ошибки

Теперь `ProcessWithdrawal` возвращает значение ошибки, _отличное_ от `ErrInsufficientFunds`, и сравнение через `==` (или через наш хелпер `assertError`) провалится, хотя первопричина та же. Именно эту проблему решает [`errors.Is`](https://pkg.go.dev/errors#Is): он проверяет всю цепочку обёрнутых ошибок, а не только самую внешнюю:

```go
if errors.Is(err, ErrInsufficientFunds) {
	// still true, even though err's message now also mentions the account
}
```

`errors.Is` раз за разом вызывает у `err` [`errors.Unwrap`](https://pkg.go.dev/errors#Unwrap), пока не найдёт совпадение или пока разворачивать станет нечего. (Unwrap умеет доставать обёрнутую ошибку, потому что `fmt.Errorf` с `%w` возвращает значение с методом `Unwrap() error`.) Именно поэтому в главе [Мапы](maps.md) хелпер `assertError` тоже использует `errors.Is`, а не `==`: это безопасный вариант по умолчанию, который работает и с ошибками, которые никто никогда не оборачивал.

Если из цепочки обёрнутых ошибок нужно достать ошибку _определённого типа_ (а не сравнить с сигнальным значением вроде `ErrInsufficientFunds`), для этого тоже есть функция — [`errors.As`](https://pkg.go.dev/errors#As). Подробнее об этом — в главе [Типы ошибок](error-types.md).

## Подводим итоги

### Указатели

* Go копирует значения, когда вы передаёте их в функции и методы. Поэтому, если функция должна менять состояние, она должна принимать указатель на то, что нужно изменить.
* То, что Go копирует значения, часто удобно. Но иногда копировать что-то не нужно — тогда передают ссылку. Например, когда речь об очень больших структурах данных или о вещах, которые должны существовать в единственном экземпляре (вроде пула соединений с базой данных).

### nil

* Указатели могут быть nil
* Если функция возвращает указатель, обязательно проверьте, не nil ли он, иначе можно получить ошибку во время выполнения — компилятор тут не поможет.
* nil удобен, чтобы описать значение, которого может не быть

### Ошибки

* Ошибки — это способ сообщить о неудаче при вызове функции или метода.
* Прислушавшись к тестам, мы поняли, что проверять строку в ошибке — путь к хрупкому тесту. Поэтому мы переделали реализацию на осмысленное значение. Код стало проще тестировать, и, как мы решили, пользователям нашего API тоже станет проще.
* Это ещё не всё про обработку ошибок: можно делать вещи и посложнее, а это только введение. В следующих главах мы разберём и другие подходы.
* [Не просто проверяйте ошибки, а обрабатывайте их изящно](https://dave.cheney.net/2016/04/27/dont-just-check-errors-handle-them-gracefully)

### Создание новых типов на основе существующих

* Помогает придать значениям смысл из предметной области
* Позволяет реализовывать интерфейсы

Указатели и ошибки — важная часть программирования на Go, и с ними нужно освоиться. К счастью, если вы что-то сделаете не так, компилятор _обычно_ подскажет — просто не торопитесь и прочитайте ошибку.
