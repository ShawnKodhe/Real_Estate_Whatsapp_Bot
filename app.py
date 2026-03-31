from flask import Flask, request
from twilio.twiml.messaging_response import MessagingResponse
import sqlite3

app = Flask(__name__)

# -------------------------
# DATABASE SETUP
# -------------------------
def init_db():
    conn = sqlite3.connect("realestate.db")
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS clients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phone TEXT UNIQUE,
        name TEXT,
        interest TEXT,
        budget TEXT,
        location TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS inquiries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        phone TEXT,
        property_type TEXT,
        budget TEXT,
        location TEXT
    )
    """)

    conn.commit()
    conn.close()

init_db()

# -------------------------
# HELPERS
# -------------------------
def save_client(phone, name):
    conn = sqlite3.connect("realestate.db")
    cursor = conn.cursor()

    cursor.execute("""
    INSERT OR IGNORE INTO clients (phone, name)
    VALUES (?, ?)
    """, (phone, name))

    conn.commit()
    conn.close()

def save_inquiry(phone, property_type, budget, location):
    conn = sqlite3.connect("realestate.db")
    cursor = conn.cursor()

    cursor.execute("""
    INSERT INTO inquiries (phone, property_type, budget, location)
    VALUES (?, ?, ?, ?)
    """, (phone, property_type, budget, location))

    conn.commit()
    conn.close()

# Temporary session
user_sessions = {}

# -------------------------
# BOT LOGIC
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
            "🏠 Welcome to Prime Properties Bot\n\n"
            "1️⃣ Buy Property\n"
            "2️⃣ Rent Property\n"
            "3️⃣ View My Requests\n"
            "4️⃣ Talk to Agent"
        )

    # BUY / RENT FLOW
    elif incoming_msg in ["1", "2"]:
        user_sessions[sender]["interest"] = "buy" if incoming_msg == "1" else "rent"
        user_sessions[sender]["step"] = "name"
        msg.body("👋 What's your name?")

    elif step == "name":
        name = incoming_msg.title()
        user_sessions[sender]["name"] = name
        save_client(sender, name)

        user_sessions[sender]["step"] = "type"
        msg.body("What property type?\nApartment\nHouse\nLand")

    elif step == "type":
        user_sessions[sender]["type"] = incoming_msg
        user_sessions[sender]["step"] = "budget"
        msg.body("💰 What's your budget? (e.g. 50k/month or 5M)")

    elif step == "budget":
        user_sessions[sender]["budget"] = incoming_msg
        user_sessions[sender]["step"] = "location"
        msg.body("📍 Preferred location?")

    elif step == "location":
        location = incoming_msg
        data = user_sessions[sender]

        save_inquiry(
            sender,
            data["type"],
            data["budget"],
            location
        )

        msg.body(
            f"✅ Request saved!\n\n"
            f"Type: {data['type']}\n"
            f"Budget: {data['budget']}\n"
            f"Location: {location}\n\n"
            "An agent will contact you shortly."
        )

        user_sessions[sender]["step"] = "menu"

    # VIEW REQUESTS
    elif incoming_msg == "3":
        conn = sqlite3.connect("realestate.db")
        cursor = conn.cursor()

        cursor.execute("""
        SELECT property_type, budget, location
        FROM inquiries WHERE phone=?
        """, (sender,))

        rows = cursor.fetchall()
        conn.close()

        if rows:
            response = "📄 Your Requests:\n"
            for r in rows:
                response += f"- {r[0]} | {r[1]} | {r[2]}\n"
        else:
            response = "No requests yet."

        msg.body(response)

    # AGENT
    elif incoming_msg == "4":
        msg.body("👨‍💼 An agent will reach out shortly. (Demo)")

    else:
        msg.body("Type *menu* to continue")

    return str(resp)

if __name__ == "__main__":
    app.run(port=5000, debug=True)