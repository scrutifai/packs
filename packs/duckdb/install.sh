#!/bin/bash
# DuckDB: Runs SQL straight on CSV, Parquet and JSON files, also very large ones.
. /packs/lib.sh

# The sha256 is the one GitHub shows for this file on the release page of v2.0.1.
fetch duckdb tar b676268be4d39e4e41a904442c9796c9914e645cc085c7505f048f2c992b5eca \
    https://github.com/duckdb/duckdb/releases/download/v2.0.1/duckdb-cli-linux-amd64.tar.gz
launcher duckdb /opt/duckdb/duckdb

pack_done
