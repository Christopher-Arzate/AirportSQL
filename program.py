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
        cur.commit()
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
    execute("INSERT INTO customer (email, first_name, last_name, middle_initial) "
            "VALUES (%s, %s, %s, %s)", (email, first, last, middle and middle[:1].upper()))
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
       # ("Manage credit cards", lambda: card_menu(email)),
       # ("Search and book flights", lambda: search(email)),
       # ("My bookings", lambda: list_bookings(email)),
       # ("Cancel a booking", lambda: cancel_booking(email)),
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

if __name__ == "__main__":
    try:
        menu("Airline Booking", [("Register", register), ("Log in", login)])
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        conn.close()