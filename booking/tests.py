from datetime import date, time, timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from booking.models import BookedSeat, Booking, Bus, Route, Seat, Trip


class BusTravelPlatformTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="traveler", password="pass1234", email="t@example.com")
        self.staff = User.objects.create_user(
            username="admin_staff", password="pass1234", email="a@example.com", is_staff=True
        )
        self.route = Route.objects.create(
            origin="Ahmedabad",
            destination="Mumbai",
            distance_km=525,
            duration_label="6h 30m",
            base_starting_price=Decimal("799.00"),
        )
        self.bus = Bus.objects.create(
            operator_name="BusTravel Prime Volvo",
            bus_number="GJ-01-BT-9999",
            bus_type="LUXURY_VOLVO",
            total_seats=4,
        )
        for idx, code in enumerate(["1A", "1B", "1C", "1D"], start=1):
            Seat.objects.create(bus=self.bus, seat_number=code, row=1, column=idx, seat_type="WINDOW")

        self.trip = Trip.objects.create(
            route=self.route,
            bus=self.bus,
            departure_time=time(7, 0),
            arrival_time=time(13, 30),
            fare=Decimal("899.00"),
        )
        self.tomorrow = (date.today() + timedelta(days=1)).isoformat()

    def test_zero_javascript_in_all_rendered_pages(self):
        pages = [
            reverse("home"),
            reverse("search"),
            reverse("select_seats", args=[self.trip.id]),
            reverse("login"),
            reverse("signup"),
        ]
        for url in pages:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertNotIn(b"<script", resp.content.lower())

    def test_full_booking_and_seat_lock_flow(self):
        self.client.login(username="traveler", password="pass1234")
        seats = list(self.bus.seats.all()[:2])
        resp = self.client.post(
            reverse("checkout_booking", args=[self.trip.id]),
            {
                "journey_date": self.tomorrow,
                "seats": [str(s.id) for s in seats],
                "promo_code": "TRAVEL20",
                "passenger_name": "Rahul Sharma",
                "passenger_email": "rahul@example.com",
                "passenger_phone": "+91 9876543210",
                "passenger_age": "27",
                "passenger_gender": "Male",
                "confirm_booking": "1",
            },
        )
        self.assertEqual(resp.status_code, 302)
        booking = Booking.objects.get()
        self.assertEqual(booking.status, "CONFIRMED")
        self.assertEqual(BookedSeat.objects.filter(booking=booking).count(), 2)
        self.assertEqual(self.trip.available_seats_count(date.fromisoformat(self.tomorrow)), 2)

        # User dashboard & cancel
        dash_resp = self.client.get(reverse("user_dashboard"))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertContains(dash_resp, booking.pnr)

        cancel_resp = self.client.post(reverse("cancel_booking", args=[booking.pnr]))
        self.assertEqual(cancel_resp.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "CANCELLED")
        self.assertEqual(self.trip.available_seats_count(date.fromisoformat(self.tomorrow)), 4)

    def test_admin_dashboard_access_and_route_creation(self):
        self.client.login(username="admin_staff", password="pass1234")
        resp = self.client.get(reverse("admin_dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertNotIn(b"<script", resp.content.lower())
        post_resp = self.client.post(
            reverse("admin_dashboard"),
            {
                "action": "add_route",
                "origin": "Surat",
                "destination": "Goa",
                "duration_label": "11h 00m",
                "distance_km": "650",
                "base_starting_price": "1299",
            },
        )
        self.assertEqual(post_resp.status_code, 302)
        self.assertTrue(Route.objects.filter(origin="Surat", destination="Goa").exists())
