import secrets
from datetime import datetime, timezone
from functools import wraps

from bson import ObjectId
from cryptography.fernet import Fernet
from flask import jsonify, session
from werkzeug.security import check_password_hash, generate_password_hash


_fernet = None
users_collection = None
patients_collection = None
medical_records_collection = None
audit_logs_collection = None


def configure_crypto(encryption_key):
    global _fernet
    if isinstance(encryption_key, str):
        encryption_key = encryption_key.encode("utf-8")
    _fernet = Fernet(encryption_key)


def configure_collections(users, patients, medical_records, audit_logs):
    global users_collection, patients_collection, medical_records_collection, audit_logs_collection
    users_collection = users
    patients_collection = patients
    medical_records_collection = medical_records
    audit_logs_collection = audit_logs


def hash_password(password):
    return generate_password_hash(password)


def verify_password(stored_hash, password):
    return check_password_hash(stored_hash, password)


def encrypt_text(value):
    if value is None:
        return None
    if _fernet is None:
        raise RuntimeError("Encryption key has not been configured")
    return _fernet.encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_text(token):
    if token is None:
        return None
    if _fernet is None:
        raise RuntimeError("Encryption key has not been configured")
    return _fernet.decrypt(token.encode("utf-8")).decode("utf-8")


def to_object_id(value):
    if isinstance(value, ObjectId):
        return value
    try:
        return ObjectId(str(value))
    except Exception:
        return value


def json_safe(value):
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    return value


def serialize_document(document):
    return json_safe(document)


def generate_otp():
    return f"{secrets.randbelow(1000000):06d}"


def send_mock_otp(destination):
    otp = generate_otp()
    print(f"[MOCK SMTP] OTP for {destination}: {otp}")
    return otp


def log_audit(user_id, action, patient_id):
    if audit_logs_collection is None:
        raise RuntimeError("Audit log collection has not been configured")

    audit_logs_collection.insert_one(
        {
            "user_id": str(user_id),
            "action": action,
            "patient_id": str(patient_id),
            "created_at": datetime.now(timezone.utc),
        }
    )


def _require_role(role):
    def decorator(view_function):
        @wraps(view_function)
        def wrapper(*args, **kwargs):
            if not session.get("authenticated"):
                return jsonify({"error": "Authentication required"}), 401
            if session.get("role") != role:
                return jsonify({"error": "Forbidden"}), 403
            return view_function(*args, **kwargs)

        return wrapper

    return decorator


def doctor_required(view_function):
    return _require_role("doctor")(view_function)


def patient_required(view_function):
    return _require_role("patient")(view_function)
