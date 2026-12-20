"""Create a separate sample store. Never reuse a developer account database."""
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from queries import TABLES


def create(path):
    path.touch(exist_ok=False)
    with closing(sqlite3.connect(path)) as db, db:
        for table, fields in TABLES.items():
            definitions = []
            for field in fields.split():
                kind = "TEXT"
                if field.endswith("_id"):
                    kind = "INTEGER PRIMARY KEY"
                elif field.endswith(("_price", "_weight", "_length", "_width", "_height", "_quantity")):
                    kind = "NUMERIC"
                definitions.append(f"{field} {kind}")
            db.execute(f"CREATE TABLE {table} ({', '.join(definitions)})")
        for name, category, price, units in [
            ("Monitor", "Electronics", 9500, 284),
            ("Lamp", "Home", 850, 212),
            ("Jacket", "Clothing", 2200, 167),
            ("Racket", "Sports", 3100, 113),
            ("Field guide", "Books", 450, 78),
        ]:
            db.execute("INSERT INTO product(product_name, product_category, product_price) VALUES (?,?,?)",
                       (name, category, price))
            db.execute("INSERT INTO orders(product_name, product_category, product_price, product_quantity) VALUES (?,?,?,?)",
                       (name, category, price, units))
        db.executemany("INSERT INTO mock_data(city,country,membership_status) VALUES (?,?,?)",
                       [("Delhi", "India", "Gold"), ("Pune", "India", "Silver"), ("London", "UK", "Gold")])


if __name__ == "__main__":
    create(Path(sys.argv[1]))
