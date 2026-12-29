"""Recover the three sanitized H transcripts. Caller jobs launch separately from the copy step."""
from pathlib import Path
import sys
import argparse
import hashlib
import json
import re

STATUS=('state','exit_code','output_complete','output_durable','timed_out','automatic_retry','cancelled',
        'log_bytes','log_errors','log_synced','log_truncated','terminal_publication_confirmed')
KEYS=('copy','fresh','revoke')


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def extract(name,item,summary):
    status={k:item['status'][k] for k in STATUS}
    text=item['stdout']
    require(status['log_bytes']['stdout']['stored']==len(text.encode()) and status['output_complete'] is True,'complete stdout')
    require((summary['host'],summary['tag'],summary['state'],summary['exit'])==('rog','s123'+name,'succeeded',0)
            and summary['output']==text+'\n' and summary['job_id']==item['job_id'],'exact counterpart')
    rows=[]
    for raw in text.splitlines():
        value=re.sub(r' \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$','',raw)
        require(re.fullmatch(r"[A-Za-z0-9_ \.='\[\],;:-]+",value) and value.startswith(
            ('ready ','verified ','prefix ready','exit ','B04_WINDOW ','B04_FIFTH ','B04_FIFTH_REVOKED ',
             'test result: ','progress ','after [','complete ','checked ')), 'unexpected record')
        rows.append(value)
    return dict(status=status,records=rows,archive_extra_newlines=1,archive_output_sha256=hashlib.sha256(summary['output'].encode()).hexdigest())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('logs',type=Path)
    args=parser.parse_args()
    inputs=json.load(sys.stdin)
    require(set(inputs)==set(KEYS) and len({x['job_id']for x in inputs.values()})==3,'three jobs')
    output={}
    for k in KEYS:
        raw=(args.logs/('rog-s123'+k+'-succeeded.json')).read_bytes()
        output[k]=extract(k,inputs[k],json.loads(raw))
    print(json.dumps(output,sort_keys=True,indent=2))
