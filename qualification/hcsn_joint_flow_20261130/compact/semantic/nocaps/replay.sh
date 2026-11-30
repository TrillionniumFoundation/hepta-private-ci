#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -lt 3 ]; then
  echo "usage: replay.sh PRIVATE_WORK_DIR COMPACT_DIR FRESH_COCO_PACKET [COCO_CAPTIONS_VAL2017_JSON]" >&2
  exit 2
fi
here=$(cd "$(dirname "$0")" && pwd)
work=$(mkdir -p "$1" && cd "$1" && pwd)
compact=$(cd "$2" && pwd)
fresh=$(cd "$3" && pwd)
py="${PYTHON:-python}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
if [ "$#" -gt 3 ]; then
  "$py" "$here/register.py" "$work" "$4"
else
  "$py" - "$here/roster.json" "$work/nocaps.json" <<'PY'
import hashlib,json,sys,urllib.request
from pathlib import Path
src,h=json.loads(Path(sys.argv[1]).read_text())['sources']['nocaps.json']
path=Path(sys.argv[2])
if not path.exists():
    with urllib.request.urlopen(src,timeout=70) as stream:path.write_bytes(stream.read())
assert hashlib.sha256(path.read_bytes()).hexdigest()==h
PY
fi
"$py" "$here/prepare.py" fetch "$work" "$fresh"
"$py" "$here/measure.py" score "$work" "$compact" "$fresh"
"$py" "$here/measure.py" eval "$work" "$compact" "$fresh"
"$py" "$here/text_control.py" score "$work" "$compact/semantic"
"$py" "$here/text_control.py" eval "$work" "$compact/semantic"
"$py" "$here/four_refs.py" "$work"
"$py" "$here/oov.py" "$work"
"$py" "$here/verify.py" "$work"
