from flask import Flask, request, render_template_string, redirect, session
from twilio.twiml.messaging_response import MessagingResponse
import psycopg2

app = Flask(__name__)
app.secret_key = "supersecretkey"  # change this later

# -------------------------
# DATABASE
# -------------------------
def get_db():
    return psycopg2.connect(
        host="whatsappbot.c7eg860comqm.eu-north-1.rds.amazonaws.com",
        database="postgres",
        user="admin",
        password="YOUR_PASSWORD"
    )

# -------------------------
# AUTH CHECK
# -------------------------
def is_logged_in():
    return "user" in session

# -------------------------
# LOGIN PAGE
# -------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        # simple login (upgrade later)
        if username == "admin" and password == "admin123":
            session["user"] = username
            return redirect("/dashboard")
        else:
            return "Invalid credentials"

    return """
    <html>
    <head>
        <title>Login</title>
        <style>
            body {font-family: Arial; background:#0f172a; color:white; display:flex; justify-content:center; align-items:center; height:100vh;}
            .box {background:#1e293b; padding:30px; border-radius:10px; width:300px;}
            input {width:100%; padding:10px; margin:10px 0;}
            button {width:100%; padding:10px; background:#22c55e; border:none; color:white;}
        </style>
    </head>
    <body>
        <div class="box">
            <h2>🔐 CRM Login</h2>
            <form method="POST">
                <input name="username" placeholder="Username"/>
                <input name="password" type="password" placeholder="Password"/>
                <button>Login</button>
            </form>
        </div>
    </body>
    </html>
    """

# -------------------------
# LOGOUT
# -------------------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# -------------------------
# DASHBOARD
# -------------------------
@app.route("/dashboard")
def dashboard():
    if not is_logged_in():
        return redirect("/login")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
    SELECT id, name, phone, property_type, budget, location, status
    FROM clients ORDER BY created_at DESC
    """)
    leads = cursor.fetchall()
    conn.close()

    html = """
    <html>
    <head>
        <title>Dashboard</title>
        <style>
            body {font-family: Arial; background:#0f172a; color:white; margin:0;}
            header {background:#1e293b; padding:15px; display:flex; justify-content:space-between;}
            table {width:100%; border-collapse:collapse;}
            th, td {padding:12px; border-bottom:1px solid #334155;}
            th {background:#1e293b;}
            tr:hover {background:#1e293b;}
            a {color:#38bdf8;}
            .container {padding:20px;}
            .card {background:#1e293b; padding:15px; margin-bottom:20px; border-radius:10px;}
            .logout {color:red;}
        </style>
    </head>
    <body>

    <header>
        <h2>📊 CRM Dashboard</h2>
        <a href="/logout" class="logout">Logout</a>
    </header>

    <div class="container">
        <div class="card">
            <h3>Total Leads: """ + str(len(leads)) + """</h3>
        </div>

        <table>
            <tr>
                <th>Name</th>
                <th>Phone</th>
                <th>Type</th>
                <th>Budget</th>
                <th>Location</th>
                <th>Status</th>
                <th>Action</th>
            </tr>

            {% for lead in leads %}
            <tr>
                <td>{{lead[1]}}</td>
                <td>{{lead[2]}}</td>
                <td>{{lead[3]}}</td>
                <td>{{lead[4]}}</td>
                <td>{{lead[5]}}</td>
                <td>{{lead[6]}}</td>
                <td><a href="/lead/{{lead[0]}}">View</a></td>
            </tr>
            {% endfor %}
        </table>
    </div>

    </body>
    </html>
    """

    return render_template_string(html, leads=leads)

# -------------------------
# LEAD DETAILS
# -------------------------
@app.route("/lead/<int:id>", methods=["GET", "POST"])
def lead(id):
    if not is_logged_in():
        return redirect("/login")

    conn = get_db()
    cursor = conn.cursor()

    if request.method == "POST":
        status = request.form.get("status")
        notes = request.form.get("notes")

        cursor.execute("""
        UPDATE clients SET status=%s, notes=%s WHERE id=%s
        """, (status, notes, id))
        conn.commit()

    cursor.execute("SELECT * FROM clients WHERE id=%s", (id,))
    lead = cursor.fetchone()
    conn.close()

    return render_template_string("""
    <h2>Lead Detail</h2>
    <p>Name: {{lead[2]}}</p>
    <p>Phone: {{lead[1]}}</p>

    <form method="POST">
        <select name="status">
            <option>new</option>
            <option>contacted</option>
            <option>closed</option>
        </select><br><br>

        <textarea name="notes"></textarea><br><br>

        <button>Update</button>
    </form>

    <br><a href="/dashboard">Back</a>
    """, lead=lead)

# -------------------------
# WHATSAPP BOT
# -------------------------
user_sessions = {}

@app.route("/webhook", methods=["POST"])
def webhook():
    msg = MessagingResponse().message("Bot running")
    return str(msg)

# -------------------------
# RUN
# -------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
