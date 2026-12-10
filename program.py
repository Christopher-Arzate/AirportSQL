import calendar
from datetime import date
import os
import psycopg2
from psycopg2 import OperationalError
from dotenv import load_dotenv
load_dotenv()

conn_params = {
"dbname": os.environ.get('PGDATABASE'),
"user": os.environ.get('PGUSER'),
"password": os.environ.get('PGPASSWORD'),
"host": os.environ.get('PGHOST', 'localhost'),
"port": os.environ.get('PGPORT', '5432'),
}

STATE_COUNTRIES = ("United States", "USA", "US", "Canada")

conn = None
try:
    conn = psycopg2.connect(**conn_params)
    print("Connection successful!")
except OperationalError as e:
    print(f"Connection failed: {e}")


# ---------- database helpers ----------
def query(sql, params=()):
    """SELECT: return all rows."""
    with conn, conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def execute(sql, params=()):
    """INSERT / UPDATE / DELETE: commit and return the number of rows changed."""
    with conn, conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.rowcount


# ---------- input helpers ----------
def ask(prompt):
    while True:
        value = input(prompt + ": ").strip()
        if value:
            return value
        print("A value is required.")


def optional(prompt):
    return input(prompt + " (Enter to skip): ").strip() or None


def menu(title, options):
    """Show a numbered menu until the user picks 0."""
    while True:
        print(f"\n=== {title} ===")
        for i, (label, _) in enumerate(options, 1):
            print(f"{i}. {label}")
        print("0. Back / Exit")
        choice = input("Choose: ").strip()
        if choice == "0":
            return
        if not (choice.isdecimal() and 1 <= int(choice) <= len(options)):
            print("Invalid choice.")
            continue
        try:
            options[int(choice) - 1][1]()
        except psycopg2.IntegrityError as e:
            print("Not allowed:", str(e).strip())
        except psycopg2.DataError as e:
            print("Bad value:", str(e).strip())
        except ValueError as e:
            print("Invalid input:", e)

#------ Login and Register functions ------
def register():
    email = ask("Email").lower()
    if "@" not in email:
        raise ValueError("that is not an email address")
    first = ask("First name")
    middle = optional("Middle initial")
    last = ask("Last name")
    home = ask("Home airport code (e.g. ORD)").upper()
    execute("INSERT INTO customer (email, first_name, last_name, middle_initial, home_airport) "
            "VALUES (%s, %s, %s, %s, %s)", (email, first, last, middle and middle[:1].upper(), home))
    print("Account created. You can now log in.")


def login():
    email = ask("Email").lower()
    rows = query("SELECT first_name FROM customer WHERE email = %s", (email,))
    if not rows:
        print("No account with that email.")
        return
    print(f"Welcome, {rows[0][0]}.")
    menu(f"Account: {email}", [
       ("Manage addresses", lambda: address_menu(email)),
       ("Manage credit cards", lambda: card_menu(email)),
       ("Search and book flights", lambda: search(email)),
       ("My bookings", lambda: list_bookings(email)),
       ("Cancel a booking", lambda: cancel_booking(email)),
    ])

# ---------- addresses ----------
def list_addresses(email):
    rows = query("SELECT address_id, street, city, state, zip_code, country FROM address "
                 "WHERE email = %s ORDER BY address_id", (email,))
    for aid, street, city, state, zip_code, country in rows:
        place = ", ".join(x for x in (street, city, state, zip_code, country) if x)
        print(f"  [{aid}] {place}")
    if not rows:
        print("  No addresses yet.")
    return rows


def ask_address_fields():
    country = ask("Country")
    state = None
    if country in STATE_COUNTRIES:
        state = ask("State/province")
    return (country, state, ask("City"), ask("Street"), optional("Zip code"))

def resync(table, column):
    execute(f"SELECT setval(pg_get_serial_sequence('{table}', '{column}'), "
            f"(SELECT MAX({column}) FROM {table}))")

def add_address(email):
    fields = ask_address_fields()
    sql = ("INSERT INTO address (email, country, state, city, street, zip_code) "
           "VALUES (%s, %s, %s, %s, %s, %s)")
    try:
        execute(sql, (email, *fields))
    except psycopg2.IntegrityError:
        resync("address", "address_id")
        execute(sql, (email, *fields))
    print("Address added.")


def update_address(email):
    list_addresses(email)
    aid = int(ask("Address ID to modify"))
    n = execute("UPDATE address SET country = %s, state = %s, city = %s, street = %s, zip_code = %s "
                "WHERE address_id = %s AND email = %s", (*ask_address_fields(), aid, email))
    print("Updated." if n else "No such address.")


def delete_address(email):
    list_addresses(email)
    aid = int(ask("Address ID to delete"))
    # Fails with a foreign key error while a credit card still uses it as billing address.
    n = execute("DELETE FROM address WHERE address_id = %s AND email = %s", (aid, email))
    print("Deleted." if n else "No such address.")


def address_menu(email):
    menu("Addresses", [
        ("List", lambda: list_addresses(email)),
        ("Add", lambda: add_address(email)),
        ("Modify", lambda: update_address(email)),
        ("Delete", lambda: delete_address(email)),
    ])

##-----Credit card menu -----

def list_cards(email):
    rows = query("SELECT card_number, exp_date, address_id FROM credit_card "
                 "WHERE email = %s ORDER BY card_number", (email,))
    for  i, (number, exp, aid) in enumerate(rows, start=1):
     print(f" [{i}] ****{number[-4:]} (exp {exp:%m/%y}), billing address ID {aid}")
    if not rows:
        print(" No credit cards yet.")
    return rows

def pick_card(email, prompt):
    """Let the user choose one of their cards by list number; return its card_number."""
    rows = list_cards(email)
    if not rows:
        return None
    n = int(ask(prompt))
    if not 1 <= n <= len(rows):
        raise ValueError("no card with that number")
    return rows[n - 1][0]



## Helper function to parse expiry date in MM/YY format into a date object
def parse_expiry(text):
    month, year = text.split("/")
    year = 2000 + int(year)
    return date(year, int(month), calendar.monthrange(year, int(month))[1])

def billing_address(email):
    list_addresses(email)
    aid = int(ask("Billing address ID"))
    if not query("SELECT 1 FROM address WHERE address_id = %s AND email = %s", (aid, email)):
        raise ValueError("that is not one of your addresses")
    return aid


def add_card(email):
    if not list_addresses(email):
        print("You must add an address first.")
        return
    number = ask("Card number")
    sec=ask("Security code")
    first = ask("First name on card")
    last = ask("Last name on card")
    exp_date = parse_expiry(ask("Expiry date (MM/YY)"))
    execute("INSERT INTO credit_card (card_number, email, address_id, sec_code, first_name, last_name, exp_date) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)", (number, email, billing_address(email), sec, first, last, exp_date))
    print("Credit card added.")


def update_card(email):
    number = pick_card(email, "Input Card ID to modify")
    if not number:
        return
    exp = parse_expiry(ask("New expiry MM/YY"))
    execute("UPDATE credit_card SET exp_date = %s, address_id = %s, sec_code = %s "
            "WHERE card_number = %s AND email = %s",
            (exp, billing_address(email), ask("New security code"), number, email))
    print("Updated.")

def delete_card(email):
    number = pick_card(email, "Input Card ID to delete")
    if not number:
        return  
    execute("DELETE FROM credit_card WHERE card_number = %s AND email = %s", (number, email))
    print("Card deleted.")



def card_menu(email):
    menu("Credit Cards", [
        ("List", lambda: list_cards(email)),
        ("Add", lambda: add_card(email)),
        ("Modify", lambda: update_card(email)),
        ("Delete", lambda: delete_card(email)),
    ])


# ---------- search and book flights ----------
# Every flight on a day that still has a free seat, with the price of each class.
# LEFT JOIN on ticket so a flight with no tickets sold still shows up.
# The price comes back NULL (None in python) if that class is sold out.
FLIGHTS_SQL = """
SELECT f.air_id, f.flight_number, f.flight_date, f.departure_airport, f.arrival_airport,
       f.departure_time, f.arrival_time,
       CASE WHEN SUM(CASE WHEN t.class = 'Economy' THEN 1 ELSE 0 END) < f.economy_seats THEN pe.amount END,
       CASE WHEN SUM(CASE WHEN t.class = 'First' THEN 1 ELSE 0 END) < f.first_class_seats THEN pf.amount END
FROM flight f
JOIN price pe ON pe.air_id = f.air_id AND pe.flight_number = f.flight_number
     AND pe.flight_date = f.flight_date AND pe.class = 'Economy'
JOIN price pf ON pf.air_id = f.air_id AND pf.flight_number = f.flight_number
     AND pf.flight_date = f.flight_date AND pf.class = 'First'
LEFT JOIN ticket t ON t.air_id = f.air_id AND t.flight_number = f.flight_number
     AND t.flight_date = f.flight_date
WHERE f.flight_date = %s
GROUP BY f.air_id, f.flight_number, f.flight_date, pe.amount, pf.amount
HAVING SUM(CASE WHEN t.class = 'Economy' THEN 1 ELSE 0 END) < f.economy_seats
    OR SUM(CASE WHEN t.class = 'First' THEN 1 ELSE 0 END) < f.first_class_seats
"""
# columns in each flight row:
# 0 airline, 1 flight number, 2 date, 3 from, 4 to, 5 departs, 6 arrives, 7 economy price, 8 first price


def find_trips(start, end, day, max_flights):
    # every way to get from start to end using flights on that day
    flights = query(FLIGHTS_SQL, (day,))
    trips = []
    todo = [[f] for f in flights if f[3] == start]
    while todo:
        trip = todo.pop()
        last = trip[-1]
        if last[4] == end:
            trips.append(trip)
        elif max_flights == 0 or len(trip) < max_flights:
            been = [f[3] for f in trip]
            for f in flights:
                # leaves from where we landed, after we land, and doesnt go back to an airport we were at
                if f[3] == last[4] and f[5] > last[6] and f[4] not in been:
                    todo.append(trip + [f])
    return trips


def total_price(trip, col):
    # col 7 = economy, 8 = first. no price if any flight in the trip is sold out in that class
    total = 0
    for f in trip:
        if f[col] is None:
            return None
        total += f[col]
    return total


def pick_trip(start, end, day, max_flights, max_hours, max_price, sort_by):
    results = []
    for trip in find_trips(start, end, day, max_flights):
        econ = total_price(trip, 7)
        first = total_price(trip, 8)
        length = trip[-1][6] - trip[0][5]
        cheapest = econ if econ is not None else first  # first class always costs more
        if cheapest is None or (max_price and cheapest > max_price):
            continue
        if max_hours and length.total_seconds() > max_hours * 3600:
            continue
        results.append((trip, econ, first, length, cheapest))
    # sort by trip length or by cheapest price
    results.sort(key=lambda r: r[3] if sort_by == "2" else r[4])

    print(f"\n{start} to {end} on {day}:")
    if not results:
        print("No flights found.")
        return None
    for i, (trip, econ, first, length, cheapest) in enumerate(results, 1):
        route = " -> ".join([trip[0][3]] + [f[4] for f in trip])
        print(f"{i}. {route}  leaves {trip[0][5]}  arrives {trip[-1][6]}  length {length}  "
              f"economy {econ or 'full'}  first {first or 'full'}")
    while True:
        n = int(ask("Trip # to see its flights (0 to cancel)"))
        if n == 0:
            return None
        if not 1 <= n <= len(results):
            raise ValueError("no trip with that number")
        for f in results[n - 1][0]:
            print(f"   {f[0]} {f[1]}: {f[3]} {f[5]} -> {f[4]} {f[6]} ({f[6] - f[5]})  "
                  f"economy {f[7] or 'full'}  first {f[8] or 'full'}")
        if ask("Book this trip? (y/n)").lower() == "y":
            return results[n - 1]


def search(email):
    start = ask("From (airport code)").upper()
    end = ask("To (airport code)").upper()
    day = ask("Departure date (YYYY-MM-DD)")
    back_day = optional("Return date (YYYY-MM-DD) for a round trip")
    # 0 means no limit. the limits count for each direction on its own
    max_flights = int(optional("Max number of flights") or 0)
    max_hours = float(optional("Max trip length in hours") or 0)
    max_price = float(optional("Max price") or 0)
    sort_by = ask("Sort by 1) price or 2) trip length")

    trip = pick_trip(start, end, day, max_flights, max_hours, max_price, sort_by)
    if trip is None:
        return
    trips = [trip]
    if back_day:
        trip = pick_trip(end, start, back_day, max_flights, max_hours, max_price, sort_by)
        if trip is None:
            return
        trips.append(trip)
    book(email, trips)


def book(email, trips):
    # trips has one entry for each direction: (flights, economy total, first total, length, cheapest)
    seat_class = ask("Economy or First").capitalize()
    if seat_class not in ("Economy", "First"):
        raise ValueError("class has to be Economy or First")
    col = 1 if seat_class == "Economy" else 2
    flights = []
    total = 0
    for t in trips:
        if t[col] is None:
            print(f"{seat_class} is sold out on this trip.")
            return
        flights += t[0]
        total += t[col]

    card = pick_card(email, "Card # to pay with")
    if card is None:
        return
    if ask(f"Book {len(flights)} flight(s) in {seat_class} for ${total}? (y/n)").lower() != "y":
        print("Booking cancelled.")
        return

    # the sample data puts booking ids in by hand, so fix the counter first (same as addresses)
    resync("booking", "booking_id")
    # one transaction: the booking and all its tickets get saved together or not at all
    with conn, conn.cursor() as cur:
        cur.execute("INSERT INTO booking (email) VALUES (%s) RETURNING booking_id", (email,))
        booking_id = cur.fetchone()[0]
        for f in flights:
            # give them the first free seat, E1, E2... for economy or F1, F2... for first
            cur.execute("SELECT seat_number FROM ticket WHERE air_id = %s AND flight_number = %s "
                        "AND flight_date = %s", f[:3])
            taken = [row[0] for row in cur.fetchall()]
            n = 1
            while seat_class[0] + str(n) in taken:
                n += 1
            cur.execute("INSERT INTO ticket (air_id, flight_number, flight_date, seat_number, booking_id, "
                        "card_number, class) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                        f[:3] + (seat_class[0] + str(n), booking_id, card, seat_class))
    print(f"Booked! Your booking number is {booking_id}.")


# ---------- my bookings ----------
def list_bookings(email):
    # one row per ticket, the join to price gets what each flight cost in the class they booked
    rows = query("""
        SELECT b.booking_id, t.air_id, t.flight_number, f.departure_airport, f.arrival_airport,
               f.departure_time, t.class, t.seat_number, p.amount
        FROM booking b
        JOIN ticket t ON t.booking_id = b.booking_id
        JOIN flight f ON f.air_id = t.air_id AND f.flight_number = t.flight_number AND f.flight_date = t.flight_date
        JOIN price p ON p.air_id = t.air_id AND p.flight_number = t.flight_number
             AND p.flight_date = t.flight_date AND p.class = t.class
        WHERE b.email = %s
        ORDER BY b.booking_id, f.departure_time""", (email,))
    last = None
    for bid, air, num, dep, arr, leaves, seat_class, seat, amount in rows:
        if bid != last:
            print(f"Booking {bid}:")
            last = bid
        print(f"   {air} {num}: {dep} -> {arr}  leaves {leaves}  {seat_class} seat {seat}  ${amount}")
    if not rows:
        print("No bookings yet.")
    return rows


def cancel_booking(email):
    if not list_bookings(email):
        return
    bid = int(ask("Booking # to cancel"))
    if ask("Are you sure? (y/n)").lower() != "y":
        return
    # ticket has ON DELETE CASCADE, so deleting the booking deletes its tickets and frees the seats
    n = execute("DELETE FROM booking WHERE booking_id = %s AND email = %s", (bid, email))
    print("Booking cancelled." if n else "No such booking.")


##----- main -----

if __name__ == "__main__":
    try:
        menu("Airline Booking", [("Register", register), ("Log in", login)])
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        conn.close()