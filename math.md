# Математика

[**Весь код этой главы можно найти здесь**](https://github.com/quii/learn-go-with-tests/tree/main/math)

Современные компьютеры молниеносно проворачивают огромные вычисления, но среднестатистический разработчик в работе почти не пользуется математикой. Но не сегодня! Сегодня мы решим с помощью математики _настоящую_ задачу. И не скучной математики: нас ждут тригонометрия, векторы и прочие штуки, про которые вы после школы говорили, что они вам никогда не пригодятся.

## Задача

Вы хотите нарисовать часы в SVG. Не электронные — нет, это было бы слишком просто, — а _стрелочные_. Ничего вычурного: просто симпатичная функция, которая берёт `Time` из пакета `time` и выдаёт SVG с часами, где все стрелки — часовая, минутная и секундная — показывают куда надо. Ну насколько это может быть сложно?

Для начала нам понадобится SVG с часами, чтобы было с чем поиграть. SVG — отличный формат для программной работы с картинками: изображение в нём записано как набор фигур, описанных в XML. Вот эти часы:

![SVG-изображение часов](.gitbook/assets/example_clock.svg)

описываются так:

```xml
<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">
<svg xmlns="http://www.w3.org/2000/svg"
     width="300"
     height="300"
     viewBox="0 0 300 300"
     version="2.0">

  <!-- bezel -->
  <circle cx="150" cy="150" r="100" style="fill:#fff;stroke:#000;stroke-width:5px;"/>

  <!-- hour hand -->
  <line x1="150" y1="150" x2="114.150000" y2="132.260000"
        style="fill:none;stroke:#000;stroke-width:7px;"/>

  <!-- minute hand -->
  <line x1="150" y1="150" x2="101.290000" y2="99.730000"
        style="fill:none;stroke:#000;stroke-width:7px;"/>

  <!-- second hand -->
  <line x1="150" y1="150" x2="77.190000" y2="202.900000"
        style="fill:none;stroke:#f00;stroke-width:3px;"/>
</svg>
```

Это окружность и три линии. Каждая линия начинается в центре окружности (x=150, y=150) и заканчивается где-то на некотором расстоянии от него.

Значит, нам нужно как-то воспроизвести всё это, но развернуть линии так, чтобы они показывали заданное время.

## Приёмочный тест

Прежде чем закапываться в детали, подумаем о приёмочном тесте.

Погодите, вы же ещё не знаете, что такое приёмочный тест. Давайте попробую объяснить.

Вопрос: как выглядит победа? Как понять, что работа закончена? В TDD есть хороший способ это понять: тест прошёл — значит, готово. Иногда приятно — а если честно, почти всегда приятно — иметь тест, который скажет, что вы закончили всю фичу целиком и ей можно пользоваться. Не тест, который проверяет, что отдельная функция работает как задумано, а тест, который говорит, что готово всё, чего вы добиваетесь, — вся «фича».

Такие тесты иногда называют «приёмочными», иногда — «функциональными» (feature tests). Идея в том, чтобы написать тест очень высокого уровня, описывающий цель: например, пользователь нажимает кнопку на сайте и видит полный список пойманных им покемонов. Написав такой тест, мы пишем другие тесты — юнит-тесты, — которые шаг за шагом приближают нас к работающей системе, проходящей приёмочный тест. В нашем примере это могли бы быть тесты на отрисовку страницы с кнопкой, на обработчики маршрутов веб-сервера, на запросы к базе данных и так далее. Всё это мы напишем через TDD, и всё это будет приближать момент, когда пройдёт исходный приёмочный тест.

Примерно как на этой _классической_ картинке Ната Прайса и Стива Фримена

![Петли обратной связи «снаружи внутрь» в TDD](.gitbook/assets/TDD-outside-in.jpg)

Так вот, давайте попробуем написать этот приёмочный тест — тот, что даст нам знать, что мы закончили.

У нас есть пример часов, так что подумаем, какие параметры здесь важны.

```
<line x1="150" y1="150" x2="114.150000" y2="132.260000"
        style="fill:none;stroke:#000;stroke-width:7px;"/>
```

Центр часов (атрибуты `x1` и `y1` у этой линии) у всех стрелок один и тот же. Для каждой стрелки меняются атрибуты `x2` и `y2` — именно они будут параметрами для того, что строит SVG. Для каждой стрелки нам понадобятся X и Y.

Параметров можно было бы придумать и _больше_: радиус циферблата, размер SVG, цвет стрелок, их форма и так далее... Но лучше начать с простого конкретного решения простой конкретной задачи, а потом добавлять параметры, чтобы его обобщить.

Поэтому договоримся, что

* у любых часов центр в точке (150, 150)
* длина часовой стрелки — 50
* длина минутной стрелки — 80
* длина секундной стрелки — 90.

Одна особенность SVG: начало координат — точка (0,0) — находится в _левом верхнем_ углу, а не в _левом нижнем_, как можно было бы ожидать. Это важно помнить, когда будем выяснять, какие числа подставлять в наши линии.

И наконец, я пока не решаю, _как_ строить SVG: можно взять шаблон из пакета [`text/template`](https://golang.org/pkg/text/template/), а можно просто писать байты в `bytes.Buffer` или во writer. Но мы знаем, что числа нам понадобятся в любом случае, так что сосредоточимся на тестировании того, что их вычисляет.

### Сначала пишем тест

Мой первый тест выглядит так:

```go
package clockface_test

import (
	"projectpath/clockface"
	"testing"
	"time"
)

func TestSecondHandAtMidnight(t *testing.T) {
	tm := time.Date(1337, time.January, 1, 0, 0, 0, 0, time.UTC)

	want := clockface.Point{X: 150, Y: 150 - 90}
	got := clockface.SecondHand(tm)

	if got != want {
		t.Errorf("Got %v, wanted %v", got, want)
	}
}
```

`projectpath` здесь — заглушка: замените её на путь вашего модуля плюс `/clockface` (например, если в вашем `go.mod` написано `module example.com/learning-go`, импорт будет `"example.com/learning-go/clockface"`). Это работает, потому что мы кладём `clockface_test.go` в отдельную директорию `clockface`, рядом с `clockface.go` (его мы создадим следом). Если директория называется так же, как пакет внутри неё, Go разрешит импорт без всякого псевдонима. А `package clockface_test` в той же директории — особый случай, который Go допускает: внешний тестовый пакет может жить в одной папке с файлами `package clockface`.

Помните, что в SVG координаты отсчитываются от левого верхнего угла? Чтобы секундная стрелка показывала полночь, по оси X она не должна сдвинуться от центра циферблата — там по-прежнему 150, — а по оси Y она уходит «вверх» от центра на длину стрелки: 150 минус 90.

### Пробуем запустить тест

Получаем ожидаемые ошибки про отсутствующие функции и типы:

```
--- FAIL: TestSecondHandAtMidnight (0.00s)
./clockface_test.go:13:10: undefined: clockface.Point
./clockface_test.go:14:9: undefined: clockface.SecondHand
```

Итак, нужен `Point` — туда, где должен оказаться кончик секундной стрелки, — и функция, которая его вычисляет.

### Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

Объявим эти типы, чтобы код скомпилировался

```go
package clockface

import "time"

// A Point represents a two-dimensional Cartesian coordinate
type Point struct {
	X float64
	Y float64
}

// SecondHand is the unit vector of the second hand of an analogue clock at time `t`
// represented as a Point.
func SecondHand(t time.Time) Point {
	return Point{}
}
```

и теперь получаем:

```
--- FAIL: TestSecondHandAtMidnight (0.00s)
    clockface_test.go:17: Got {0 0}, wanted {150 60}
FAIL
exit status 1
FAIL	learn-go-with-tests/math/clockface	0.006s
```

### Пишем ровно столько кода, чтобы тест прошёл

Раз мы получили ожидаемое падение, можно заполнить возвращаемое значение `SecondHand`:

```go
// SecondHand is the unit vector of the second hand of an analogue clock at time `t`
// represented as a Point.
func SecondHand(t time.Time) Point {
	return Point{150, 60}
}
```

Узрите: тест прошёл.

```
PASS
ok  	    clockface	0.006s
```

### Рефакторинг

Рефакторить пока незачем — кода почти нет!

### Повторяем для новых требований

Похоже, придётся поработать над чем-то посерьёзнее, чем часы, которые всегда показывают полночь...

### Сначала пишем тест

```go
func TestSecondHandAt30Seconds(t *testing.T) {
	tm := time.Date(1337, time.January, 1, 0, 0, 30, 0, time.UTC)

	want := clockface.Point{X: 150, Y: 150 + 90}
	got := clockface.SecondHand(tm)

	if got != want {
		t.Errorf("Got %v, wanted %v", got, want)
	}
}
```

Та же идея, но теперь секундная стрелка смотрит _вниз_, поэтому длину мы _прибавляем_ к координате Y.

Это скомпилируется... но как заставить тест пройти?

## Время подумать

Как мы будем решать эту задачу?

Каждую минуту секундная стрелка проходит одни и те же 60 положений, указывая в 60 разных направлений. На 0 секундах она смотрит на верх циферблата, на 30 секундах — на низ. Пока всё просто.

Допустим, я хочу понять, куда смотрит секундная стрелка, скажем, на 37 секундах. Мне нужен угол между отметкой 12 часов и точкой, которая находится на 37/60 окружности. В градусах это `(360 / 60 ) * 37 = 222`, но проще запомнить, что это `37/60` полного оборота.

Но угол — это лишь полдела: нам нужны координаты X и Y, на которые указывает кончик секундной стрелки. Как их вычислить?

## Математика

Представьте окружность радиусом 1 с центром в начале координат — точке `0, 0`.

![изображение единичной окружности](.gitbook/assets/unit_circle.png)

Её называют «единичной окружностью», потому что... ну, её радиус равен единице!

Окружность состоит из точек на координатной сетке — то есть из тех же координат. Составляющие x и y каждой такой точки образуют прямоугольный треугольник, гипотенуза которого всегда равна 1 (то есть радиусу окружности).

![изображение единичной окружности с точкой на ней](.gitbook/assets/unit_circle_coords.png)

Тригонометрия позволяет вычислить длины катетов X и Y для каждого такого треугольника, если известен угол. Координата X будет равна cos(a), а координата Y — sin(a), где a — угол между линией и (положительным направлением) оси x.

![изображение единичной окружности, где проекции луча на оси x и y равны cos(a) и sin(a) соответственно, а a — угол между лучом и осью x](<.gitbook/assets/unit_circle_params (1).png>)

(Если не верите, [загляните в Википедию...](https://en.wikipedia.org/wiki/Sine#Unit_circle_definition))

И последний поворот сюжета: мы хотим отсчитывать угол от отметки 12 часов, а не от оси X (отметки 3 часа), поэтому оси нужно поменять местами. Теперь x = sin(a), а y = cos(a).

![луч на единичной окружности, заданный углом от оси y](.gitbook/assets/unit_circle_12_oclock.png)

Теперь мы знаем, как получить угол секундной стрелки (1/60 окружности на каждую секунду) и её координаты X и Y. Нам понадобятся функции и для `sin`, и для `cos`.

## `math`

К счастью, в пакете `math` есть обе. Правда, есть небольшая загвоздка, в которой придётся разобраться. Посмотрим на описание [`math.Cos`](https://golang.org/pkg/math/#Cos):

> Cos возвращает косинус аргумента x, заданного в радианах.

Угол нужно передавать в радианах. Так что же такое радиан? Вместо того чтобы считать, что полный оборот — это 360 градусов, мы считаем, что полный оборот — это 2π радиан. На то есть веские причины, но вдаваться в них мы не будем.

Мы почитали, поучились и подумали — теперь можно писать следующий тест.

### Сначала пишем тест

Вся эта математика сложная и запутанная. Я не уверен, что понимаю, что происходит, — значит, пишем тест! Не нужно решать всю задачу за раз. Начнём с того, что вычислим правильный угол секундной стрелки в радианах для заданного времени.

Пока я работаю над этими тестами, я _закомментирую_ приёмочный тест, над которым трудился: не хочу на него отвлекаться, пока довожу до прохождения этот.

### Напоминание о пакетах

Сейчас наши приёмочные тесты лежат в пакете `clockface_test`. Тесты могут находиться вне пакета `clockface` — если имя файла заканчивается на `_test.go`, они будут запускаться.

Тесты на радианы я напишу _внутри_ пакета `clockface`. Эти функции, возможно, никогда не будут экспортированы, а когда я лучше разберусь, что к чему, их можно будет удалить (или перенести). Я переименую файл с приёмочным тестом в `clockface_acceptance_test.go`, чтобы создать _новый_ файл `clockface_test` для тестов секунд в радианах.

```go
package clockface

import (
	"math"
	"testing"
	"time"
)

func TestSecondsInRadians(t *testing.T) {
	thirtySeconds := time.Date(312, time.October, 28, 0, 0, 30, 0, time.UTC)
	want := math.Pi
	got := secondsInRadians(thirtySeconds)

	if want != got {
		t.Fatalf("Wanted %v radians, but got %v", want, got)
	}
}
```

Здесь мы проверяем, что на 30-й секунде секундная стрелка проходит ровно половину круга. И это первое знакомство с пакетом `math`! Раз полный оборот — это 2π радиан, то половина оборота — это просто π радиан. Значение π даёт `math.Pi`.

### Пробуем запустить тест

```
./clockface_test.go:12:9: undefined: secondsInRadians
```

### Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

```go
func secondsInRadians(t time.Time) float64 {
	return 0
}
```

```
clockface_test.go:15: Wanted 3.141592653589793 radians, but got 0
```

### Пишем ровно столько кода, чтобы тест прошёл

```go
func secondsInRadians(t time.Time) float64 {
	return math.Pi
}
```

```
PASS
ok  	clockface	0.011s
```

### Рефакторинг

Рефакторить пока нечего

### Повторяем для новых требований

Теперь можно расширить тест ещё на несколько сценариев. Я немного забегу вперёд и покажу уже отрефакторенный код теста — как я к нему пришёл, должно быть и так понятно.

```go
func TestSecondsInRadians(t *testing.T) {
	cases := []struct {
		time  time.Time
		angle float64
	}{
		{simpleTime(0, 0, 30), math.Pi},
		{simpleTime(0, 0, 0), 0},
		{simpleTime(0, 0, 45), (math.Pi / 2) * 3},
		{simpleTime(0, 0, 7), (math.Pi / 30) * 7},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := secondsInRadians(c.time)
			if got != c.angle {
				t.Fatalf("Wanted %v radians, but got %v", c.angle, got)
			}
		})
	}
}
```

Чтобы писать этот табличный тест было не так муторно, я добавил пару вспомогательных функций. `testName` превращает время в формат электронных часов (ЧЧ:ММ:СС), а `simpleTime` собирает `time.Time` только из тех частей, которые нам действительно важны (опять же часы, минуты и секунды). Вот они:

```go
func simpleTime(hours, minutes, seconds int) time.Time {
	return time.Date(312, time.October, 28, hours, minutes, seconds, 0, time.UTC)
}

func testName(t time.Time) string {
	return t.Format("15:04:05")
}
```

С этими двумя функциями писать и поддерживать эти (и будущие) тесты станет немного проще.

А вывод тестов получается вполне симпатичным:

```
clockface_test.go:24: Wanted 0 radians, but got 3.141592653589793

clockface_test.go:24: Wanted 4.71238898038469 radians, but got 3.141592653589793
```

Пора воплотить всю ту математику, о которой мы говорили выше:

```go
func secondsInRadians(t time.Time) float64 {
	return float64(t.Second()) * (math.Pi / 30)
}
```

Одна секунда — это (2π / 60) радиан... сокращаем двойку и получаем π/30 радиан. Умножаем на количество секунд (как `float64`) — и теперь все тесты должны пройти...

```
clockface_test.go:24: Wanted 3.141592653589793 radians, but got 3.1415926535897936
```

Погодите, что?

### Числа с плавающей точкой — это ужасно

Арифметика с плавающей точкой [печально известна своей неточностью](https://0.30000000000000004.com/). По-настоящему компьютеры умеют работать только с целыми числами и, до некоторой степени, с рациональными. Дробные десятичные числа начинают терять точность, особенно когда их то делят, то умножают, как мы делаем в функции `secondsInRadians`. Разделив `math.Pi` на 30, а потом умножив на 30, мы получили _число, которое уже не совпадает с `math.Pi`_.

Обойти это можно двумя способами:

1. Смириться
2. Отрефакторить функцию, преобразовав формулу

Вариант (1) может показаться не слишком привлекательным, но часто это единственный способ сравнивать числа с плавающей точкой. Ошибка на бесконечно малую долю для рисования циферблата, честно говоря, ничего не значит, так что можно было бы написать функцию, которая считает углы равными, если они «достаточно близки». Но есть простой способ вернуть точность: преобразовать формулу так, чтобы не делить, а потом умножать. Можно обойтись одним делением.

Так что вместо

```
numberOfSeconds * π / 30
```

можно написать

```
π / (30 / numberOfSeconds)
```

а это одно и то же.

На Go:

```go
func secondsInRadians(t time.Time) float64 {
	return (math.Pi / (30 / (float64(t.Second()))))
}
```

И тест проходит.

```
PASS
ok      clockface     0.005s
```

Всё должно выглядеть [примерно так](https://github.com/quii/learn-go-with-tests/tree/main/math/v3/clockface).

### Пара слов о делении на ноль

Компьютеры часто не любят делить на ноль, потому что бесконечность — штука странная.

Если в Go явно попытаться разделить на ноль, получится ошибка компиляции.

```go
package main

import (
	"fmt"
)

func main() {
	fmt.Println(10.0 / 0.0) // fails to compile
}
```

Разумеется, компилятор не всегда может предугадать, что вы будете делить на ноль, — как в случае с нашим `t.Second()`

Попробуйте вот это

```go
func main() {
	fmt.Println(10.0 / zero())
}

func zero() float64 {
	return 0.0
}
```

Напечатается `+Inf` (бесконечность). А деление на +Inf, судя по всему, даёт ноль — в этом можно убедиться так:

```go
package main

import (
	"fmt"
	"math"
)

func main() {
	fmt.Println(secondsinradians())
}

func zero() float64 {
	return 0.0
}

func secondsinradians() float64 {
	return (math.Pi / (30 / (float64(zero()))))
}
```

### Повторяем для новых требований

Итак, с первой частью мы разобрались: мы знаем, под каким углом в радианах будет смотреть секундная стрелка. Теперь нужно вычислить координаты.

Опять же, давайте не усложнять и работать только с _единичной окружностью_ — окружностью радиусом 1. Это значит, что длина всех стрелок будет равна единице, зато математику переварить будет легко.

### Сначала пишем тест

```go
func TestSecondHandPoint(t *testing.T) {
	cases := []struct {
		time  time.Time
		point Point
	}{
		{simpleTime(0, 0, 30), Point{0, -1}},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := secondHandPoint(c.time)
			if got != c.point {
				t.Fatalf("Wanted %v Point, but got %v", c.point, got)
			}
		})
	}
}
```

### Пробуем запустить тест

```
./clockface_test.go:40:11: undefined: secondHandPoint
```

### Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

```go
func secondHandPoint(t time.Time) Point {
	return Point{}
}
```

```
clockface_test.go:42: Wanted {0 -1} Point, but got {0 0}
```

### Пишем ровно столько кода, чтобы тест прошёл

```go
func secondHandPoint(t time.Time) Point {
	return Point{0, -1}
}
```

```
PASS
ok  	clockface	0.007s
```

### Повторяем для новых требований

```go
func TestSecondHandPoint(t *testing.T) {
	cases := []struct {
		time  time.Time
		point Point
	}{
		{simpleTime(0, 0, 30), Point{0, -1}},
		{simpleTime(0, 0, 45), Point{-1, 0}},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := secondHandPoint(c.time)
			if got != c.point {
				t.Fatalf("Wanted %v Point, but got %v", c.point, got)
			}
		})
	}
}
```

### Пробуем запустить тест

```
clockface_test.go:43: Wanted {-1 0} Point, but got {0 -1}
```

### Пишем ровно столько кода, чтобы тест прошёл

Помните картинку с единичной окружностью?

![изображение единичной окружности, где проекции луча на оси x и y равны cos(a) и sin(a) соответственно, а a — угол между лучом и осью x](<.gitbook/assets/unit_circle_params (1).png>)

И вспомните, что угол мы хотим отсчитывать от отметки 12 часов, то есть от оси Y, а не от оси X — иначе мы мерили бы угол между секундной стрелкой и отметкой 3 часа.

![луч на единичной окружности, заданный углом от оси y](.gitbook/assets/unit_circle_12_oclock.png)

Теперь нужна формула, которая даёт X и Y. Запишем её в коде для секунд:

```go
func secondHandPoint(t time.Time) Point {
	angle := secondsInRadians(t)
	x := math.Sin(angle)
	y := math.Cos(angle)

	return Point{x, y}
}
```

Теперь получаем

```
clockface_test.go:43: Wanted {0 -1} Point, but got {1.2246467991473515e-16 -1}

clockface_test.go:43: Wanted {-1 0} Point, but got {-1 -1.8369701987210272e-16}
```

Погодите, что (опять)? Похоже, числа с плавающей точкой снова нас прокляли: оба неожиданных числа _бесконечно малы_ — где-то в 16-м знаке после запятой. И снова можно либо попытаться повысить точность, либо просто сказать, что числа примерно равны, и жить дальше.

Чтобы повысить точность углов, можно было бы взять рациональный тип `Rat` из пакета `math/big`. Но наша цель — нарисовать SVG, а не посадить корабль на Луну, так что, думаю, с небольшой погрешностью мы проживём.

```go
func TestSecondHandPoint(t *testing.T) {
	cases := []struct {
		time  time.Time
		point Point
	}{
		{simpleTime(0, 0, 30), Point{0, -1}},
		{simpleTime(0, 0, 45), Point{-1, 0}},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := secondHandPoint(c.time)
			if !roughlyEqualPoint(got, c.point) {
				t.Fatalf("Wanted %v Point, but got %v", c.point, got)
			}
		})
	}
}

func roughlyEqualFloat64(a, b float64) bool {
	const equalityThreshold = 1e-7
	return math.Abs(a-b) < equalityThreshold
}

func roughlyEqualPoint(a, b Point) bool {
	return roughlyEqualFloat64(a.X, b.X) &&
		roughlyEqualFloat64(a.Y, b.Y)
}
```

Мы написали две функции, которые задают приближённое равенство двух `Points`: они считают точки равными, если X и Y отличаются не больше чем на 0.0000001. Это всё ещё весьма точно.

И теперь получаем:

```
PASS
ok  	clockface	0.007s
```

### Рефакторинг

Меня по-прежнему всё вполне устраивает.

Вот [как всё выглядит сейчас](https://github.com/quii/learn-go-with-tests/tree/main/math/v4/clockface)

### Повторяем для новых требований

Ну, «новых» — не совсем точно сказано. На самом деле теперь мы можем заставить пройти тот самый приёмочный тест! Напомню, как он выглядит:

```go
func TestSecondHandAt30Seconds(t *testing.T) {
	tm := time.Date(1337, time.January, 1, 0, 0, 30, 0, time.UTC)

	want := clockface.Point{X: 150, Y: 150 + 90}
	got := clockface.SecondHand(tm)

	if got != want {
		t.Errorf("Got %v, wanted %v", got, want)
	}
}
```

### Пробуем запустить тест

```
clockface_acceptance_test.go:28: Got {150 60}, wanted {150 240}
```

### Пишем ровно столько кода, чтобы тест прошёл

Чтобы превратить единичный вектор в точку на SVG, нужно сделать три вещи:

1. Масштабировать его до длины стрелки
2. Отразить относительно оси X, ведь в SVG начало координат в левом верхнем углу
3. Сдвинуть в нужное место (чтобы он начинался в точке (150,150))

Весело!

```go
// SecondHand is the unit vector of the second hand of an analogue clock at time `t`
// represented as a Point.
func SecondHand(t time.Time) Point {
	p := secondHandPoint(t)
	p = Point{p.X * 90, p.Y * 90}   // scale
	p = Point{p.X, -p.Y}            // flip
	p = Point{p.X + 150, p.Y + 150} // translate
	return p
}
```

Масштабируем, отражаем и сдвигаем — именно в таком порядке. Ура математике!

```
PASS
ok  	clockface	0.007s
```

### Рефакторинг

Здесь есть несколько магических чисел, которые стоит вынести в константы. Так и сделаем

```go
const secondHandLength = 90
const clockCentreX = 150
const clockCentreY = 150

// SecondHand is the unit vector of the second hand of an analogue clock at time `t`
// represented as a Point.
func SecondHand(t time.Time) Point {
	p := secondHandPoint(t)
	p = Point{p.X * secondHandLength, p.Y * secondHandLength}
	p = Point{p.X, -p.Y}
	p = Point{p.X + clockCentreX, p.Y + clockCentreY} //translate
	return p
}
```

## Рисуем часы

Ну... по крайней мере секундную стрелку...

Сделаем это: нет ничего хуже, чем не отдать людям ценность, которая уже готова и только ждёт, чтобы выйти в мир и всех поразить. Нарисуем секундную стрелку!

Внутри директории нашего основного пакета `clockface` создадим новую директорию с (как ни странно) тем же именем — `clockface`. Туда положим пакет `main`, из которого соберётся программа, рисующая SVG:

```
|-- clockface
|       |-- main.go
|-- clockface.go
|-- clockface_acceptance_test.go
|-- clockface_test.go
```

Начните `main.go` с этого кода, но поменяйте импорт пакета clockface, чтобы он указывал на вашу версию:

```go
package main

import (
	"fmt"
	"io"
	"os"
	"time"

	"learn-go-with-tests/math/clockface" // REPLACE THIS!
)

func main() {
	t := time.Now()
	sh := clockface.SecondHand(t)
	io.WriteString(os.Stdout, svgStart)
	io.WriteString(os.Stdout, bezel)
	io.WriteString(os.Stdout, secondHandTag(sh))
	io.WriteString(os.Stdout, svgEnd)
}

func secondHandTag(p clockface.Point) string {
	return fmt.Sprintf(`<line x1="150" y1="150" x2="%f" y2="%f" style="fill:none;stroke:#f00;stroke-width:3px;"/>`, p.X, p.Y)
}

const svgStart = `<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">
<svg xmlns="http://www.w3.org/2000/svg"
     width="100%"
     height="100%"
     viewBox="0 0 300 300"
     version="2.0">`

const bezel = `<circle cx="150" cy="150" r="100" style="fill:#fff;stroke:#000;stroke-width:5px;"/>`

const svgEnd = `</svg>`
```

Ох, с _этим_ безобразием я точно не претендую на приз за красивый код, но своё дело оно делает. Код пишет SVG в `os.Stdout` — строчку за строчкой.

Если собрать программу

```
go build
```

и запустить её, направив вывод в файл

```
./clockface > clock.svg
```

мы должны увидеть что-то вроде

![часы с одной только секундной стрелкой](.gitbook/assets/clock.svg)

А вот [как выглядит код](https://github.com/quii/learn-go-with-tests/tree/main/math/v6/clockface).

### Рефакторинг

Что-то тут попахивает. Ну, не то чтобы прямо _воняет_, но меня это не радует.

1. Вся функция `SecondHand` _намертво_ завязана на SVG... хотя нигде не упоминает SVG и сама его не создаёт...
2. ...и при этом мой код, генерирующий SVG, никак не тестируется.

Да, похоже, я напортачил. Что-то здесь не так. Попробуем исправиться с помощью теста, который больше ориентирован на SVG.

Какие у нас варианты? Можно проверять, что символы, которые выплёвывает `SVGWriter`, содержат что-то похожее на SVG-тег, ожидаемый для заданного времени. Например:

```go
func TestSVGWriterAtMidnight(t *testing.T) {
	tm := time.Date(1337, time.January, 1, 0, 0, 0, 0, time.UTC)

	var b strings.Builder
	clockface.SVGWriter(&b, tm)
	got := b.String()

	want := `<line x1="150" y1="150" x2="150" y2="60"`

	if !strings.Contains(got, want) {
		t.Errorf("Expected to find the second hand %v, in the SVG output %v", want, got)
	}
}
```

Но действительно ли это лучше?

Такой тест пройдёт, даже если я сгенерирую невалидный SVG (он ведь проверяет только, что в выводе есть некая строка). И при этом упадёт от малейшего несущественного изменения в этой строке — например, если я добавлю лишний пробел между атрибутами.

_Самый_ дурной запах здесь в том, что я тестирую структуру данных — XML — через её представление в виде последовательности символов, то есть строки. Это _никогда_, _никогда_ не бывает хорошей идеей: получаются как раз те проблемы, о которых я написал выше. Тест одновременно слишком хрупкий и недостаточно чувствительный. Тест, который проверяет не то!

Так что единственный выход — проверять вывод _как XML_. А для этого его придётся распарсить.

## Парсим XML

[`encoding/xml`](https://pkg.go.dev/encoding/xml) — пакет Go, который умеет всё, что связано с простым парсингом XML.

Функция [`xml.Unmarshal`](https://pkg.go.dev/encoding/xml#Unmarshal) принимает `[]byte` с XML-данными и указатель на структуру, в которую их нужно распаковать.

Значит, нам нужна структура, в которую мы распакуем XML. Можно было бы потратить время, выясняя правильные имена всех узлов и атрибутов и как правильно описать структуру. Но, к счастью, кто-то написал [`zek`](https://github.com/miku/zek) — программу, которая сделает всю эту тяжёлую работу за нас. Более того, есть онлайн-версия: [https://xml-to-go.github.io/](https://xml-to-go.github.io/). Просто вставьте SVG из начала файла в одно поле, и — бац! — получаете:

```go
type Svg struct {
	XMLName xml.Name `xml:"svg"`
	Text    string   `xml:",chardata"`
	Xmlns   string   `xml:"xmlns,attr"`
	Width   string   `xml:"width,attr"`
	Height  string   `xml:"height,attr"`
	ViewBox string   `xml:"viewBox,attr"`
	Version string   `xml:"version,attr"`
	Circle  struct {
		Text  string `xml:",chardata"`
		Cx    string `xml:"cx,attr"`
		Cy    string `xml:"cy,attr"`
		R     string `xml:"r,attr"`
		Style string `xml:"style,attr"`
	} `xml:"circle"`
	Line []struct {
		Text  string `xml:",chardata"`
		X1    string `xml:"x1,attr"`
		Y1    string `xml:"y1,attr"`
		X2    string `xml:"x2,attr"`
		Y2    string `xml:"y2,attr"`
		Style string `xml:"style,attr"`
	} `xml:"line"`
}
```

При необходимости это можно подправить (например, переименовать структуру в `SVG`), но для начала вполне сойдёт. Вставьте структуру в файл `clockface_acceptance_test` и напишем с ней тест:

```go
func TestSVGWriterAtMidnight(t *testing.T) {
	tm := time.Date(1337, time.January, 1, 0, 0, 0, 0, time.UTC)

	b := bytes.Buffer{}
	clockface.SVGWriter(&b, tm)

	svg := Svg{}
	xml.Unmarshal(b.Bytes(), &svg)

	x2 := "150"
	y2 := "60"

	for _, line := range svg.Line {
		if line.X2 == x2 && line.Y2 == y2 {
			return
		}
	}

	t.Errorf("Expected to find the second hand with x2 of %+v and y2 of %+v, in the SVG output %v", x2, y2, b.String())
}
```

Мы пишем вывод `clockface.SVGWriter` в `bytes.Buffer`, а затем распаковываем его через `Unmarshal` в `Svg`. Потом перебираем все `Line` в `Svg` и ищем ту, у которой ожидаемые значения `X2` и `Y2`. Если нашли — выходим досрочно (тест пройден), если нет — падаем с (надеюсь) понятным сообщением.

```sh
./clockface_acceptance_test.go:41:2: undefined: clockface.SVGWriter
```

Похоже, пора создать `SVGWriter.go`...

```go
package clockface

import (
	"fmt"
	"io"
	"time"
)

const (
	secondHandLength = 90
	clockCentreX     = 150
	clockCentreY     = 150
)

// SVGWriter writes an SVG representation of an analogue clock, showing the time t, to the writer w
func SVGWriter(w io.Writer, t time.Time) {
	io.WriteString(w, svgStart)
	io.WriteString(w, bezel)
	secondHand(w, t)
	io.WriteString(w, svgEnd)
}

func secondHand(w io.Writer, t time.Time) {
	p := secondHandPoint(t)
	p = Point{p.X * secondHandLength, p.Y * secondHandLength} // scale
	p = Point{p.X, -p.Y}                                      // flip
	p = Point{p.X + clockCentreX, p.Y + clockCentreY}         // translate
	fmt.Fprintf(w, `<line x1="150" y1="150" x2="%f" y2="%f" style="fill:none;stroke:#f00;stroke-width:3px;"/>`, p.X, p.Y)
}

const svgStart = `<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">
<svg xmlns="http://www.w3.org/2000/svg"
     width="100%"
     height="100%"
     viewBox="0 0 300 300"
     version="2.0">`

const bezel = `<circle cx="150" cy="150" r="100" style="fill:#fff;stroke:#000;stroke-width:5px;"/>`

const svgEnd = `</svg>`
```

Самый красивый в мире генератор SVG? Нет. Но, надеюсь, со своей задачей справится...

```
clockface_acceptance_test.go:56: Expected to find the second hand with x2 of 150 and y2 of 60, in the SVG output <?xml version="1.0" encoding="UTF-8" standalone="no"?>
    <!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">
    <svg xmlns="http://www.w3.org/2000/svg"
         width="100%"
         height="100%"
         viewBox="0 0 300 300"
         version="2.0"><circle cx="150" cy="150" r="100" style="fill:#fff;stroke:#000;stroke-width:5px;"/><line x1="150" y1="150" x2="150.000000" y2="60.000000" style="fill:none;stroke:#f00;stroke-width:3px;"/></svg>
```

Ой-ой! Директива формата `%f` печатает координаты с точностью по умолчанию — шесть знаков после запятой. Стоит явно указать, какую точность координат мы ожидаем. Скажем, три знака после запятой.

```go
	fmt.Fprintf(w, `<line x1="150" y1="150" x2="%.3f" y2="%.3f" style="fill:none;stroke:#f00;stroke-width:3px;"/>`, p.X, p.Y)
```

И после того как мы обновим ожидания в тесте

```go
	x2 := "150.000"
	y2 := "60.000"
```

получаем:

```
PASS
ok  	clockface	0.006s
```

Теперь можно сократить функцию `main`:

```go
package main

import (
	"os"
	"time"

	"learn-go-with-tests/math/clockface"
)

func main() {
	t := time.Now()
	clockface.SVGWriter(os.Stdout, t)
}
```

Вот [как всё должно выглядеть сейчас](https://github.com/quii/learn-go-with-tests/tree/main/math/v7b/clockface).

Можно написать тест для другого времени по тому же образцу, но сначала...

### Рефакторинг

В глаза бросаются три вещи:

1. Мы проверяем не всю информацию, которая должна быть в выводе, — как насчёт значений `x1`, например?
2. И разве атрибуты `x1` и прочие — это `strings`? Это же числа!
3. Так ли мне важен `style` стрелки? Или, раз уж на то пошло, пустой узел `Text`, который сгенерировал `zak`?

Можно сделать лучше. Немного поправим структуру `Svg` и тесты, чтобы всё стало чётче.

```go
type SVG struct {
	XMLName xml.Name `xml:"svg"`
	Xmlns   string   `xml:"xmlns,attr"`
	Width   string   `xml:"width,attr"`
	Height  string   `xml:"height,attr"`
	ViewBox string   `xml:"viewBox,attr"`
	Version string   `xml:"version,attr"`
	Circle  Circle   `xml:"circle"`
	Line    []Line   `xml:"line"`
}

type Circle struct {
	Cx float64 `xml:"cx,attr"`
	Cy float64 `xml:"cy,attr"`
	R  float64 `xml:"r,attr"`
}

type Line struct {
	X1 float64 `xml:"x1,attr"`
	Y1 float64 `xml:"y1,attr"`
	X2 float64 `xml:"x2,attr"`
	Y2 float64 `xml:"y2,attr"`
}
```

Что я сделал:

* Сделал важные части структуры именованными типами — `Line` и `Circle`
* Превратил числовые атрибуты из `string` в `float64`.
* Удалил неиспользуемые атрибуты вроде `Style` и `Text`
* Переименовал `Svg` в `SVG`, потому что _так правильно_.

Теперь можно точнее проверять линию, которую мы ищем:

```go
func TestSVGWriterAtMidnight(t *testing.T) {
	tm := time.Date(1337, time.January, 1, 0, 0, 0, 0, time.UTC)
	b := bytes.Buffer{}

	clockface.SVGWriter(&b, tm)

	svg := SVG{}

	xml.Unmarshal(b.Bytes(), &svg)

	want := Line{150, 150, 150, 60}

	for _, line := range svg.Line {
		if line == want {
			return
		}
	}

	t.Errorf("Expected to find the second hand line %+v, in the SVG lines %+v", want, svg.Line)
}
```

Наконец, можно позаимствовать идею у табличных юнит-тестов и написать хелпер `containsLine(line Line, lines []Line) bool`, чтобы тесты по-настоящему засияли. Снова пригодятся `simpleTime` и `testName`. Но этот файл (`clockface_acceptance_test.go`) лежит в `package clockface_test` — это не тот пакет, что у файла `clockface_test.go`, где мы их изначально написали (`package clockface`). Функции не экспортируются, а значит, за пределами своего пакета не видны, так что здесь нам нужны собственные копии.

```go
func TestSVGWriterSecondHand(t *testing.T) {
	cases := []struct {
		time time.Time
		line Line
	}{
		{
			simpleTime(0, 0, 0),
			Line{150, 150, 150, 60},
		},
		{
			simpleTime(0, 0, 30),
			Line{150, 150, 150, 240},
		},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			b := bytes.Buffer{}
			clockface.SVGWriter(&b, c.time)

			svg := SVG{}
			xml.Unmarshal(b.Bytes(), &svg)

			if !containsLine(c.line, svg.Line) {
				t.Errorf("Expected to find the second hand line %+v, in the SVG lines %+v", c.line, svg.Line)
			}
		})
	}
}

func containsLine(l Line, ls []Line) bool {
	for _, line := range ls {
		if line == l {
			return true
		}
	}
	return false
}

func simpleTime(hours, minutes, seconds int) time.Time {
	return time.Date(312, time.October, 28, hours, minutes, seconds, 0, time.UTC)
}

func testName(t time.Time) string {
	return t.Format("15:04:05")
}
```

Вот [как это выглядит](https://github.com/quii/learn-go-with-tests/tree/main/math/v7c/clockface)

Вот _это_ я понимаю — приёмочный тест!

### Сначала пишем тест

С секундной стрелкой покончено. Возьмёмся за минутную.

```go
func TestSVGWriterMinuteHand(t *testing.T) {
	cases := []struct {
		time time.Time
		line Line
	}{
		{
			simpleTime(0, 0, 0),
			Line{150, 150, 150, 70},
		},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			b := bytes.Buffer{}
			clockface.SVGWriter(&b, c.time)

			svg := SVG{}
			xml.Unmarshal(b.Bytes(), &svg)

			if !containsLine(c.line, svg.Line) {
				t.Errorf("Expected to find the minute hand line %+v, in the SVG lines %+v", c.line, svg.Line)
			}
		})
	}
}
```

### Пробуем запустить тест

```
clockface_acceptance_test.go:87: Expected to find the minute hand line {X1:150 Y1:150 X2:150 Y2:70}, in the SVG lines [{X1:150 Y1:150 X2:150 Y2:60}]
```

Пора браться за остальные стрелки. Так же, как мы писали тесты для секундной стрелки, итерациями дойдём до такого набора тестов. И снова закомментируем приёмочный тест, пока всё это не заработает:

```go
func TestMinutesInRadians(t *testing.T) {
	cases := []struct {
		time  time.Time
		angle float64
	}{
		{simpleTime(0, 30, 0), math.Pi},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := minutesInRadians(c.time)
			if got != c.angle {
				t.Fatalf("Wanted %v radians, but got %v", c.angle, got)
			}
		})
	}
}
```

### Пробуем запустить тест

```
./clockface_test.go:59:11: undefined: minutesInRadians
```

### Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

```go
func minutesInRadians(t time.Time) float64 {
	return math.Pi
}
```

### Повторяем для новых требований

Ладно, теперь заставим себя поработать _по-настоящему_. Можно было бы сделать так, чтобы минутная стрелка сдвигалась только раз в минуту — «прыгала» с 30-й минуты на 31-ю, не двигаясь в промежутке. Но выглядело бы это так себе. Мы хотим, чтобы она сдвигалась _на чуть-чуть_ каждую секунду.

```go
func TestMinutesInRadians(t *testing.T) {
	cases := []struct {
		time  time.Time
		angle float64
	}{
		{simpleTime(0, 30, 0), math.Pi},
		{simpleTime(0, 0, 7), 7 * (math.Pi / (30 * 60))},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := minutesInRadians(c.time)
			if got != c.angle {
				t.Fatalf("Wanted %v radians, but got %v", c.angle, got)
			}
		})
	}
}
```

Насколько это «чуть-чуть»? Ну...

* В минуте шестьдесят секунд
* в половине оборота (`math.Pi` радиан) тридцать минут
* значит, в половине оборота `30 * 60` секунд.
* Так что если сейчас 7 секунд после начала часа...
* ...мы ожидаем, что минутная стрелка отклонится от отметки 12 на `7 * (math.Pi / (30 * 60))` радиан.

### Пробуем запустить тест

```
clockface_test.go:62: Wanted 0.012217304763960306 radians, but got 3.141592653589793
```

### Пишем ровно столько кода, чтобы тест прошёл

Как говорила незабвенная Дженнифер Энистон: [а теперь немного науки](https://www.youtube.com/watch?v=29Im23SPNok)

```go
func minutesInRadians(t time.Time) float64 {
	return (secondsInRadians(t) / 60) +
		(math.Pi / (30 / float64(t.Minute())))
}
```

Вместо того чтобы с нуля вычислять, насколько сдвигается минутная стрелка по циферблату с каждой секундой, можно просто воспользоваться функцией `secondsInRadians`. За каждую секунду минутная стрелка поворачивается на 1/60 того угла, на который поворачивается секундная.

```go
secondsInRadians(t) / 60
```

Затем просто добавляем поворот за минуты — так же, как это было с секундной стрелкой.

```go
math.Pi / (30 / float64(t.Minute()))
```

И...

```
PASS
ok  	clockface	0.007s
```

Легко и просто. Вот [как всё выглядит сейчас](https://github.com/quii/learn-go-with-tests/tree/main/math/v8/clockface/clockface_acceptance_test.go)

### Повторяем для новых требований

Может, добавить в тест `minutesInRadians` ещё случаев? Сейчас их всего два. Сколько их нужно, прежде чем переходить к тестированию функции `minuteHandPoint`?

Одна из моих любимых цитат про TDD, которую часто приписывают Кенту Беку:

> Пишите тесты, пока страх не превратится в скуку.

И, честно говоря, мне уже скучно тестировать эту функцию. Я уверен, что понимаю, как она работает. Так что переходим к следующей.

### Сначала пишем тест

```go
func TestMinuteHandPoint(t *testing.T) {
	cases := []struct {
		time  time.Time
		point Point
	}{
		{simpleTime(0, 30, 0), Point{0, -1}},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := minuteHandPoint(c.time)
			if !roughlyEqualPoint(got, c.point) {
				t.Fatalf("Wanted %v Point, but got %v", c.point, got)
			}
		})
	}
}
```

### Пробуем запустить тест

```
./clockface_test.go:79:11: undefined: minuteHandPoint
```

### Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

```go
func minuteHandPoint(t time.Time) Point {
	return Point{}
}
```

```
clockface_test.go:80: Wanted {0 -1} Point, but got {0 0}
```

### Пишем ровно столько кода, чтобы тест прошёл

```go
func minuteHandPoint(t time.Time) Point {
	return Point{0, -1}
}
```

```
PASS
ok  	clockface	0.007s
```

### Повторяем для новых требований

А теперь немного настоящей работы

```go
func TestMinuteHandPoint(t *testing.T) {
	cases := []struct {
		time  time.Time
		point Point
	}{
		{simpleTime(0, 30, 0), Point{0, -1}},
		{simpleTime(0, 45, 0), Point{-1, 0}},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := minuteHandPoint(c.time)
			if !roughlyEqualPoint(got, c.point) {
				t.Fatalf("Wanted %v Point, but got %v", c.point, got)
			}
		})
	}
}
```

```
clockface_test.go:81: Wanted {-1 0} Point, but got {0 -1}
```

### Пишем ровно столько кода, чтобы тест прошёл

Быстро скопируем функцию `secondHandPoint` с небольшими изменениями — этого должно хватить...

```go
func minuteHandPoint(t time.Time) Point {
	angle := minutesInRadians(t)
	x := math.Sin(angle)
	y := math.Cos(angle)

	return Point{x, y}
}
```

```
PASS
ok  	clockface	0.009s
```

### Рефакторинг

В `minuteHandPoint` и `secondHandPoint` определённо есть повторение — я точно знаю, ведь мы только что сделали одну из другой копипастой. Уберём дублирование с помощью функции.

```go
func angleToPoint(angle float64) Point {
	x := math.Sin(angle)
	y := math.Cos(angle)

	return Point{x, y}
}
```

и перепишем `minuteHandPoint` и `secondHandPoint` в одну строку:

```go
func minuteHandPoint(t time.Time) Point {
	return angleToPoint(minutesInRadians(t))
}
```

```go
func secondHandPoint(t time.Time) Point {
	return angleToPoint(secondsInRadians(t))
}
```

```
PASS
ok  	clockface	0.007s
```

Теперь можно раскомментировать приёмочный тест и взяться за отрисовку минутной стрелки.

### Пишем ровно столько кода, чтобы тест прошёл

Функция `minuteHand` — копия `secondHand` с небольшими правками, например с объявлением `minuteHandLength`:

```go
const minuteHandLength = 80

//...

func minuteHand(w io.Writer, t time.Time) {
	p := minuteHandPoint(t)
	p = Point{p.X * minuteHandLength, p.Y * minuteHandLength}
	p = Point{p.X, -p.Y}
	p = Point{p.X + clockCentreX, p.Y + clockCentreY}
	fmt.Fprintf(w, `<line x1="150" y1="150" x2="%.3f" y2="%.3f" style="fill:none;stroke:#000;stroke-width:3px;"/>`, p.X, p.Y)
}
```

И её вызов в функции `SVGWriter`:

```go
func SVGWriter(w io.Writer, t time.Time) {
	io.WriteString(w, svgStart)
	io.WriteString(w, bezel)
	secondHand(w, t)
	minuteHand(w, t)
	io.WriteString(w, svgEnd)
}
```

Теперь `TestSVGWriterMinuteHand` должен проходить:

```
PASS
ok  	clockface	0.006s
```

Но всё познаётся на практике. Если теперь скомпилировать и запустить программу `clockface`, мы увидим что-то вроде

![часы с секундной и минутной стрелками](<.gitbook/assets/clock (1).svg>)

### Рефакторинг

Уберём дублирование из функций `secondHand` и `minuteHand` и соберём всю логику масштабирования, отражения и сдвига в одном месте.

```go
func secondHand(w io.Writer, t time.Time) {
	p := makeHand(secondHandPoint(t), secondHandLength)
	fmt.Fprintf(w, `<line x1="150" y1="150" x2="%.3f" y2="%.3f" style="fill:none;stroke:#f00;stroke-width:3px;"/>`, p.X, p.Y)
}

func minuteHand(w io.Writer, t time.Time) {
	p := makeHand(minuteHandPoint(t), minuteHandLength)
	fmt.Fprintf(w, `<line x1="150" y1="150" x2="%.3f" y2="%.3f" style="fill:none;stroke:#000;stroke-width:3px;"/>`, p.X, p.Y)
}

func makeHand(p Point, length float64) Point {
	p = Point{p.X * length, p.Y * length}
	p = Point{p.X, -p.Y}
	return Point{p.X + clockCentreX, p.Y + clockCentreY}
}
```

```
PASS
ok  	clockface	0.007s
```

Вот [где мы сейчас](https://github.com/quii/learn-go-with-tests/tree/main/math/v9/clockface).

Ну вот... осталась только часовая стрелка!

### Сначала пишем тест

```go
func TestSVGWriterHourHand(t *testing.T) {
	cases := []struct {
		time time.Time
		line Line
	}{
		{
			simpleTime(6, 0, 0),
			Line{150, 150, 150, 200},
		},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			b := bytes.Buffer{}
			clockface.SVGWriter(&b, c.time)

			svg := SVG{}
			xml.Unmarshal(b.Bytes(), &svg)

			if !containsLine(c.line, svg.Line) {
				t.Errorf("Expected to find the hour hand line %+v, in the SVG lines %+v", c.line, svg.Line)
			}
		})
	}
}
```

### Пробуем запустить тест

```
clockface_acceptance_test.go:113: Expected to find the hour hand line {X1:150 Y1:150 X2:150 Y2:200}, in the SVG lines [{X1:150 Y1:150 X2:150 Y2:60} {X1:150 Y1:150 X2:150 Y2:70}]
```

И снова закомментируем этот тест, пока не покроем всё тестами более низкого уровня:

### Сначала пишем тест

```go
func TestHoursInRadians(t *testing.T) {
	cases := []struct {
		time  time.Time
		angle float64
	}{
		{simpleTime(6, 0, 0), math.Pi},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := hoursInRadians(c.time)
			if got != c.angle {
				t.Fatalf("Wanted %v radians, but got %v", c.angle, got)
			}
		})
	}
}
```

### Пробуем запустить тест

```
./clockface_test.go:97:11: undefined: hoursInRadians
```

### Пишем минимум кода, чтобы тест запустился, и смотрим, как он падает

```go
func hoursInRadians(t time.Time) float64 {
	return math.Pi
}
```

```
PASS
ok  	clockface	0.007s
```

### Повторяем для новых требований

```go
func TestHoursInRadians(t *testing.T) {
	cases := []struct {
		time  time.Time
		angle float64
	}{
		{simpleTime(6, 0, 0), math.Pi},
		{simpleTime(0, 0, 0), 0},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := hoursInRadians(c.time)
			if got != c.angle {
				t.Fatalf("Wanted %v radians, but got %v", c.angle, got)
			}
		})
	}
}
```

### Пробуем запустить тест

```
clockface_test.go:100: Wanted 0 radians, but got 3.141592653589793
```

### Пишем ровно столько кода, чтобы тест прошёл

```go
func hoursInRadians(t time.Time) float64 {
	return (math.Pi / (6 / float64(t.Hour())))
}
```

### Повторяем для новых требований

```go
func TestHoursInRadians(t *testing.T) {
	cases := []struct {
		time  time.Time
		angle float64
	}{
		{simpleTime(6, 0, 0), math.Pi},
		{simpleTime(0, 0, 0), 0},
		{simpleTime(21, 0, 0), math.Pi * 1.5},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := hoursInRadians(c.time)
			if got != c.angle {
				t.Fatalf("Wanted %v radians, but got %v", c.angle, got)
			}
		})
	}
}
```

### Пробуем запустить тест

```
clockface_test.go:101: Wanted 4.71238898038469 radians, but got 10.995574287564276
```

### Пишем ровно столько кода, чтобы тест прошёл

```go
func hoursInRadians(t time.Time) float64 {
	return (math.Pi / (6 / (float64(t.Hour() % 12))))
}
```

Помните, что у нас не 24-часовой циферблат: нужно взять остаток от деления текущего часа на 12 с помощью оператора остатка.

```
PASS
ok  	learn-go-with-tests/math/clockface	0.008s
```

### Сначала пишем тест

Теперь попробуем двигать часовую стрелку по циферблату в зависимости от прошедших минут и секунд.

```go
func TestHoursInRadians(t *testing.T) {
	cases := []struct {
		time  time.Time
		angle float64
	}{
		{simpleTime(6, 0, 0), math.Pi},
		{simpleTime(0, 0, 0), 0},
		{simpleTime(21, 0, 0), math.Pi * 1.5},
		{simpleTime(0, 1, 30), math.Pi / ((6 * 60 * 60) / 90)},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := hoursInRadians(c.time)
			if got != c.angle {
				t.Fatalf("Wanted %v radians, but got %v", c.angle, got)
			}
		})
	}
}
```

### Пробуем запустить тест

```
clockface_test.go:102: Wanted 0.013089969389957472 radians, but got 0
```

### Пишем ровно столько кода, чтобы тест прошёл

И снова придётся немного подумать. Часовая стрелка должна чуть-чуть сдвигаться и за минуты, и за секунды. К счастью, угол для минут и секунд у нас уже есть — его возвращает `minutesInRadians`. Его и переиспользуем!

Остаётся единственный вопрос: во сколько раз уменьшить этот угол. Для минутной стрелки полный оборот — это один час, а для часовой — двенадцать часов. Так что просто делим угол, который возвращает `minutesInRadians`, на двенадцать:

```go
func hoursInRadians(t time.Time) float64 {
	return (minutesInRadians(t) / 12) +
		(math.Pi / (6 / float64(t.Hour()%12)))
}
```

и вот:

```
clockface_test.go:104: Wanted 0.013089969389957472 radians, but got 0.01308996938995747
```

Арифметика с плавающей точкой наносит ответный удар.

Обновим тест, чтобы углы сравнивались через `roughlyEqualFloat64`.

```go
func TestHoursInRadians(t *testing.T) {
	cases := []struct {
		time  time.Time
		angle float64
	}{
		{simpleTime(6, 0, 0), math.Pi},
		{simpleTime(0, 0, 0), 0},
		{simpleTime(21, 0, 0), math.Pi * 1.5},
		{simpleTime(0, 1, 30), math.Pi / ((6 * 60 * 60) / 90)},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := hoursInRadians(c.time)
			if !roughlyEqualFloat64(got, c.angle) {
				t.Fatalf("Wanted %v radians, but got %v", c.angle, got)
			}
		})
	}
}
```

```
PASS
ok  	clockface	0.007s
```

### Рефакторинг

Раз уж мы используем `roughlyEqualFloat64` в _одном_ из тестов на радианы, наверное, стоит использовать её во _всех_. Это приятный и простой рефакторинг, после которого всё будет [выглядеть так](https://github.com/quii/learn-go-with-tests/tree/main/math/v10/clockface).

## Точка часовой стрелки

Итак, пора вычислить, где окажется кончик часовой стрелки, — для этого найдём единичный вектор.

### Сначала пишем тест

```go
func TestHourHandPoint(t *testing.T) {
	cases := []struct {
		time  time.Time
		point Point
	}{
		{simpleTime(6, 0, 0), Point{0, -1}},
		{simpleTime(21, 0, 0), Point{-1, 0}},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			got := hourHandPoint(c.time)
			if !roughlyEqualPoint(got, c.point) {
				t.Fatalf("Wanted %v Point, but got %v", c.point, got)
			}
		})
	}
}
```

Погодите, я что, собираюсь написать _два_ тестовых случая _сразу_? Разве это не _плохой TDD_?

### О фанатизме в TDD

Разработка через тестирование — не религия. Некоторые ведут себя так, будто это религия, — обычно те, кто сам TDD не практикует, зато с удовольствием жалуется в Twitter или на Dev.to, что им занимаются одни фанатики, а сами они, не написав ни одного теста, «подходят к делу прагматично». Но это не религия. Это инструмент.

Я _знаю_, какими будут эти два теста: двух других стрелок я тестировал точно так же. И я уже знаю, какой будет реализация: когда мы работали над минутной стрелкой, я написал функцию для общего случая — превращения угла в точку.

Я не собираюсь продираться через ритуалы TDD ради самих ритуалов. TDD — это техника, которая помогает мне лучше понять код, который я пишу, и код, который мне ещё предстоит написать. TDD даёт мне обратную связь, знания и понимание. Но если эти знания у меня уже есть, я не стану продираться через ритуалы без всякой причины. Ни тесты, ни TDD не самоцель.

Моя уверенность выросла, так что, мне кажется, можно шагать шире. Я «пропущу» несколько шагов, потому что знаю, где я нахожусь, знаю, куда иду, и уже ходил этой дорогой.

Но заметьте: совсем без тестов я не обхожусь — я по-прежнему пишу их первыми. Просто они появляются более крупными порциями.

### Пробуем запустить тест

```
./clockface_test.go:119:11: undefined: hourHandPoint
```

### Пишем ровно столько кода, чтобы тест прошёл

```go
func hourHandPoint(t time.Time) Point {
	return angleToPoint(hoursInRadians(t))
}
```

Как я и сказал, я знаю, где нахожусь и куда иду. Зачем притворяться? Если я ошибаюсь, тесты быстро мне об этом скажут.

```
PASS
ok  	learn-go-with-tests/math/clockface	0.009s
```

## Рисуем часовую стрелку

И наконец мы добрались до отрисовки часовой стрелки. Вернём приёмочный тест, раскомментировав его:

```go
func TestSVGWriterHourHand(t *testing.T) {
	cases := []struct {
		time time.Time
		line Line
	}{
		{
			simpleTime(6, 0, 0),
			Line{150, 150, 150, 200},
		},
	}

	for _, c := range cases {
		t.Run(testName(c.time), func(t *testing.T) {
			b := bytes.Buffer{}
			clockface.SVGWriter(&b, c.time)

			svg := SVG{}
			xml.Unmarshal(b.Bytes(), &svg)

			if !containsLine(c.line, svg.Line) {
				t.Errorf("Expected to find the hour hand line %+v, in the SVG lines %+v", c.line, svg.Line)
			}
		})
	}
}
```

### Пробуем запустить тест

```
clockface_acceptance_test.go:113: Expected to find the hour hand line {X1:150 Y1:150 X2:150 Y2:200},
    in the SVG lines [{X1:150 Y1:150 X2:150 Y2:60} {X1:150 Y1:150 X2:150 Y2:70}]
```

### Пишем ровно столько кода, чтобы тест прошёл

Теперь можно внести последние правки в константы и функции, которые пишут SVG:

```go
const (
	secondHandLength = 90
	minuteHandLength = 80
	hourHandLength   = 50
	clockCentreX     = 150
	clockCentreY     = 150
)

// SVGWriter writes an SVG representation of an analogue clock, showing the time t, to the writer w
func SVGWriter(w io.Writer, t time.Time) {
	io.WriteString(w, svgStart)
	io.WriteString(w, bezel)
	secondHand(w, t)
	minuteHand(w, t)
	hourHand(w, t)
	io.WriteString(w, svgEnd)
}

// ...

func hourHand(w io.Writer, t time.Time) {
	p := makeHand(hourHandPoint(t), hourHandLength)
	fmt.Fprintf(w, `<line x1="150" y1="150" x2="%.3f" y2="%.3f" style="fill:none;stroke:#000;stroke-width:3px;"/>`, p.X, p.Y)
}

```

И вот...

```
ok  	clockface	0.007s
```

Проверим: скомпилируем и запустим программу `clockface`.

![часы](<.gitbook/assets/clock (2).svg>)

### Рефакторинг

В `clockface.go` то тут, то там встречаются «магические числа». Все они связаны с тем, сколько часов, минут и секунд приходится на пол-оборота циферблата. Отрефакторим код, чтобы их смысл был явным.

```go
const (
	secondsInHalfClock = 30
	secondsInClock     = 2 * secondsInHalfClock
	minutesInHalfClock = 30
	minutesInClock     = 2 * minutesInHalfClock
	hoursInHalfClock   = 6
	hoursInClock       = 2 * hoursInHalfClock
)
```

Зачем это нужно? Так становится явным, что _означает_ каждое число в формуле. Если — _когда_ — мы вернёмся к этому коду, эти имена помогут понять, что происходит.

Более того, если нам когда-нибудь захочется сделать по-настоящему СТРАННЫЕ часы — скажем, с 4 часами на циферблате для часовой стрелки и 20 секундами для секундной, — эти константы легко превратятся в параметры. Мы оставляем эту дверь открытой (даже если никогда в неё не войдём).

## Подводим итоги

Нужно ли сделать что-то ещё?

Для начала похвалим себя: мы написали программу, которая рисует циферблат в SVG. Она работает, и это здорово. Рисовать она будет только один вид циферблата — ну и ладно! Может, вам и _нужен_ только один вид. Нет ничего плохого в программе, которая решает одну конкретную задачу и ничего больше.

### Программа... и библиотека

Но код, который мы написали, _действительно_ решает более общий круг задач, связанных с рисованием циферблата. Мы с помощью тестов продумывали каждую маленькую часть задачи по отдельности и закрепляли эту изоляцию в функциях — и в итоге получили вполне разумный маленький API для расчётов циферблата.

Этот проект можно развивать и превратить во что-то более общее — библиотеку для вычисления углов и/или векторов стрелок.

Более того, выпустить библиотеку вместе с программой — _очень хорошая идея_. Нам это ничего не стоит, а полезность программы растёт, и заодно становится понятнее, как она работает.

> API должны поставляться вместе с программами, и наоборот. API, ради которого нужно писать код на C и который нельзя просто вызвать из командной строки, труднее изучать и использовать. И наоборот, сущее мучение — интерфейсы, единственная открытая и документированная форма которых — программа, так что их нельзя просто вызвать из программы на C. -- Генри Спенсер, _The Art of Unix Programming_

В [окончательной версии этой программы](https://github.com/quii/learn-go-with-tests/tree/main/math/vFinal/clockface) я превратил неэкспортируемые функции `clockface` в публичный API библиотеки — с функциями, которые вычисляют угол и единичный вектор для каждой стрелки. А генерацию SVG вынес в отдельный пакет `svg`, которым напрямую пользуется программа `clockface`. Разумеется, у каждой функции и каждого пакета есть документация.

Кстати, об SVG...

### Самый ценный тест

Вы наверняка заметили, что самый сложный код для работы с SVG находится вовсе не в коде приложения, а в коде тестов. Должно ли это нас смущать? Может, стоит

* взять шаблон из `text/template`?
* взять библиотеку для XML (как мы сделали в тесте)?
* взять библиотеку для SVG?

Мы могли бы отрефакторить код под любой из этих вариантов — и можем это сделать, потому что неважно, _как_ мы получаем SVG; важно, _что_ мы получаем, — _SVG_. Поэтому та часть системы, которой нужно знать об SVG больше всех и строже всех судить, что считается SVG, — это тест вывода SVG. У него должно быть достаточно контекста и знаний о том, что такое SVG, чтобы мы были уверены: на выходе действительно SVG. _Что_ такое SVG, живёт в наших тестах; _как_ его получить — в коде.

Возможно, нам казалось странным, что мы вбухали столько времени и сил в тесты для SVG — подключили библиотеку для XML, парсили XML, рефакторили структуры. Но этот тестовый код — ценная часть кодовой базы, возможно, даже ценнее текущего продакшен-кода. Он гарантирует, что на выходе всегда будет валидный SVG, чем бы мы его ни генерировали.

Тесты — не граждане второго сорта и не «одноразовый» код. Хорошие тесты живут гораздо дольше, чем версия кода, которую они проверяют. Никогда не думайте, что тратите на тесты «слишком много времени». Это инвестиция.

1. Если коротко, с радианами проще работать с окружностями в математическом анализе: если считать в обычных градусах, π постоянно вылезает в формулах в качестве угла, а если считать углы в π, все формулы становятся проще.
