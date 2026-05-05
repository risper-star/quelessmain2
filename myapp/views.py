from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from django.contrib import messages
from django.db.models import Q, Count
from .models import Service, Counter, Ticket, QueueStats
from .forms import TicketForm
import json


def home(request):
    """Main dashboard showing all services and queue status"""
    services = Service.objects.filter(is_active=True).prefetch_related('counters')
    waiting_tickets = Ticket.objects.filter(status='waiting').select_related('service', 'counter')
    
    context = {
        'services': services,
        'waiting_count': waiting_tickets.count(),
        'waiting_tickets': waiting_tickets[:10],
    }
    return render(request, 'myapp/home.html', context)


def edit_ticket(request, ticket_id):
    ticket = get_object_or_404(Ticket, id=ticket_id)
    if request.method == 'POST':
        form = TicketForm(request.POST, instance=ticket)
        if form.is_valid():
            form.save()
            messages.success(request, f'Ticket {ticket.ticket_number} updated successfully.')
            return redirect('home')
    else:
        form = TicketForm(instance=ticket)

    return render(request, 'myapp/edit_ticket.html', {
        'ticket': ticket,
        'form': form,
    })


def delete_ticket(request, ticket_id):
    ticket = get_object_or_404(Ticket, id=ticket_id)
    if request.method == 'POST':
        ticket_number = ticket.ticket_number
        ticket.delete()
        messages.success(request, f'Ticket {ticket_number} deleted successfully.')
    return redirect('home')


def get_ticket(request):
    """Issue a new ticket to a customer"""
    if request.method == 'POST':
        service_id = request.POST.get('service_id')
        customer_name = request.POST.get('customer_name', '')
        customer_phone = request.POST.get('customer_phone', '')
        priority = request.POST.get('priority', 'normal')
        
        service = get_object_or_404(Service, id=service_id, is_active=True)
        
        # Calculate estimated wait time
        waiting_ahead = Ticket.objects.filter(
            service=service,
            status='waiting'
        ).exclude(priority='normal').count()
        
        # Priority customers get in front
        if priority != 'normal':
            waiting_ahead = Ticket.objects.filter(
                service=service,
                status='waiting',
                priority='normal'
            ).count()
        
        estimated_wait = waiting_ahead * service.average_service_time
        
        ticket = Ticket.objects.create(
            service=service,
            customer_name=customer_name,
            customer_phone=customer_phone,
            priority=priority,
            estimated_wait_minutes=estimated_wait,
            status='waiting'
        )
        
        messages.success(request, f'Ticket {ticket.ticket_number} issued! Estimated wait: {estimated_wait} minutes')
        return redirect('home')
    
    services = Service.objects.filter(is_active=True)
    return render(request, 'myapp/get_ticket.html', {'services': services})


def queue_status(request):
    """Real-time queue status for display screens"""
    services = Service.objects.filter(is_active=True).prefetch_related('counters')
    
    queue_data = []
    for service in services:
        waiting = Ticket.objects.filter(service=service, status='waiting').order_by('priority', 'issued_at')
        called = Ticket.objects.filter(service=service, status='called').first()
        serving = Ticket.objects.filter(service=service, status='serving').first()
        
        queue_data.append({
            'service': service,
            'waiting_count': waiting.count(),
            'waiting_tickets': waiting[:5],
            'called_ticket': called,
            'serving_ticket': serving,
        })
    
    return render(request, 'myapp/queue_status.html', {'queue_data': queue_data})


def counter_dashboard(request, counter_id):
    """Counter staff dashboard to manage queue"""
    counter = get_object_or_404(Counter, id=counter_id)
    current_ticket = counter.current_ticket
    
    # Get next waiting ticket (priority customers first)
    next_ticket = Ticket.objects.filter(
        service=counter.service,
        status='waiting'
    ).order_by(
        # Priority order: elderly, pregnant, disability, vip, normal
        Case(
            When(priority='elderly', then=1),
            When(priority='pregnant', then=2),
            When(priority='disability', then=3),
            When(priority='vip', then=4),
            default=5,
        ),
        'issued_at'
    ).first()
    
    waiting_count = Ticket.objects.filter(
        service=counter.service,
        status='waiting'
    ).count()
    
    context = {
        'counter': counter,
        'current_ticket': current_ticket,
        'next_ticket': next_ticket,
        'waiting_count': waiting_count,
    }
    return render(request, 'myapp/counter_dashboard.html', context)


@require_http_methods(["POST"])
def call_next_ticket(request, counter_id):
    """Counter calls the next ticket"""
    counter = get_object_or_404(Counter, id=counter_id)
    
    # Get next waiting ticket
    next_ticket = Ticket.objects.filter(
        service=counter.service,
        status='waiting'
    ).order_by(
        'priority',
        'issued_at'
    ).first()
    
    if next_ticket:
        next_ticket.status = 'called'
        next_ticket.called_at = timezone.now()
        next_ticket.counter = counter
        next_ticket.save()
        
        return JsonResponse({
            'success': True,
            'ticket_number': next_ticket.ticket_number,
            'priority': next_ticket.get_priority_display(),
        })
    
    return JsonResponse({'success': False, 'message': 'No waiting tickets'})


@require_http_methods(["POST"])
def start_service(request, counter_id):
    """Counter starts serving a ticket"""
    counter = get_object_or_404(Counter, id=counter_id)
    ticket_id = request.POST.get('ticket_id')
    
    ticket = get_object_or_404(Ticket, id=ticket_id, counter=counter)
    ticket.status = 'serving'
    ticket.started_at = timezone.now()
    ticket.save()
    
    counter.current_ticket = ticket
    counter.save()
    
    messages.success(request, f'Now serving {ticket.ticket_number}')
    return redirect('counter_dashboard', counter_id=counter_id)


@require_http_methods(["POST"])
def complete_service(request, counter_id):
    """Counter completes serving a ticket"""
    counter = get_object_or_404(Counter, id=counter_id)
    ticket_id = request.POST.get('ticket_id')
    
    ticket = get_object_or_404(Ticket, id=ticket_id)
    ticket.status = 'completed'
    ticket.completed_at = timezone.now()
    
    # Calculate actual wait time
    if ticket.called_at:
        ticket.actual_wait_minutes = int((ticket.started_at - ticket.called_at).total_seconds() / 60)
    else:
        ticket.actual_wait_minutes = int((ticket.started_at - ticket.issued_at).total_seconds() / 60)
    
    ticket.save()
    
    # Clear counter
    counter.current_ticket = None
    counter.save()
    
    messages.success(request, f'Ticket {ticket.ticket_number} completed')
    return redirect('counter_dashboard', counter_id=counter_id)


@require_http_methods(["POST"])
def cancel_ticket(request):
    """Customer cancels their ticket"""
    if request.method == 'POST':
        ticket_number = request.POST.get('ticket_number')
        
        try:
            ticket = Ticket.objects.get(ticket_number=ticket_number)
            ticket.status = 'cancelled'
            ticket.save()
            messages.success(request, f'Ticket {ticket.ticket_number} cancelled')
        except Ticket.DoesNotExist:
            messages.error(request, 'Ticket not found')
        
        return redirect('home')


def my_ticket(request):
    """Customer checks their ticket status"""
    if request.method == 'POST':
        ticket_number = request.POST.get('ticket_number')
        try:
            ticket = Ticket.objects.get(ticket_number=ticket_number)
            return render(request, 'myapp/my_ticket.html', {'ticket': ticket})
        except Ticket.DoesNotExist:
            messages.error(request, 'Ticket not found')
            return redirect('home')
    
    return render(request, 'myapp/my_ticket.html', {})


def statistics(request):
    """View queue statistics and analytics"""
    today = timezone.now().date()
    
    # Get or create today's stats
    stats, _ = QueueStats.objects.get_or_create(date=today)
    
    # Calculate real-time stats
    total_today = Ticket.objects.filter(issued_at__date=today).count()
    served_today = Ticket.objects.filter(issued_at__date=today, status='completed').count()
    waiting_now = Ticket.objects.filter(status='waiting').count()
    
    # Remote booking statistics for the dashboard
    remote_bookings_today = Ticket.objects.filter(issued_at__date=today, booking_type='remote').count()
    appointment_bookings_today = Ticket.objects.filter(issued_at__date=today, booking_type='appointment').count()
    remote_waiting_now = Ticket.objects.filter(
        booking_type__in=['remote', 'appointment'],
        status='waiting'
    ).count()
    remote_completed_today = Ticket.objects.filter(
        issued_at__date=today,
        booking_type__in=['remote', 'appointment'],
        status='completed'
    ).count()

    # Average wait time
    completed_today = Ticket.objects.filter(issued_at__date=today, status='completed')
    avg_wait = 0
    if completed_today.exists():
        avg_wait = sum(t.actual_wait_minutes for t in completed_today) / completed_today.count()
    
    context = {
        'stats': stats,
        'total_today': total_today,
        'served_today': served_today,
        'waiting_now': waiting_now,
        'avg_wait': int(avg_wait),
        'remote_bookings_today': remote_bookings_today,
        'appointment_bookings_today': appointment_bookings_today,
        'remote_waiting_now': remote_waiting_now,
        'remote_completed_today': remote_completed_today,
    }
    return render(request, 'myapp/statistics.html', context)


def api_queue_data(request):
    """API endpoint for real-time queue data"""
    services = Service.objects.filter(is_active=True)
    
    data = []
    for service in services:
        waiting = Ticket.objects.filter(service=service, status='waiting').count()
        called = Ticket.objects.filter(service=service, status='called').count()
        serving = Ticket.objects.filter(service=service, status='serving').count()
        
        data.append({
            'service': service.name,
            'waiting': waiting,
            'called': called,
            'serving': serving,
            'total': waiting + called + serving,
        })
    
    return JsonResponse({'services': data})


def remote_booking(request):
    """Remote booking form - book tickets from anywhere"""
    if request.method == 'POST':
        service_id = request.POST.get('service_id')
        customer_name = request.POST.get('customer_name', '')
        customer_phone = request.POST.get('customer_phone', '')
        priority = request.POST.get('priority', 'normal')
        booking_type = request.POST.get('booking_type', 'remote')
        scheduled_date = request.POST.get('scheduled_date', '')
        scheduled_time = request.POST.get('scheduled_time', '')
        
        service = get_object_or_404(Service, id=service_id, is_active=True)
        
        # Validate remote booking is allowed
        if not service.allow_remote_booking:
            messages.error(request, 'Remote booking is not available for this service')
            return redirect('remote_booking')
        
        # Calculate queue position
        waiting_count = Ticket.objects.filter(
            service=service,
            status='waiting'
        ).count()
        
        # Priority adjustment
        if priority != 'normal':
            priority_waiting = Ticket.objects.filter(
                service=service,
                status='waiting'
            ).exclude(priority='normal').count()
            queue_position = priority_waiting + 1
        else:
            queue_position = waiting_count + 1
        
        estimated_wait = waiting_count * service.average_service_time
        
        # Handle scheduled datetime
        scheduled_datetime = None
        if booking_type == 'appointment' and scheduled_date and scheduled_time:
            from datetime import datetime
            try:
                scheduled_datetime = datetime.strptime(f"{scheduled_date} {scheduled_time}", "%Y-%m-%d %H:%M")
                from django.utils import timezone as tz
                scheduled_datetime = tz.make_aware(scheduled_datetime)
            except ValueError:
                messages.error(request, 'Invalid date/time format')
                return redirect('remote_booking')
        
        # Create the ticket
        ticket = Ticket.objects.create(
            service=service,
            customer_name=customer_name,
            customer_phone=customer_phone,
            priority=priority,
            booking_type=booking_type,
            scheduled_datetime=scheduled_datetime,
            estimated_wait_minutes=estimated_wait,
            queue_position=queue_position,
            status='waiting' if booking_type == 'walk_in' else 'waiting',
            notify_sms=request.POST.get('notify_sms', 'on') == 'on',
            notify_whatsapp=request.POST.get('notify_whatsapp', 'off') == 'on',
        )
        
        # Send notification
        try:
            from myapp.notifications import notification_service
            notification_service.send_ticket_created(ticket)
        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Notification error: {e}")
        
        messages.success(request, f'Remote booking confirmed! Ticket: {ticket.ticket_number}')
        return render(request, 'myapp/booking_confirmation.html', {'ticket': ticket})
    
    # Get services that allow remote booking
    services = Service.objects.filter(is_active=True, allow_remote_booking=True)
    return render(request, 'myapp/remote_booking.html', {'services': services})


def booking_confirmation(request):
    """Show booking confirmation with QR code"""
    ticket_number = request.GET.get('ticket')
    if ticket_number:
        try:
            ticket = Ticket.objects.get(ticket_number=ticket_number)
            # Generate QR code
            try:
                from myapp.utils.qr_utils import generate_ticket_qr
                qr_image = generate_ticket_qr(ticket)
            except:
                qr_image = None
            return render(request, 'myapp/booking_confirmation.html', {'ticket': ticket, 'qr_image': qr_image})
        except Ticket.DoesNotExist:
            pass
    return redirect('home')


def qr_check_in(request, qr_code):
    """Process QR code check-in"""
    from myapp.utils.qr_utils import validate_qr_code, QRCheckInHandler
    
    is_valid, ticket = validate_qr_code(qr_code)
    
    if not is_valid:
        messages.error(request, 'Invalid QR code')
        return redirect('home')
    
    if request.method == 'POST':
        result = QRCheckInHandler.process_check_in(qr_code)
        if result['success']:
            messages.success(request, result['message'])
            return render(request, 'myapp/check_in_success.html', result)
        else:
            messages.error(request, result['message'])
            return redirect('home')
    
    return render(request, 'myapp/qr_check_in.html', {
        'ticket': ticket,
        'qr_code': qr_code
    })


def check_in_by_ticket(request):
    """Manual check-in by ticket number"""
    if request.method == 'POST':
        ticket_number = request.POST.get('ticket_number', '').strip()
        try:
            ticket = Ticket.objects.get(ticket_number=ticket_number)
            if ticket.is_checked_in:
                messages.error(request, 'Already checked in')
            else:
                ticket.is_checked_in = True
                ticket.check_in_time = timezone.now()
                ticket.save()
                messages.success(request, f'Check-in successful for {ticket.ticket_number}')
        except Ticket.DoesNotExist:
            messages.error(request, 'Ticket not found')
    
    return redirect('home')
