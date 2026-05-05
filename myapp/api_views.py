from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.db.models import Q, Count
from rest_framework import viewsets, status
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Service, Counter, Ticket, QueueStats
from .serializers import (
    UserSerializer, RegisterSerializer, ServiceSerializer, 
    CounterSerializer, TicketSerializer, TicketCreateSerializer,
    QueueStatsSerializer, DashboardStatsSerializer
)


# ==================== Authentication Views ====================

def login_view(request):
    """User login view"""
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f'Welcome back, {user.username}!')
            return redirect('home')
        else:
            messages.error(request, 'Invalid username or password')
    
    return render(request, 'myapp/login.html')


def register_view(request):
    """User registration view"""
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        password_confirm = request.POST.get('password_confirm')
        first_name = request.POST.get('first_name', '')
        last_name = request.POST.get('last_name', '')
        
        if password != password_confirm:
            messages.error(request, 'Passwords do not match')
            return redirect('register')
        
        from django.contrib.auth.models import User
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists')
            return redirect('register')
        
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        login(request, user)
        messages.success(request, 'Registration successful!')
        return redirect('home')
    
    return render(request, 'myapp/register.html')


@login_required
def logout_view(request):
    """User logout view"""
    logout(request)
    messages.success(request, 'You have been logged out')
    return redirect('home')


# ==================== REST API Views ====================

class ServiceViewSet(viewsets.ModelViewSet):
    """API endpoint for services"""
    queryset = Service.objects.all()
    serializer_class = ServiceSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        queryset = Service.objects.all()
        is_active = self.request.query_params.get('is_active')
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() == 'true')
        return queryset


class CounterViewSet(viewsets.ModelViewSet):
    """API endpoint for counters"""
    queryset = Counter.objects.all()
    serializer_class = CounterSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        queryset = Counter.objects.select_related('service', 'current_ticket')
        service_id = self.request.query_params.get('service_id')
        if service_id:
            queryset = queryset.filter(service_id=service_id)
        is_active = self.request.query_params.get('is_active')
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() == 'true')
        return queryset


class TicketViewSet(viewsets.ModelViewSet):
    """API endpoint for tickets"""
    queryset = Ticket.objects.all()
    serializer_class = TicketSerializer
    permission_classes = [IsAuthenticated]
    
    def get_serializer_class(self):
        if self.action == 'create':
            return TicketCreateSerializer
        return TicketSerializer
    
    def get_queryset(self):
        queryset = Ticket.objects.select_related('service', 'counter')
        
        # Filter by status
        ticket_status = self.request.query_params.get('status')
        if ticket_status:
            queryset = queryset.filter(status=ticket_status)
        
        # Filter by service
        service_id = self.request.query_params.get('service_id')
        if service_id:
            queryset = queryset.filter(service_id=service_id)
        
        # Filter by date
        date = self.request.query_params.get('date')
        if date:
            queryset = queryset.filter(issued_at__date=date)
        
        return queryset.order_by('-issued_at')
    
    @action(detail=False, methods=['get'])
    def my_tickets(self, request):
        """Get current user's tickets"""
        phone = request.query_params.get('phone')
        if not phone:
            return Response({'error': 'Phone number required'}, status=400)
        
        tickets = Ticket.objects.filter(customer_phone=phone).order_by('-issued_at')
        serializer = self.get_serializer(tickets, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def call(self, request, pk=None):
        """Call a ticket"""
        ticket = self.get_object()
        ticket.status = 'called'
        ticket.called_at = timezone.now()
        ticket.save()
        return Response({'status': 'called', 'ticket_number': ticket.ticket_number})
    
    @action(detail=True, methods=['post'])
    def start(self, request, pk=None):
        """Start serving a ticket"""
        ticket = self.get_object()
        ticket.status = 'serving'
        ticket.started_at = timezone.now()
        ticket.save()
        return Response({'status': 'serving', 'ticket_number': ticket.ticket_number})
    
    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """Complete a ticket"""
        ticket = self.get_object()
        ticket.status = 'completed'
        ticket.completed_at = timezone.now()
        
        if ticket.called_at:
            ticket.actual_wait_minutes = int((ticket.started_at - ticket.called_at).total_seconds() / 60)
        else:
            ticket.actual_wait_minutes = int((ticket.started_at - ticket.issued_at).total_seconds() / 60)
        
        ticket.save()
        return Response({'status': 'completed', 'ticket_number': ticket.ticket_number})
    
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Cancel a ticket"""
        ticket = self.get_object()
        ticket.status = 'cancelled'
        ticket.save()
        return Response({'status': 'cancelled', 'ticket_number': ticket.ticket_number})


class QueueStatsViewSet(viewsets.ModelViewSet):
    """API endpoint for queue statistics"""
    queryset = QueueStats.objects.all()
    serializer_class = QueueStatsSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        queryset = QueueStats.objects.all()
        date_from = self.request.query_params.get('date_from')
        date_to = self.request.query_params.get('date_to')
        
        if date_from:
            queryset = queryset.filter(date__gte=date_from)
        if date_to:
            queryset = queryset.filter(date__lte=date_to)
        
        return queryset.order_by('-date')


# ==================== API Endpoints ====================

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dashboard_stats(request):
    """Get dashboard statistics"""
    today = timezone.now().date()
    
    stats = {
        'total_services': Service.objects.filter(is_active=True).count(),
        'total_counters': Counter.objects.count(),
        'active_counters': Counter.objects.filter(is_active=True).count(),
        'waiting_tickets': Ticket.objects.filter(status='waiting').count(),
        'called_tickets': Ticket.objects.filter(status='called').count(),
        'serving_tickets': Ticket.objects.filter(status='serving').count(),
        'completed_today': Ticket.objects.filter(issued_at__date=today, status='completed').count(),
        'avg_wait_time': 0,
    }
    
    # Calculate average wait time
    completed = Ticket.objects.filter(issued_at__date=today, status='completed')
    if completed.exists():
        stats['avg_wait_time'] = sum(t.actual_wait_minutes for t in completed) // completed.count()
    
    serializer = DashboardStatsSerializer(stats)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def queue_status_api(request):
    """Get queue status for all services (public API)"""
    services = Service.objects.filter(is_active=True)
    
    data = []
    for service in services:
        waiting = Ticket.objects.filter(service=service, status='waiting').order_by('priority', 'issued_at')
        called = Ticket.objects.filter(service=service, status='called').first()
        serving = Ticket.objects.filter(service=service, status='serving').first()
        
        data.append({
            'service': {
                'id': service.id,
                'name': service.name,
                'average_service_time': service.average_service_time,
            },
            'waiting_count': waiting.count(),
            'waiting_tickets': [
                {'ticket_number': t.ticket_number, 'priority': t.priority, 'wait_time': t.wait_time}
                for t in waiting[:5]
            ],
            'called_ticket': {
                'ticket_number': called.ticket_number,
                'counter': called.counter.number if called.counter else None
            } if called else None,
            'serving_ticket': {
                'ticket_number': serving.ticket_number,
                'counter': serving.counter.number if serving.counter else None
            } if serving else None,
        })
    
    return Response({'services': data, 'timestamp': timezone.now().isoformat()})


@api_view(['POST'])
@permission_classes([AllowAny])
def api_create_ticket(request):
    """API endpoint to create a new ticket"""
    serializer = TicketCreateSerializer(data=request.data)
    if serializer.is_valid():
        ticket = serializer.save()
        return Response({
            'success': True,
            'ticket': TicketSerializer(ticket).data
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['GET'])
@permission_classes([AllowAny])
def api_check_ticket(request):
    """API endpoint to check ticket status"""
    ticket_number = request.query_params.get('ticket_number')
    if not ticket_number:
        return Response({'error': 'ticket_number required'}, status=400)
    
    try:
        ticket = Ticket.objects.get(ticket_number=ticket_number)
        serializer = TicketSerializer(ticket)
        return Response(serializer.data)
    except Ticket.DoesNotExist:
        return Response({'error': 'Ticket not found'}, status=404)


class RegisterAPIView(APIView):
    """API endpoint for user registration"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            return Response({
                'success': True,
                'user': UserSerializer(user).data
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoginAPIView(APIView):
    """API endpoint for user login"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        
        user = authenticate(username=username, password=password)
        if user:
            return Response({
                'success': True,
                'user': UserSerializer(user).data
            })
        return Response({'error': 'Invalid credentials'}, status=401)


# ==================== Remote Booking & QR API ====================

@api_view(['POST'])
@permission_classes([AllowAny])
def api_remote_booking(request):
    """API endpoint for remote booking"""
    from .utils.qr_utils import generate_ticket_qr
    
    service_id = request.data.get('service_id')
    customer_name = request.data.get('customer_name', '')
    customer_phone = request.data.get('customer_phone', '')
    priority = request.data.get('priority', 'normal')
    booking_type = request.data.get('booking_type', 'remote')
    scheduled_date = request.data.get('scheduled_date')
    scheduled_time = request.data.get('scheduled_time')
    
    try:
        service = Service.objects.get(id=service_id, is_active=True)
        if not service.allow_remote_booking:
            return Response({'error': 'Remote booking not available for this service'}, status=400)
    except Service.DoesNotExist:
        return Response({'error': 'Service not found'}, status=404)
    
    # Calculate queue position
    waiting_count = Ticket.objects.filter(service=service, status='waiting').count()
    if priority != 'normal':
        priority_waiting = Ticket.objects.filter(service=service, status='waiting').exclude(priority='normal').count()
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
            scheduled_datetime = timezone.make_aware(scheduled_datetime)
        except ValueError:
            return Response({'error': 'Invalid date/time format'}, status=400)
    
    # Create ticket
    ticket = Ticket.objects.create(
        service=service,
        customer_name=customer_name,
        customer_phone=customer_phone,
        priority=priority,
        booking_type=booking_type,
        scheduled_datetime=scheduled_datetime,
        estimated_wait_minutes=estimated_wait,
        queue_position=queue_position,
        status='waiting',
        notify_sms=request.data.get('notify_sms', True),
        notify_whatsapp=request.data.get('notify_whatsapp', False),
    )
    
    # Generate QR code
    qr_image = generate_ticket_qr(ticket)
    
    # Send notification
    try:
        from myapp.notifications import notification_service
        notification_service.send_ticket_created(ticket)
    except Exception as e:
        pass
    
    return Response({
        'success': True,
        'ticket': TicketSerializer(ticket).data,
        'qr_code': qr_image
    }, status=status.HTTP_201_CREATED)


@api_view(['POST'])
@permission_classes([AllowAny])
def api_qr_check_in(request):
    """API endpoint for QR code check-in"""
    from .utils.qr_utils import validate_qr_code, QRCheckInHandler
    
    qr_data = request.data.get('qr_code') or request.data.get('qr_code_data')
    if not qr_data:
        return Response({'error': 'qr_code required'}, status=400)
    
    result = QRCheckInHandler.process_check_in(qr_data)
    return Response(result)


@api_view(['GET'])
@permission_classes([AllowAny])
def api_available_slots(request):
    """API endpoint to get available time slots for booking"""
    service_id = request.query_params.get('service_id')
    date = request.query_params.get('date')
    
    if not service_id or not date:
        return Response({'error': 'service_id and date required'}, status=400)
    
    try:
        service = Service.objects.get(id=service_id)
    except Service.DoesNotExist:
        return Response({'error': 'Service not found'}, status=404)
    
    from datetime import datetime, timedelta
    from django.utils.dateparse import parse_date
    
    try:
        booking_date = parse_date(date)
    except:
        return Response({'error': 'Invalid date format'}, status=400)
    
    # Get existing bookings for that date
    existing = Ticket.objects.filter(
        service=service,
        booking_type='appointment',
        scheduled_datetime__date=booking_date,
        status__in=['waiting', 'called', 'serving']
    )
    
    # Generate available slots (9 AM - 5 PM)
    slots = []
    start_hour = 9
    end_hour = 17
    
    for hour in range(start_hour, end_hour):
        slot_time = datetime.combine(booking_date, datetime.min.time().replace(hour=hour))
        slot_count = existing.filter(scheduled_datetime__hour=hour).count()
        max_per_hour = service.counters.filter(is_active=True).count() or 1
        
        slots.append({
            'time': f"{hour:02d}:00",
            'available': slot_count < max_per_hour,
            'remaining': max_per_hour - slot_count
        })
    
    return Response({'date': date, 'slots': slots})