#!/bin/bash
# Writes flows/geodesia_eos_answer_check.json again, with the oldest Langflow that IBM accepts (so that newer ones read it too). Run it after build.py.
set -e; cd "$(dirname "$0")/.."; F=flows/geodesia_eos_answer_check.json
docker run --rm -e DO_NOT_TRACK=true -v "$PWD":/plugin:ro --entrypoint python langflowai/langflow:1.5.0.post2 /plugin/tests/make_flow.py 2>/dev/null \
  | python3 -c 'import json,sys; print(json.dumps(json.loads(sys.stdin.read().split("=====FLOW",1)[1]),ensure_ascii=False))' > "$F.new"
mv "$F.new" "$F"; python3 tests/finish_flow.py "$F"; ls -l "$F"
