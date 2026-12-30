# DuckDB

- One query on a file: `duckdb -c "select count(*) from 'sales.csv'"`.
- Several files at once: `from 'data/*.parquet'`.
- A result as a file: `duckdb -c "copy (select * from 'in.csv' where amount > 100) to 'out.parquet'"`.
- A database that stays: `duckdb work.duckdb`, then `create table t as from 'in.csv';`.
- CSV, Parquet and JSON are built in and work with no internet.
