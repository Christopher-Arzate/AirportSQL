# AirportSQL

This is the work space for CS 425 Introduction to Relational Database Airline Project.

## Files
- `program.py` - the app, this is the one to run
- `airline_booking_flight_schema.sql` - tables, constraints and indexes
- `simple_data_test_airline_project.sql` - sample data
- `test_connecting_flights.sql` - extra flights so the search can show a connection (PHL -> ORD -> SEA on 2026-12-20)

## How to run
1. Install the packages: `pip3 install psycopg2-binary python-dotenv`
2. Make a database and load the sql files in this order:
   ```
   createdb -U postgres airline_test
   psql -U postgres -d airline_test -f airline_booking_flight_schema.sql -f simple_data_test_airline_project.sql -f test_connecting_flights.sql
   ```
3. Make a `.env` file next to program.py (it's in .gitignore so it won't get pushed):
   ```
   PGDATABASE=airline_test
   PGUSER=postgres
   PGPASSWORD=your password
   PGHOST=localhost
   PGPORT=5432
   ```
4. Run `python3 program.py`

To try the search, log in as `janine.teagues@abbott.edu` and search PHL to SEA on 2026-12-20 with return date 2026-12-22.
