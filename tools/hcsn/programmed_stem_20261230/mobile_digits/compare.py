"""Offline receipt check. Does not connect to Android."""
from pathlib import Path
from hashlib import sha256
import json
from frame import frame,require

root=Path(__file__).resolve().parent
desktop=json.loads((root/'RESULTS.json').read_bytes())
android=json.loads((root/'ANDROID.json').read_bytes())
for name,want in desktop['source'].items():
    require(sha256((root/name).read_bytes()).hexdigest()==want)
require(sha256(frame()).hexdigest()==desktop['frame_sha256']==android['input_sha256'])
require(desktop['artifacts']['HeptaDigits.jar']['sha256']==android['jar_sha256'])
require(desktop['stdout_sha256']==android['stdout_sha256'])
require(android['equal_jvm'] and android['valid']==2 and android['negative']==3)
require(android['removed'] and not android['installed'])
view=android['result']
for k in ('accepted','authority','external_actions','guarded_regrouping_rejections','persisted',
          'raw_regrouping_accepts','restore_replay_equal','scores_sha256','state',
          'temporary_weight_changes_to_predictions','weights_restored','wrong_regroupings'):
    require(desktop[k]==view[k])
require(len(view['leaders'])==240 and len(view['fused'])==80)
require(sum(d==i%10 for i,d in enumerate(view['leaders']))==desktop['oracle']['individual_correct'])
require(sum(d==i%10 for i,d in enumerate(view['fused']))==desktop['oracle']['fused_correct'])
print(view['scores_sha256'])
