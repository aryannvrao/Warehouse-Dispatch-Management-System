# Warehouse Dispatch Management System

[![tests](https://github.com/aryannvrao/Warehouse-Dispatch-Management-System/actions/workflows/tests.yml/badge.svg)](https://github.com/aryannvrao/Warehouse-Dispatch-Management-System/actions/workflows/tests.yml)

A web app for warehouse staff. They register packages, track each one's status and group packages into dispatch batches. The backend is FastAPI with SQLite, and the frontend is React.

## Who can do what

| | Staff | Admin |
| --- | --- | --- |
| Add, view, search and update packages | Yes | Yes |
| View dispatch batches | Yes | Yes |
| Create a dispatch batch | No | Yes |
| Delete a package | No | Yes, unless it has been dispatched |
| See the warehouse totals | No | Yes |

Anyone who signs up becomes staff. The only admin is the one you set when starting the server.

## Run it

**Backend** (Python 3.10 or newer)

```bash
cd Warehouse/Backend
pip install -r requirements.txt
export WAREHOUSE_ADMIN_USERNAME=admin
export WAREHOUSE_ADMIN_PASSWORD='choose your own'
uvicorn main:app --reload --port 8001
```

In Windows PowerShell, set the two values like this instead:

```powershell
$env:WAREHOUSE_ADMIN_USERNAME = "admin"
$env:WAREHOUSE_ADMIN_PASSWORD = "choose your own"
```

The API and its interactive docs are at http://127.0.0.1:8001/docs.

**Frontend** (Node 20 or newer), in a second terminal

```bash
cd Warehouse/Frontend
npm install
npm run dev
```

Open http://localhost:5173 and sign in.

| Setting | What it does | If you leave it out |
| --- | --- | --- |
| `WAREHOUSE_ADMIN_USERNAME`, `WAREHOUSE_ADMIN_PASSWORD` | Create the admin account at first start | There is no admin |
| `WAREHOUSE_SECRET_KEY` | Signs the login tokens | A random key is made at each start, so everyone signs in again after a restart |
| `WAREHOUSE_DB` | Where the database file lives | `warehouse.db` next to the code |

## API

| Method and path | What it does | Who |
| --- | --- | --- |
| `POST /register` | Create a staff account | Anyone |
| `POST /login` | Get an access token | Anyone |
| `POST /packages` | Register a package | Staff, admin |
| `GET /packages` | List packages, filtered by destination, status or arrival date | Staff, admin |
| `GET /packages/{id}` | View one package | Staff, admin |
| `PATCH /packages/{id}` | Change some of its details | Staff, admin |
| `DELETE /packages/{id}` | Delete it | Admin |
| `GET /dispatch-batches` | List batches, filtered by destination, vehicle or status | Staff, admin |
| `POST /dispatch-batches` | Create a batch and assign packages to it | Admin |
| `GET /analytics/summary` | Totals by status and destination | Admin |

Passwords are stored as Argon2 hashes. The access token goes in a `token` header and lasts 60 minutes.

## Tests

```bash
cd Warehouse/Backend
pip install pytest httpx
pytest -v
```

The tests cover sign-up, roles, tokens and the package rules. GitHub runs them, and builds the frontend, on every push.

## Known limits

- Filters run in Python after loading every package. A large warehouse would need them in the SQL query.
- A token can't be cancelled before it expires, and there is no refresh endpoint yet.
- The [original brief](Warehouse/Readme.md) asked for PostgreSQL. This version uses SQLite so it runs with no setup.
