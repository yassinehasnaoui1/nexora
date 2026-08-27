"""
Nexora Supply — internal product catalog service.
Small Flask app serving a product catalog and document downloads.
"""
import os
import sqlite3
from flask import Flask, request, render_template, jsonify, send_file, abort, Response

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(__file__), "catalog.db")
DOCS_DIR = os.path.join(os.path.dirname(__file__), "documents")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY,
        name TEXT, category TEXT, price REAL, sku TEXT, description TEXT
    )""")
    c.execute("SELECT COUNT(*) AS n FROM products")
    if c.fetchone()["n"] == 0:
        products = [
            (1, "Aluminium Enclosure 2U", "Hardware", 189.00, "NX-ENC-2U", "Rack-mount aluminium enclosure, 2U form factor."),
            (2, "Fiber Patch Cable 5m", "Networking", 24.50, "NX-FBR-05", "OM4 multimode LC-LC fiber patch cable, 5 meters."),
            (3, "Edge Router X400", "Networking", 1290.00, "NX-RTR-X400", "High-throughput edge router, 10GbE uplinks."),
            (4, "PDU Smart 16-port", "Power", 349.99, "NX-PDU-16", "Managed power distribution unit, 16 outlets."),
            (5, "Thermal Sensor Kit", "Monitoring", 79.00, "NX-THS-KIT", "Environmental thermal sensor kit for racks."),
            (6, "SSD Array 8TB", "Storage", 2100.00, "NX-SSD-8T", "Enterprise NVMe SSD array, 8TB usable."),
        ]
        c.executemany("INSERT INTO products VALUES (?,?,?,?,?,?)", products)
    conn.commit()
    conn.close()


@app.route("/")
def index():
    conn = get_db()
    products = conn.execute("SELECT * FROM products").fetchall()
    conn.close()
    return render_template("index.html", products=products)


@app.route("/search")
def search():
    # Product search by category.
    q = request.args.get("category", "")
    conn = get_db()
    # VULNERABLE: category is concatenated directly into the SQL query (SQLi).
    query = "SELECT * FROM products WHERE category = '%s'" % q
    try:
        rows = conn.execute(query).fetchall()
        products = [dict(r) for r in rows]
        conn.close()
        return render_template("index.html", products=products, query=q)
    except Exception as e:
        conn.close()
        return render_template("index.html", products=[], query=q, error=str(e))


@app.route("/api/product")
def api_product():
    # JSON endpoint used by the storefront JS.
    pid = request.args.get("id", "")
    conn = get_db()
    # VULNERABLE: id is concatenated directly into the SQL query (SQLi).
    query = "SELECT * FROM products WHERE id = %s" % pid
    try:
        rows = conn.execute(query).fetchall()
        result = [dict(r) for r in rows]
        conn.close()
        return jsonify(result)
    except Exception as e:
        conn.close()
        return jsonify({"error": str(e)}), 400


@app.route("/download")
def download():
    # Serves product spec sheets from the documents directory.
    name = request.args.get("file", "")
    # VULNERABLE: filename is joined without sanitisation (path traversal).
    path = os.path.join(DOCS_DIR, name)
    if not os.path.exists(path):
        abort(404)
    try:
        with open(path, "rb") as f:
            data = f.read()
        return Response(data, mimetype="application/octet-stream")
    except Exception:
        abort(404)


@app.route("/healthz")
def healthz():
    return "ok", 200


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
