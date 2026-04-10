import os
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template, request, session
from pymongo import MongoClient

from utils import (
    configure_collections,
    configure_crypto,
    decrypt_text,
    doctor_required,
    encrypt_text,
    hash_password,
    log_audit,
    patient_required,
    send_mock_otp,
    serialize_document,
    to_object_id,
    verify_password,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-me")

mongo_uri = os.environ.get("MONGODB_URI", "mongodb://localhost:27017/")
mongo_db_name = os.environ.get("MONGODB_DB", "hospital_records")

client = MongoClient(mongo_uri)
db = client[mongo_db_name]

users_collection = db["Users"]
patients_collection = db["Patients"]
medical_records_collection = db["MedicalRecords"]
audit_logs_collection = db["AuditLogs"]

encryption_key = os.environ.get("FERNET_KEY")
if not encryption_key:
    from cryptography.fernet import Fernet

    encryption_key = Fernet.generate_key().decode("utf-8")

configure_crypto(encryption_key)
configure_collections(
    users_collection,
    patients_collection,
    medical_records_collection,
    audit_logs_collection,
)


@app.route("/")
def index():
    return render_template("login.html")


@app.route("/register")
def register_page():
    return render_template("register.html")


@app.route("/doctor-dashboard")
def doctor_dashboard_page():
    return render_template("doctor_dashboard.html")


@app.route("/patient-portal")
def patient_portal_page():
    return render_template("patient_portal.html")


@app.post("/api/login")
def login():
    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""

    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    user = users_collection.find_one({"email": email})
    if not user or not verify_password(user.get("password_hash", ""), password):
        return jsonify({"error": "Invalid credentials"}), 401

    otp = send_mock_otp(email)
    patient_reference = user.get("patient_id")
    if user.get("role") == "patient" and not patient_reference:
        patient_profile = patients_collection.find_one({"user_id": user["_id"]})
        if patient_profile:
            patient_reference = patient_profile["_id"]

    session["pending_otp"] = {
        "user_id": str(user["_id"]),
        "email": email,
        "role": user.get("role"),
        "patient_id": str(patient_reference or user.get("_id")),
        "otp": otp,
    }

    return jsonify({"otp_required": True, "message": "OTP sent to the registered email address"}), 200


@app.post("/api/register")
def register():
    payload = request.get_json(silent=True) or {}
    full_name = (payload.get("full_name") or "").strip()
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""
    role = (payload.get("role") or "").strip().lower()

    if not full_name or not email or not password or role not in {"doctor", "patient"}:
        return jsonify({"error": "Full name, email, password, and a valid role are required"}), 400

    existing_user = users_collection.find_one({"email": email})
    if existing_user:
        return jsonify({"error": "An account already exists for this email"}), 409

    user_document = {
        "full_name": full_name,
        "email": email,
        "role": role,
        "password_hash": hash_password(password),
        "created_at": datetime.now(timezone.utc),
    }
    inserted_user = users_collection.insert_one(user_document)

    if role == "patient":
        patients_collection.insert_one(
            {
                "user_id": inserted_user.inserted_id,
                "full_name": full_name,
                "email": email,
                "patient_id": f"PT-{str(inserted_user.inserted_id)[-8:].upper()}",
                "created_at": datetime.now(timezone.utc),
            }
        )

    return jsonify({"message": "Registration successful. You can now log in."}), 201


@app.post("/api/verify-otp")
def verify_otp():
    payload = request.get_json(silent=True) or {}
    submitted_otp = (payload.get("otp") or "").strip()
    pending = session.get("pending_otp")

    if not pending:
        return jsonify({"error": "No pending OTP session found"}), 400

    if submitted_otp != pending.get("otp"):
        return jsonify({"error": "Invalid OTP"}), 401

    session["authenticated"] = True
    session["user_id"] = pending["user_id"]
    session["email"] = pending["email"]
    session["role"] = pending["role"]
    session["patient_id"] = pending["patient_id"]
    session.pop("pending_otp", None)

    return jsonify({"message": "Login successful", "role": session["role"]}), 200


@app.post("/search-patient")
@doctor_required
def search_patient():
    payload = request.get_json(silent=True) or {}
    query = (payload.get("query") or payload.get("patient_id") or "").strip()

    if not query:
        return jsonify({"error": "Search query is required"}), 400

    patient = patients_collection.find_one(
        {
            "$or": [
                {"patient_id": query},
                {"email": query.lower()},
                {"full_name": {"$regex": query, "$options": "i"}},
            ]
        }
    )

    if not patient:
        return jsonify({"error": "Patient not found"}), 404

    records = []
    for record in medical_records_collection.find({"patient_id": patient["_id"]}).sort("created_at", -1):
        log_audit(session["user_id"], "READ_MEDICAL_RECORD", patient["_id"])
        records.append(
            {
                "_id": str(record["_id"]),
                "patient_id": str(record["patient_id"]),
                "doctor_id": str(record["doctor_id"]),
                "diagnosis": decrypt_text(record.get("diagnosis")),
                "prescription": decrypt_text(record.get("prescription")),
                "notes": record.get("notes"),
                "created_at": serialize_document(record.get("created_at")),
            }
        )

    return jsonify(
        {
            "patient": serialize_document(patient),
            "medical_records": records,
        }
    ), 200


@app.post("/add-record/<patient_id>")
@doctor_required
def add_record(patient_id):
    payload = request.get_json(silent=True) or {}
    diagnosis = (payload.get("diagnosis") or "").strip()
    prescription = (payload.get("prescription") or "").strip()
    notes = (payload.get("notes") or "").strip()

    if not diagnosis or not prescription:
        return jsonify({"error": "Diagnosis and prescription are required"}), 400

    patient_object_id = to_object_id(patient_id)
    patient = patients_collection.find_one({"_id": patient_object_id})
    if not patient:
        return jsonify({"error": "Patient not found"}), 404

    record_document = {
        "patient_id": patient_object_id,
        "doctor_id": to_object_id(session["user_id"]),
        "diagnosis": encrypt_text(diagnosis),
        "prescription": encrypt_text(prescription),
        "notes": notes,
        "created_at": datetime.now(timezone.utc),
    }

    inserted = medical_records_collection.insert_one(record_document)
    log_audit(session["user_id"], "CREATE_MEDICAL_RECORD", patient["_id"])

    return jsonify(
        {
            "message": "Medical record created",
            "medical_record_id": str(inserted.inserted_id),
        }
    ), 201


@app.get("/my-health-portal")
@patient_required
def my_health_portal():
    patient_object_id = to_object_id(session.get("patient_id"))
    if patient_object_id is None:
        return jsonify({"error": "Patient profile not linked to the session"}), 400

    patient = patients_collection.find_one({"_id": patient_object_id})
    if not patient:
        return jsonify({"error": "Patient not found"}), 404

    records = []
    for record in medical_records_collection.find({"patient_id": patient_object_id}).sort("created_at", -1):
        records.append(
            {
                "_id": str(record["_id"]),
                "doctor_id": str(record["doctor_id"]),
                "diagnosis": decrypt_text(record.get("diagnosis")),
                "prescription": decrypt_text(record.get("prescription")),
                "notes": record.get("notes"),
                "created_at": serialize_document(record.get("created_at")),
            }
        )

    return jsonify(
        {
            "patient": serialize_document(patient),
            "medical_records": records,
        }
    ), 200


if __name__ == "__main__":
    app.run(debug=True)
