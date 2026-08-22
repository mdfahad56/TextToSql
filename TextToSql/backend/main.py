import token

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from google import genai
from dotenv import load_dotenv
from passlib.context import CryptContext
from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
from fastapi import FastAPI, Header
import sqlite3
import os


# ---------------- ENVIRONMENT ----------------

load_dotenv()

# ---------------- JWT CONFIGURATION ----------------

JWT_SECRET = os.getenv("JWT_SECRET")

if not JWT_SECRET:
    raise ValueError("JWT_SECRET not found")

JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60


# ---------------- JWT FUNCTIONS ----------------

def create_access_token(user_id, email):
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=JWT_EXPIRE_MINUTES
    )

    payload = {
        "user_id": user_id,
        "email": email,
        "exp": expire
    }

    return jwt.encode(
        payload,
        JWT_SECRET,
        algorithm=JWT_ALGORITHM
    )


# ---------------- FASTAPI ----------------

app = FastAPI(
    title="Text-to-SQL API",
    description="Natural Language to SQL backend",
    version="1.0.0"
)


# ---------------- CORS ----------------

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------- DATABASE ----------------

DB_PATH = "../text_to_sql.db"

conn = sqlite3.connect(
    DB_PATH,
    check_same_thread=False
)

cursor = conn.cursor()
# ---------------- USERS TABLE ----------------

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL
)
""")

conn.commit()
# ---------------- PASSWORD HASHING ----------------

pwd_context = CryptContext(
    schemes=["pbkdf2_sha256"],
    deprecated="auto"
)


# ---------------- GEMINI ----------------

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY not found")


client = genai.Client(
    api_key=api_key
)


# ---------------- DATABASE SCHEMA ----------------

schema = """
Table: MOCK_DATA

Columns:
customer_id,
first_name,
last_name,
email,
phone_number,
address,
city,
country,
postal_code,
membership_status


Table: product

Columns:
product_id,
product_name,
product_category,
product_subcategory,
product_price,
product_description,
product_weight,
product_length,
product_width,
product_height,
product_color


Table: orders

Columns:
order_id,
product_name,
product_category,
product_subcategory,
product_price,
product_description,
product_weight,
product_quantity,
product_manufacturer,
product_color,
product_material
"""


# ---------------- REQUEST MODEL ----------------

class QueryRequest(BaseModel):
    question: str

class SignupRequest(BaseModel):
    name: str
    email: str
    password: str
    
class LoginRequest(BaseModel):
    email: str
    password: str

# ---------------- SQL VALIDATION ----------------

def validate_sql(sql):

    sql_upper = sql.strip().upper()

    forbidden = [
        "INSERT",
        "UPDATE",
        "DELETE",
        "DROP",
        "ALTER",
        "CREATE",
        "TRUNCATE"
    ]

    # Only SELECT queries are allowed

    if not sql_upper.startswith("SELECT"):
        return False

    # Block dangerous SQL operations

    for word in forbidden:

        if word in sql_upper:
            return False

    return True


# ---------------- HOME ----------------

@app.get("/")
def home():

    return {
        "message": "Text-to-SQL API is running"
    }


# ---------------- QUERY API ----------------

# ---------------- SIGNUP API ----------------

@app.post("/api/signup")
def signup(request: SignupRequest):

    name = request.name.strip()
    email = request.email.strip().lower()
    password = request.password

    # Validate fields
    if not name or not email or not password:
        return {
            "success": False,
            "error": "All fields are required."
        }

    # Minimum password length
    if len(password) < 6:
        return {
            "success": False,
            "error": "Password must contain at least 6 characters."
        }

    try:

        # Hash password before storing it
        hashed_password = pwd_context.hash(password)

        cursor.execute(
            """
            INSERT INTO users (name, email, password)
            VALUES (?, ?, ?)
            """,
            (name, email, hashed_password)
        )

        conn.commit()

        return {
            "success": True,
            "message": "Account created successfully."
        }

    except sqlite3.IntegrityError:

        return {
            "success": False,
            "error": "An account with this email already exists."
        }

    except Exception as e:

        return {
            "success": False,
            "error": str(e)
        }
        
        
        
    # ---------------- LOGIN API ----------------

@app.post("/api/login")
def login(request: LoginRequest):

    email = request.email.strip().lower()
    password = request.password

    if not email or not password:
        return {
            "success": False,
            "error": "Email and password are required."
        }

    try:

        cursor.execute(
            """
            SELECT id, name, email, password
            FROM users
            WHERE email = ?
            """,
            (email,)
        )

        user = cursor.fetchone()

        if not user:
            return {
                "success": False,
                "error": "Invalid email or password."
            }

        user_id, name, user_email, hashed_password = user

        # Verify password
        if not pwd_context.verify(password, hashed_password):
            return {
                "success": False,
                "error": "Invalid email or password."
            }

        token = create_access_token(
            user_id,
            user_email
        )

        return {
            "success": True,
            "message": "Login successful.",
            "token": token,
            "user": {
                "id": user_id,
                "name": name,
                "email": user_email
            }
        }

    except Exception as e:

        return {
            "success": False,
            "error": str(e)
        }    


# ---------------- QUERY API ----------------

def verify_token(token: str):

    try:
        payload = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM]
        )

        user_id = payload.get("user_id")
        email = payload.get("email")

        if user_id is None or email is None:
            return None

        return {
            "user_id": user_id,
            "email": email
        }

    except JWTError:
        return None

@app.post("/api/query")
def query_database(
    request: QueryRequest,
    authorization: str = Header(None)
):

    # ---------------- AUTHENTICATION ----------------

    if not authorization:
        return {
            "success": False,
            "error": "Authentication required."
        }

    if not authorization.startswith("Bearer "):
        return {
            "success": False,
            "error": "Invalid authorization format."
        }

    token = authorization.replace("Bearer ", "", 1)

    user = verify_token(token)

    if not user:
        return {
            "success": False,
            "error": "Invalid or expired token."
        }

    # ---------------- QUESTION ----------------

    question = request.question.strip()

    # ---------------- PROMPT ----------------

    prompt = f"""
You are an expert SQLite Text-to-SQL generator.

Convert the user's natural language question into a SQLite SQL query.

Database schema:

{schema}

Rules:

1. Return ONLY the SQL query.
2. Use only tables and columns from the schema.
3. Generate ONLY SELECT queries for legitimate data-retrieval questions.
4. NEVER convert a modification request into a SELECT query.
5. If the user asks to INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, or TRUNCATE,
   return exactly: UNSAFE_REQUEST
6. Use valid SQLite syntax.
7. Do not use markdown code fences.
8. The query must directly answer the user's question.

User question:

{question}
"""

    # ---------------- GEMINI ----------------

    try:

        response = client.models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt
        )

        sql_query = response.text.strip()

        # Remove markdown code fences
        sql_query = sql_query.replace("```sql", "")
        sql_query = sql_query.replace("```", "")
        sql_query = sql_query.strip()

        # ---------------- UNSAFE REQUEST ----------------

        if sql_query == "UNSAFE_REQUEST":

            return {
                "success": False,
                "error": "This application only supports read-only SELECT queries."
            }

    except Exception as e:

        return {
            "success": False,
            "error": f"Gemini error: {str(e)}"
        }

    # ---------------- SQL VALIDATION ----------------

    if not validate_sql(sql_query):

        return {
            "success": False,
            "sql": sql_query,
            "error": "Unsafe SQL query blocked"
        }

    # ---------------- EXECUTE SQL ----------------

    try:

        cursor.execute(sql_query)

        rows = cursor.fetchall()

        # Get column names
        columns = [
            description[0]
            for description in cursor.description
        ]

        # Convert rows to dictionaries
        results = [
            dict(zip(columns, row))
            for row in rows
        ]

        return {
            "success": True,
            "question": question,
            "sql": sql_query,
            "columns": columns,
            "results": results,
            "row_count": len(results)
        }

    except Exception as e:

        return {
            "success": False,
            "sql": sql_query,
            "error": f"SQL execution error: {str(e)}"
        }