# OS Exec

**[Весь код можно найти здесь](https://github.com/quii/learn-go-with-tests/tree/main/q-and-a/os-exec)**

[keith6014](https://www.reddit.com/user/keith6014) спрашивает на [reddit](https://www.reddit.com/r/golang/comments/aaz8ji/testdata_and_function_setup_help/)

> Я запускаю команду через os/exec.Command(), и она генерирует XML. Команда выполняется в функции GetData().

> Чтобы протестировать GetData(), я подготовил тестовые данные.

> В моём _test.go есть TestGetData, который вызывает GetData(), но та использует os.exec, а мне хотелось бы, чтобы она брала мои тестовые данные.

> Как это лучше сделать? Добавить в GetData флаг «тестового режима», чтобы она читала файл, то есть GetData(mode string)?

Несколько соображений

- Если что-то трудно тестировать, чаще всего обязанности в коде разделены не совсем удачно
- Не добавляйте в код «тестовые режимы». Вместо этого используйте [внедрение зависимостей](./dependency-injection.md): так можно смоделировать зависимости и разделить обязанности.

Я позволил себе предположить, как может выглядеть этот код

```go
type Payload struct {
	Message string `xml:"message"`
}

func GetData() string {
	cmd := exec.Command("cat", "msg.xml")

	out, _ := cmd.StdoutPipe()
	var payload Payload
	decoder := xml.NewDecoder(out)

	// these 3 can return errors but I'm ignoring for brevity
	cmd.Start()
	decoder.Decode(&payload)
	cmd.Wait()

	return strings.ToUpper(payload.Message)
}
```

- Он использует `exec.Command`, чтобы запустить внешнюю команду из процесса
- Вывод мы получаем через `cmd.StdoutPipe`, который возвращает `io.ReadCloser` (это нам ещё пригодится)
- Остальной код более-менее скопирован из [отличной документации](https://golang.org/pkg/os/exec/#example_Cmd_StdoutPipe).
    - Весь вывод из stdout мы ловим в `io.ReadCloser`, затем запускаем команду через `Start` и ждём, пока все данные будут прочитаны, вызвав `Wait`. Между этими двумя вызовами декодируем данные в нашу структуру `Payload`.

Вот что лежит в `msg.xml`

```xml
<payload>
    <message>Happy New Year!</message>
</payload>
```

Я написал простой тест, чтобы показать всё это в деле

```go
func TestGetData(t *testing.T) {
	got := GetData()
	want := "HAPPY NEW YEAR!"

	if got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}
```

## Тестируемый код

Тестируемый код слабо связан и решает одну задачу. Как мне кажется, у этого кода две основные обязанности

1. Получить сырые XML-данные
2. Декодировать XML и применить бизнес-логику (у нас это `strings.ToUpper` для `<message>`)

Первая часть — просто пример, скопированный из стандартной библиотеки.

Во второй части живёт бизнес-логика, и, глядя на код, видно, где проходит «шов»: там, где мы получаем `io.ReadCloser`. Этой готовой абстракцией и воспользуемся, чтобы разделить обязанности и сделать код тестируемым.

**Проблема GetData в том, что бизнес-логика сцеплена со способом получения XML. Чтобы улучшить дизайн, их нужно развязать**

`TestGetData` может служить интеграционным тестом для обеих частей, так что оставим его — пусть следит, что всё по-прежнему работает.

Вот как выглядит код после разделения

```go
type Payload struct {
	Message string `xml:"message"`
}

func GetData(data io.Reader) string {
	var payload Payload
	xml.NewDecoder(data).Decode(&payload)
	return strings.ToUpper(payload.Message)
}

func getXMLFromCommand() io.Reader {
	cmd := exec.Command("cat", "msg.xml")
	out, _ := cmd.StdoutPipe()

	cmd.Start()
	data, _ := io.ReadAll(out)
	cmd.Wait()

	return bytes.NewReader(data)
}

func TestGetDataIntegration(t *testing.T) {
	got := GetData(getXMLFromCommand())
	want := "HAPPY NEW YEAR!"

	if got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}
```

Теперь `GetData` получает данные просто из `io.Reader`. Функцию стало можно тестировать, и ей больше нет дела до того, откуда берутся данные. Её можно переиспользовать с чем угодно, что возвращает `io.Reader` (а таких вещей очень много). Например, мы могли бы брать XML не из командной строки, а по URL.

```go
func TestGetData(t *testing.T) {
	input := strings.NewReader(`
<payload>
    <message>Cats are the best animal</message>
</payload>`)

	got := GetData(input)
	want := "CATS ARE THE BEST ANIMAL"

	if got != want {
		t.Errorf("got %q, want %q", got, want)
	}
}

```

Вот пример юнит-теста для `GetData`.

Мы разделили обязанности, воспользовались готовыми абстракциями Go — и тестировать важную бизнес-логику стало проще простого.
