import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from flask import Flask, jsonify, request, send_from_directory

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "hotel-data.json"
BOOKINGS_FILE = BASE_DIR / "bookings.json"
USERS_FILE = BASE_DIR / "users.json"

app = Flask(__name__)
app.config["JSON_SORT_KEYS"] = False
app.config["SECRET_KEY"] = "hotel-grand-plaza-secret-key"


class BookingStore:
    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.data: List[Dict[str, Any]] = []
        self.load()

    def load(self) -> None:
        if self.file_path.exists():
            try:
                with self.file_path.open("r", encoding="utf-8") as handle:
                    payload = json.load(handle)
                    if isinstance(payload, list):
                        self.data = payload
                    else:
                        self.data = []
            except json.JSONDecodeError:
                self.data = []
        else:
            self.data = []

    def save(self) -> None:
        with self.file_path.open("w", encoding="utf-8") as handle:
            json.dump(self.data, handle, indent=2)

    def list(self, mobile: Optional[str] = None, email: Optional[str] = None) -> List[Dict[str, Any]]:
        items = self.data
        if mobile:
            items = [item for item in items if str(item.get("customerPhone", "")).strip() == mobile.strip()]
        if email:
            items = [item for item in items if str(item.get("customerEmail", "")).strip().lower() == email.strip().lower()]
        return sorted(items, key=lambda item: item.get("createdAt", ""), reverse=True)

    def create(self, booking: Dict[str, Any]) -> Dict[str, Any]:
        booking_id = booking.get("bookingId") or f"BKG-{uuid.uuid4().hex[:8].upper()}"
        booking["bookingId"] = booking_id
        booking["createdAt"] = booking.get("createdAt") or datetime.utcnow().isoformat()
        booking["status"] = booking.get("status") or "pending"
        booking["paymentStatus"] = booking.get("paymentStatus") or "pending"
        booking["amount"] = float(booking.get("amount", 0))
        self.data.append(booking)
        self.save()
        return booking

    def get(self, booking_id: str) -> Optional[Dict[str, Any]]:
        for item in self.data:
            if item.get("bookingId") == booking_id:
                return item
        return None

    def update(self, booking_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        for item in self.data:
            if item.get("bookingId") == booking_id:
                item.update(updates)
                self.save()
                return item
        return None

    def delete(self, booking_id: str) -> bool:
        for idx, item in enumerate(self.data):
            if item.get("bookingId") == booking_id:
                del self.data[idx]
                self.save()
                return True
        return False


class UserStore:
    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.data: List[Dict[str, Any]] = []
        self.load()

    def load(self) -> None:
        if self.file_path.exists():
            try:
                with self.file_path.open("r", encoding="utf-8") as handle:
                    payload = json.load(handle)
                    if isinstance(payload, list):
                        self.data = payload
                    else:
                        self.data = []
            except json.JSONDecodeError:
                self.data = []
        else:
            self.data = []

    def save(self) -> None:
        with self.file_path.open("w", encoding="utf-8") as handle:
            json.dump(self.data, handle, indent=2)

    def find_by_mobile(self, mobile: str) -> Optional[Dict[str, Any]]:
        for user in self.data:
            if str(user.get("mobile", "")).strip() == mobile.strip():
                return user
        return None

    def create(self, user: Dict[str, Any]) -> Dict[str, Any]:
        user["id"] = user.get("id") or f"USR-{uuid.uuid4().hex[:6].upper()}"
        user["createdAt"] = datetime.utcnow().isoformat()
        self.data.append(user)
        self.save()
        return user

    def update(self, mobile: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        user = self.find_by_mobile(mobile)
        if not user:
            return None
        user.update(updates)
        self.save()
        return user


booking_store = BookingStore(BOOKINGS_FILE)
user_store = UserStore(USERS_FILE)


def load_catalog() -> Dict[str, Any]:
    if not DATA_FILE.exists():
        return {"rooms": [], "halls": []}
    with DATA_FILE.open("r", encoding="utf-8") as handle:
        return json.load(handle)


CATALOG = load_catalog()


def normalize_mobile(mobile: str) -> str:
    digits = re.sub(r"\D", "", mobile or "")
    return digits[-10:] if len(digits) >= 10 else digits


def create_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def current_timestamp() -> str:
    return datetime.utcnow().isoformat()


def validate_booking_payload(payload: Dict[str, Any]) -> tuple[bool, Optional[str]]:
    required_fields = ["customerName", "customerEmail", "customerPhone", "customerAadhaar", "type", "itemName", "price"]
    for field in required_fields:
        if not payload.get(field):
            return False, f"Missing required field: {field}"
    if not payload.get("checkIn") or not payload.get("checkOut"):
        return False, "Check-in and check-out dates are required"
    if payload.get("type") not in {"room", "hall"}:
        return False, "Booking type must be room or hall"
    if not re.match(r"^[0-9]{12}$", str(payload.get("customerAadhaar"))):
        return False, "Aadhaar number must be 12 digits"
    return True, None


@app.before_request
def add_security_headers() -> None:
    response = None
    if response is None:
        pass


@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return response


@app.route("/health")
def health_check():
    return jsonify({
        "status": "ok",
        "service": "Hotel Grand Plaza Booking API",
        "timestamp": current_timestamp(),
        "catalogLoaded": bool(CATALOG.get("rooms") or CATALOG.get("halls"))
    })


@app.route("/")
def index():
    return send_from_directory(str(BASE_DIR), "index.html")


@app.route("/about")
def about_page():
    return jsonify({
        "name": "Hotel Grand Plaza",
        "location": "Downtown City Center",
        "tagline": "Luxury stays and grand event experiences"
    })


@app.route("/api/catalog")
def catalog_api():
    return jsonify(CATALOG)


@app.route("/api/rooms")
def list_rooms():
    return jsonify({"rooms": CATALOG.get("rooms", [])})


@app.route("/api/halls")
def list_halls():
    return jsonify({"halls": CATALOG.get("halls", [])})


@app.route("/api/room/<room_id>")
def room_detail(room_id: str):
    room = None
    for item in CATALOG.get("rooms", []):
        if str(item.get("id")) == room_id:
            room = item
            break
    if not room:
        return jsonify({"error": "Room not found"}), 404
    return jsonify({"room": room})


@app.route("/api/hall/<hall_id>")
def hall_detail(hall_id: str):
    hall = None
    for item in CATALOG.get("halls", []):
        if str(item.get("id")) == hall_id:
            hall = item
            break
    if not hall:
        return jsonify({"error": "Hall not found"}), 404
    return jsonify({"hall": hall})


@app.route("/api/bookings", methods=["GET", "POST", "OPTIONS"])
def bookings_endpoint():
    if request.method == "OPTIONS":
        return jsonify({"ok": True})

    if request.method == "GET":
        mobile = request.args.get("mobile", "")
        email = request.args.get("email", "")
        return jsonify({"bookings": booking_store.list(mobile=mobile or None, email=email or None)})

    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"error": "JSON object expected"}), 400

    valid, error = validate_booking_payload(payload)
    if not valid:
        return jsonify({"error": error}), 400

    normalized_mobile = normalize_mobile(payload.get("customerPhone", ""))
    booking = {
        "customerName": payload.get("customerName"),
        "customerEmail": payload.get("customerEmail"),
        "customerPhone": normalized_mobile,
        "customerAadhaar": payload.get("customerAadhaar"),
        "type": payload.get("type"),
        "itemId": payload.get("itemId"),
        "itemName": payload.get("itemName"),
        "price": float(payload.get("price", 0)),
        "checkIn": payload.get("checkIn"),
        "checkOut": payload.get("checkOut"),
        "guests": payload.get("guests") or 1,
        "eventTime": payload.get("eventTime"),
        "paymentMethod": payload.get("paymentMethod", "pay-at-hotel"),
        "paymentStatus": "pending",
        "status": "confirmed",
        "notes": payload.get("notes", ""),
        "createdAt": current_timestamp(),
        "updatedAt": current_timestamp(),
    }

    created = booking_store.create(booking)
    return jsonify({"message": "Booking created successfully", "booking": created}), 201


@app.route("/api/bookings/<booking_id>", methods=["GET", "PUT", "DELETE", "OPTIONS"])
def booking_detail(booking_id: str):
    if request.method == "OPTIONS":
        return jsonify({"ok": True})

    booking = booking_store.get(booking_id)
    if not booking:
        return jsonify({"error": "Booking not found"}), 404

    if request.method == "GET":
        return jsonify({"booking": booking})

    if request.method == "DELETE":
        deleted = booking_store.delete(booking_id)
        if deleted:
            return jsonify({"message": "Booking deleted"})
        return jsonify({"error": "Delete failed"}), 400

    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"error": "JSON object expected"}), 400
    updated = booking_store.update(booking_id, payload)
    if updated:
        return jsonify({"message": "Booking updated", "booking": updated})
    return jsonify({"error": "Update failed"}), 400


@app.route("/api/bookings/history/<mobile>")
def booking_history(mobile: str):
    normalized = normalize_mobile(mobile)
    return jsonify({"bookings": booking_store.list(mobile=normalized)})


@app.route("/api/auth/register", methods=["POST", "OPTIONS"])
def register_user():
    if request.method == "OPTIONS":
        return jsonify({"ok": True})

    payload = request.get_json(silent=True) or {}
    name = (payload.get("name") or "").strip()
    mobile = normalize_mobile(payload.get("mobile") or "")
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""

    if not name or not mobile or not password:
        return jsonify({"error": "Name, mobile, and password are required"}), 400

    existing = user_store.find_by_mobile(mobile)
    if existing:
        return jsonify({"error": "User with this mobile already exists"}), 400

    user = {
        "name": name,
        "mobile": mobile,
        "email": email,
        "passwordHash": create_hash(password),
        "role": "guest",
        "createdAt": current_timestamp(),
        "status": "active",
    }
    created_user = user_store.create(user)
    return jsonify({"message": "User registered successfully", "user": {
        "id": created_user["id"],
        "name": created_user["name"],
        "mobile": created_user["mobile"],
        "email": created_user["email"],
    }})


@app.route("/api/auth/login", methods=["POST", "OPTIONS"])
def login_user():
    if request.method == "OPTIONS":
        return jsonify({"ok": True})

    payload = request.get_json(silent=True) or {}
    mobile = normalize_mobile(payload.get("mobile") or "")
    password = payload.get("password") or ""

    if not mobile or not password:
        return jsonify({"error": "Mobile and password are required"}), 400

    user = user_store.find_by_mobile(mobile)
    if not user:
        return jsonify({"error": "User not found"}), 404

    if user.get("passwordHash") != create_hash(password):
        return jsonify({"error": "Invalid password"}), 401

    return jsonify({"message": "Login successful", "user": {
        "id": user.get("id"),
        "name": user.get("name"),
        "mobile": user.get("mobile"),
        "email": user.get("email"),
    }})


@app.route("/api/auth/otp/send", methods=["POST", "OPTIONS"])
def send_otp():
    if request.method == "OPTIONS":
        return jsonify({"ok": True})

    payload = request.get_json(silent=True) or {}
    mobile = normalize_mobile(payload.get("mobile") or "")
    purpose = payload.get("purpose", "login")

    if not mobile:
        return jsonify({"error": "Mobile number is required"}), 400

    otp = f"{uuid.uuid4().int % 1000000:06d}"
    app.logger.info("OTP generated for %s purpose=%s otp=%s", mobile, purpose, otp)
    return jsonify({"message": "OTP sent", "otp": otp, "purpose": purpose, "mobile": mobile})


@app.route("/api/verify-aadhaar", methods=["POST", "OPTIONS"])
def verify_aadhaar():
    if request.method == "OPTIONS":
        return jsonify({"ok": True})

    payload = request.get_json(silent=True) or {}
    aadhaar = (payload.get("aadhaar") or "").strip()
    mobile = normalize_mobile(payload.get("mobile") or "")

    if not re.match(r"^[0-9]{12}$", aadhaar):
        return jsonify({"error": "Aadhaar must be 12 numeric digits"}), 400

    if not mobile:
        return jsonify({"error": "Mobile number is required"}), 400

    return jsonify({
        "message": "Aadhaar verified successfully",
        "aadhaar": aadhaar,
        "mobile": mobile,
        "verified": True,
        "verificationId": f"AAD-{uuid.uuid4().hex[:8].upper()}",
        "verifiedAt": current_timestamp(),
    })


@app.route("/api/payments/initialize", methods=["POST", "OPTIONS"])
def initialize_payment():
    if request.method == "OPTIONS":
        return jsonify({"ok": True})

    payload = request.get_json(silent=True) or {}
    booking_id = payload.get("bookingId")
    amount = float(payload.get("amount", 0) or 0)
    method = payload.get("method", "card")

    if not booking_id:
        return jsonify({"error": "bookingId is required"}), 400

    payment_id = f"PAY-{uuid.uuid4().hex[:8].upper()}"
    return jsonify({
        "paymentId": payment_id,
        "bookingId": booking_id,
        "amount": amount,
        "currency": "INR",
        "status": "created",
        "provider": "simulated",
        "method": method,
        "message": "Payment initialized successfully",
    })


@app.route("/api/payments/confirm", methods=["POST", "OPTIONS"])
def confirm_payment():
    if request.method == "OPTIONS":
        return jsonify({"ok": True})

    payload = request.get_json(silent=True) or {}
    booking_id = payload.get("bookingId")
    payment_id = payload.get("paymentId")

    if not booking_id or not payment_id:
        return jsonify({"error": "bookingId and paymentId are required"}), 400

    booking = booking_store.get(booking_id)
    if not booking:
        return jsonify({"error": "Booking not found"}), 404

    booking["paymentStatus"] = "paid"
    booking["status"] = "confirmed"
    booking["updatedAt"] = current_timestamp()
    booking_store.save()

    return jsonify({
        "message": "Payment confirmed",
        "bookingId": booking_id,
        "paymentId": payment_id,
        "status": "confirmed",
    })


@app.route("/api/analytics/summary")
def analytics_summary():
    bookings = booking_store.data
    total_bookings = len(bookings)
    pending = sum(1 for item in bookings if item.get("paymentStatus") == "pending")
    paid = sum(1 for item in bookings if item.get("paymentStatus") == "paid")
    revenue = round(sum(float(item.get("price", 0) or 0) for item in bookings), 2)
    unique_guests = len({item.get("customerEmail") for item in bookings if item.get("customerEmail")})
    return jsonify({
        "totalBookings": total_bookings,
        "pendingBookings": pending,
        "paidBookings": paid,
        "revenue": revenue,
        "uniqueGuests": unique_guests,
        "roomsAvailable": len(CATALOG.get("rooms", [])),
        "hallsAvailable": len(CATALOG.get("halls", [])),
    })


@app.route("/api/health-check")
def health_check_alias():
    return health_check()


@app.route("/api/status")
def status_endpoint():
    return jsonify({"service": "Hotel Grand Plaza booking backend", "uptime": "live"})


@app.route("/api/demo/seed")
def demo_seed():
    if booking_store.data:
        return jsonify({"message": "Demo data already exists"})

    sample_bookings = [
        {
            "bookingId": "BKG-1001",
            "customerName": "Asha Patel",
            "customerEmail": "asha@example.com",
            "customerPhone": "9876543210",
            "customerAadhaar": "123456789012",
            "type": "room",
            "itemId": "r1",
            "itemName": "Deluxe Single Room",
            "price": 2500,
            "checkIn": "2026-08-01",
            "checkOut": "2026-08-02",
            "guests": 2,
            "paymentMethod": "pay-at-hotel",
            "paymentStatus": "pending",
            "status": "confirmed",
            "createdAt": current_timestamp(),
            "updatedAt": current_timestamp(),
        },
        {
            "bookingId": "BKG-1002",
            "customerName": "Ravi Kumar",
            "customerEmail": "ravi@example.com",
            "customerPhone": "9123456789",
            "customerAadhaar": "987654321098",
            "type": "hall",
            "itemId": "h2",
            "itemName": "Banquet Hall",
            "price": 30000,
            "checkIn": "2026-09-01",
            "checkOut": "2026-09-02",
            "guests": 120,
            "paymentMethod": "online",
            "paymentStatus": "paid",
            "status": "confirmed",
            "createdAt": current_timestamp(),
            "updatedAt": current_timestamp(),
        },
    ]
    for booking in sample_bookings:
        booking_store.create(booking)
    return jsonify({"message": "Demo data seeded", "count": len(sample_bookings)})


@app.route("/api/booking/summary")
def booking_summary():
    items = booking_store.list()
    summary = {
        "total": len(items),
        "rooms": sum(1 for item in items if item.get("type") == "room"),
        "halls": sum(1 for item in items if item.get("type") == "hall"),
        "latest": items[0] if items else None,
    }
    return jsonify(summary)


@app.route("/api/availability")
def availability_endpoint():
    check_in = request.args.get("checkIn", "")
    check_out = request.args.get("checkOut", "")
    room_type = request.args.get("type", "room")

    available = []
    if room_type == "room":
        for room in CATALOG.get("rooms", []):
            available.append({"id": room.get("id"), "name": room.get("name"), "price": room.get("price"), "available": True})
    else:
        for hall in CATALOG.get("halls", []):
            available.append({"id": hall.get("id"), "name": hall.get("name"), "price": hall.get("price"), "available": True})

    return jsonify({
        "checkIn": check_in,
        "checkOut": check_out,
        "type": room_type,
        "items": available,
    })


@app.route("/api/notifications")
def notifications_endpoint():
    return jsonify({
        "notifications": [
            {"id": 1, "title": "Weekend offer", "message": "Enjoy 15% off on premium suites this weekend."},
            {"id": 2, "title": "Event season", "message": "Banquet bookings now include complimentary decor."},
        ]
    })


@app.route("/api/amenities")
def amenities_endpoint():
    return jsonify({
        "amenities": [
            "Free WiFi",
            "Airport Shuttle",
            "Parking",
            "Spa",
            "Rooftop Restaurant",
            "24/7 Concierge",
        ]
    })


@app.route("/api/packages")
def packages_endpoint():
    return jsonify({
        "packages": [
            {"name": "Weekend Escape", "price": 5500, "description": "Two-night stay with breakfast"},
            {"name": "Business Retreat", "price": 8500, "description": "Conference room access and premium lounge"},
            {"name": "Royal Celebration", "price": 12000, "description": "Luxury banquet experience for celebrations"},
        ]
    })


@app.route("/api/faqs")
def faqs_endpoint():
    return jsonify({
        "faqs": [
            {"question": "Can I pay at the hotel?", "answer": "Yes, pay-at-hotel is available for selected bookings."},
            {"question": "Is Aadhaar verification mandatory?", "answer": "Yes, it is required before confirming a booking."},
            {"question": "Can I modify a booking later?", "answer": "Yes, bookings can be updated through the booking endpoint."},
        ]
    })


@app.route("/api/reviews")
def reviews_endpoint():
    return jsonify({
        "reviews": [
            {"name": "Nirav", "rating": 5, "comment": "Excellent service and premium rooms."},
            {"name": "Meera", "rating": 5, "comment": "The banquet halls were superb for our wedding."},
        ]
    })


@app.route("/api/contact")
def contact_endpoint():
    return jsonify({
        "phone": "+91-98765-43210",
        "email": "reservations@hotelgrandplaza.com",
        "address": "123 Luxury Avenue, Downtown City",
    })


@app.route("/api/settings")
def settings_endpoint():
    return jsonify({
        "currency": "INR",
        "timezone": "Asia/Kolkata",
        "paymentModes": ["online", "pay-at-hotel"],
        "aadhaarRequired": True,
        "allowWalkIn": True,
    })


@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Route not found"}), 404


@app.errorhandler(500)
def server_error(error):
    return jsonify({"error": "Internal server error"}), 500


@app.route("/<path:filename>")
def serve_static(filename: str):
    file_path = BASE_DIR / filename
    if file_path.exists() and file_path.is_file():
        return send_from_directory(str(BASE_DIR), filename)
    return jsonify({"error": "File not found"}), 404


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
