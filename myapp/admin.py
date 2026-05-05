from django.contrib import admin
from .models import Service, Counter, Ticket, QueueStats


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ['name', 'average_service_time', 'is_active', 'priority_enabled', 'created_at']
    list_filter = ['is_active', 'priority_enabled']
    search_fields = ['name', 'description']


@admin.register(Counter)
class CounterAdmin(admin.ModelAdmin):
    list_display = ['number', 'service', 'is_active', 'staff_name', 'current_ticket']
    list_filter = ['service', 'is_active']
    search_fields = ['number', 'staff_name']


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ['ticket_number', 'service', 'status', 'priority', 'issued_at', 'wait_time']
    list_filter = ['status', 'priority', 'service', 'issued_at']
    search_fields = ['ticket_number', 'customer_name', 'customer_phone']
    readonly_fields = ['ticket_number', 'issued_at', 'called_at', 'started_at', 'completed_at']
    ordering = ['-issued_at']


@admin.register(QueueStats)
class QueueStatsAdmin(admin.ModelAdmin):
    list_display = ['date', 'total_tickets', 'served_tickets', 'average_wait_time', 'average_service_time']
    list_filter = ['date']
    readonly_fields = ['date']
