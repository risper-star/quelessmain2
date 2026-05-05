from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views, api_views

router = DefaultRouter()
router.register(r'services', api_views.ServiceViewSet)
router.register(r'counters', api_views.CounterViewSet)
router.register(r'tickets', api_views.TicketViewSet)
router.register(r'queue-stats', api_views.QueueStatsViewSet)

urlpatterns = [
    path('', views.home, name='home'),
    path('get-ticket/', views.get_ticket, name='get_ticket'),
    path('queue-status/', views.queue_status, name='queue_status'),
    path('my-ticket/', views.my_ticket, name='my_ticket'),
    path('statistics/', views.statistics, name='statistics'),
    path('api/queue-data/', views.api_queue_data, name='api_queue_data'),
    path('cancel-ticket/', views.cancel_ticket, name='cancel_ticket'),
    path('ticket/<int:ticket_id>/edit/', views.edit_ticket, name='edit_ticket'),
    path('ticket/<int:ticket_id>/delete/', views.delete_ticket, name='delete_ticket'),
    
    # Remote booking URLs
    path('book/', views.remote_booking, name='remote_booking'),
    path('book/confirmation/', views.booking_confirmation, name='booking_confirmation'),
    path('check-in/qr/<str:qr_code>/', views.qr_check_in, name='qr_check_in'),
    path('check-in/', views.check_in_by_ticket, name='check_in_by_ticket'),
    
    # Counter URLs
    path('counter/<int:counter_id>/', views.counter_dashboard, name='counter_dashboard'),
    path('counter/<int:counter_id>/call/', views.call_next_ticket, name='call_next_ticket'),
    path('counter/<int:counter_id>/start/', views.start_service, name='start_service'),
    path('counter/<int:counter_id>/complete/', views.complete_service, name='complete_service'),
    
    # REST API endpoints
    path('api/', include(router.urls)),
    path('api/dashboard-stats/', api_views.dashboard_stats, name='dashboard_stats'),
    path('api/queue-status/', api_views.queue_status_api, name='queue_status_api'),
    path('api/tickets/create/', api_views.api_create_ticket, name='api_create_ticket'),
    path('api/tickets/check/', api_views.api_check_ticket, name='api_check_ticket'),
    path('api/remote-booking/', api_views.api_remote_booking, name='api_remote_booking'),
    path('api/qr-check-in/', api_views.api_qr_check_in, name='api_qr_check_in'),
    path('api/available-slots/', api_views.api_available_slots, name='api_available_slots'),
    path('api/register/', api_views.RegisterAPIView.as_view(), name='api_register'),
    path('api/login/', api_views.LoginAPIView.as_view(), name='api_login'),
]