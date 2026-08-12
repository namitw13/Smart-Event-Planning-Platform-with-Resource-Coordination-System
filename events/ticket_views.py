import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse, HttpResponseNotFound
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.generic import ListView, DetailView

from .models import Ticket, EventMember, Event
from .mixins import RoleRequiredMixin
from .permissions import get_role, is_admin, is_organizer
from .notify import notify
from .ticketing import build_qr_payload, parse_qr_payload, render_qr_png, decode_qr_image


def _owns_ticket_event(user, ticket):
    return is_admin(user) or ticket.event.created_user_id == user.id


# ---------------------------------------------------------------------------
# Ticket viewing — owner, or the Admin/Organizer who owns the event
# ---------------------------------------------------------------------------

class TicketDetailView(LoginRequiredMixin, DetailView):
    login_url = 'login'
    model = Ticket
    slug_field = 'ticket_uuid'
    slug_url_kwarg = 'ticket_uuid'
    template_name = 'events/ticket_detail.html'
    context_object_name = 'ticket'

    def get_object(self, queryset=None):
        ticket = get_object_or_404(Ticket, ticket_uuid=self.kwargs['ticket_uuid'])
        if ticket.user_id != self.request.user.id and not _owns_ticket_event(self.request.user, ticket):
            raise PermissionDenied("You don't have access to this ticket.")
        return ticket


@login_required(login_url='login')
def ticket_qr_image(request, ticket_uuid):
    ticket = get_object_or_404(Ticket, ticket_uuid=ticket_uuid)
    if ticket.user_id != request.user.id and not _owns_ticket_event(request.user, ticket):
        raise PermissionDenied("You don't have access to this ticket.")
    png_bytes = render_qr_png(build_qr_payload(ticket))
    return HttpResponse(png_bytes, content_type='image/png')


@login_required(login_url='login')
def download_ticket_qr(request, ticket_uuid):
    """Standalone QR-only download (PNG) — separate from the PDF, so the
    file can be uploaded straight back into QR Verification without any
    extra ticket details/text confusing the image scan."""
    ticket = get_object_or_404(Ticket, ticket_uuid=ticket_uuid)
    if ticket.user_id != request.user.id and not _owns_ticket_event(request.user, ticket):
        raise PermissionDenied("You don't have access to this ticket.")
    png_bytes = render_qr_png(build_qr_payload(ticket))
    response = HttpResponse(png_bytes, content_type='image/png')
    response['Content-Disposition'] = f'attachment; filename="{ticket.ticket_id}-qr.png"'
    return response


@login_required(login_url='login')
def download_ticket_pdf(request, ticket_uuid):
    ticket = get_object_or_404(Ticket, ticket_uuid=ticket_uuid)
    if ticket.user_id != request.user.id and not _owns_ticket_event(request.user, ticket):
        raise PermissionDenied("You don't have access to this ticket.")

    from reportlab.lib.pagesizes import A5
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    import io

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A5)
    width, height = A5

    c.setFillColorRGB(0.078, 0.094, 0.122)
    c.rect(0, height - 28 * mm, width, 28 * mm, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont('Helvetica-Bold', 16)
    c.drawString(14 * mm, height - 16 * mm, 'Eventory')
    c.setFont('Helvetica', 9)
    c.drawString(14 * mm, height - 22 * mm, 'Digital Event Ticket')

    y = height - 40 * mm
    c.setFillColorRGB(0, 0, 0)
    c.setFont('Helvetica-Bold', 13)
    c.drawString(14 * mm, y, ticket.event.name)
    y -= 8 * mm

    rows = [
        ('Ticket ID', ticket.ticket_id),
        ('Event UID', str(ticket.event.uid)),
        ('Participant', ticket.user.get_full_name() or ticket.user.username),
        ('Email', ticket.user.email or '\u2014'),
        ('Organizer', ticket.event.created_user.username if ticket.event.created_user else '\u2014'),
        ('Event date', str(ticket.event.start_date)),
        ('Venue', ticket.event.venue),
        ('Registration status', ticket.registration.attend_status.title()),
        ('Ticket status', ticket.get_status_display()),
        ('Generated', ticket.generated_at.strftime('%b %d, %Y %H:%M')),
    ]
    c.setFont('Helvetica', 9)
    for label, value in rows:
        c.setFont('Helvetica-Bold', 9)
        c.drawString(14 * mm, y, f'{label}:')
        c.setFont('Helvetica', 9)
        c.drawString(45 * mm, y, str(value))
        y -= 6 * mm

    qr_bytes = render_qr_png(build_qr_payload(ticket))
    qr_reader = ImageReader(io.BytesIO(qr_bytes))
    qr_size = 45 * mm
    c.drawImage(qr_reader, width - qr_size - 14 * mm, 14 * mm, qr_size, qr_size)
    c.setFont('Helvetica', 7)
    c.drawCentredString(width - qr_size / 2 - 14 * mm, 10 * mm, 'Scan at check-in')

    c.showPage()
    c.save()
    buf.seek(0)

    response = HttpResponse(buf.read(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{ticket.ticket_id}.pdf"'
    return response


class MyTicketsListView(LoginRequiredMixin, ListView):
    login_url = 'login'
    model = Ticket
    template_name = 'events/my_tickets.html'
    context_object_name = 'tickets'

    def get_queryset(self):
        return Ticket.objects.filter(user=self.request.user).select_related('event', 'registration')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Registrations that are still pending approval have no Ticket yet —
        # show them too so "My Tickets" reflects every registration, not
        # just the approved ones.
        ticketed_ids = set(Ticket.objects.filter(user=self.request.user).values_list('registration_id', flat=True))
        context['pending_registrations'] = EventMember.objects.filter(
            user=self.request.user, attend_status='waiting'
        ).exclude(pk__in=ticketed_ids).select_related('event')
        return context


# ---------------------------------------------------------------------------
# QR Verification / Attendance Scanner — Admin (any event) / Organizer
# (own events only)
# ---------------------------------------------------------------------------

@login_required(login_url='login')
def qr_verification(request):
    role = get_role(request.user)
    if role not in ('admin', 'organizer'):
        raise PermissionDenied("Only Admins and Organizers can verify tickets.")

    result = None
    ticket_for_action = None

    if request.method == 'POST' and request.POST.get('action') == 'verify':
        raw_payload = None
        if request.FILES.get('qr_image'):
            raw_payload = decode_qr_image(request.FILES['qr_image'])
            if raw_payload is None:
                result = {'ok': False, 'title': 'Invalid Ticket', 'message': 'No QR code could be read from that image. You can paste the verification token instead \u2014 it works exactly the same way.'}
        elif request.POST.get('token', '').strip():
            raw_payload = request.POST.get('token').strip()
        else:
            result = {'ok': False, 'title': 'Invalid Ticket', 'message': 'Upload a QR image or paste a ticket token.'}

        if raw_payload is not None and result is None:
            result, ticket_for_action = _verify_payload(request.user, raw_payload)

    context = {'result': result, 'ticket_for_action': ticket_for_action}
    return render(request, 'events/qr_verification.html', context)


def _verify_payload(user, raw_payload):
    """Returns (result_dict, ticket_or_None). Isolated so the dummy
    parsing/lookup logic here is the obvious place to replace with real
    signature verification later."""
    token = None
    # Accept either the full JSON QR payload, or a bare pasted token string.
    try:
        data = parse_qr_payload(raw_payload)
        token = data.get('token')
    except (ValueError, json.JSONDecodeError):
        token = raw_payload  # treat as a bare pasted token

    if not token:
        return {'ok': False, 'title': 'Invalid Ticket', 'message': 'That QR code or token could not be read.'}, None

    ticket = Ticket.objects.select_related('event', 'user', 'registration').filter(token=token).first()
    if ticket is None:
        # Tolerate pasting the Ticket ID or the raw ticket UUID instead of
        # the verification token — easy to mix up, and there's no reason
        # to fail verification just because the wrong-but-still-unique
        # identifier was pasted.
        ticket = Ticket.objects.select_related('event', 'user', 'registration').filter(ticket_id=token).first()
    if ticket is None:
        try:
            ticket = Ticket.objects.select_related('event', 'user', 'registration').filter(ticket_uuid=token).first()
        except (ValueError, TypeError):
            pass
    if ticket is None:
        return {'ok': False, 'title': 'Ticket Not Found', 'message': 'No ticket matches this code.'}, None

    if is_organizer(user) and ticket.event.created_user_id != user.id:
        return {'ok': False, 'title': 'Invalid Ticket', 'message': 'This ticket belongs to another organizer\u2019s event.'}, None

    if ticket.registration.attend_status != 'attending':
        return {'ok': False, 'title': 'Registration Not Approved', 'message': 'This registration hasn\u2019t been approved yet.'}, None

    if ticket.status != 'active' or ticket.checked_in:
        return {'ok': False, 'title': 'Ticket Already Used', 'message': f'Checked in at {ticket.checked_in_at.strftime("%b %d, %Y %H:%M") if ticket.checked_in_at else "an earlier time"}.'}, ticket

    return {
        'ok': True, 'title': 'Ticket Valid',
        'participant': ticket.user.get_full_name() or ticket.user.username,
        'event': ticket.event.name,
        'registration_status': ticket.registration.get_attend_status_display(),
        'ticket_status': ticket.get_status_display(),
    }, ticket


@login_required(login_url='login')
def mark_attendance(request, ticket_uuid):
    role = get_role(request.user)
    if role not in ('admin', 'organizer'):
        raise PermissionDenied("Only Admins and Organizers can mark attendance.")

    ticket = get_object_or_404(Ticket, ticket_uuid=ticket_uuid)
    if is_organizer(request.user) and ticket.event.created_user_id != request.user.id:
        raise PermissionDenied("This ticket belongs to another organizer's event.")
    if ticket.event.is_completed and role == 'organizer':
        raise PermissionDenied(
            "This event has already ended. Only an Admin can mark attendance on a completed event."
        )

    if request.method == 'POST':
        if ticket.checked_in:
            messages.warning(request, 'This ticket has already been used.')
        else:
            ticket.checked_in = True
            ticket.checked_in_at = timezone.now()
            ticket.checked_in_by = request.user
            ticket.status = 'used'
            ticket.save()
            notify(ticket.user, 'event_starts_today', f'Checked in to "{ticket.event.name}"',
                   'Attendance recorded.', link=f'/events/tickets/{ticket.ticket_uuid}/')
            messages.success(request, 'Attendance successfully recorded.')
    return redirect('qr-verification')


# ---------------------------------------------------------------------------
# Admin — All Tickets, Attendance Reports
# ---------------------------------------------------------------------------

class AllTicketsListView(LoginRequiredMixin, RoleRequiredMixin, ListView):
    login_url = 'login'
    allowed_roles = ['admin']
    model = Ticket
    template_name = 'events/all_tickets.html'
    context_object_name = 'tickets'

    def get_queryset(self):
        return Ticket.objects.select_related('event', 'user', 'registration').order_by('-generated_at')


@login_required(login_url='login')
def attendance_reports(request):
    if get_role(request.user) != 'admin':
        raise PermissionDenied("Attendance reports are Admin-only.")

    total_registered = EventMember.objects.exclude(attend_status='cancelled').count()
    checked_in = Ticket.objects.filter(checked_in=True).count()
    pending_checkins = Ticket.objects.filter(checked_in=False, status='active').count()
    pending_approval = EventMember.objects.filter(attend_status='waiting').count()
    total_tickets = Ticket.objects.count()
    percentage = round((checked_in / total_tickets) * 100, 1) if total_tickets else 0

    context = {
        'stats': {
            'registered': total_registered,
            'checked_in': checked_in,
            'pending_checkins': pending_checkins,
            'pending_approval': pending_approval,
            'percentage': percentage,
        },
        'recent_checkins': Ticket.objects.filter(checked_in=True).select_related('event', 'user').order_by('-checked_in_at')[:10],
    }
    return render(request, 'events/attendance_reports.html', context)
