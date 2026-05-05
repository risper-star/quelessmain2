from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Service, Counter, Ticket, QueueStats


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User model"""
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']
        extra_kwargs = {'password': {'write_only': True}}


class RegisterSerializer(serializers.ModelSerializer):
    """Serializer for user registration"""
    password = serializers.CharField(write_only=True, min_length=8)
    password_confirm = serializers.CharField(write_only=True)
    
    class Meta:
        model = User
        fields = ['username', 'email', 'password', 'password_confirm', 'first_name', 'last_name']
    
    def validate(self, data):
        if data['password'] != data['password_confirm']:
            raise serializers.ValidationError("Passwords do not match")
        return data
    
    def create(self, validated_data):
        validated_data.pop('password_confirm')
        user = User.objects.create_user(**validated_data)
        return user


class ServiceSerializer(serializers.ModelSerializer):
    """Serializer for Service model"""
    counters_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Service
        fields = ['id', 'name', 'description', 'average_service_time', 'is_active', 'priority_enabled', 
                  'counters_count', 'created_at', 'allow_remote_booking', 'remote_booking_hours', 'max_remote_days_ahead']
    
    def get_counters_count(self, obj):
        return obj.counters.filter(is_active=True).count()


class CounterSerializer(serializers.ModelSerializer):
    """Serializer for Counter model"""
    service_name = serializers.CharField(source='service.name', read_only=True)
    current_ticket_number = serializers.CharField(source='current_ticket.ticket_number', read_only=True)
    
    class Meta:
        model = Counter
        fields = ['id', 'number', 'service', 'service_name', 'is_active', 'staff_name', 'current_ticket', 'current_ticket_number']


class TicketSerializer(serializers.ModelSerializer):
    """Serializer for Ticket model"""
    service_name = serializers.CharField(source='service.name', read_only=True)
    counter_number = serializers.CharField(source='counter.number', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    booking_type_display = serializers.CharField(source='get_booking_type_display', read_only=True)
    wait_time = serializers.IntegerField(read_only=True)
    
    class Meta:
        model = Ticket
        fields = [
            'id', 'ticket_number', 'service', 'service_name', 'counter', 'counter_number',
            'status', 'status_display', 'priority', 'priority_display',
            'booking_type', 'booking_type_display',
            'issued_at', 'called_at', 'started_at', 'completed_at',
            'customer_name', 'customer_phone', 'notes',
            'estimated_wait_minutes', 'actual_wait_minutes', 'wait_time',
            'scheduled_datetime', 'is_checked_in', 'check_in_time',
            'qr_code_data', 'queue_position', 'position_when_called',
            'notify_sms', 'notify_whatsapp', 'notification_sent'
        ]


class TicketCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating tickets"""
    class Meta:
        model = Ticket
        fields = ['service', 'priority', 'customer_name', 'customer_phone', 'notes', 
                  'booking_type', 'scheduled_datetime', 'notify_sms', 'notify_whatsapp']
    
    def create(self, validated_data):
        # Get service and calculate estimated wait
        service = validated_data['service']
        waiting_ahead = Ticket.objects.filter(service=service, status='waiting').count()
        estimated_wait = waiting_ahead * service.average_service_time
        
        ticket = Ticket.objects.create(
            **validated_data,
            estimated_wait_minutes=estimated_wait,
            status='waiting'
        )
        return ticket


class QueueStatsSerializer(serializers.ModelSerializer):
    """Serializer for QueueStats model"""
    class Meta:
        model = QueueStats
        fields = [
            'id', 'date', 'total_tickets', 'served_tickets', 'cancelled_tickets', 
            'no_show_tickets', 'average_wait_time', 'average_service_time',
            'peak_hour', 'peak_queue_length'
        ]


class DashboardStatsSerializer(serializers.Serializer):
    """Serializer for dashboard statistics"""
    total_services = serializers.IntegerField()
    total_counters = serializers.IntegerField()
    active_counters = serializers.IntegerField()
    waiting_tickets = serializers.IntegerField()
    called_tickets = serializers.IntegerField()
    serving_tickets = serializers.IntegerField()
    completed_today = serializers.IntegerField()
    avg_wait_time = serializers.IntegerField()