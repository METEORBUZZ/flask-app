from datetime import date, time, timedelta
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from booking.models import BookedSeat, Booking, Bus, Route, Seat, Trip


class Command(BaseCommand):
    help = "Seed BusTravel database with realistic routes, luxury buses, seats, trips, users, and bookings."

    def handle(self, *args, **options):
        self.stdout.write("Seeding BusTravel database...")

        # Users
        admin_user, _ = User.objects.get_or_create(
            username="admin",
            defaults={
                "email": "admin@bustravel.in",
                "first_name": "Aarav",
                "last_name": "Patel",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        admin_user.set_password("admin123")
        admin_user.is_staff = True
        admin_user.is_superuser = True
        admin_user.save()

        demo_user, _ = User.objects.get_or_create(
            username="rahul",
            defaults={
                "email": "rahul.sharma@bustravel.in",
                "first_name": "Rahul",
                "last_name": "Sharma",
            },
        )
        demo_user.set_password("travel123")
        demo_user.save()

        # Routes
        routes_data = [
            ("Ahmedabad", "Mumbai", 525, "6h 30m", Decimal("799.00"), "images/route-mumbai.jpg", True),
            ("Surat", "Pune", 415, "7h 15m", Decimal("749.00"), "images/route-pune.jpg", True),
            ("Vadodara", "Ahmedabad", 112, "3h 00m", Decimal("499.00"), "images/route-ahmedabad.jpg", True),
            ("Rajkot", "Mumbai", 685, "8h 20m", Decimal("899.00"), "images/route-mumbai.jpg", True),
            ("Mumbai", "Pune", 150, "3h 15m", Decimal("449.00"), "images/route-pune.jpg", False),
            ("Ahmedabad", "Udaipur", 260, "5h 00m", Decimal("649.00"), "images/route-ahmedabad.jpg", False),
        ]
        routes = {}
        for origin, dest, dist, dur, price, img, pop in routes_data:
            route, _ = Route.objects.update_or_create(
                origin=origin,
                destination=dest,
                defaults={
                    "distance_km": dist,
                    "duration_label": dur,
                    "base_starting_price": price,
                    "image_name": img,
                    "is_popular": pop,
                    "is_active": True,
                },
            )
            routes[(origin, dest)] = route

        # Buses
        buses_data = [
            (
                "BusTravel Prime Volvo",
                "GJ-01-BT-9600",
                "LUXURY_VOLVO",
                32,
                "High-Speed WiFi,USB-C Power,Live GPS,Water Bottle,Blanket,Recliner",
                Decimal("4.9"),
                "images/hero-bus.jpg",
            ),
            (
                "Royal Horizon Sleeper",
                "GJ-05-BT-4201",
                "AC_SLEEPER",
                32,
                "Privacy Curtains,WiFi,Reading Light,USB-C Power,Live GPS,Blanket",
                Decimal("4.8"),
                "images/bus-sleeper.jpg",
            ),
            (
                "Express Executive Glide",
                "MH-02-BT-7788",
                "AC_SEATER",
                32,
                "Air Suspension,USB Charging,Live GPS,Water Bottle,Luggage Bay",
                Decimal("4.7"),
                "images/bus-seater.jpg",
            ),
            (
                "Skyline Multi-Axle",
                "GJ-03-BT-5510",
                "LUXURY_VOLVO",
                32,
                "Panoramic Glass,WiFi,USB-C Power,Live GPS,Snacks,Blanket",
                Decimal("4.9"),
                "images/bus-sleeper.jpg",
            ),
        ]
        buses = []
        for op, num, btype, total, amen, rating, img in buses_data:
            bus, _ = Bus.objects.update_or_create(
                bus_number=num,
                defaults={
                    "operator_name": op,
                    "bus_type": btype,
                    "total_seats": total,
                    "amenities": amen,
                    "rating": rating,
                    "image_name": img,
                    "is_active": True,
                },
            )
            buses.append(bus)
            # Create 32 seats (8 rows x 4 columns: A, B | aisle | C, D)
            if bus.seats.count() == 0:
                cols = ["A", "B", "C", "D"]
                for r in range(1, 9):
                    for idx, c in enumerate(cols, start=1):
                        stype = "WINDOW" if idx in (1, 4) else "AISLE"
                        Seat.objects.create(
                            bus=bus,
                            seat_number=f"{r}{c}",
                            row=r,
                            column=idx,
                            seat_type=stype,
                        )

        # Trips
        trips_spec = [
            (("Ahmedabad", "Mumbai"), buses[0], time(6, 30), time(13, 0), "Paldi Bus Port, Ahmedabad", "Borivali West Hub, Mumbai", Decimal("899.00")),
            (("Ahmedabad", "Mumbai"), buses[1], time(21, 30), time(4, 15), "Gita Mandir Terminal, Ahmedabad", "Dadar TT Circle, Mumbai", Decimal("1099.00")),
            (("Ahmedabad", "Mumbai"), buses[2], time(14, 0), time(20, 45), "C.G. Road Pickup, Ahmedabad", "Andheri East Terminal, Mumbai", Decimal("799.00")),
            (("Surat", "Pune"), buses[1], time(22, 0), time(5, 15), "Athwa Gate Terminal, Surat", "Shivajinagar Hub, Pune", Decimal("849.00")),
            (("Surat", "Pune"), buses[2], time(8, 15), time(15, 30), "Kamrej Bypass, Surat", "Wakad Flyover, Pune", Decimal("749.00")),
            (("Vadodara", "Ahmedabad"), buses[2], time(7, 30), time(10, 30), "Central Bus Stand, Vadodara", "Nehrunagar Hub, Ahmedabad", Decimal("499.00")),
            (("Vadodara", "Ahmedabad"), buses[0], time(17, 0), time(20, 0), "Amit Nagar Circle, Vadodara", "Iskcon Cross Road, Ahmedabad", Decimal("549.00")),
            (("Rajkot", "Mumbai"), buses[3], time(19, 30), time(4, 50), "Greenland Chokdi, Rajkot", "Mumbai Central Hub", Decimal("1199.00")),
            (("Rajkot", "Mumbai"), buses[1], time(21, 0), time(6, 20), "Limda Chowk, Rajkot", "Bandra Kurla Hub, Mumbai", Decimal("899.00")),
            (("Mumbai", "Pune"), buses[0], time(7, 0), time(10, 15), "Dadar East, Mumbai", "Hinjewadi Phase 1, Pune", Decimal("449.00")),
            (("Ahmedabad", "Udaipur"), buses[2], time(9, 0), time(14, 0), "Naroda Terminal, Ahmedabad", "Udiapole Bus Stand, Udaipur", Decimal("649.00")),
        ]
        trips = []
        for route_key, bus, dep, arr, bp, dp, fare in trips_spec:
            route = routes[route_key]
            trip, _ = Trip.objects.get_or_create(
                route=route,
                bus=bus,
                departure_time=dep,
                defaults={
                    "arrival_time": arr,
                    "boarding_point": bp,
                    "dropping_point": dp,
                    "fare": fare,
                    "is_active": True,
                },
            )
            trips.append(trip)

        # Sample Bookings for Dashboard & Seat Occupancy
        today = date.today()
        if Booking.objects.count() == 0:
            # 1. Upcoming trip for demo user
            t0 = trips[0]
            b1 = Booking.objects.create(
                user=demo_user,
                trip=t0,
                journey_date=today + timedelta(days=2),
                passenger_name="Rahul Sharma",
                passenger_email="rahul.sharma@bustravel.in",
                passenger_phone="+91 98765 43210",
                passenger_age=27,
                passenger_gender="Male",
                promo_code="TRAVEL20",
                base_fare=Decimal("1798.00"),
                gst_amount=Decimal("89.90"),
                convenience_fee=Decimal("49.00"),
                discount_amount=Decimal("200.00"),
                total_amount=Decimal("1736.90"),
                status="CONFIRMED",
            )
            for snum in ("2A", "2B"):
                seat = Seat.objects.get(bus=t0.bus, seat_number=snum)
                BookedSeat.objects.create(booking=b1, trip=t0, seat=seat, journey_date=b1.journey_date)

            # 2. Past completed trips for demo user (for travel history & stats)
            past_specs = [
                (trips[3], today - timedelta(days=12), "1C", Decimal("849.00")),
                (trips[5], today - timedelta(days=28), "3D", Decimal("499.00")),
                (trips[1], today - timedelta(days=45), "4A", Decimal("1099.00")),
            ]
            for tr, jdate, snum, base in past_specs:
                gst = (base * Decimal("0.05")).quantize(Decimal("0.01"))
                total = base + gst + Decimal("49.00")
                bk = Booking.objects.create(
                    user=demo_user,
                    trip=tr,
                    journey_date=jdate,
                    passenger_name="Rahul Sharma",
                    passenger_email="rahul.sharma@bustravel.in",
                    passenger_phone="+91 98765 43210",
                    passenger_age=27,
                    passenger_gender="Male",
                    base_fare=base,
                    gst_amount=gst,
                    convenience_fee=Decimal("49.00"),
                    discount_amount=Decimal("0.00"),
                    total_amount=total,
                    status="COMPLETED",
                )
                seat = Seat.objects.get(bus=tr.bus, seat_number=snum)
                BookedSeat.objects.create(booking=bk, trip=tr, seat=seat, journey_date=jdate)

            # 3. Pre-book a few seats on today/tomorrow for visual seat map realism
            demo_occupied = Booking.objects.create(
                user=admin_user,
                trip=t0,
                journey_date=today,
                passenger_name="Priya Mehta",
                passenger_email="priya@example.com",
                passenger_phone="+91 98200 11223",
                passenger_age=25,
                passenger_gender="Female",
                base_fare=Decimal("2697.00"),
                gst_amount=Decimal("134.85"),
                convenience_fee=Decimal("49.00"),
                discount_amount=Decimal("0.00"),
                total_amount=Decimal("2880.85"),
                status="CONFIRMED",
            )
            for snum in ("1A", "1B", "3C", "5D", "6A"):
                seat = Seat.objects.get(bus=t0.bus, seat_number=snum)
                BookedSeat.objects.create(booking=demo_occupied, trip=t0, seat=seat, journey_date=today)

        self.stdout.write(self.style.SUCCESS("BusTravel database seeded successfully!"))
