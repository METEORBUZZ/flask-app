from django.contrib import admin
from .models import BookedSeat, Booking, Bus, Route, Seat, Trip


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ("origin", "destination", "distance_km", "duration_label", "base_starting_price", "is_popular", "is_active")
    list_filter = ("is_popular", "is_active")
    search_fields = ("origin", "destination")


@admin.register(Bus)
class BusAdmin(admin.ModelAdmin):
    list_display = ("operator_name", "bus_number", "bus_type", "total_seats", "rating", "is_active")
    list_filter = ("bus_type", "is_active")
    search_fields = ("operator_name", "bus_number")


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ("route", "bus", "departure_time", "arrival_time", "fare", "is_active")
    list_filter = ("is_active", "route")


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("pnr", "passenger_name", "trip", "journey_date", "total_amount", "status", "created_at")
    list_filter = ("status", "journey_date")
    search_fields = ("pnr", "passenger_name", "passenger_email")


admin.site.register(Seat)
admin.site.register(BookedSeat)
