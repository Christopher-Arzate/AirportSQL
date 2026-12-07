#connect the database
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

conn = None
try:
    conn = psycopg2.connect(**conn_params)
    print("Connection successful!")
except OperationalError as e:
    print(f"Connection failed: {e}")
##############################################################################
# let the user chose if they want to close the connection
# or continue with the data manipulation in the database 
close_connection = input("do you wanna close connection or continue?:").strip()

if (close_connection == "close"):
        if conn and not conn.closed:
                conn.close()
                print("Connection closed")

        else:
                print("Connection already closed or never opened")
elif (close_connection == "continue"):
        print("okay, choose your next move:")
else:
        print("error case can be handled here")
##############################################################################
#customer registration code
#customer give the necessary information to enter the data base
from psycopg2 import errors

email = input("email: ").strip().lower()

#verify if iata_code is valid 
home_airport = input("home airport (IATA CODE ONLY) : ").strip().upper()
while (len(home_airport) != 3):
    print("Please enter only 3 character for the iata_code.")
    home_airport = input("home airport (IATA CODE ONLY) : ").strip().upper()

first_name = input("first name: ").strip().capitalize()
last_name = input("last name: ").strip().capitalize() 

m_initial_raw = input("Middle name iniatial: ").strip().upper()
m_initial = m_initial_raw or None

#in case the user type a wrong initial, we will ask him again
while (m_initial is not None and len(m_initial) > 1):
    print("Please enter only a single character for the middle initial.")
    m_initial_raw = input("Middle name iniatial: ").strip().upper()
    m_initial = m_initial_raw or None

insert_sql = """
INSERT INTO customer (email,home_airport,first_name,last_name,middle_initial)
VALUES (%s, %s, %s,%s,%s)
"""
try:
    with conn.cursor() as cursor:
        cursor.execute(insert_sql, (email,home_airport,first_name,last_name,m_initial))
        conn.commit()
        print(f"Added customer with email: {email} and  home_airport: {home_airport}")
except errors.UniqueViolation:
    conn.rollback()
    print("That email already exists.")
except errors.ForeignKeyViolation:
    conn.rollback()
    print("This airport doesn't exist, try again")
except Exception as e:
        conn.rollback()
        print("An error occurred:", e)
#########################################################################################
#adding an address
#customer give the necessary information to enter the data base
from psycopg2 import errors

#ask_user_action = input("Do you want to insert, updtate or delete an address? :").strip().lower()

email_raw = input("email: ").strip().lower()
email = email_raw or None
#check if customer entered an email
while email is None:
    print("Please enter an email")
    email_raw = input("email: ").strip().lower()
    email = email_raw or None

country_raw = input("country name : ").strip().title()
country = country_raw or None
#check if customer entered an email
while country is None:
    print("Please enter a country")
    country_raw = input("country name : ").strip().title()
    country = country_raw or None

state_raw = input("enter state name: ").strip().capitalize()
state = state_raw or None 

#check if the customer entered a state of the US or CANADA
#skip it other while and put null value for state
while country in ('United States','USA','US','Canada') and state is None:
    print("Please enter state for this country")
    state_raw = input("enter state name: ").strip().capitalize()
    state = state_raw or None

while country not in ('United States','USA','US','Canada') and state is not None:
    print("press 'Enter' to leave blank")
    state_raw = input("enter state name: ").strip().capitalize()
    state = state_raw or None

city_raw = input("enter city name: ").strip().title() 
city = city_raw or None
while city is None:
    print("Please enter city for this country")
    city_raw = input("enter city name: ").strip().title() 
    city = city_raw or None

street_raw = input("enter street name: ").strip().title()
street = street_raw or None
while street is None:
    print("Please enter street for this city")
    street_raw = input("enter street name").strip().title()
    street = street_raw or None

zip_code_raw = input("enter zip_code: ").strip().upper()
zip_code = zip_code_raw or None

queries =  """INSERT INTO address (email,country,state,city,street,zip_code) 
            VALUES ( %s, %s,%s,%s,%s,%s) 
            returning address_id """

try:
    with conn.cursor() as cursor:
        cursor.execute(queries,(email,country,state,city,street,zip_code))
        add_id = cursor.fetchone()[0]
        conn.commit()
        print(f"Added customer address: {add_id} with email: {email} ")
except errors.ForeignKeyViolation:
    conn.rollback()
    print("This customer doesn't exist, try another email")
except Exception as e:
        conn.rollback()
        print("An error occurred:", e) 
