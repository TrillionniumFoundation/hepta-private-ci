"""Check byte receipts, transport commitments and every native batch descriptor."""
from hashlib import sha256
from pathlib import Path
import argparse
import json

from bridge_q30 import need
from rust_replay import QUALIFIED

D=Path(__file__).resolve().parent


def check(repeated=None):
    evidence=(D/'RUST_Q30.json').read_bytes()
    receipt=json.loads((D/'RECEIPT_Q30.json').read_bytes())
    out=receipt['stdout']
    need((len(evidence),sha256(evidence).hexdigest())==
         (out['evidence_bytes'],out['evidence_sha256']),'remote log')
    status=receipt['terminal']
    need(status['state']=='succeeded' and status['exit_code']==0 and status['output_complete']
         and not status['timed_out'] and not status['cancelled'],'terminal')
    need(receipt['runner_sha256']==sha256((D.parent/'adapter'/'rust_replay.py').read_bytes()).hexdigest(),'runner')
    br=json.loads((D/'BRIDGE_Q30.json').read_bytes())
    ma=json.loads((D/'MARGINS_Q30.json').read_bytes())
    native=json.loads(evidence)
    if repeated:
        copy=json.loads(repeated.read_bytes())
        def stable(report):
            for domain in report['domains'].values():
                for b in domain['batches']:b.pop('process_elapsed_ns')
            return report
        need(stable(copy)==stable(native),'fresh native replay changed')
    need(native['binary_sha256']==QUALIFIED and native['authority_claimed'] is False and
         native['fresh_encoder_forwards']==0 and native['masked_edit'] is False,'scope')
    for k in ('payload_sha256','payload_uncompressed_sha256'):need(br[k]==native[k],k)
    need(set(native['domains'])==set(br['domains'])==set(ma['domains'])=={'airline','retail'},'domains')
    rows=logits=jobs=pairs=0
    for dm,x in native['domains'].items():
        b=br['domains'][dm]
        old=json.loads((D.parent/'adapter'/'RUST.json').read_bytes())['domains'][dm]
        earlier=json.loads((D.parent/'adapter'/'WITHDRAW_Q30.json').read_bytes())['domains'][dm]
        need(earlier['base_head']==x['head']!=old['head'],'Q30 head')
        need(old['argmax']==x['argmax'] and old['logits']!=x['logits'],'agreement scope')
        m=ma['domains'][dm]
        need({k:v for k,v in x.items() if k!='batches'}==out['domains'][dm],'stdout')
        need(x['head']==b['head'],'head')
        need(x['argmax']==b['expected_argmax']==m['exact_argmax_sha256'],'argmax')
        need(x['logits']==b['expected_logits']==m['native_logits_sha256'],'logits')
        pos=0
        for batch in x['batches']:
            need(batch['exit']==0 and batch['start']==pos and 1<=batch['rows']<=96,'batch')
            pos+=batch['rows']
        need(len(x['batches'])==x['invocations'],'batches')
        need(pos==x['rows']==b['cold_inputs']==m['rows']==m['exact_argmax_matches'],'rows')
        need(m['min_positive_slack_ratio'][0]>0 and m['min_positive_slack_ratio'][1]>0,'margin')
        need(pos*b['actions']==x['action_logits']==m['margins']+pos,'dimensions')
        rows+=pos
        pairs+=m['margins']
        logits+=x['action_logits']
        jobs+=x['invocations']
    return dict(rows=rows,margins=pairs,logits=logits,invocations=jobs,repeated=bool(repeated))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--repeated',type=Path)
    print(json.dumps(check(p.parse_args().repeated),sort_keys=True))
