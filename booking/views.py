from datetime import date, datetime
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.db.models import Count, Sum
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import BookedSeat, Booking, Bus, Route, Seat, Trip


def healthz(request):
    return JsonResponse({"status": "ok"})


def readyz(request):
    return JsonResponse({"status": "ready"})


def _parse_journey_date(raw_date):
    if raw_date:
        try:
            return datetime.strptime(raw_date, "%Y-%m-%d").date()
        except ValueError:
            pass
    return date.today()


def home(request):
    active_routes = Route.objects.filter(is_active=True)
    origins = sorted(set(active_routes.values_list("origin", flat=True)))
    destinations = sorted(set(active_routes.values_list("destination", flat=True)))
    popular_routes = active_routes.filter(is_popular=True)[:4]
    return render(
        request,
        "booking/home.html",
        {
            "origins": origins,
            "destinations": destinations,
            "popular_routes": popular_routes,
            "today_str": date.today().isoformat(),
        },
    )


def search_buses(request):
    origin = request.GET.get("origin", "").strip()
    destination = request.GET.get("destination", "").strip()
    journey_date = _parse_journey_date(request.GET.get("journey_date"))
    bus_type = request.GET.get("bus_type", "").strip()
    sort_by = request.GET.get("sort", "dep_asc").strip()

    trips_qs = Trip.objects.filter(is_active=True, route__is_active=True, bus__is_active=True).select_related(
        "route", "bus"
    )
    if origin:
        trips_qs = trips_qs.filter(route__origin__iexact=origin)
    if destination:
        trips_qs = trips_qs.filter(route__destination__iexact=destination)
    if bus_type:
        trips_qs = trips_qs.filter(bus__bus_type=bus_type)

    sort_map = {
        "price_asc": "fare",
        "price_desc": "-fare",
        "dep_asc": "departure_time",
        "rating_desc": "-bus__rating",
    }
    trips_qs = trips_qs.order_by(sort_map.get(sort_by, "departure_time"))

    trip_results = []
    for trip in trips_qs:
        avail = trip.available_seats_count(journey_date)
        trip_results.append({"trip": trip, "available_seats": avail})

    active_routes = Route.objects.filter(is_active=True)
    origins = sorted(set(active_routes.values_list("origin", flat=True)))
    destinations = sorted(set(active_routes.values_list("destination", flat=True)))

    return render(
        request,
        "booking/search.html",
        {
            "trip_results": trip_results,
            "origin": origin,
            "destination": destination,
            "journey_date": journey_date,
            "journey_date_str": journey_date.isoformat(),
            "bus_type": bus_type,
            "sort_by": sort_by,
            "origins": origins,
            "destinations": destinations,
            "bus_type_choices": Bus.BUS_TYPE_CHOICES,
        },
    )


def select_seats(request, trip_id):
    trip = get_object_or_404(Trip.objects.select_related("route", "bus"), pk=trip_id, is_active=True)
    journey_date = _parse_journey_date(request.GET.get("journey_date"))

    booked_ids = set(
        BookedSeat.objects.filter(trip=trip, journey_date=journey_date).values_list("seat_id", flat=True)
    )

    seats = list(trip.bus.seats.all().order_by("row", "column"))
    rows_dict = {}
    for seat in seats:
        rows_dict.setdefault(seat.row, []).append(
            {
                "seat": seat,
                "is_booked": seat.id in booked_ids,
            }
        )

    seat_rows = []
    for row_num in sorted(rows_dict.keys()):
        row_seats = sorted(rows_dict[row_num], key=lambda item: item["seat"].column)
        seat_rows.append(
            {
                "row_num": row_num,
                "left": [s for s in row_seats if s["seat"].column in (1, 2)],
                "right": [s for s in row_seats if s["seat"].column in (3, 4)],
            }
        )

    return render(
        request,
        "booking/seat_selection.html",
        {
            "trip": trip,
            "journey_date": journey_date,
            "journey_date_str": journey_date.isoformat(),
            "seat_rows": seat_rows,
            "available_count": max(trip.bus.total_seats - len(booked_ids), 0),
        },
    )


def checkout_booking(request, trip_id):
    if request.method != "POST":
        return redirect("select_seats", trip_id=trip_id)

    trip = get_object_or_404(Trip.objects.select_related("route", "bus"), pk=trip_id, is_active=True)
    journey_date = _parse_journey_date(request.POST.get("journey_date"))
    seat_ids = [int(sid) for sid in request.POST.getlist("seats") if sid.isdigit()]

    if not seat_ids:
        messages.error(request, "Please select at least one seat to continue.")
        return redirect(f"/trips/{trip.id}/seats/?journey_date={journey_date.isoformat()}")

    selected_seats = list(Seat.objects.filter(bus=trip.bus, id__in=seat_ids).order_by("row", "column"))
    if len(selected_seats) != len(seat_ids):
        messages.error(request, "One or more selected seats are invalid.")
        return redirect(f"/trips/{trip.id}/seats/?journey_date={journey_date.isoformat()}")

    already_booked = BookedSeat.objects.filter(
        trip=trip, journey_date=journey_date, seat_id__in=seat_ids
    ).exists()
    if already_booked:
        messages.error(request, "One or more selected seats were just booked. Please pick available seats.")
        return redirect(f"/trips/{trip.id}/seats/?journey_date={journey_date.isoformat()}")

    promo_code = request.POST.get("promo_code", "").strip().upper()
    base_fare = (trip.fare * len(selected_seats)).quantize(Decimal("0.01"))
    gst_amount = (base_fare * Decimal("0.05")).quantize(Decimal("0.01"))
    convenience_fee = Decimal("49.00")
    discount_amount = Decimal("200.00") if promo_code == "TRAVEL20" else Decimal("0.00")
    discount_amount = min(discount_amount, base_fare)
    total_amount = (base_fare + gst_amount + convenience_fee - discount_amount).quantize(Decimal("0.01"))

    if request.POST.get("confirm_booking") == "1":
        passenger_name = request.POST.get("passenger_name", "").strip()
        passenger_email = request.POST.get("passenger_email", "").strip()
        passenger_phone = request.POST.get("passenger_phone", "").strip()
        passenger_age = request.POST.get("passenger_age", "28").strip()
        passenger_gender = request.POST.get("passenger_gender", "Male").strip()

        if not (passenger_name and passenger_email and passenger_phone):
            messages.error(request, "Please fill in passenger name, email, and phone number.")
        else:
            try:
                age_int = max(1, min(120, int(passenger_age)))
            except ValueError:
                age_int = 28

            try:
                with transaction.atomic():
                    booking = Booking.objects.create(
                        user=request.user if request.user.is_authenticated else None,
                        trip=trip,
                        journey_date=journey_date,
                        passenger_name=passenger_name,
                        passenger_email=passenger_email,
                        passenger_phone=passenger_phone,
                        passenger_age=age_int,
                        passenger_gender=passenger_gender,
                        promo_code=promo_code,
                        base_fare=base_fare,
                        gst_amount=gst_amount,
                        convenience_fee=convenience_fee,
                        discount_amount=discount_amount,
                        total_amount=total_amount,
                        status="CONFIRMED",
                    )
                    for seat in selected_seats:
                        BookedSeat.objects.create(
                            booking=booking,
                            trip=trip,
                            seat=seat,
                            journey_date=journey_date,
                        )
                messages.success(request, f"Booking confirmed! Your PNR is {booking.pnr}.")
                return redirect("booking_confirmation", pnr=booking.pnr)
            except IntegrityError:
                messages.error(request, "Seat conflict detected. Please select different seats.")
                return redirect(f"/trips/{trip.id}/seats/?journey_date={journey_date.isoformat()}")

    default_name = request.user.get_full_name() or request.user.username if request.user.is_authenticated else ""
    default_email = request.user.email if request.user.is_authenticated else ""

    return render(
        request,
        "booking/checkout.html",
        {
            "trip": trip,
            "journey_date": journey_date,
            "journey_date_str": journey_date.isoformat(),
            "selected_seats": selected_seats,
            "base_fare": base_fare,
            "gst_amount": gst_amount,
            "convenience_fee": convenience_fee,
            "discount_amount": discount_amount,
            "total_amount": total_amount,
            "promo_code": promo_code,
            "default_name": default_name,
            "default_email": default_email,
        },
    )


def booking_confirmation(request, pnr):
    booking = get_object_or_404(
        Booking.objects.select_related("trip__route", "trip__bus").prefetch_related("booked_seats__seat"),
        pnr=pnr,
    )
    return render(request, "booking/confirmation.html", {"booking": booking})


@login_required
def user_dashboard(request):
    user_bookings = (
        Booking.objects.filter(user=request.user)
        .select_related("trip__route", "trip__bus")
        .prefetch_related("booked_seats__seat")
    )
    today = date.today()
    upcoming = [b for b in user_bookings if b.status == "CONFIRMED" and b.journey_date >= today]
    total_trips = user_bookings.exclude(status="CANCELLED").count()
    total_spent = (
        user_bookings.exclude(status="CANCELLED").aggregate(total=Sum("total_amount"))["total"]
        or Decimal("0.00")
    )
    loyalty_points = total_trips * 120

    # Pure CSS 3D Travel Activity Bars (by route)
    route_activity = list(
        user_bookings.exclude(status="CANCELLED")
        .values("trip__route__destination")
        .annotate(spent=Sum("total_amount"), trips=Count("id"))
        .order_by("-spent")[:5]
    )
    max_spent = max((item["spent"] for item in route_activity), default=Decimal("1.00"))
    activity_bars = []
    for item in route_activity:
        pct = int((item["spent"] / max_spent) * 85) + 15 if max_spent > 0 else 25
        activity_bars.append(
            {
                "label": item["trip__route__destination"],
                "value": f"₹{int(item['spent'])}",
                "height_pct": min(pct, 100),
            }
        )

    return render(
        request,
        "booking/user_dashboard.html",
        {
            "upcoming_bookings": upcoming,
            "all_bookings": user_bookings,
            "total_trips": total_trips,
            "upcoming_count": len(upcoming),
            "total_spent": total_spent,
            "loyalty_points": loyalty_points,
            "activity_bars": activity_bars,
        },
    )


@login_required
@require_POST
def cancel_booking(request, pnr):
    booking = get_object_or_404(Booking, pnr=pnr, user=request.user)
    if booking.status == "CONFIRMED":
        booking.status = "CANCELLED"
        booking.save(update_fields=["status"])
        booking.booked_seats.all().delete()
        messages.success(request, f"Booking {booking.pnr} cancelled and seats released.")
    return redirect("user_dashboard")


@user_passes_test(lambda u: u.is_staff)
def admin_dashboard(request):
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "add_route":
            origin = request.POST.get("origin", "").strip()
            destination = request.POST.get("destination", "").strip()
            duration_label = request.POST.get("duration_label", "5h 00m").strip()
            distance_km = int(request.POST.get("distance_km") or 250)
            base_price = Decimal(request.POST.get("base_starting_price") or "699.00")
            if origin and destination:
                Route.objects.get_or_create(
                    origin=origin,
                    destination=destination,
                    defaults={
                        "duration_label": duration_label,
                        "distance_km": distance_km,
                        "base_starting_price": base_price,
                        "image_name": "images/route-mumbai.jpg",
                        "is_popular": True,
                    },
                )
                messages.success(request, f"Route {origin} → {destination} saved.")
        elif action == "add_bus":
            operator_name = request.POST.get("operator_name", "").strip()
            bus_number = request.POST.get("bus_number", "").strip().upper()
            bus_type = request.POST.get("bus_type", "LUXURY_VOLVO")
            if operator_name and bus_number:
                bus, created = Bus.objects.get_or_create(
                    bus_number=bus_number,
                    defaults={
                        "operator_name": operator_name,
                        "bus_type": bus_type,
                        "total_seats": 32,
                        "image_name": "images/bus-sleeper.jpg",
                    },
                )
                if created:
                    cols = ["A", "B", "C", "D"]
                    for r in range(1, 9):
                        for idx, c in enumerate(cols, start=1):
                            Seat.objects.create(
                                bus=bus,
                                seat_number=f"{r}{c}",
                                row=r,
                                column=idx,
                                seat_type="WINDOW" if idx in (1, 4) else "AISLE",
                            )
                messages.success(request, f"Bus {operator_name} ({bus_number}) saved.")
        elif action == "toggle_trip":
            trip_id = request.POST.get("trip_id")
            tr = get_object_or_404(Trip, pk=trip_id)
            tr.is_active = not tr.is_active
            tr.save(update_fields=["is_active"])
            messages.success(request, f"Trip #{tr.id} status updated.")
        return redirect("admin_dashboard")

    active_bookings = Booking.objects.exclude(status="CANCELLED")
    total_revenue = active_bookings.aggregate(total=Sum("total_amount"))["total"] or Decimal("0.00")
    total_bookings = Booking.objects.count()
    active_buses = Bus.objects.filter(is_active=True).count()
    active_routes = Route.objects.filter(is_active=True).count()

    route_rev = list(
        active_bookings.values("trip__route__origin", "trip__route__destination")
        .annotate(rev=Sum("total_amount"), count=Count("id"))
        .order_by("-rev")[:5]
    )
    max_rev = max((item["rev"] for item in route_rev), default=Decimal("1.00"))
    revenue_bars = []
    for item in route_rev:
        pct = int((item["rev"] / max_rev) * 85) + 15 if max_rev > 0 else 25
        revenue_bars.append(
            {
                "label": f"{item['trip__route__origin'][:3]}→{item['trip__route__destination'][:3]}",
                "value": f"₹{int(item['rev'])}",
                "height_pct": min(pct, 100),
            }
        )

    recent_bookings = Booking.objects.select_related("trip__route", "trip__bus")[:10]
    trips = Trip.objects.select_related("route", "bus").all()
    routes = Route.objects.all()
    buses = Bus.objects.all()

    return render(
        request,
        "booking/admin_dashboard.html",
        {
            "total_revenue": total_revenue,
            "total_bookings": total_bookings,
            "active_buses": active_buses,
            "active_routes": active_routes,
            "revenue_bars": revenue_bars,
            "recent_bookings": recent_bookings,
            "trips": trips,
            "routes": routes,
            "buses": buses,
            "bus_type_choices": Bus.BUS_TYPE_CHOICES,
        },
    )


def login_view(request):
    if request.user.is_authenticated:
        return redirect("user_dashboard")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            messages.success(request, f"Welcome back, {user.first_name or user.username}!")
            return redirect(request.GET.get("next") or "user_dashboard")
        messages.error(request, "Invalid username or password.")
    return render(request, "booking/login.html")


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("user_dashboard")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        email = request.POST.get("email", "").strip()
        first_name = request.POST.get("first_name", "").strip()
        password = request.POST.get("password", "")
        if not (username and email and password):
            messages.error(request, "All fields are required.")
        elif User.objects.filter(username=username).exists():
            messages.error(request, "Username already taken.")
        else:
            user = User.objects.create_user(
                username=username, email=email, password=password, first_name=first_name
            )
            login(request, user)
            messages.success(request, "Account created! Welcome to BusTravel.")
            return redirect("user_dashboard")
    return render(request, "booking/signup.html")


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out.")
    return redirect("home")
