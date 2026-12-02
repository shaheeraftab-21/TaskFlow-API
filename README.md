# TaskFlow API

A task-management REST API built with **FastAPI**, **SQLAlchemy 2.0** and **JWT authentication**.

Live Demo: https://taskflow-api-1se0.onrender.com/docs

## Features
- Register / login with hashed passwords (bcrypt) and JWT bearer tokens
- Full task CRUD, scoped per user (users never see each other's data)
- Filter by status and priority, text search, sorting, pagination
- `/tasks/stats` summary: counts by status and priority, plus overdue tasks
- Auto-generated Swagger docs at `/docs`
- SQLite by default, PostgreSQL in production via `DATABASE_URL`
- Pytest suite, Dockerfile, one-click Render deploy

## Run locally
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000/docs

## Run tests
```bash
pytest -q
```

## Run with Docker
```bash
docker build -t taskflow-api .
docker run -p 8000:8000 -e SECRET_KEY=change-me taskflow-api
```

## Deploy (Render, free)
1. Push this folder to a GitHub repository.
2. On https://render.com choose **New → Blueprint** and select the repo.
3. Render reads `render.yaml`, creates the web service and a PostgreSQL database, and generates `SECRET_KEY`.
4. Your API is live at `https://<service-name>.onrender.com/docs`.

## API overview
| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Create account |
| POST | `/auth/login` | Get JWT (form: `username`=email, `password`) |
| GET | `/auth/me` | Current user |
| POST | `/tasks` | Create task |
| GET | `/tasks` | List with `status`, `priority`, `q`, `sort`, `order`, `page`, `size` |
| GET | `/tasks/stats` | Summary stats |
| GET/PATCH/DELETE | `/tasks/{id}` | Read / update / delete |

## Project structure
```
app/
  main.py        # app setup, CORS, startup
  config.py      # env-based settings
  database.py    # engine and session
  models.py      # User, Task
  schemas.py     # Pydantic models
  security.py    # hashing, JWT, auth dependency
  routers/       # auth.py, tasks.py
tests/test_api.py
```
