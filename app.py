
import os

# Matplotlib Tkinter Error Fix
os.environ["MPLBACKEND"] = "Agg"

from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3
import matplotlib

matplotlib.use("Agg", force=True)

import matplotlib.pyplot as plt
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash


app = Flask(__name__)
app.secret_key = "smart_energy_secret_key"


# Database Connection
def get_db():
    return sqlite3.connect(
        os.path.join(app.root_path, "energy.db")
    )


# Create Database
def create_database():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS energy_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            units REAL,
            rate REAL,
            bill REAL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            email TEXT UNIQUE,
            password TEXT
        )
    """)

    cursor.execute("PRAGMA table_info(energy_records)")
    columns = [column[1] for column in cursor.fetchall()]

    if "user_id" not in columns:
        cursor.execute(
            "ALTER TABLE energy_records ADD COLUMN user_id INTEGER"
        )

    if "created_at" not in columns:
        cursor.execute(
            "ALTER TABLE energy_records ADD COLUMN created_at TEXT"
        )

    conn.commit()
    conn.close()


create_database()


# Login Required
def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return function(*args, **kwargs)

    return wrapper


# Registration
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form["username"]
        email = request.form["email"]
        password = generate_password_hash(
            request.form["password"]
        )

        conn = get_db()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                INSERT INTO users (username, email, password)
                VALUES (?, ?, ?)
            """, (username, email, password))

            conn.commit()
            conn.close()

            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            conn.close()

            return render_template(
                "register.html",
                message="Username or Email already exists!"
            )

    return render_template("register.html")


# Login
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        )

        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user[3], password):

            session["user_id"] = user[0]
            session["username"] = user[1]

            return redirect(url_for("home"))

        return render_template(
            "login.html",
            message="Invalid email or password!"
        )

    return render_template("login.html")


# Logout
@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# Dashboard
@app.route("/")
@login_required
def home():

    return render_template("index.html")


# Usage History
@app.route("/history")
@login_required
def history():

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, units, rate, bill
        FROM energy_records
        WHERE user_id = ?
        ORDER BY id DESC
    """, (session["user_id"],))

    records = cursor.fetchall()

    conn.close()

    return render_template(
        "history.html",
        records=records
    )


# Electricity Bill Calculation
@app.route("/calculate", methods=["POST"])
@login_required
def calculate():

    try:
        units = float(request.form["units"])
    except (ValueError, TypeError):
        return redirect(url_for("home"))

    if units <= 0:
        return redirect(url_for("home"))

    rate = 8
    bill = units * rate

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO energy_records
        (units, rate, bill, user_id, created_at)
        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
    """, (
        units,
        rate,
        bill,
        session["user_id"]
    ))

    conn.commit()
    conn.close()

    return render_template(
        "result.html",
        units=units,
        rate=rate,
        bill=bill
    )


# Monthly Consumption Graph
@app.route("/graph")
@login_required
def graph():

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            strftime('%Y-%m', created_at) AS month,
            SUM(units)
        FROM energy_records
        WHERE user_id = ?
        AND created_at IS NOT NULL
        GROUP BY month
        ORDER BY month
    """, (session["user_id"],))

    data = cursor.fetchall()
    conn.close()

    months = [row[0] for row in data]
    units = [row[1] for row in data]

    # Create Graph
    fig, ax = plt.subplots(figsize=(9, 5))

    if months:

        ax.bar(months, units)

        ax.set_xlabel("Month")
        ax.set_ylabel("Electricity Units")

        ax.set_title(
            "Monthly Electricity Consumption"
        )

        ax.grid(
            axis="y",
            linestyle="--",
            alpha=0.5
        )

        plt.setp(
            ax.get_xticklabels(),
            rotation=45
        )

    else:

        ax.text(
            0.5,
            0.5,
            "No Data Available. Calculate your bill first.",
            ha="center",
            va="center",
            transform=ax.transAxes
        )

        ax.set_title(
            "Monthly Electricity Consumption"
        )

        ax.axis("off")

    fig.tight_layout()

    # Save Graph Image
    graph_path = os.path.join(
        app.root_path,
        "static",
        "monthly_usage.png"
    )

    fig.savefig(
        graph_path,
        format="png",
        dpi=120
    )

    plt.close(fig)

    return render_template("graph.html")


# Run Flask Application
if __name__ == "__main__":

    app.run(
        debug=False,
        use_reloader=False
    )


