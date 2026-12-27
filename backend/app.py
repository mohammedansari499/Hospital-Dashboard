import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

from flask import Flask, jsonify, request
from flask_cors import CORS


DATABASE_PATH = os.environ.get("DATABASE_PATH", "/data/hospital.db")
RESOURCES = {
    "patients",
    "appointments",
    "doctors",
    "admissions",
    "lab",
    "pharmacy",
    "billing",
}
ID_PREFIXES = {
    "patients": ("PT-", 1001),
    "appointments": ("AP-", 2001),
    "doctors": ("ST-", 101),
    "admissions": ("AD-", 3001),
    "lab": ("LB-", 4001),
    "pharmacy": ("RX-", 5001),
    "billing": ("INV-", 6001),
}
DEFAULT_SETTINGS = {"name": "Crestview", "admin": "Alex Morgan", "currency": "INR"}
SUPPORTED_CURRENCIES = {"INR", "USD", "EUR", "GBP"}

app = Flask(__name__)
CORS(app)


@contextmanager
def connect():
    Path(DATABASE_PATH).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def days_ago(days):
    return (date.today() - timedelta(days=days)).isoformat()


def seed_data():
    names = ["Ananya Sharma", "Arjun Mehta", "Fatima Khan", "Vikram Rao", "Nisha Patel", "Rahul Desai", "Meera Nair", "Kabir Shah"]
    first = ["Aditi", "Ishaan", "Zoya", "Rohan", "Priya", "Adil", "Kavya", "Dev", "Leena", "Naveen", "Riya", "Sameer"]
    last = ["Kapoor", "Varma", "Singh", "Joshi", "Kumar", "Ali", "Das", "Gupta", "Iyer", "Reddy"]
    departments = ["General Medicine", "Cardiology", "Orthopedics", "Neurology", "Pediatrics"]
    patients = [
        {
            "id": f"PT-{1001 + index}",
            "name": names[index] if index < len(names) else f"{first[(index - 8) % len(first)]} {last[((index - 8) // len(first)) % len(last)]}",
            "age": 0 if index == 24 else 19 + (index * 7) % 63,
            "gender": "Male" if index % 2 else "Female",
            "phone": f"555-01{index:03}",
            "email": "",
            "date": days_ago(index if index < 8 else index + 4),
        }
        for index in range(128)
    ]
    doctor_names = [
        "Dr. Aisha Thomas", "Dr. Rohan Verma", "Dr. Neha Kulkarni", "Dr. Sanjay Kapoor",
        "Dr. Sara Hussain", "Dr. Maya Reddy", "Dr. Dev Malhotra", "Dr. Isha Menon",
        "Dr. Ayan Das", "Dr. Reema Seth", "Dr. Ravi Jain", "Dr. Leena Roy",
    ]
    department_indices = [1, 0, 2, 3, 4, 0, 1, 4, 0, 2, 4, 3]
    doctors = [
        {
            "id": f"ST-{101 + index}",
            "name": name,
            "department": departments[department_indices[index]],
            "role": "Doctor",
            "status": "On duty" if index < 8 else "Off duty",
            "phone": "",
        }
        for index, name in enumerate(doctor_names)
    ]
    appointments = []
    counts = [32, 50, 38, 44, 28, 33, 22]
    slots = ["09:00", "09:30", "10:00", "10:30", "11:15", "11:45", "12:15", "12:45", "13:30", "14:00", "14:30", "15:00", "15:30", "16:00", "16:30", "17:00", "17:30", "18:00", "18:30", "19:00"]
    today_statuses = ["Confirmed", "Checked in", "Pending", "Completed"]
    for day in range(30):
        count = counts[day] if day < len(counts) else 19 + (day * 17) % 31
        for index in range(count):
            status = (
                today_statuses[index] if index < len(today_statuses)
                else ("Pending" if index % 7 == 0 else "Confirmed")
            ) if day == 0 else ("Cancelled" if index % 11 == 0 else "Completed")
            slot_index = index if day == 0 and index < 4 else 4 + (index - (4 if day == 0 else 0)) // 5
            appointments.append({
                "id": f"AP-{2001 + len(appointments)}",
                "patient": patients[(index + day * 11) % len(patients)]["id"],
                "doctor": doctors[index % 8]["id"],
                "date": days_ago(day),
                "time": slots[min(slot_index, len(slots) - 1)],
                "status": status,
                "reason": "Consultation" if index % 3 == 0 else "Follow-up",
            })
    admissions = []
    patient_index = 45
    ward_codes = ["GW", "ICU", "MAT", "PR"]
    ward_counts = [15, 8, 7, 6]
    for code, count in zip(ward_codes, ward_counts):
        for bed in range(1, count + 1):
            admissions.append({
                "id": f"AD-{3001 + len(admissions)}",
                "patient": patients[patient_index]["id"],
                "ward": code,
                "bed": bed,
                "date": days_ago(bed % 8),
                "status": "Admitted",
                "discharged": "",
            })
            patient_index += 1
    lab = [
        {"id": f"LB-{4001 + index}", "patient": patients[index]["id"], "test": test,
         "date": days_ago(index), "status": status, "result": ""}
        for index, (test, status) in enumerate(zip(
            ["Complete blood count", "Lipid panel", "HbA1c", "Urinalysis", "Thyroid function"],
            ["Requested", "In progress", "Ready", "Ready", "Requested"],
        ))
    ]
    pharmacy = [
        {"id": f"RX-{5001 + index}", "name": name, "category": category, "quantity": quantity, "threshold": threshold}
        for index, (name, category, quantity, threshold) in enumerate([
            ("Paracetamol 500 mg", "Analgesics", 164, 25),
            ("Amoxicillin 500 mg", "Antibiotics", 18, 30),
            ("Cetirizine 10 mg", "Antihistamines", 52, 20),
            ("Saline 0.9% (500 mL)", "IV fluids", 64, 20),
            ("Insulin syringes", "Supplies", 0, 15),
            ("Pantoprazole 40 mg", "Gastrointestinal", 88, 20),
        ])
    ]
    billing = [
        {"id": f"INV-{6001 + index}", "patient": patients[index]["id"], "service": service,
         "amount": amount, "status": "Unpaid" if index % 3 == 1 else "Paid", "date": days_ago(index)}
        for index, (service, amount) in enumerate(zip(
            ["Consultation", "Laboratory tests", "Outpatient services", "Imaging", "Ward charges", "Consultation"],
            [1200, 2400, 1650, 3500, 6800, 1100],
        ))
    ]
    return {
        "patients": patients,
        "doctors": doctors,
        "appointments": appointments,
        "admissions": admissions,
        "lab": lab,
        "pharmacy": pharmacy,
        "billing": billing,
        "settings": DEFAULT_SETTINGS.copy(),
        "readAlerts": False,
    }


def initialize_database():
    with connect() as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS records (resource TEXT NOT NULL, id TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY (resource, id))"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )
        if connection.execute("SELECT COUNT(*) FROM records").fetchone()[0] == 0:
            write_data(connection, seed_data())


def validate_settings(settings):
    if not isinstance(settings, dict):
        raise ValueError("settings must be an object.")
    name = settings.get("name")
    admin = settings.get("admin")
    currency = settings.get("currency")
    if not isinstance(name, str) or not name.strip() or len(name) > 45:
        raise ValueError("Hospital name is required and must be 45 characters or fewer.")
    if not isinstance(admin, str) or not admin.strip() or len(admin) > 45:
        raise ValueError("Administrator name is required and must be 45 characters or fewer.")
    if currency not in SUPPORTED_CURRENCIES:
        raise ValueError("Currency must be INR, USD, EUR, or GBP.")
    return {"name": name.strip(), "admin": admin.strip(), "currency": currency}


def write_data(connection, state):
    if not isinstance(state, dict):
        raise ValueError("Request body must be an object.")
    for resource in RESOURCES:
        items = state.get(resource)
        if not isinstance(items, list):
            raise ValueError(f"{resource} must be an array.")
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"].strip():
                raise ValueError(f"Every {resource} record must have an id.")
    settings = validate_settings(state.get("settings"))
    read_alerts = state.get("readAlerts", False)
    if not isinstance(read_alerts, bool):
        raise ValueError("readAlerts must be a boolean.")
    connection.execute("DELETE FROM records")
    for resource in RESOURCES:
        connection.executemany(
            "INSERT INTO records (resource, id, payload) VALUES (?, ?, ?)",
            [(resource, item["id"], json.dumps(item)) for item in state[resource]],
        )
    connection.execute(
        "INSERT OR REPLACE INTO app_settings (key, value) VALUES ('settings', ?)",
        (json.dumps(settings),),
    )
    connection.execute(
        "INSERT OR REPLACE INTO app_settings (key, value) VALUES ('readAlerts', ?)",
        (json.dumps(read_alerts),),
    )


def read_data(connection):
    state = {resource: [] for resource in RESOURCES}
    for row in connection.execute("SELECT resource, payload FROM records ORDER BY rowid"):
        state[row["resource"]].append(json.loads(row["payload"]))
    settings = connection.execute("SELECT value FROM app_settings WHERE key='settings'").fetchone()
    read_alerts = connection.execute("SELECT value FROM app_settings WHERE key='readAlerts'").fetchone()
    state["settings"] = json.loads(settings["value"]) if settings else DEFAULT_SETTINGS.copy()
    state["readAlerts"] = json.loads(read_alerts["value"]) if read_alerts else False
    return state


def json_object():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return None, (jsonify(error="Request body must be a JSON object."), 400)
    return body, None


@app.errorhandler(sqlite3.Error)
def handle_database_error(error):
    app.logger.exception("Database operation failed: %s", error)
    return jsonify(error="Database operation failed."), 500


@app.get("/health")
def health():
    with connect() as connection:
        connection.execute("SELECT 1")
    return jsonify(status="ok")


@app.get("/api/data")
def get_data():
    with connect() as connection:
        return jsonify(read_data(connection))


@app.put("/api/data")
def put_data():
    state, error = json_object()
    if error:
        return error
    try:
        with connect() as connection:
            write_data(connection, state)
    except ValueError as error:
        return jsonify(error=str(error)), 400
    return jsonify(ok=True)


@app.post("/api/reset")
def reset_data():
    with connect() as connection:
        write_data(connection, seed_data())
        return jsonify(read_data(connection))


@app.get("/api/settings")
def get_settings():
    with connect() as connection:
        state = read_data(connection)
    return jsonify(state["settings"])


@app.put("/api/settings")
def put_settings():
    body, error = json_object()
    if error:
        return error
    try:
        settings = validate_settings(body)
    except ValueError as error:
        return jsonify(error=str(error)), 400
    with connect() as connection:
        connection.execute(
            "INSERT OR REPLACE INTO app_settings (key, value) VALUES ('settings', ?)",
            (json.dumps(settings),),
        )
    return jsonify(settings)


@app.put("/api/alerts")
def put_alerts():
    body, error = json_object()
    if error:
        return error
    read_alerts = body.get("readAlerts")
    if not isinstance(read_alerts, bool):
        return jsonify(error="readAlerts must be a boolean."), 400
    with connect() as connection:
        connection.execute(
            "INSERT OR REPLACE INTO app_settings (key, value) VALUES ('readAlerts', ?)",
            (json.dumps(read_alerts),),
        )
    return jsonify(readAlerts=read_alerts)


@app.route("/api/<resource>", methods=["GET", "POST"])
def collection(resource):
    if resource not in RESOURCES:
        return jsonify(error="Unknown resource."), 404
    if request.method == "GET":
        with connect() as connection:
            rows = connection.execute(
                "SELECT payload FROM records WHERE resource=? ORDER BY rowid", (resource,)
            )
            return jsonify([json.loads(row["payload"]) for row in rows])
    body, error = json_object()
    if error:
        return error
    if not body.get("id"):
        prefix, base = ID_PREFIXES[resource]
        with connect() as connection:
            ids = connection.execute("SELECT id FROM records WHERE resource=?", (resource,))
            number = max(
                [base - 1, *(int(row["id"].rsplit("-", 1)[-1]) for row in ids if row["id"].startswith(prefix) and row["id"].rsplit("-", 1)[-1].isdigit())]
            ) + 1
            body["id"] = f"{prefix}{number}"
    if not isinstance(body["id"], str) or not body["id"].strip() or len(body["id"]) > 80:
        return jsonify(error="Record id must be a non-empty string of at most 80 characters."), 400
    try:
        with connect() as connection:
            connection.execute(
                "INSERT INTO records (resource, id, payload) VALUES (?, ?, ?)",
                (resource, body["id"], json.dumps(body)),
            )
    except sqlite3.IntegrityError:
        return jsonify(error="A record with this id already exists."), 409
    return jsonify(body), 201


@app.route("/api/<resource>/<record_id>", methods=["GET", "PUT", "PATCH", "DELETE"])
def record(resource, record_id):
    if resource not in RESOURCES:
        return jsonify(error="Unknown resource."), 404
    with connect() as connection:
        current = connection.execute(
            "SELECT payload FROM records WHERE resource=? AND id=?", (resource, record_id)
        ).fetchone()
        if request.method == "GET":
            return (jsonify(json.loads(current["payload"])), 200) if current else (jsonify(error="Record not found."), 404)
        if request.method == "DELETE":
            if not current:
                return jsonify(error="Record not found."), 404
            connection.execute("DELETE FROM records WHERE resource=? AND id=?", (resource, record_id))
            return "", 204
        body, error = json_object()
        if error:
            return error
        if not current:
            return jsonify(error="Record not found."), 404
        if request.method == "PATCH":
            updated = json.loads(current["payload"])
            updated.update(body)
        else:
            updated = body
        if "id" in updated and updated["id"] != record_id:
            return jsonify(error="Record id cannot be changed."), 400
        updated["id"] = record_id
        connection.execute(
            "UPDATE records SET payload=? WHERE resource=? AND id=?",
            (json.dumps(updated), resource, record_id),
        )
        return jsonify(updated)


initialize_database()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
