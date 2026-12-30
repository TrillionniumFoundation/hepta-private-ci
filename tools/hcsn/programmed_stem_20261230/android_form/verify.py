"""Compare a supplied single hepta field with the build oracle. No connection or acquisition."""
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent


def unique(pairs):
    d=dict(pairs)
    if len(d)!=len(pairs):
        raise ValueError('duplicate fields')
    return d


def verify(raw):
    if len(raw)>4096 or len(raw.splitlines())!=1:
        return False
    result=json.loads(raw,object_pairs_hook=unique)
    proof=json.loads((HERE/'BUILD.json').read_bytes())['jvm_classifier_only']
    minutes=[420+d for d in proof['predictions'] if d>=0]
    if len(minutes)!=9:
        return False
    expected=dict(schema='hepta.lab.android-form.v1',authority='DENY_ALL',external_actions=0,
        system_input=False,ok=True,accepted=9,conflicts=1,touch_down=45,touch_up=45,clicks=45,
        transaction_rollbacks=9,unarmed_touch_rejected=True,minutes=minutes,detached=True,
        database_empty=True,**proof)
    return json.dumps(result,sort_keys=True)==json.dumps(expected,sort_keys=True)


if __name__=='__main__':
    try:
        ok=len(sys.argv)==1 and verify(sys.stdin.buffer.read(4097))
    except (ValueError,KeyError,TypeError,RecursionError):
        ok=False
    print(json.dumps(dict(receipt_matches=ok,source_authenticated=False),sort_keys=True))
    if not ok:
        raise SystemExit(1)
