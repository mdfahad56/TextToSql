"""Public portfolio sandbox. No account database, model key or user-supplied SQL."""
import json
import re
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler

PRODUCTS = [
    ('Notebook', 'Stationery', 80, 24), ('Pen', 'Stationery', 20, 46),
    ('Bag', 'Accessories', 650, 12), ('Mouse', 'Electronics', 850, 9),
    ('Keyboard', 'Electronics', 2400, 8), ('Headphones', 'Electronics', 3200, 7),
    ('Monitor', 'Electronics', 12500, 3), ('Desk', 'Furniture', 5600, 5),
    ('Chair', 'Furniture', 3900, 6), ('Lamp', 'Accessories', 1200, 13),
]


def translate(question):
    q = question.lower().replace(',', '').replace('₹', '')
    if re.search(r'\b(drop|delete|alter|insert|update|truncate|replace|create|users|passwords?)\b', q):
        raise ValueError('This demo only reads sample products.')
    if not re.search(r'\b(products?|items?|prices?|stock|inventory|categories|category|electronics|stationery|furniture|accessories)\b', q):
        raise ValueError('Try “Show products above 2000” or “Average price by category”.')
    filters = []
    for category in sorted({row[1] for row in PRODUCTS}):
        if category.lower() in q:
            filters.append(f"category = '{category}'")
    for pattern, op in [(r'at least|>=', '>='), (r'at most|<=', '<='),
                        (r'above|greater than|more than|over|>', '>'),
                        (r'below|under|less than|cheaper than|<', '<')]:
        match = re.search(r'(?:' + pattern + r')\s*(\d{1,8}(?:\.\d{1,2})?)\b', q)
        if match:
            filters.append('price ' + op + ' ' + match[1])
    group = re.search(r'(by|each|per) (?:product )?category', q)
    fields = '*'
    if 'average' in q or 'avg' in q:
        fields = 'ROUND(AVG(price), 2) AS average_price'
    elif 'how many' in q or 'count' in q or group:
        fields = 'COUNT(*) AS product_count'
    elif 'total' in q and 'stock' in q:
        fields = 'SUM(stock) AS total_stock'
    sql = 'SELECT ' + ('category, ' if group else '') + fields + ' FROM products'
    if filters:
        sql += ' WHERE ' + ' AND '.join(filters)
    if group:
        sql += ' GROUP BY category'
    elif fields == '*':
        ascending = any(word in q for word in ('cheap', 'lowest', 'ascending', 'least expensive'))
        sql += ' ORDER BY price ' + ('ASC' if ascending else 'DESC')
        count = re.search(r'\b(?:top |first |show |the )?(\d{1,2}|one|two|three|four|five) (?:most |least )?(?:expensive |cheapest |priciest )?(?:products?|items?)', q)
        if count:
            number = count[1]
            limit = int(number) if number.isdigit() else 'zero one two three four five'.split().index(number)
            sql += f' LIMIT {limit}'
        elif 'cheapest' in q or 'most expensive' in q:
            sql += ' LIMIT 1'
    return sql + ';'


class handler(BaseHTTPRequestHandler):
    def reply(self, data):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def do_GET(self):
        self.reply(dict(mode='sample', products=len(PRODUCTS)))

    def do_POST(self):
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 2048:
                raise ValueError('Please send a short question.')
            sql = translate(str(json.loads(self.rfile.read(size)).get('question', '')))
            with closing(sqlite3.connect(':memory:')) as db:
                db.row_factory = sqlite3.Row
                db.execute('CREATE TABLE products (name TEXT, category TEXT, price INTEGER, stock INTEGER)')
                db.executemany('INSERT INTO products VALUES (?, ?, ?, ?)', PRODUCTS)
                db.execute('PRAGMA query_only = ON')
                rows = [dict(row) for row in db.execute(sql)]
            self.reply(dict(success=True, sql=sql, results=rows, row_count=len(rows)))
        except (ValueError, AttributeError) as exc:
            self.reply(dict(success=False, error=str(exc)))
