#!/bin/bash
# PostgreSQL: A full SQL database server for building and testing software.
. /packs/lib.sh

# Debian makes a database under /var/lib when the server is installed. A computer's system is read-only and it
# runs as user 1000, so that database could never start. With this setting none is made. Each computer makes its
# own in its home folder instead (pg-start).
apt_install postgresql-common
sed -ri 's/^#?(create_main_cluster) .*$/\1 = false/' /etc/postgresql-common/createcluster.conf
grep -qx 'create_main_cluster = false' /etc/postgresql-common/createcluster.conf || die "could not switch off Debian's own database"
apt_install postgresql-17 postgresql-client-17

# Debian keeps the server's programs off the PATH.
launcher initdb /usr/lib/postgresql/17/bin/initdb
launcher pg_ctl /usr/lib/postgresql/17/bin/pg_ctl
launcher postgres /usr/lib/postgresql/17/bin/postgres
install -m 755 "$PACK_DIR/pg-start" /usr/local/bin/pg-start

pack_done "$(apt_version postgresql-17)"
