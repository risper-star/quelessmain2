from django.db import models
from django.utils import timezone
import uuid


class Service(models.Model):
    """Different services offered (banking, medical, Huduma services)"""
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    average_service_time = models.IntegerField(default=15, help_text="Average time in minutes")
    is_active = models.BooleanField(default=True)
    priority_enabled = models.BooleanField(default=False, help_text="Enable priority queue for this service")
    created_at = models.DateTimeField(auto_now_add=True)
    # Remote booking settings
    allow_remote_booking = models.BooleanField(default=True, help_text="Allow customers to book remotely")
    remote_booking_hours = models.JSONField(default=dict, help_text="Operating hours for remote booking: {'start': '08:00', 'end': '17:00'}")
    max_remote_days_ahead = models.IntegerField(default=7, help_text="How many days ahead can be booked")

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']


class Counter(models.Model):
    """Service counters/counters"""
    number = models.CharField(max_length=10)
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name='counters')
    is_active = models.BooleanField(default=True)
    current_ticket = models.OneToOneField('Ticket', null=True, blank=True, on_delete=models.SET_NULL, related_name='serving_counter')
    staff_name = models.CharField(max_length=100, blank=True)
    
    def __str__(self):
        return f"Counter {self.number} - {self.service.name}"

    class Meta:
        ordering = ['number']


class Ticket(models.Model):
    """Queue tickets with status tracking"""
    STATUS_CHOICES = [
        ('waiting', 'Waiting'),
        ('called', 'Called'),
        ('serving', 'Serving'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
        ('no_show', 'No Show'),
    ]
    
    PRIORITY_CHOICES = [
        ('normal', 'Normal'),
        ('elderly', 'Elderly'),
        ('pregnant', 'Pregnant'),
        ('disability', 'Disability'),
        ('vip', 'VIP'),
    ]
    
    BOOKING_TYPE_CHOICES = [
        ('walk_in', 'Walk-in'),
        ('remote', 'Remote Booking'),
        ('appointment', 'Scheduled Appointment'),
    ]

    ticket_number = models.CharField(max_length=20, unique=True)
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name='tickets')
    counter = models.ForeignKey(Counter, null=True, blank=True, on_delete=models.SET_NULL, related_name='tickets')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='waiting')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='normal')
    booking_type = models.CharField(max_length=20, choices=BOOKING_TYPE_CHOICES, default='walk_in')
    
    issued_at = models.DateTimeField(auto_now_add=True)
    called_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    customer_name = models.CharField(max_length=100, blank=True)
    customer_phone = models.CharField(max_length=20, blank=True)
    notes = models.TextField(blank=True)
    
    # Wait time tracking
    estimated_wait_minutes = models.IntegerField(default=0)
    actual_wait_minutes = models.IntegerField(default=0)
    
    # Remote booking fields
    scheduled_datetime = models.DateTimeField(null=True, blank=True, help_text="Scheduled time for remote/appointment bookings")
    check_in_time = models.DateTimeField(null=True, blank=True, help_text="When customer checked in at premises")
    is_checked_in = models.BooleanField(default=False, help_text="Whether remote booking has been checked in")
    
    # QR Code fields
    qr_code_data = models.CharField(max_length=255, blank=True, unique=True, help_text="Unique QR code identifier")
    
    # Notification preferences
    notify_sms = models.BooleanField(default=True, help_text="Send SMS notifications")
    notify_whatsapp = models.BooleanField(default=False, help_text="Send WhatsApp notifications")
    notification_sent = models.JSONField(default=dict, help_text="Track sent notifications: {'reminder': datetime, 'due': datetime}")
    
    # Position tracking
    queue_position = models.IntegerField(default=0, help_text="Position in queue when created")
    position_when_called = models.IntegerField(default=0, help_text="Queue position when ticket was called")
    
    def __str__(self):
        return f"{self.ticket_number} - {self.service.name}"

    def save(self, *args, **kwargs):
        if not self.ticket_number:
            # Generate unique ticket number: SVC-YYYYMMDD-XXXX
            date_str = timezone.now().strftime('%Y%m%d')
            last_today = Ticket.objects.filter(
                ticket_number__startswith=f'{self.service.name[:3].upper()}-{date_str}'
            ).order_by('-ticket_number').first()
            
            if last_today:
                try:
                    last_num = int(last_today.ticket_number.split('-')[-1])
                    new_num = last_num + 1
                except:
                    new_num = 1
            else:
                new_num = 1
            
            self.ticket_number = f'{self.service.name[:3].upper()}-{date_str}-{new_num:04d}'
        
        # Generate unique QR code data if not exists
        if not self.qr_code_data:
            self.qr_code_data = str(uuid.uuid4())
        
        super().save(*args, **kwargs)

    @property
    def wait_time(self):
        """Calculate current wait time in minutes"""
        if self.status in ['waiting', 'called']:
            delta = timezone.now() - self.issued_at
            return int(delta.total_seconds() / 60)
        return self.actual_wait_minutes


class QueueStats(models.Model):
    """Daily statistics for queue monitoring"""
    date = models.DateField(unique=True)
    total_tickets = models.IntegerField(default=0)
    served_tickets = models.IntegerField(default=0)
    cancelled_tickets = models.IntegerField(default=0)
    no_show_tickets = models.IntegerField(default=0)
    average_wait_time = models.IntegerField(default=0, help_text="Average wait time in minutes")
    average_service_time = models.IntegerField(default=0, help_text="Average service time in minutes")
    peak_hour = models.CharField(max_length=10, blank=True)
    peak_queue_length = models.IntegerField(default=0)
    
    def __str__(self):
        return f"Stats for {self.date}"
