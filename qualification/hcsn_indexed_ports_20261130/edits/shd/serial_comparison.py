"""One-core paired full-run fits, keeping result artifacts and comparing all individual held predictions."""
from argparse import Namespace
import json
import os
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
from tangent_followup import run

root=Path(sys.argv[1]);bank=Path(sys.argv[2]);dest=root/'serial'
dest.mkdir(exist_ok=True)
if not (dest/'panels.npz').exists():(dest/'panels.npz').symlink_to((root/'panels.npz').resolve())
reports=[]
for arm,method in [('prices','partition'),('prices','adam025'),('moments','adam025'),('moments','partition')]:
    t=perf_counter();run(Namespace(root=dest,bank=bank,arm=arm,mode=method));pipeline=perf_counter()-t
    prefix='tplus_'+arm+'_'+method
    a=np.load(root/(prefix+'_pred.npz'));b=np.load(dest/(prefix+'_pred.npz'))
    assert set(a.files)==set(b.files)
    changes={k:int(np.count_nonzero(a[k]!=b[k])) for k in a};assert not any(changes.values())
    rr=json.loads((dest/(prefix+'.json')).read_text())
    reports.append({'arm':arm,'method':method,'affinity':sorted(os.sched_getaffinity(0)),'wall_seconds_two_seeds_including_all_recorded_val_intermediates':pipeline,
                    'init_seconds':rr['init_seconds'],'panel_seconds':rr['panel_seconds'],'all_saved_prediction_changes':sum(changes.values()),
                    'rows':rr['rows']})
(root/'tplus_serial.json').write_text(json.dumps(reports,indent=2)+'\n')
