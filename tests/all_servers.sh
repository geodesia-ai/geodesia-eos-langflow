#!/bin/bash
# The real Langflow server with the ready flow, one version at a time (the disk is slow).
cd "$(dirname "$0")/.."; : "${EOS_KEY:?set EOS_KEY}"; mkdir -p log
# With SCREENS=1 it also takes the pictures of the editor (needs playwright and Chrome).
one() { ${PYTHON:-python3} tests/server.py $1 $2 > log/server_$1.txt 2>&1; [ -n "${SCREENS:-}" ] && [ $1 != 1.7.1 ] && [ $1 != 1.5.0.post2 ] && ${PYTHON:-python3} tests/screens.py $2 $1 > log/screens_$1.txt 2>&1; docker stop -t 2 eoslf-srv-$1; }
one 1.11.2 17811
one 1.7.1 17807
one 1.14.1 17814
one 1.5.0.post2 17805
