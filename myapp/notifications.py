"""
SMS and WhatsApp Notification Service for Queue Management System

This module handles sending SMS and WhatsApp notifications to customers
about their queue position, reminders, and ticket status updates.

Supported providers:
- Twilio (SMS + WhatsApp)
- Africa's Talking (SMS)
- Custom HTTP API

Usage:
    from myapp.notifications import NotificationService
    
    notifier = NotificationService()
    notifier.send_ticket_created(ticket)
    notifier.send_reminder(ticket)
    notifier.send_due_notification(ticket)
"""

import os
import json
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import hashlib

logger = logging.getLogger(__name__)


class NotificationService:
    """Service for sending SMS and WhatsApp notifications"""
    
    def __init__(self):
        # Use Django settings with fallback to environment variables
        from django.conf import settings
        
        self.provider = getattr(settings, 'NOTIFICATION_PROVIDER', 'console')
        self.twilio_sid = getattr(settings, 'TWILIO_ACCOUNT_SID', os.environ.get('TWILIO_ACCOUNT_SID', ''))
        self.twilio_token = getattr(settings, 'TWILIO_AUTH_TOKEN', os.environ.get('TWILIO_AUTH_TOKEN', ''))
        self.twilio_whatsapp_number = getattr(settings, 'TWILIO_WHATSAPP_NUMBER', os.environ.get('TWILIO_WHATSAPP_NUMBER', ''))
        self.from_number = getattr(settings, 'NOTIFICATION_FROM_NUMBER', os.environ.get('NOTIFICATION_FROM_NUMBER', ''))
        self.africas_talking_api_key = getattr(settings, 'AFRICAS_TALKING_API_KEY', os.environ.get('AFRICAS_TALKING_API_KEY', ''))
        self.africas_talking_username = getattr(settings, 'AFRICAS_TALKING_USERNAME', os.environ.get('AFRICAS_TALKING_USERNAME', ''))
        
    def _get_provider(self):
        """Get the notification provider instance"""
        if self.provider == 'twilio':
            return TwilioProvider(
                self.twilio_sid, 
                self.twilio_token, 
                self.twilio_whatsapp_number
            )
        elif self.provider == 'africastalking':
            return AfricaStalkingProvider(
                self.africas_talking_api_key,
                self.africas_talking_username
            )
        else:
            return ConsoleProvider()
    
    def send_sms(self, phone: str, message: str) -> Dict[str, Any]:
        """Send SMS notification"""
        provider = self._get_provider()
        return provider.send_sms(phone, message)
    
    def send_whatsapp(self, phone: str, message: str) -> Dict[str, Any]:
        """Send WhatsApp notification"""
        provider = self._get_provider()
        return provider.send_whatsapp(phone, message)
    
    def send_ticket_created(self, ticket) -> Dict[str, Any]:
        """Send notification when ticket is created"""
        if not ticket.customer_phone:
            return {'success': False, 'error': 'No phone number'}
        
        phone = self._normalize_phone(ticket.customer_phone)
        
        if ticket.booking_type in ['remote', 'appointment']:
            message = self._format_appointment_confirmation(ticket)
        else:
            message = self._format_ticket_confirmation(ticket)
        
        results = {'sms': None, 'whatsapp': None}
        
        if ticket.notify_sms:
            results['sms'] = self.send_sms(phone, message)
        
        if ticket.notify_whatsapp:
            results['whatsapp'] = self.send_whatsapp(phone, message)
        
        return results
    
    def send_reminder(self, ticket, minutes_ahead: int = 15) -> Dict[str, Any]:
        """Send reminder notification when ticket is approaching"""
        if not ticket.customer_phone:
            return {'success': False, 'error': 'No phone number'}
        
        phone = self._normalize_phone(ticket.customer_phone)
        message = self._format_reminder(ticket, minutes_ahead)
        
        results = {'sms': None, 'whatsapp': None}
        
        if ticket.notify_sms:
            results['sms'] = self.send_sms(phone, message)
        
        if ticket.notify_whatsapp:
            results['whatsapp'] = self.send_whatsapp(phone, message)
        
        return results
    
    def send_due_notification(self, ticket) -> Dict[str, Any]:
        """Send notification when ticket is next in line"""
        if not ticket.customer_phone:
            return {'success': False, 'error': 'No phone number'}
        
        phone = self._normalize_phone(ticket.customer_phone)
        message = self._format_due_notification(ticket)
        
        results = {'sms': None, 'whatsapp': None}
        
        if ticket.notify_sms:
            results['sms'] = self.send_sms(phone, message)
        
        if ticket.notify_whatsapp:
            results['whatsapp'] = self.send_whatsapp(phone, message)
        
        return results
    
    def send_called_notification(self, ticket) -> Dict[str, Any]:
        """Send notification when ticket is called to counter"""
        if not ticket.customer_phone:
            return {'success': False, 'error': 'No phone number'}
        
        phone = self._normalize_phone(ticket.customer_phone)
        message = self._format_called_notification(ticket)
        
        results = {'sms': None, 'whatsapp': None}
        
        if ticket.notify_sms:
            results['sms'] = self.send_sms(phone, message)
        
        if ticket.notify_whatsapp:
            results['whatsapp'] = self.send_whatsapp(phone, message)
        
        return results
    
    def _normalize_phone(self, phone: str) -> str:
        """Normalize phone number to international format"""
        phone = phone.strip().replace(' ', '').replace('-', '')
        
        if phone.startswith('0'):
            # Convert 07xx to +2547xx for Kenya
            return '+254' + phone[1:]
        elif phone.startswith('7'):
            return '+254' + phone
        elif not phone.startswith('+'):
            return '+' + phone
        
        return phone
    
    def _format_ticket_confirmation(self, ticket) -> str:
        """Format ticket creation confirmation message"""
        return (
            f"🎫 Ticket Confirmed!\n\n"
            f"Ticket: {ticket.ticket_number}\n"
            f"Service: {ticket.service.name}\n"
            f"Position: #{ticket.queue_position}\n"
            f"Est. Wait: {ticket.estimated_wait_minutes} mins\n\n"
            f"We'll notify you when you're next in line.\n"
            f"Reply CANCEL to cancel."
        )
    
    def _format_appointment_confirmation(self, ticket) -> str:
        """Format appointment booking confirmation"""
        scheduled = ticket.scheduled_datetime.strftime('%a, %b %d at %I:%M %p') if ticket.scheduled_datetime else 'TBD'
        return (
            f"📅 Appointment Confirmed!\n\n"
            f"Ticket: {ticket.ticket_number}\n"
            f"Service: {ticket.service.name}\n"
            f"Date/Time: {scheduled}\n\n"
            f"Please arrive 10 mins early.\n"
            f"Show this QR at check-in:\n"
            f"{ticket.qr_code_data[:20]}...\n\n"
            f"Reply CANCEL to cancel."
        )
    
    def _format_reminder(self, ticket, minutes_ahead: int) -> str:
        """Format reminder message"""
        return (
            f"⏰ Reminder: You're next!\n\n"
            f"Ticket: {ticket.ticket_number}\n"
            f"Service: {ticket.service.name}\n"
            f"Please proceed to the counter.\n"
            f"Queue position: #{ticket.queue_position}"
        )
    
    def _format_due_notification(self, ticket) -> str:
        """Format 'you're next' notification"""
        return (
            f"🔔 Almost there!\n\n"
            f"Ticket: {ticket.ticket_number}\n"
            f"Service: {ticket.service.name}\n"
            f"Please be ready at the counter.\n"
            f"You'll be called shortly!"
        )
    
    def _format_called_notification(self, ticket) -> str:
        """Format ticket called notification"""
        counter_num = ticket.counter.number if ticket.counter else 'TBD'
        return (
            f"🎉 Your turn!\n\n"
            f"Ticket: {ticket.ticket_number}\n"
            f"Please go to Counter {counter_num}\n"
            f"Thank you for your patience!"
        )


class ConsoleProvider:
    """Mock provider for testing - prints to console"""
    
    def send_sms(self, phone: str, message: str) -> Dict[str, Any]:
        print(f"\n📱 SMS to {phone}:\n{message}\n")
        return {'success': True, 'provider': 'console', 'phone': phone}
    
    def send_whatsapp(self, phone: str, message: str) -> Dict[str, Any]:
        print(f"\n💬 WhatsApp to {phone}:\n{message}\n")
        return {'success': True, 'provider': 'console', 'phone': phone}


class TwilioProvider:
    """Twilio SMS and WhatsApp provider"""
    
    def __init__(self, account_sid: str, auth_token: str, whatsapp_from: str):
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.whatsapp_from = whatsapp_from
    
    def send_sms(self, phone: str, message: str) -> Dict[str, Any]:
        if not self.account_sid or not self.auth_token:
            logger.warning("Twilio not configured - using console")
            return ConsoleProvider().send_sms(phone, message)
        
        try:
            from twilio.rest import Client
            client = Client(self.account_sid, self.auth_token)
            
            msg = client.messages.create(
                body=message,
                from_=self.whatsapp_from or None,
                to=phone
            )
            
            return {
                'success': True, 
                'provider': 'twilio',
                'sid': msg.sid,
                'status': msg.status
            }
        except ImportError:
            logger.error("twilio library not installed")
            return {'success': False, 'error': 'twilio not installed'}
        except Exception as e:
            logger.error(f"Twilio SMS error: {e}")
            return {'success': False, 'error': str(e)}
    
    def send_whatsapp(self, phone: str, message: str) -> Dict[str, Any]:
        if not self.account_sid or not self.auth_token:
            logger.warning("Twilio not configured - using console")
            return ConsoleProvider().send_whatsapp(phone, message)
        
        try:
            from twilio.rest import Client
            client = Client(self.account_sid, self.auth_token)
            
            # WhatsApp messages use a different format
            msg = client.messages.create(
                body=message,
                from_=f'whatsapp:{self.whatsapp_from}',
                to=f'whatsapp:{phone}'
            )
            
            return {
                'success': True, 
                'provider': 'twilio',
                'sid': msg.sid,
                'status': msg.status
            }
        except ImportError:
            logger.error("twilio library not installed")
            return {'success': False, 'error': 'twilio not installed'}
        except Exception as e:
            logger.error(f"Twilio WhatsApp error: {e}")
            return {'success': False, 'error': str(e)}


class AfricaStalkingProvider:
    """Africa's Talking SMS provider"""
    
    def __init__(self, api_key: str, username: str):
        self.api_key = api_key
        self.username = username
    
    def send_sms(self, phone: str, message: str) -> Dict[str, Any]:
        if not self.api_key:
            logger.warning("Africa's Talking not configured - using console")
            return ConsoleProvider().send_sms(phone, message)
        
        try:
            import requests
            
            url = f"https://api.africastalking.com/version1/messaging"
            headers = {
                'ApiKey': self.api_key,
                'Content-Type': 'application/json',
                'Accept': 'application/json'
            }
            payload = {
                'username': self.username,
                'to': phone,
                'message': message
            }
            
            response = requests.post(url, json=payload, headers=headers)
            data = response.json()
            
            if response.status_code == 200 and data.get('SMSMessageData', {}).get('Recipients'):
                return {
                    'success': True,
                    'provider': 'africastalking',
                    'data': data
                }
            return {'success': False, 'error': data}
            
        except ImportError:
            logger.error("requests library not installed")
            return {'success': False, 'error': 'requests not installed'}
        except Exception as e:
            logger.error(f"Africa's Talking error: {e}")
            return {'success': False, 'error': str(e)}
    
    def send_whatsapp(self, phone: str, message: str) -> Dict[str, Any]:
        # Africa's Talking doesn't support WhatsApp natively yet
        # Fall back to SMS
        return self.send_sms(phone, f"[WhatsApp]: {message}")


class ReminderScheduler:
    """
    Scheduler for sending reminder notifications.
    Should be run as a periodic task (celery beat / cron)
    """
    
    def __init__(self):
        self.notification_service = NotificationService()
    
    def process_pending_reminders(self):
        """
        Check for tickets that need reminders and send notifications.
        Should be called every minute via cron/celery beat.
        """
        from myapp.models import Ticket
        from django.utils import timezone
        from django.db.models import Q
        
        now = timezone.now()
        
        # Find tickets that need due notification (next in line)
        due_tickets = Ticket.objects.filter(
            status='waiting',
            notify_sms=True
        ).filter(
            # Tickets where position is 1-3 and no due notification sent
            queue_position__lte=3
        )
        
        results = {'sent': 0, 'failed': 0}
        
        for ticket in due_tickets:
            notification_log = ticket.notification_sent or {}
            
            # Send "you're next" if not already sent
            if 'due' not in notification_log:
                result = self.notification_service.send_due_notification(ticket)
                if result.get('sms', {}).get('success') or result.get('whatsapp', {}).get('success'):
                    notification_log['due'] = now.isoformat()
                    ticket.notification_sent = notification_log
                    ticket.save(update_fields=['notification_sent'])
                    results['sent'] += 1
                else:
                    results['failed'] += 1
        
        return results
    
    def send_scheduled_reminders(self):
        """
        Send reminders for remote/appointment bookings.
        Should be called every 5 minutes.
        """
        from myapp.models import Ticket
        from django.utils import timezone
        
        now = timezone.now()
        reminder_window = now + timedelta(minutes=15)
        
        # Find appointments due in next 15 minutes
        upcoming = Ticket.objects.filter(
            booking_type__in=['remote', 'appointment'],
            status='waiting',
            scheduled_datetime__lte=reminder_window,
            scheduled_datetime__gte=now,
            is_checked_in=False
        )
        
        results = {'sent': 0, 'failed': 0}
        
        for ticket in upcoming:
            notification_log = ticket.notification_sent or {}
            
            if 'reminder' not in notification_log:
                result = self.notification_service.send_reminder(ticket, 15)
                if result.get('sms', {}).get('success') or result.get('whatsapp', {}).get('success'):
                    notification_log['reminder'] = now.isoformat()
                    ticket.notification_sent = notification_log
                    ticket.save(update_fields=['notification_sent'])
                    results['sent'] += 1
                else:
                    results['failed'] += 1
        
        return results


# Singleton instances
notification_service = NotificationService()
reminder_scheduler = ReminderScheduler()