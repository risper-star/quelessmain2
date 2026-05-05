"""
QR Code Generation Utility for Queue Tickets

This module provides QR code generation and validation for tickets.
QR codes can be displayed on mobile devices or printed for check-in.

Usage:
    from myapp.utils.qr_utils import generate_ticket_qr, validate_qr_code
    
    # Generate QR code as base64 image
    qr_image = generate_ticket_qr(ticket)
    
    # Validate QR code data
    is_valid, ticket = validate_qr_code(qr_data)
"""

import io
import base64
import json
from typing import Tuple, Optional, Dict, Any
from django.conf import settings


def generate_ticket_qr(ticket, size: int = 200) -> str:
    """
    Generate QR code for a ticket.
    
    Args:
        ticket: Ticket model instance
        size: QR code size in pixels (default 200)
    
    Returns:
        Base64 encoded PNG image string
    """
    try:
        import qrcode
        from qrcode.image.styledpil import StyledPilImage
        from qrcode.image.styles.moduledrawers import SquareModuleDrawer
        from qrcode.image.styles.colormasks import SolidFillColorMask
        
        # QR code data contains ticket info
        qr_data = json.dumps({
            'ticket_number': ticket.ticket_number,
            'qr_code': ticket.qr_code_data,
            'service': ticket.service.name,
            'status': ticket.status,
            'timestamp': ticket.issued_at.isoformat() if ticket.issued_at else None
        })
        
        # Create QR code
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=4,
        )
        qr.add_data(qr_data)
        qr.make(fit=True)
        
        # Create styled image
        img = qr.make_image(
            image_factory=StyledPilImage,
            module_drawer=SquareModuleDrawer(),
            color_mask=SolidFillColorMask(back_color=(255, 255, 255), front_color=(0, 82, 73))
        )
        
        # Resize if needed
        if size != 200:
            from PIL import Image
            img = img.resize((size, size), Image.LANCZOS)
        
        # Convert to base64
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        
        img_base64 = base64.b64encode(buffer.getvalue()).decode()
        return f"data:image/png;base64,{img_base64}"
        
    except ImportError:
        # Fallback: return simple text-based QR placeholder
        return _generate_fallback_qr(ticket)
    except Exception as e:
        import logging
        logging.getLogger(__name__).error(f"QR generation error: {e}")
        return _generate_fallback_qr(ticket)


def _generate_fallback_qr(ticket) -> str:
    """Generate a fallback QR representation when qrcode library not available"""
    # Create a simple data URL with ticket info
    qr_data = f"TICKET:{ticket.ticket_number}|QR:{ticket.qr_code_data[:8]}"
    return f"data:text/plain;base64,{base64.b64encode(qr_data.encode()).decode()}"


def validate_qr_code(qr_data: str) -> Tuple[bool, Optional[Any]]:
    """
    Validate QR code data and return associated ticket.
    
    Args:
        qr_data: The raw QR code data string
    
    Returns:
        Tuple of (is_valid, ticket_or_none)
    """
    from myapp.models import Ticket
    import logging
    
    logger = logging.getLogger(__name__)
    
    try:
        # Try to parse as JSON first
        try:
            data = json.loads(qr_data)
            qr_code = data.get('qr_code') or data.get('qr_code_data')
            ticket_number = data.get('ticket_number')
        except json.JSONDecodeError:
            # Try as plain text format
            if qr_data.startswith('TICKET:'):
                parts = qr_data.replace('TICKET:', '').split('|QR:')
                qr_code = parts[1] if len(parts) > 1 else None
                ticket_number = parts[0]
            else:
                # Assume it's the qr_code_data directly
                qr_code = qr_data
                ticket_number = None
        
        # Look up ticket
        if qr_code:
            try:
                ticket = Ticket.objects.get(qr_code_data=qr_code)
                return True, ticket
            except Ticket.DoesNotExist:
                pass
        
        if ticket_number:
            try:
                ticket = Ticket.objects.get(ticket_number=ticket_number)
                return True, ticket
            except Ticket.DoesNotExist:
                pass
        
        return False, None
        
    except Exception as e:
        logger.error(f"QR validation error: {e}")
        return False, None


def get_qr_code_url(ticket) -> str:
    """
    Get a URL that can be used to check in via QR code.
    
    Args:
        ticket: Ticket model instance
    
    Returns:
        URL string for QR check-in
    """
    from django.urls import reverse
    from django.utils import encoding
    
    check_in_url = reverse('qr_check_in', kwargs={'qr_code': ticket.qr_code_data})
    return check_in_url


def generate_check_in_qr_data(ticket) -> str:
    """
    Generate QR data specifically for check-in.
    
    Args:
        ticket: Ticket model instance
    
    Returns:
        JSON string with check-in data
    """
    return json.dumps({
        'action': 'check_in',
        'ticket_number': ticket.ticket_number,
        'qr_code': ticket.qr_code_data,
        'service': ticket.service.name,
        'scheduled': ticket.scheduled_datetime.isoformat() if ticket.scheduled_datetime else None
    })


class QRCheckInHandler:
    """Handle QR code check-in operations"""
    
    @staticmethod
    def process_check_in(qr_data: str) -> Dict[str, Any]:
        """
        Process a QR code check-in.
        
        Args:
            qr_data: QR code data from scanned QR
        
        Returns:
            Dict with success status and message
        """
        is_valid, ticket = validate_qr_code(qr_data)
        
        if not is_valid:
            return {
                'success': False,
                'message': 'Invalid QR code. Please check your ticket.'
            }
        
        if ticket.status == 'completed':
            return {
                'success': False,
                'message': 'This ticket has already been completed.'
            }
        
        if ticket.status == 'cancelled':
            return {
                'success': False,
                'message': 'This ticket has been cancelled.'
            }
        
        if ticket.is_checked_in:
            return {
                'success': False,
                'message': f'Already checked in at {ticket.check_in_time}'
            }
        
        # Process check-in
        from django.utils import timezone
        ticket.is_checked_in = True
        ticket.check_in_time = timezone.now()
        
        # If it was a remote booking, update status
        if ticket.booking_type in ['remote', 'appointment']:
            ticket.status = 'waiting'
        
        ticket.save(update_fields=['is_checked_in', 'check_in_time', 'status'])
        
        return {
            'success': True,
            'message': f'Check-in successful! Your ticket: {ticket.ticket_number}',
            'ticket': {
                'number': ticket.ticket_number,
                'service': ticket.service.name,
                'position': ticket.queue_position,
                'status': ticket.status
            }
        }