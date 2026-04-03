from flask import Flask, request, render_template_string
from twilio.twiml.messaging_response import MessagingResponse
import psycopg2

app = Flask(__name__)

# -------------------------
# DATABASE CONNECTION
# -------------------------
def get_db():
    return psycopg2.connect(
        host="YOUR_RDS_ENDPOINT",
        database="whatsappbot",
        user="admin",
        password="YOUR_PASSWORD"
    )

# -------------------------
# INIT TABLE
# -------------------------
def init_db():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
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
    cursor.close()
    conn.close()

init_db()

# -------------------------
# SAVE DATA
# -------------------------
def save_client(phone, name, property_type, budget, location):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO clients (phone, name, property_type, budget, location)
    VALUES (%s, %s, %s, %s, %s)
    """, (phone, name, property_type, budget, location))

    conn.commit()
    cursor.close()
    conn.close()

# -------------------------
# SESSION MEMORY
# -------------------------
user_sessions = {}

# -------------------------
# HOME (TEST)
# -------------------------
@app.route("/")
def home():
    return "✅ Real Estate Bot is running!"

# -------------------------
# DASHBOARD
# -------------------------
@app.route("/dashboard")
def dashboard():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT name, phone, property_type, budget, location FROM clients ORDER BY id DESC")
    rows = cursor.fetchall()

    cursor.close()
    conn.close()

    html = """
    <h2>📊 Real Estate Leads Dashboard</h2>
    <table border="1" cellpadding="10">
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
    """

    return render_template_string(html, rows=rows)

# -------------------------
# WHATSAPP BOT
# -------------------------
@app.route("/webhook", methods=["POST"])
def whatsapp_bot():
    incoming_msg = request.values.get("Body", "").lower()
    sender = request.values.get("From")

    resp = MessagingResponse()
    msg = resp.message()

    if sender not in user_sessions:
        user_sessions[sender] = {"step": "menu"}

    step = user_sessions[sender]["step"]

    # MENU
    if incoming_msg in ["hi", "hello", "menu"]:
        user_sessions[sender]["step"] = "menu"
        msg.body(
            "🏠 Welcome to Prime Properties\n\n"
            "1️⃣ Buy Property\n"
            "2️⃣ Rent Property\n"
            "3️⃣ Talk to Agent"
        )

    elif incoming_msg in ["1", "2"]:
        user_sessions[sender]["step"] = "name"
        msg.body("👋 What's your name?")

    elif step == "name":
        user_sessions[sender]["name"] = incoming_msg.title()
        user_sessions[sender]["step"] = "type"
        msg.body("Property type?\nApartment\nHouse\nLand")

    elif step == "type":
        user_sessions[sender]["type"] = incoming_msg
        user_sessions[sender]["step"] = "budget"
        msg.body("💰 Budget?")

    elif step == "budget":
        user_sessions[sender]["budget"] = incoming_msg
        user_sessions[sender]["step"] = "location"
        msg.body("📍 Preferred location?")

    elif step == "location":
        data = user_sessions[sender]

        save_client(
            sender,
            data["name"],
            data["type"],
            data["budget"],
            incoming_msg
        )

        msg.body("✅ Your request has been saved! An agent will contact you.")

        user_sessions[sender]["step"] = "menu"

    else:
        msg.body("Type *menu* to continue")

    return str(resp)

# -------------------------
# RUN
# -------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)