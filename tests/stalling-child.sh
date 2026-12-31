#!/bin/sh
# Record the child identity before sending the JSON frame. exec retains that PID.
set -eu
IFS= read -r job
printf '%s\n' "$$" > child.pid
printf '%s\n' '{"Call":{"name":"ready","args":"[]"}}'
exec /bin/sleep 30
