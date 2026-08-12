"""
Digital ticketing helpers, deliberately isolated from views/models so this
is the one place to touch when swapping the dummy token scheme for real
signed tokens, or swapping pyzbar for a different/native QR decoder.

Dummy security note: `generate_token()` is a SHA-256 hash, not a signed or
expiring credential. It's unguessable enough for a prototype but is not a
substitute for real signing (e.g. HMAC with rotation/expiry) before this
ever handles real attendee data.
"""
import hashlib
import io
import json

from django.conf import settings
from django.utils import timezone

import qrcode


def create_ticket_for_registration(member):
    """Generate a Ticket for an approved EventMember. Called once, from
    approve_registration — idempotent in case it's ever called twice."""
    from .models import Ticket
    import uuid as uuid_module

    existing = Ticket.objects.filter(registration=member).first()
    if existing:
        return existing

    ticket_uuid = uuid_module.uuid4()
    token = generate_token(ticket_uuid, member.event.uid, member.pk)
    return Ticket.objects.create(
        ticket_uuid=ticket_uuid,
        registration=member,
        event=member.event,
        user=member.user,
        token=token,
        status="active",
    )


def generate_token(ticket_uuid, event_uid, registration_id):
    raw = f"{ticket_uuid}:{event_uid}:{registration_id}:{settings.SECRET_KEY}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def build_qr_payload(ticket):
    """What actually gets encoded into the QR image."""
    payload = {
        "v": 1,
        "ticket": str(ticket.ticket_uuid),
        "event_uid": ticket.event.uid,
        "reg_id": ticket.registration_id,
        "token": ticket.token,
        "ts": ticket.generated_at.isoformat() if ticket.generated_at else timezone.now().isoformat(),
    }
    return json.dumps(payload, separators=(",", ":"))


def parse_qr_payload(raw):
    """Returns the decoded dict, or raises ValueError on anything malformed.
    This is the swap point for real signature/expiry verification later —
    right now it only checks shape, not authenticity beyond the token
    string matching what's stored on the Ticket row."""
    data = json.loads(raw)
    required = {"ticket", "event_uid", "reg_id", "token"}
    if not required.issubset(data.keys()):
        raise ValueError("Malformed QR payload")
    return data


def render_qr_png(data_str):
    """Render a QR code PNG for the given payload string. Returns bytes."""
    img = qrcode.make(data_str, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def decode_qr_image(file_obj):
    """Decode an uploaded image file and return the embedded string, or
    None if no QR code could be found (or decoding isn't available in this
    environment at all). Isolated import so the rest of the app doesn't
    hard-depend on pyzbar/PIL at import time — this is the literal swap
    point mentioned in the phase spec for a real scanner library later.

    Windows note: since Python 3.8, Windows stopped implicitly searching a
    DLL's own folder for *its* dependencies (a security change), which
    breaks pyzbar's bundled libzbar-64.dll unless that folder is
    explicitly added to the DLL search path first. os.add_dll_directory
    only exists on Windows/3.8+; guarded so this is a no-op elsewhere.
    """
    import os

    if hasattr(os, 'add_dll_directory'):
        try:
            import pyzbar
            pyzbar_dir = os.path.dirname(pyzbar.__file__)
            os.add_dll_directory(pyzbar_dir)
        except Exception:
            pass  # fall through — the import below will surface the real error if it still fails

    try:
        from PIL import Image
        from pyzbar.pyzbar import decode as zbar_decode
    except Exception:
        # pyzbar/libzbar genuinely unavailable in this environment — don't
        # crash the request, just report "couldn't read" so the person can
        # fall back to pasting the token instead.
        return None

    try:
        image = Image.open(file_obj)
    except Exception:
        return None

    results = zbar_decode(image)
    if not results:
        return None
    return results[0].data.decode("utf-8", errors="ignore")
