import os
import sqlite3
from functools import wraps

from flask import (Flask, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret")
DB_PATH = os.environ.get("DB_PATH", "data/store.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('admin','staff'))
);
CREATE TABLE IF NOT EXISTS products(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  category TEXT DEFAULT '',
  price REAL NOT NULL DEFAULT 0,
  quantity INTEGER NOT NULL DEFAULT 0,
  reorder_level INTEGER NOT NULL DEFAULT 5
);
CREATE TABLE IF NOT EXISTS movements(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_id INTEGER NOT NULL,
  kind TEXT NOT NULL,
  qty INTEGER NOT NULL,
  note TEXT DEFAULT '',
  username TEXT NOT NULL,
  created_at TEXT DEFAULT (datetime('now','localtime')),
  FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
);
"""

SAMPLE = [
    ("Lucky Me Pancit Canton", "Noodles", 15, 40, 10),
    ("Coke Mismo 295ml", "Drinks", 20, 24, 12),
    ("Kopiko 3-in-1 Sachet", "Coffee", 8, 3, 10),
    ("Piattos 40g", "Snacks", 18, 15, 6),
    ("Safeguard Soap", "Toiletries", 35, 2, 4),
]


def init_db():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.executescript(SCHEMA)
    if not c.execute("SELECT 1 FROM users").fetchone():
        c.execute("INSERT INTO users(username,password,role) VALUES(?,?,?)",
                  ("admin",
                   generate_password_hash(os.environ.get("ADMIN_PASSWORD", "admin123")),
                   "admin"))
        c.executemany("INSERT INTO products(name,category,price,quantity,reorder_level) "
                      "VALUES(?,?,?,?,?)", SAMPLE)
    c.commit()
    c.close()


init_db()


def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


@app.teardown_appcontext
def close_db(_):
    conn = g.pop("db", None)
    if conn:
        conn.close()


def login_required(admin=False):
    def deco(f):
        @wraps(f)
        def wrapper(*a, **kw):
            if "user" not in session:
                return redirect(url_for("login"))
            if admin and session.get("role") != "admin":
                flash("Admin access only.", "error")
                return redirect(url_for("index"))
            return f(*a, **kw)
        return wrapper
    return deco


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = db().execute("SELECT * FROM users WHERE username=?",
                         (request.form["username"].strip(),)).fetchone()
        if u and check_password_hash(u["password"], request.form["password"]):
            session["user"], session["role"] = u["username"], u["role"]
            return redirect(url_for("index"))
        flash("Wrong username or password.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required()
def index():
    q = request.args.get("q", "").strip()
    rows = db().execute(
        "SELECT * FROM products WHERE name LIKE ? OR category LIKE ? ORDER BY name",
        (f"%{q}%", f"%{q}%")).fetchall()
    low = sum(1 for r in rows if r["quantity"] <= r["reorder_level"])
    value = sum(r["quantity"] * r["price"] for r in rows)
    return render_template("index.html", products=rows, q=q, low=low, value=value)


@app.route("/product/new", methods=["GET", "POST"])
@app.route("/product/<int:pid>/edit", methods=["GET", "POST"])
@login_required(admin=True)
def product_form(pid=None):
    p = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone() if pid else None
    if request.method == "POST":
        f = request.form
        vals = (f["name"].strip(), f["category"].strip(), float(f["price"] or 0),
                int(f["reorder_level"] or 0))
        if p:
            db().execute("UPDATE products SET name=?,category=?,price=?,reorder_level=? WHERE id=?",
                         vals + (pid,))
        else:
            qty = int(f.get("quantity") or 0)
            cur = db().execute("INSERT INTO products(name,category,price,reorder_level,quantity) "
                               "VALUES(?,?,?,?,?)", vals + (qty,))
            if qty:
                db().execute("INSERT INTO movements(product_id,kind,qty,note,username) "
                             "VALUES(?,?,?,?,?)",
                             (cur.lastrowid, "in", qty, "Opening stock", session["user"]))
        db().commit()
        flash("Product saved.", "ok")
        return redirect(url_for("index"))
    return render_template("product_form.html", p=p)


@app.route("/product/<int:pid>/delete", methods=["POST"])
@login_required(admin=True)
def delete_product(pid):
    db().execute("DELETE FROM products WHERE id=?", (pid,))
    db().commit()
    flash("Product deleted.", "ok")
    return redirect(url_for("index"))


@app.route("/move/<int:pid>", methods=["POST"])
@login_required()
def move(pid):
    p = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    kind = request.form["kind"]  # in | out
    try:
        qty = int(request.form["qty"])
    except ValueError:
        qty = 0
    if not p or kind not in ("in", "out") or qty <= 0:
        flash("Invalid stock entry.", "error")
    elif kind == "out" and qty > p["quantity"]:
        flash(f"Only {p['quantity']} left of {p['name']}.", "error")
    else:
        delta = qty if kind == "in" else -qty
        db().execute("UPDATE products SET quantity=quantity+? WHERE id=?", (delta, pid))
        db().execute("INSERT INTO movements(product_id,kind,qty,note,username) VALUES(?,?,?,?,?)",
                     (pid, kind, qty, request.form.get("note", "").strip(), session["user"]))
        db().commit()
        flash(f"{p['name']}: {'+' if kind == 'in' else '-'}{qty} recorded.", "ok")
    return redirect(url_for("index"))


@app.route("/history")
@login_required()
def history():
    rows = db().execute(
        "SELECT m.*, p.name FROM movements m JOIN products p ON p.id=m.product_id "
        "ORDER BY m.id DESC LIMIT 200").fetchall()
    return render_template("history.html", rows=rows)


@app.route("/users", methods=["GET", "POST"])
@login_required(admin=True)
def users():
    if request.method == "POST":
        try:
            db().execute("INSERT INTO users(username,password,role) VALUES(?,?,?)",
                         (request.form["username"].strip(),
                          generate_password_hash(request.form["password"]), "staff"))
            db().commit()
            flash("Staff account created.", "ok")
        except sqlite3.IntegrityError:
            flash("Username already exists.", "error")
    return render_template("users.html", users=db().execute("SELECT * FROM users").fetchall())


@app.route("/health")
def health():
    return "ok"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
