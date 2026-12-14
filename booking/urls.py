from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("healthz", views.healthz, name="healthz"),
    path("readyz", views.readyz, name="readyz"),
    path("search/", views.search_buses, name="search"),
    path("trips/<int:trip_id>/seats/", views.select_seats, name="select_seats"),
    path("trips/<int:trip_id>/checkout/", views.checkout_booking, name="checkout_booking"),
    path("booking/<str:pnr>/confirmed/", views.booking_confirmation, name="booking_confirmation"),
    path("booking/<str:pnr>/cancel/", views.cancel_booking, name="cancel_booking"),
    path("dashboard/", views.user_dashboard, name="user_dashboard"),
    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path("login/", views.login_view, name="login"),
    path("signup/", views.signup_view, name="signup"),
    path("logout/", views.logout_view, name="logout"),
]
