# PostgreSQL

- Start the server: `pg-start`. The first start makes the database in `~/pgdata`.
- Connect: `psql -h 127.0.0.1 postgres`. A program uses `postgresql://127.0.0.1:5432/postgres`.
- New database: `createdb -h 127.0.0.1 shop`.
- Stop: `pg_ctl -D ~/pgdata stop`. The log is `~/pgdata/server.log`.
- The server answers only inside this computer and asks for no password.
