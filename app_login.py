from flask import Flask, request, render_template_string, redirect, url_for, session
from twilio.twiml.messaging_response import MessagingResponse
import psycopg2
import os
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "supersecretkey"

# -------------------------
# DATABASE CONNECTION
# -------------------------
def get_db():
    return psycopg2.connect(
        host=os.environ.get("DB_HOST"),
        database=os.environ.get("DB_NAME"),
        user=os.environ.get("DB_USER"),
        password=os.environ.get("DB_PASSWORD")
    )

# -------------------------
# INIT TABLES
# -------------------------
def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id SERIAL PRIMARY KEY,
        username TEXT UNIQUE,
        password TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS clients (
        id SERIAL PRIMARY KEY,
        phone TEXT,
        name TEXT,
        property_type TEXT,
        budget TEXT,
        location TEXT
    )
    """)

    conn.commit()
    cur.close()
    conn.close()

init_db()

# -------------------------
# AUTH
# -------------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])

        conn = get_db()
        cur = conn.cursor()
        try:
            cur.execute("INSERT INTO users (username, password) VALUES (%s, %s)", (username, password))
            conn.commit()
        except:
            return "User already exists"
        finally:
            cur.close()
            conn.close()

        return redirect(url_for('login'))

    return '''
    <h2>Register</h2>
    <form method="post">
        <input name="username" placeholder="Username" required><br>
        <input name="password" type="password" placeholder="Password" required><br>
        <button type="submit">Register</button>
    </form>
    '''

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT password FROM users WHERE username=%s", (username,))
        user = cur.fetchone()
        cur.close()
        conn.close()

        if user and check_password_hash(user[0], password):
            session['user'] = username
            return redirect(url_for('dashboard'))
        else:
            return "Invalid credentials"

    return '''
    <h2>Login</h2>
    <form method="post">
        <input name="username" placeholder="Username" required><br>
        <input name="password" type="password" placeholder="Password" required><br>
        <button type="submit">Login</button>
    </form>
    '''

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

# -------------------------
# DASHBOARD (BEAUTIFUL UI)
# -------------------------
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT name, phone, property_type, budget, location FROM clients ORDER BY id DESC")
    rows = cur.fetchall()
    cur.close()
    conn.close()

    html = '''
    <html>
    <head>
        <title>Dashboard</title>
        <style>
            body { font-family: Arial; background:#0f172a; color:white; }
            .container { width:90%; margin:auto; }
            .card { background:#1e293b; padding:20px; border-radius:10px; margin:10px 0; }
            table { width:100%; border-collapse:collapse; }
            th, td { padding:10px; border-bottom:1px solid #334155; }
            th { background:#334155; }
            input { padding:10px; width:100%; margin-bottom:10px; }
            a { color:#38bdf8; }
        </style>
    </head>
    <body>
        <div class="container">
            <h2>📊 Real Estate Leads</h2>
            <a href="/logout">Logout</a>
            <div class="card">
                <input id="search" placeholder="Search..." onkeyup="filterTable()">
                <table id="table">
                    <tr>
                        <th>Name</th>
                        <th>Phone</th>
                        <th>Type</th>
                        <th>Budget</th>
                        <th>Location</th>
                    </tr>
                    {% for row in rows %}
                    <tr>
                        <td>{{row[0]}}</td>
                        <td>{{row[1]}}</td>
                        <td>{{row[2]}}</td>
                        <td>{{row[3]}}</td>
                        <td>{{row[4]}}</td>
                    </tr>
                    {% endfor %}
                </table>
            </div>
        </div>

        <script>
        function filterTable() {
            let input = document.getElementById("search");
            let filter = input.value.toLowerCase();
            let rows = document.querySelectorAll("#table tr");

            rows.forEach((row, i) => {
                if(i === 0) return;
                let text = row.innerText.toLowerCase();
                row.style.display = text.includes(filter) ? "" : "none";
            });
        }
        </script>
    </body>
    </html>
    '''

    return render_template_string(html, rows=rows)

# -------------------------
# WHATSAPP BOT
# -------------------------
user_sessions = {}

def save_client(phone, name, property_type, budget, location):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO clients (phone, name, property_type, budget, location) VALUES (%s,%s,%s,%s,%s)",
                (phone, name, property_type, budget, location))
    conn.commit()
    cur.close()
    conn.close()

@app.route('/webhook', methods=['POST'])
def whatsapp_bot():
    incoming_msg = request.values.get("Body", "").lower()
    sender = request.values.get("From")

    resp = MessagingResponse()
    msg = resp.message()

    if sender not in user_sessions:
        user_sessions[sender] = {"step": "menu"}

    step = user_sessions[sender]["step"]

    if incoming_msg in ["hi", "hello", "menu"]:
        user_sessions[sender]["step"] = "menu"
        msg.body("🏠 Welcome to Prime Properties\n1 Buy\n2 Rent")

    elif incoming_msg in ["1", "2"]:
        user_sessions[sender]["step"] = "name"
        msg.body("Your name?")

    elif step == "name":
        user_sessions[sender]["name"] = incoming_msg.title()
        user_sessions[sender]["step"] = "type"
        msg.body("Apartment / House / Land?")

    elif step == "type":
        user_sessions[sender]["type"] = incoming_msg
        user_sessions[sender]["step"] = "budget"
        msg.body("Budget?")

    elif step == "budget":
        user_sessions[sender]["budget"] = incoming_msg
        user_sessions[sender]["step"] = "location"
        msg.body("Location?")

    elif step == "location":
        data = user_sessions[sender]
        save_client(sender, data['name'], data['type'], data['budget'], incoming_msg)
        msg.body("Saved! Agent will contact you.")
        user_sessions[sender]["step"] = "menu"

    return str(resp)

if __name__ == '__main__':
    app.run(debug=True)
