# Text-to-SQL Generator

**[Try the live demo](https://text-to-sql-phi.vercel.app/#query)** · No sign-in required. Select “Top 3 most expensive products” and click **Generate SQL** to see the query and results. The [demo API](TextToSql/frontend/api/query.py) uses rules and 10 sample products in SQLite.

## Local Gemini version

![React](https://img.shields.io/badge/React-17263C?style=flat-square&logo=react&logoColor=white) ![FastAPI](https://img.shields.io/badge/FastAPI-17263C?style=flat-square&logo=fastapi&logoColor=white) ![Gemini](https://img.shields.io/badge/Gemini-17263C?style=flat-square&logo=gemini&logoColor=white) ![SQLite](https://img.shields.io/badge/SQLite-17263C?style=flat-square&logo=sqlite&logoColor=white)

Ask **“Which three products are the most expensive?”** and see the matching rows without writing SQL. The React app sends your question to FastAPI, which asks Gemini for SQLite syntax and runs the validated query locally.

[React client](TextToSql/frontend) · [FastAPI service](TextToSql/backend/main.py) · [Standalone Streamlit version](TextToSql/app.py)

## Architecture

```mermaid
flowchart LR
  A[React] -->|Question and JWT| B[FastAPI]
  B -->|Schema and question| C[Gemini]
  C -->|SQL| D{SQL checks}
  D -->|Pass| E[(SQLite)]
  D -->|Reject| F[Error response]
  E -->|Rows| B
  B -->|JSON| A
```

## How it works

1. Register through `/api/signup` and sign in through `/api/login`. The client sends the access token with `POST /api/query`.
2. The backend pairs the question with the schema for `MOCK_DATA`, `product` and `orders`. For the example above, a possible query is

```sql
SELECT product_name, product_price
FROM product
ORDER BY product_price DESC
LIMIT 3;
```

3. The validator checks the SQL before execution. The API returns column names, result rows and a row count for the UI.

## Run locally

From the repository root, create a Python virtual environment and activate it. In the first terminal run

```bash
cd TextToSql/backend
python -m pip install fastapi uvicorn google-genai python-dotenv passlib python-jose
```

Create a local `.env` here with `GEMINI_API_KEY` and a randomly generated `JWT_SECRET`. Keep both private. The backend creates the users table, but the repository does not ship a populated database. For the example above, run this once from the backend directory with the SQLite CLI.

```bash
sqlite3 ../text_to_sql.db "CREATE TABLE IF NOT EXISTS product (product_name TEXT, product_price REAL); INSERT INTO product VALUES ('Notebook', 80), ('Pen', 20), ('Bag', 650), ('Ruler', 15);"
```

This fixture covers only the example. For other questions, populate the complete schema in `main.py`. Start the API with `python -m uvicorn main:app --reload`. In a second terminal from the repository root run

```bash
cd TextToSql/frontend
npm ci
npm run dev
```

Open [the app](http://localhost:5173), sign up and ask the sample question. With a fresh fixture, the first row should be **Bag, 650**.

**Data boundary** — Use synthetic data. Questions and schema go to Gemini. The SELECT check alone cannot prevent disclosure of private tables, so isolate application accounts from queryable data before deployment.
