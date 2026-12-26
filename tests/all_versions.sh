#!/bin/bash
# The versions of Langflow that IBM ships (1.5.0.post2, 1.7.1, 1.11.2: file default.env of the ADK 1.15, 2.12.4, 3.0.0), one at a time: the disk is slow.
cd "$(dirname "$0")"; for v in ${*:-1.11.2 1.7.1 1.5.0.post2}; do ./run.sh $v; docker stop -t 2 eoslf-$v >/dev/null; done
