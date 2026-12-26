#!/bin/bash
# Usage: tests/run.sh VERSION [online] : the real Langflow image against a real EOS. EOS_KEY in the environment; EOS_NETWORK and EOS_URL_IN_NETWORK say where EOS is. The container eoslf-VERSION is kept, so that the next run starts at once.
set -u; cd "$(dirname "$0")/.."; : "${EOS_KEY:?set EOS_KEY}"; NET=${EOS_NETWORK:-eos_net} URL=${EOS_URL_IN_NETWORK:-http://eos-rag-verify-1:8791}; mkdir -p log; v=${1:?version}; shift; n=eoslf-$v
if docker inspect "$n" >/dev/null 2>&1; then docker start "$n" >/dev/null
else docker run -d --name "$n" --network "$NET" -m 6g -e DO_NOT_TRACK=true -e LANGFLOW_DO_NOT_TRACK=true -v "$PWD":/plugin:ro --entrypoint sleep "langflowai/langflow:$v" infinity >/dev/null; fi
docker exec -e EOS_KEY -e EOS_URL="$URL" -e PYTHONUNBUFFERED=1 "$n" python /plugin/tests/langflow_in_container.py "$@" 2>&1 | grep -v Warning > "log/test_$v.txt"; tail -1 "log/test_$v.txt"
