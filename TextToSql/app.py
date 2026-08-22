import streamlit as st
import sqlite3
import pandas as pd
from google import genai
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

# ---------------- PAGE CONFIG ----------------

st.set_page_config(
    page_title="Text to SQL",
    page_icon="🗄️",
    layout="wide"
)

# ---------------- SIDEBAR ----------------

with st.sidebar:
    st.header("🗄️ Text-to-SQL")

    st.write(
        "Convert natural language questions "
        "into SQL queries using Gemini."
    )

    st.divider()

    st.subheader("Features")

    st.write("✅ Natural language queries")
    st.write("✅ Gemini SQL generation")
    st.write("✅ SQL safety validation")
    st.write("✅ SQLite execution")
    st.write("✅ Tabular results")

    st.divider()

    st.caption("Built with Python • Gemini • SQLite • Streamlit")


# ---------------- MAIN PAGE ----------------

st.title("🗄️ Natural Language → SQL")

st.markdown(
    """
    Ask questions about your database in plain English.
    The system generates SQL, validates it, and executes it safely.
    """
)

conn = sqlite3.connect(
    "text_to_sql.db",
    check_same_thread=False
)

cursor = conn.cursor()

# ---------------- DATABASE INFO ----------------

try:
    cursor.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type='table'
        AND name NOT LIKE 'sqlite_%'
    """)

    table_names = [row[0] for row in cursor.fetchall()]

    total_tables = len(table_names)

except Exception:
    table_names = []
    total_tables = 0


col1, col2, col3 = st.columns(3)

with col1:
    st.metric("🗃️ Tables", total_tables)

with col2:
    st.metric("🤖 AI Model", "Gemini")

with col3:
    st.metric("🛡️ SQL Mode", "SELECT Only")

st.divider()



# ---------------- DATABASE ----------------




# ---------------- GEMINI ----------------

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    st.error("❌ GEMINI_API_KEY not found in .env file.")
    st.stop()

client = genai.Client(api_key=api_key)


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

    # Only allow SELECT
    if not sql_upper.startswith("SELECT"):
        return False

    # Block dangerous SQL commands
    for word in forbidden:

        if word in sql_upper:
            return False

    return True


# ---------------- USER INPUT ----------------
st.subheader("💡 Example Questions")

examples = [
    "Show products where price is greater than 2000",
    "Show all customers from India",
    "Show the 5 most expensive products",
    "Show products from the Electronics category"
]

selected_example = st.selectbox(
    "Choose an example:",
    ["Select a question"] + examples
)



question = st.text_area(
    "💬 Ask your database",
    value="" if selected_example == "Select a question" else selected_example,
    placeholder="Example: Show products where price is greater than 2000",
    height=100
)


# ---------------- GENERATE SQL ----------------

run_query = st.button(
    "🔍 Generate SQL",
    type="primary"
)


if run_query:

    if not question.strip():

        st.warning("Please enter a question.")

        st.stop()


    # Prompt for Gemini

    prompt = f"""
You are an expert SQLite Text-to-SQL generator.

Convert the user's natural language question into a SQLite SQL query.

Database schema:

{schema}

Rules:

1. Return ONLY the SQL query.
2. Use only tables and columns from the schema.
3. Generate only SELECT queries.
4. Never generate INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, or TRUNCATE.
5. Use valid SQLite syntax.
6. Do not use markdown code fences.

User question:

{question}
"""


    # Generate SQL

  
    with st.status("Processing your query...", expanded=True) as status:

        st.write("🤖 Generating SQL with Gemini...")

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

            st.write("🔍 Validating SQL...")

            if not validate_sql(sql_query):
                status.update(
                    label="❌ Unsafe SQL blocked",
                    state="error"
                )
                st.error("The generated SQL was blocked for safety.")
                st.stop()

            st.write("🗄️ Executing query...")

            cursor.execute(sql_query)
            results = cursor.fetchall()

            status.update(
                label="✅ Query completed",
                state="complete"
            )

        except Exception as e:
            status.update(
                label="❌ Query failed",
                state="error"
            )
            st.error(f"Error: {e}")
            st.stop()

    # ---------------- SHOW SQL ----------------

    st.subheader("⚡ Generated SQL")

    st.code(
        sql_query,
        language="sql"
    )


    # ---------------- VALIDATE SQL ----------------

    if not validate_sql(sql_query):

        st.error("❌ Unsafe SQL blocked.")

        st.stop()


    st.success("✅ SQL is safe")


    # ---------------- EXECUTE SQL ----------------

    try:

        cursor.execute(sql_query)

        results = cursor.fetchall()


        # ---------------- SHOW RESULTS ----------------

        if results:

            columns = [
                description[0]
                for description in cursor.description
            ]

            df = pd.DataFrame(
                results,
                columns=columns
            )

            st.subheader("📊 Query Results")

            st.dataframe(
                df,
                width="stretch"
            )

        else:

            st.info("No results found.")


    except Exception as e:

        st.error(
            f"SQL execution error: {e}"
        )