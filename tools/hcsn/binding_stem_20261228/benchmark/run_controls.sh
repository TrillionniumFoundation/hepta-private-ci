#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
sha256sum -c FREEZE.sha256
mkdir -p controls
for mode in full no_follow no_history last_fact
do
    python3 -B symbolic_bind.py prepared/stories.json "controls/${mode}_original.json" "$mode" > "controls/${mode}_original_counts.json"
    python3 -B symbolic_bind.py prepared/renamed_stories.json "controls/${mode}_renamed.json" "$mode" > "controls/${mode}_renamed_counts.json"
    python3 -B score_bind.py prepared "controls/${mode}_original.json" "controls/${mode}_renamed.json" > "controls/${mode}_score.json"
done
python3 -B - <<'PY'
import hashlib
import json
from pathlib import Path
from symbolic_bind import MODES
folder = Path('controls')
def load(name):
    return json.loads((folder/name).read_bytes())
result = {'freeze':'347a31afd8988718a57dd19cbc88ea2a0fe7a805',
          'digests':{p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in ['FREEZE.sha256','run_controls.sh','prepared/manifest.json']},
          'controls':{}}
for mode in MODES:
    stats = load(mode+'_score.json')['metrics']
    out = {family:{key:stats[family][key] for key in ('n','correct','renamed_correct','both','declined','equivariant_nonempty','all_both_correct')} for family in ('all','qa1','qa2','qa3','qa5')}
    out['original_counts'] = load(mode+'_original_counts.json')
    out['renamed_counts'] = load(mode+'_renamed_counts.json')
    result['controls'][mode] = out
    print(mode, [out[family]['correct'] for family in ('qa1','qa2','qa3','qa5')], out['all'], out['original_counts'], out['renamed_counts'])
(folder/'summary.json').write_text(json.dumps(result, indent=2)+'\n')
PY
