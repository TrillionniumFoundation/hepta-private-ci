"""One durable outer intent, then exec into the qualified GNU timeout."""
import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
import time
from common import *


def launch(freeze_path,freeze_sha,review_path,review_sha):
    f=check_freeze(freeze_path,freeze_sha)
    check_review(review_path,review_sha,freeze_sha)
    output=Path(f['output_root'])
    if output.exists() or Path(f['artifact_path']).exists():
        raise FileExistsError('Existing intent or artifact; reconcile, never replay')
    output.mkdir(exist_ok=False)
    start=time.monotonic();deadline=start+170
    command=['/usr/bin/timeout','--signal=TERM','--kill-after=5s','RECOMPUTED_AFTER_INTENT_FSYNC',sys.executable,'-B',
        str(Path(f['adapter_root'])/'owner.py'),'--freeze',str(freeze_path),'--freeze-sha256',freeze_sha,
        '--review',str(review_path),'--review-sha256',review_sha]
    durable_json(output/'OUTER_INTENT.json',dict(schema='hepta.continuation-outer-intent.v2',
        execution_id=EXECUTION_ID,freeze_sha256=freeze_sha,review_sha256=review_sha,
        utc=datetime.now(timezone.utc).isoformat(),entry_monotonic=start,absolute_outer_deadline_monotonic=deadline,
        external_timeout_seconds=170,cancellation='GNU timeout payload group; all science workers are same-group leaves',
        command_template=command,scientific_dispatches_before_exec=0),exclusive=True)
    remaining=deadline-time.monotonic()
    if remaining<=0:raise TimeoutError('Outer budget exhausted during durable intent')
    command[3]=format(remaining,'.9f')+'s'
    os.environ['HCSN_CONTINUATION_OUTER_DEADLINE_MONOTONIC']=str(deadline)
    os.environ['HCSN_CONTINUATION_ACTUAL_OUTER_COMMAND']=json.dumps(command)
    os.environ['PYTHONDONTWRITEBYTECODE']='1'
    os.execv('/usr/bin/timeout',command)


if __name__=='__main__':
    if sys.flags.optimize:raise RuntimeError('Assertions must remain enabled')
    ap=argparse.ArgumentParser()
    for name in ('freeze','freeze-sha256','review','review-sha256'):ap.add_argument('--'+name,required=True)
    a=ap.parse_args();launch(a.freeze,a.freeze_sha256,a.review,a.review_sha256)
