# Ещё раз об HTTP-обработчиках

[**Весь код можно найти здесь**](https://github.com/quii/learn-go-with-tests/tree/main/q-and-a/http-handlers-revisited)

В книге уже есть глава о [тестировании HTTP-обработчика](http-server.md), но здесь мы шире поговорим о том, как их проектировать, чтобы их было легко тестировать.

Возьмём реальный пример и посмотрим, как улучшить его дизайн с помощью таких принципов, как принцип единственной ответственности и разделение ответственности. Воплотить эти принципы помогут [интерфейсы](structs-methods-and-interfaces.md) и [внедрение зависимостей](dependency-injection.md). А заодно увидим, что тестировать обработчики на самом деле совсем несложно.

![Частый вопрос в Go-сообществе в картинках](.gitbook/assets/amazing-art.png)

Как тестировать HTTP-обработчики — вопрос, который в Go-сообществе всплывает снова и снова. Мне кажется, за ним стоит более общая проблема: люди не понимают, как эти обработчики проектировать.

Очень часто трудности с тестированием вызваны дизайном кода, а не самим написанием тестов. Как я не устаю повторять в этой книге:

> Если тесты причиняют вам боль, прислушайтесь к этому сигналу и подумайте о дизайне своего кода.

## Пример

[Сантош Кумар написал мне в Twitter](https://twitter.com/sntshk/status/1255559003339284481)

> Как протестировать HTTP-обработчик, который зависит от MongoDB?

Вот код

```go
func Registration(w http.ResponseWriter, r *http.Request) {
	var res model.ResponseResult
	var user model.User

	w.Header().Set("Content-Type", "application/json")

	jsonDecoder := json.NewDecoder(r.Body)
	jsonDecoder.DisallowUnknownFields()
	defer r.Body.Close()

	// check if there is proper json body or error
	if err := jsonDecoder.Decode(&user); err != nil {
		res.Error = err.Error()
		// return 400 status codes
		w.WriteHeader(http.StatusBadRequest)
		json.NewEncoder(w).Encode(res)
		return
	}

	// Connect to mongodb
	client, _ := mongo.NewClient(options.Client().ApplyURI("mongodb://127.0.0.1:27017"))
	ctx, _ := context.WithTimeout(context.Background(), 10*time.Second)
	err := client.Connect(ctx)
	if err != nil {
		panic(err)
	}
	defer client.Disconnect(ctx)
	// Check if username already exists in users datastore, if so, 400
	// else insert user right away
	collection := client.Database("test").Collection("users")
	filter := bson.D{{"username", user.Username}}
	var foundUser model.User
	err = collection.FindOne(context.TODO(), filter).Decode(&foundUser)
	if foundUser.Username == user.Username {
		res.Error = UserExists
		// return 400 status codes
		w.WriteHeader(http.StatusBadRequest)
		json.NewEncoder(w).Encode(res)
		return
	}

	pass, err := bcrypt.GenerateFromPassword([]byte(user.Password), bcrypt.DefaultCost)
	if err != nil {
		res.Error = err.Error()
		// return 400 status codes
		w.WriteHeader(http.StatusBadRequest)
		json.NewEncoder(w).Encode(res)
		return
	}
	user.Password = string(pass)

	insertResult, err := collection.InsertOne(context.TODO(), user)
	if err != nil {
		res.Error = err.Error()
		// return 400 status codes
		w.WriteHeader(http.StatusBadRequest)
		json.NewEncoder(w).Encode(res)
		return
	}

	// return 200
	w.WriteHeader(http.StatusOK)
	res.Result = fmt.Sprintf("%s: %s", UserCreated, insertResult.InsertedID)
	json.NewEncoder(w).Encode(res)
	return
}
```

Давайте просто перечислим всё, что приходится делать одной этой функции:

1. Записывать HTTP-ответы, отправлять заголовки, коды статуса и т. д.
2. Декодировать тело запроса в `User`
3. Подключаться к базе данных (со всеми сопутствующими подробностями)
4. Делать запрос к базе и в зависимости от результата применять бизнес-логику
5. Генерировать пароль
6. Вставлять запись

Это слишком много.

## Что такое HTTP-обработчик и что он должен делать?

Если на минуту забыть о деталях Go, то, на каком бы языке я ни работал, меня всегда выручало мышление в терминах [разделения ответственности](https://en.wikipedia.org/wiki/Separation_of_concerns) и [принципа единственной ответственности](https://en.wikipedia.org/wiki/Single-responsibility_principle).

Применять их бывает непросто — смотря какую задачу вы решаете. Что вообще _такое_ ответственность?

Границы могут размываться в зависимости от того, насколько абстрактно вы мыслите, и первая догадка не всегда оказывается верной.

К счастью, насчёт HTTP-обработчиков у меня, кажется, есть довольно чёткое представление о том, что они должны делать, — независимо от проекта:

1. Принять HTTP-запрос, распарсить и провалидировать его.
2. Вызвать какой-нибудь `ServiceThing`, чтобы тот выполнил `ImportantBusinessLogic` с данными из шага 1.
3. Отправить подходящий `HTTP`-ответ в зависимости от того, что вернул `ServiceThing`.

Я не утверждаю, что _абсолютно каждый_ HTTP-обработчик должен выглядеть примерно так, но у меня так выходит в 99 случаях из 100.

Когда вы разделяете эти ответственности:

* Тестировать обработчики становится проще простого, и тесты сосредоточены на небольшом числе задач.
* Что важно, тестам `ImportantBusinessLogic` больше не нужно возиться с `HTTP` — бизнес-логику можно тестировать в чистом виде.
* `ImportantBusinessLogic` можно использовать в других контекстах, не меняя её.
* Если `ImportantBusinessLogic` начнёт делать что-то иначе, а интерфейс останется прежним, обработчики менять не придётся.

## Обработчики в Go

[`http.HandlerFunc`](https://golang.org/pkg/net/http/#HandlerFunc)

> Тип HandlerFunc — это адаптер, который позволяет использовать обычные функции в качестве HTTP-обработчиков.

`type HandlerFunc func(ResponseWriter, *Request)`

Читатель, переведите дух и посмотрите на код выше. Что вы замечаете?

**Это функция, которая принимает аргументы**

Никакой магии фреймворков, никаких аннотаций, никаких волшебных бинов — ничего.

Это просто функция, _а функции мы тестировать умеем_.

И это хорошо согласуется со сказанным выше:

* Она принимает [`http.Request`](https://golang.org/pkg/net/http/#Request) — просто набор данных, который мы изучаем, парсим и валидируем.
* > [Интерфейс `http.ResponseWriter` используется HTTP-обработчиком для формирования HTTP-ответа.](https://golang.org/pkg/net/http/#ResponseWriter)

### Совсем простой пример теста

```go
func Teapot(res http.ResponseWriter, req *http.Request) {
	res.WriteHeader(http.StatusTeapot)
}

func TestTeapotHandler(t *testing.T) {
	req := httptest.NewRequest(http.MethodGet, "/", nil)
	res := httptest.NewRecorder()

	Teapot(res, req)

	if res.Code != http.StatusTeapot {
		t.Errorf("got status %d but wanted %d", res.Code, http.StatusTeapot)
	}
}
```

Чтобы протестировать функцию, мы её _вызываем_.

В тесте мы передаём в качестве аргумента `http.ResponseWriter` объект `httptest.ResponseRecorder`, и функция записывает в него `HTTP`-ответ. Рекордер запоминает (или, если угодно, _шпионит_ за тем), что было отправлено, а потом мы делаем проверки.

## Вызываем `ServiceThing` в обработчике

Туториалы по TDD часто ругают за то, что они всегда «слишком простые» и «далеки от реальной жизни». Мой ответ на это:

> А разве не здорово было бы, если бы весь ваш код читался и тестировался так же просто, как эти примеры?

Это одна из главных трудностей, с которыми мы сталкиваемся, но к этому нужно стремиться и дальше. Код _можно_ спроектировать так, чтобы его было просто читать и тестировать (хоть это и не обязательно легко), — если практиковаться и применять хорошие инженерные принципы.

Напомню, что делает обработчик, который мы видели раньше:

1. Записывает HTTP-ответы, отправляет заголовки, коды статуса и т. д.
2. Декодирует тело запроса в `User`
3. Подключается к базе данных (со всеми сопутствующими подробностями)
4. Делает запрос к базе и в зависимости от результата применяет бизнес-логику
5. Генерирует пароль
6. Вставляет запись

Если разделить ответственность получше, мне хотелось бы чего-то такого:

1. Декодировать тело запроса в `User`
2. Вызвать `UserService.Register(user)` (это и есть наш `ServiceThing`)
3. Если произошла ошибка, отреагировать на неё (в примере всегда отправляется `400 BadRequest`, что, по-моему, неправильно). _Пока что_ я просто сделаю общий обработчик на все случаи, который возвращает `500 Internal Server Error`. Подчеркну: если возвращать `500` на любые ошибки, получится ужасный API! Позже обработку ошибок можно сделать изощрённее, например с помощью [типов ошибок](error-types.md).
4. Если ошибки нет — `201 Created` с ID в теле ответа (опять же ради краткости и из лени)

Для краткости я не буду проходить обычный процесс TDD — примеры есть во всех остальных главах.

### Новый дизайн

```go
type UserService interface {
	Register(user User) (insertedID string, err error)
}

type UserServer struct {
	service UserService
}

func NewUserServer(service UserService) *UserServer {
	return &UserServer{service: service}
}

func (u *UserServer) RegisterUser(w http.ResponseWriter, r *http.Request) {
	defer r.Body.Close()

	// request parsing and validation
	var newUser User
	err := json.NewDecoder(r.Body).Decode(&newUser)

	if err != nil {
		http.Error(w, fmt.Sprintf("could not decode user payload: %v", err), http.StatusBadRequest)
		return
	}

	// call a service thing to take care of the hard work
	insertedID, err := u.service.Register(newUser)

	// depending on what we get back, respond accordingly
	if err != nil {
		//todo: handle different kinds of errors differently
		http.Error(w, fmt.Sprintf("problem registering new user: %v", err), http.StatusInternalServerError)
		return
	}

	w.WriteHeader(http.StatusCreated)
	fmt.Fprint(w, insertedID)
}
```

Метод `RegisterUser` совпадает по форме с `http.HandlerFunc`, так что можно двигаться дальше. Мы сделали его методом нового типа `UserServer`, который зависит от `UserService`, описанного интерфейсом.

Интерфейсы — отличный способ отвязать наши `HTTP`-задачи от любой конкретной реализации. Мы просто вызываем метод зависимости, и нам не нужно знать, _как_ именно регистрируется пользователь.

Если хотите подробнее разобрать этот подход в духе TDD, прочитайте главу [«Внедрение зависимостей»](dependency-injection.md) и [главу «HTTP-сервер» из раздела «Создаём приложение»](http-server.md).

Теперь, когда мы отвязались от деталей реализации регистрации, код обработчика пишется просто и следует обязанностям, которые мы описали раньше.

### Тесты!

Эта простота отражается и в тестах.

```go
type MockUserService struct {
	RegisterFunc    func(user User) (string, error)
	UsersRegistered []User
}

func (m *MockUserService) Register(user User) (insertedID string, err error) {
	m.UsersRegistered = append(m.UsersRegistered, user)
	return m.RegisterFunc(user)
}

func TestRegisterUser(t *testing.T) {
	t.Run("can register valid users", func(t *testing.T) {
		user := User{Name: "CJ"}
		expectedInsertedID := "whatever"

		service := &MockUserService{
			RegisterFunc: func(user User) (string, error) {
				return expectedInsertedID, nil
			},
		}
		server := NewUserServer(service)

		req := httptest.NewRequest(http.MethodGet, "/", userToJSON(user))
		res := httptest.NewRecorder()

		server.RegisterUser(res, req)

		assertStatus(t, res.Code, http.StatusCreated)

		if res.Body.String() != expectedInsertedID {
			t.Errorf("expected body of %q but got %q", res.Body.String(), expectedInsertedID)
		}

		if len(service.UsersRegistered) != 1 {
			t.Fatalf("expected 1 user added but got %d", len(service.UsersRegistered))
		}

		if !reflect.DeepEqual(service.UsersRegistered[0], user) {
			t.Errorf("the user registered %+v was not what was expected %+v", service.UsersRegistered[0], user)
		}
	})

	t.Run("returns 400 bad request if body is not valid user JSON", func(t *testing.T) {
		server := NewUserServer(nil)

		req := httptest.NewRequest(http.MethodGet, "/", strings.NewReader("trouble will find me"))
		res := httptest.NewRecorder()

		server.RegisterUser(res, req)

		assertStatus(t, res.Code, http.StatusBadRequest)
	})

	t.Run("returns a 500 internal server error if the service fails", func(t *testing.T) {
		user := User{Name: "CJ"}

		service := &MockUserService{
			RegisterFunc: func(user User) (string, error) {
				return "", errors.New("couldn't add new user")
			},
		}
		server := NewUserServer(service)

		req := httptest.NewRequest(http.MethodGet, "/", userToJSON(user))
		res := httptest.NewRecorder()

		server.RegisterUser(res, req)

		assertStatus(t, res.Code, http.StatusInternalServerError)
	})
}
```

Раз обработчик не привязан к конкретной реализации хранилища, написать `MockUserService` проще простого. С ним получаются простые и быстрые юнит-тесты, которые проверяют именно те обязанности, что есть у обработчика.

### А как же код базы данных? Это жульничество!

Всё это сделано совершенно сознательно. Мы не хотим, чтобы HTTP-обработчики занимались бизнес-логикой, базами данных, соединениями и т. п.

Так мы освободили обработчик от грязных подробностей, а _заодно_ упростили тестирование слоя хранения и бизнес-логики: они тоже больше не завязаны на не относящиеся к ним детали HTTP.

Теперь нужно лишь реализовать `UserService` на той базе данных, которую мы хотим использовать

```go
type MongoUserService struct {
}

func NewMongoUserService() *MongoUserService {
	//todo: pass in DB URL as argument to this function
	//todo: connect to db, create a connection pool
	return &MongoUserService{}
}

func (m MongoUserService) Register(user User) (insertedID string, err error) {
	// use m.mongoConnection to perform queries
	panic("implement me")
}
```

Это можно протестировать отдельно, а когда всё нас устроит, в `main` мы соединим эти два модуля и получим работающее приложение.

```go
func main() {
	mongoService := NewMongoUserService()
	server := NewUserServer(mongoService)
	http.ListenAndServe(":8000", http.HandlerFunc(server.RegisterUser))
}
```

### Более надёжный и расширяемый дизайн почти без усилий

Эти принципы не только упрощают нам жизнь в краткосрочной перспективе, но и облегчают расширение системы в будущем.

Неудивительно, если в следующих итерациях мы захотим отправлять пользователю письмо с подтверждением регистрации.

При старом дизайне пришлось бы менять обработчик _и_ тесты вокруг него. Именно так части кода часто и становятся несопровождаемыми: туда пролезает всё больше и больше функциональности, потому что так уже _задумано_ — «HTTP-обработчик» обрабатывает... всё!

Раз мы разделили ответственность через интерфейс, обработчик _вообще_ не придётся трогать: бизнес-логика регистрации его не касается.

## Подводим итоги

Тестировать HTTP-обработчики в Go несложно, а вот проектировать хороший софт — бывает!

Люди ошибочно считают HTTP-обработчики чем-то особенным и, когда пишут их, забывают о хороших инженерных практиках, — а потом тестировать их становится трудно.

Повторю ещё раз: **HTTP-обработчики в Go — это просто функции**. Если писать их так же, как другие функции, с понятной ответственностью и хорошим разделением задач, никаких проблем с тестированием не будет, а кодовая база от этого только оздоровеет.
