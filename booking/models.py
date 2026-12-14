from decimal import Decimal
import uuid
from django.contrib.auth.models import User
from django.db import models


class Route(models.Model):
    origin = models.CharField(max_length=80)
    destination = models.CharField(max_length=80)
    distance_km = models.PositiveIntegerField(default=300)
    duration_label = models.CharField(max_length=40, default="6h 30m")
    base_starting_price = models.DecimalField(max_digits=8, decimal_places=2, default=Decimal("799.00"))
    image_name = models.CharField(max_length=120, default="images/route-mumbai.png")
    is_popular = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["origin", "destination"]
        unique_together = ("origin", "destination")

    def __str__(self):
        return f"{self.origin} → {self.destination}"


class Bus(models.Model):
    BUS_TYPE_CHOICES = [
        ("LUXURY_VOLVO", "Volvo 9600 Multi-Axle AC"),
        ("AC_SLEEPER", "AC Sleeper (2+1)"),
        ("AC_SEATER", "Executive AC Seater (2+2)"),
        ("NON_AC_SEATER", "Express Non-AC Seater"),
    ]

    operator_name = models.CharField(max_length=100)
    bus_number = models.CharField(max_length=30, unique=True)
    bus_type = models.CharField(max_length=20, choices=BUS_TYPE_CHOICES, default="LUXURY_VOLVO")
    total_seats = models.PositiveIntegerField(default=32)
    amenities = models.CharField(
        max_length=255,
        default="High-Speed WiFi,USB-C Power,Live GPS,Water Bottle,Reading Light",
    )
    rating = models.DecimalField(max_digits=3, decimal_places=1, default=Decimal("4.8"))
    image_name = models.CharField(max_length=120, default="images/bus-sleeper.png")
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Buses"
        ordering = ["-rating", "operator_name"]

    def __str__(self):
        return f"{self.operator_name} ({self.bus_number})"

    def amenities_list(self):
        return [a.strip() for a in self.amenities.split(",") if a.strip()]


class Seat(models.Model):
    SEAT_TYPE_CHOICES = [
        ("WINDOW", "Window"),
        ("AISLE", "Aisle"),
    ]

    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name="seats")
    seat_number = models.CharField(max_length=8)
    row = models.PositiveIntegerField()
    column = models.PositiveIntegerField()
    seat_type = models.CharField(max_length=12, choices=SEAT_TYPE_CHOICES, default="WINDOW")

    class Meta:
        ordering = ["row", "column"]
        unique_together = ("bus", "seat_number")

    def __str__(self):
        return f"{self.bus.bus_number} - {self.seat_number}"


class Trip(models.Model):
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="trips")
    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name="trips")
    departure_time = models.TimeField()
    arrival_time = models.TimeField()
    boarding_point = models.CharField(max_length=120, default="Central Terminal Gate 1")
    dropping_point = models.CharField(max_length=120, default="City Hub Terminal")
    fare = models.DecimalField(max_digits=8, decimal_places=2)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["departure_time"]

    def __str__(self):
        return f"{self.route} | {self.bus.operator_name} ({self.departure_time:%H:%M})"

    def available_seats_count(self, journey_date):
        booked = self.booked_seats.filter(journey_date=journey_date).count()
        return max(self.bus.total_seats - booked, 0)


class Booking(models.Model):
    STATUS_CHOICES = [
        ("CONFIRMED", "Confirmed"),
        ("COMPLETED", "Completed"),
        ("CANCELLED", "Cancelled"),
    ]

    pnr = models.CharField(max_length=16, unique=True, editable=False)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="bookings")
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="bookings")
    journey_date = models.DateField()
    passenger_name = models.CharField(max_length=100)
    passenger_email = models.EmailField()
    passenger_phone = models.CharField(max_length=20)
    passenger_age = models.PositiveIntegerField(default=28)
    passenger_gender = models.CharField(max_length=16, default="Male")
    promo_code = models.CharField(max_length=24, blank=True, default="")
    base_fare = models.DecimalField(max_digits=10, decimal_places=2)
    gst_amount = models.DecimalField(max_digits=10, decimal_places=2)
    convenience_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("49.00"))
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="CONFIRMED")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.pnr:
            self.pnr = f"BT{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.pnr} - {self.passenger_name}"

    def seat_numbers_display(self):
        return ", ".join(bs.seat.seat_number for bs in self.booked_seats.select_related("seat").all())


class BookedSeat(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="booked_seats")
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="booked_seats")
    seat = models.ForeignKey(Seat, on_delete=models.CASCADE, related_name="booked_instances")
    journey_date = models.DateField()

    class Meta:
        unique_together = ("trip", "seat", "journey_date")

    def __str__(self):
        return f"{self.trip_id} | {self.seat.seat_number} | {self.journey_date}"
