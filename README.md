## Основные эндпоинты API

### Аутентификация
- `POST /auth/register`
- `POST /auth/login`
- `GET /users/me`

### Проекты
- `POST /projects`
- `GET /projects`
- `GET /projects/{project_id}`
- `PUT /projects/{project_id}`
- `DELETE /projects/{project_id}`

### Последовательности
- `POST /sequences`
- `GET /sequences`
- `GET /sequences/{sequence_id}`
- `PUT /sequences/{sequence_id}`
- `DELETE /sequences/{sequence_id}`
- `POST /sequences/{sequence_id}/analyze`

## Автор

Автор: Ивойлова Татьяна Михайловна М06-504В 
Учебный проект "Разработка WEb-приложения на FastAPI" в рамках цифровой кафедры 

## Возможные улучшения

В дальнейшем проект можно расширить:
- редактированием данных через интерфейс
- удалением последовательностей из интерфейса
- поиском и фильтрацией
- поддержкой RNA и белковых последовательностей
- более сложными биоинформатическими расчётами