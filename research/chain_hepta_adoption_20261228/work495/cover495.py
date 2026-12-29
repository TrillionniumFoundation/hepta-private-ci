"""Independent count of the seven batches including the extra P476 integration cases.
Use the saved envelopes and registered labels directly, without loading the build drivers.
"""
import base64
import hashlib
import json
import re
import sys
import zlib
from collections import Counter
from pathlib import Path

HERE=Path(__file__).resolve().parent
PINS={
    'plan495.json':'bcc1044a1a9f1a8ced9fcc184d3ba17ae88df0ee1059d1fd78900bd20ff9c864',
    'review495.json':'ac83029d99a6791ddba02168ffa7a0745ddba89fd7cd7685c2e97ac911f0de9a',
    'source431.json':'154f58573e46103503573787ca6ee8499d8903f424bac1d8319e43931924683c',
    'balance492.json':'06701509a5ce8ff3d6819aa3338c063c74222994e188d5bab9d1c5ff19493529',
    'native486.json':'ce08c388d9703f292751678ca940f77c90a78adaebaa3acc4161a62ac4b720aa'}
def need(x,name):
    if not x:raise ValueError(name)
def digest(b):return hashlib.sha256(b).hexdigest()
def fingerprint(z):return digest(json.dumps(z,sort_keys=True,separators=(',',':')).encode())
def read(name):
    root=HERE.parent
    paths=(HERE,root/'work492',root/'work431',root/'bundle431/work431',root/'typed_trace',root/'bundle431/typed_trace')
    b=next((folder/name).read_bytes() for folder in paths if (folder/name).exists())
    need(digest(b)==PINS[name],name)
    return json.loads(b)
def inflate(obj):
    b=zlib.decompress(base64.b64decode(obj['zlib_b64'],validate=True))
    need(len(b)==obj['bytes'] and digest(b)==obj['sha256'],'compressed envelope')
    record=json.loads(b)
    need(obj['complete'] is True and record['complete'] is True,'complete run')
    return record

def summary(keys):
    per=Counter(t for t,h in keys)
    return dict(total=len(keys),library=per['library'],integration=len(keys)-per['library'],
                per_target=dict(per),id=fingerprint(sorted(keys)))

def inspect(old,state,plan):
    need(state['launcher']==plan['launcher'] and state['target_commit']==plan['commit'] and
         state['selected_plan']==plan['plan'] and state['reviewed']==plan['reviewed'],'code and plan')
    for col in ('target_plan','preflight','version','driver','plan','pre','lock_after','after','compiled_source',
                'extra','final_source','delta_files','lib_blob'):
        need(state[col]==old[col],col)
    need(state['compiled_source']==state['final_source']==plan['source'] and not state['extra'],'source')
    need(state['jobs']==1 and state['nice']>=15 and state['sandbox']['rc']==0,'isolation')
    for part in ('hepta-infer-core','hepta-neuron','listing','ignored'):
        y=state[part]
        need(y['rc']==0 and 0<y['elapsed_ns'] and y['limit_s']==old[part]['limit_s'],part)
        keys=('inputs','inputs_sha','image','argv_sha') if part.startswith('hepta-') else ('stdout_bytes','stdout_sha')
        need(all(y[k]==old[part][k] for k in keys),part)
    need(state['ignored']['stdout_bytes']==0 and state['listing']['count']==347,'limited keys')
    need(set(state['groups'])==set(plan['cases']),'groups')
    observed=set()
    for name,selected in plan['cases'].items():
        data=state['groups'][name]
        tests=data['test']
        wire=tests['stdout'].encode()
        need(data['complete'] and tests['rc']==0 and tests['limit_s']==65 and tests['elapsed_ns']>0,name)
        need(digest(wire)==tests['stdout_sha'] and len(wire)==tests['stdout_bytes'],'raw output')
        lines=tests['stdout'].strip().splitlines()
        n=len(selected)
        need(lines[0]=='running %d tests'%n,'header')
        need(re.fullmatch(f'test result: ok[.] {n} passed; 0 failed; 0 ignored; 0 measured; {347-n} filtered out; finished in [0-9]+[.][0-9]+s',
                          lines[-1]) is not None,'footer')
        need(data['selected']==selected and sorted(tests['passed'])==sorted(selected),'selection')
        need(sorted(k for k in lines[1:-1] if k)==sorted('test '+key+' ... ok' for key in selected),'exact pass lines')
        need(not observed.intersection(selected),'disjoint')
        observed.update(selected)
    return observed

def run(args):
    need(len(args)<=1,'optional native495.json')
    plan=read('plan495.json')
    review=read('review495.json')
    need(plan['launcher']==digest((HERE/'native495.py').read_bytes()),'driver identity')
    decision={k:plan[k] for k in ('cases','reviewed','roster','source','commit','previous_receipt','reference','target_plan','previous_plan')}
    need(fingerprint(decision)==plan['plan']==review['plan'] and review['source_blobs']==plan['reviewed'],'plan identity')
    names={k for row in plan['cases'].values() for k in row}
    lines=review['lines']
    need(set(lines)==names and len(names)==len({tuple(x) for x in lines.values()})==20 and
         {x[0] for x in lines.values()}==set(plan['reviewed']) and all(x[1]>0 for x in lines.values()),'reviewed names')
    registry=read('source431.json')['passed']
    keys={(t,h) for i,t,h,z in registry}
    before=read('balance492.json')
    outstanding=set(map(tuple,before['remaining_ids']))
    done=keys-outstanding
    need(len(keys)==len(registry)==366 and summary(keys)==before['registry'] and
         summary(outstanding)==before['remaining'] and summary(done)==before['verified'],'registry and prior')
    need(before['compiled']==plan['source'] and len(done)==258 and before['batches']['476']['integration']==5,'six batches')
    def labels(group):return {('library',digest(k.encode())) for k in group}
    selected=labels(names)
    need(selected<=outstanding and not selected&done,'unrun selection')
    verified=set()
    if args:
        b=Path(args[0]).read_bytes()
        need(len(b)<=16384,'receipt size')
        state=inflate(json.loads(b))
        verified=labels(inspect(inflate(read('native486.json')),state,plan))
        need(verified==selected,'complete observed set')
    combined=done|verified
    return dict(mode='observed' if verified else 'plan',plan=plan['plan'],registry=summary(keys),
                prior=summary(done),selected=summary(selected),already_run=len(done&selected),
                if_all_pass=summary(done|selected),additional=summary(verified),
                observed=summary(combined),remaining=summary(keys-combined),
                inherited_extra_integrations=5,library_only_chain_plus_first_six=len(combined)-5)

if __name__=='__main__':
    print(json.dumps(run(sys.argv[1:]),indent=2,sort_keys=True))
