#!/bin/sh
set -eu
cd /app
exec python /app/baseline.py --data /data --output /result/submission.jsonl --logs /result/logs

