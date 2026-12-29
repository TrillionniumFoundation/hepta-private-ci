"""Reduce pinned upstream receipts and normal numeric reference rows. Never execute HIA."""
from pathlib import Path
from hashlib import sha1,sha256
from collections import Counter
from argparse import ArgumentParser
import json, gzip, base64, struct,zlib
P=Path(__file__).resolve().parent
HEAD="053dbe922586b209f1949edb37f77d9e6b70aa3d"
INDEX="396eeefd9392a2e0c600bb7b551c4b0d09b3b52c1db30b1273314df1f2b35ab2"
SUB='research/cell_system_review_20261229/temporal_v2/'
F=1<<37
def h(b):return sha256(b).hexdigest()
def git(b):return sha1(b'blob %d\0'%len(b)+b).hexdigest()
def ck(b,msg):
    if not b:raise ValueError(msg)
def serial(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def norm(x):return [int(v) for v in x]
def trunc(v,d):return (-1 if v<0 else 1)*(abs(v)//d)
def reduce(root):
    new,old=root/'local396',root/'local388'
    idx=(new/'index.json').read_bytes()
    ck(h(idx)==INDEX,'index')
    inventory=json.loads(idx)
    base={}
    for item in inventory:
        k=item['path']
        b=(new/k).read_bytes()
        ck(len(b)==item['size'] and git(b)==item['sha'],'delta '+k)
        if k.startswith(SUB+'hia/'):base[k[len(SUB+'hia/'):]]=b
    manifest=base['SHA256SUMS'].decode().splitlines()
    for line in manifest:
        fingerprint,name=line.split('  ',1)
        ck(h(base[name])==fingerprint,'manifest '+name)
    ck(len(manifest)==len(base)-1==67,'evidence count')
    def file(k):return json.loads(base[k])
    info=file('EXECUTION.json')
    obj=file('objective.json')
    artifacts=info['artifacts']
    for k,p in [('source','candidate.core.json'),('candidate','candidate.canonical.core.json'),
                ('objective','objective.json'),('cost_policy','cost_policy.json'),('workload_part0','workload.part0.json')]:
        ck(artifacts[k]['sha256']==h(base[p]),'artifact '+k)
    def read(name):
        j=file('receipts/'+name+'.response.json')
        raw=json.loads(j["content"][0]['text'])['stdout']
        b=bytes.fromhex(raw['bytes_hex'])
        ck(raw['size']==len(b) and raw['text'].encode()==b,'job output')
        v=json.loads(b)
        ck(v['catalog_sha256']==info['catalog_sha256'],'catalog')
        return v['response']
    c=read('07_verify_core.job')['result']
    n=read('09_verify_native.job.p0')['result']
    emit=read('08_emit.job')['result']
    for q in (c,n,emit):
        ck(q['candidate']==artifacts['candidate'] and not q['adopted'],'identity')
    ck(c['verification_receipt']==artifacts['core_verification'] and
       n['verification_receipt']==artifacts['native_verification'],'verification receipts')
    ck(emit['build_receipt']==artifacts['build_receipt'] and not emit['native_execution_observed'],'emit')
    checks={v['claim']:v['status'] for v in c['checks']+n['checks']}
    ck(checks=={v['claim']:v['status'] for v in info['claims']} and set(checks)==set(obj['required_claims']),'claims')
    ev=read('10_evaluate.job')
    ck(ev==info['evaluation'] and ev['status']=='rejected' and not info['qualifications_closed'],'rejection')
    gold=file('golden.json')
    reference=(old/(SUB+'reference_vectors.json.gz')).read_bytes()
    rust='codex-rs/hepta-neuron/src/temporal_trace_v2_oracle_tests.rs'
    ck(gold['sources'][rust]==h((old/rust).read_bytes()) and
       gold['sources'][SUB+'reference_vectors.json.gz']==h(reference) and
       gold['sources']['reference_vectors_uncompressed']==h(gzip.decompress(reference)),'parents')
    cloud=[norm(row)for row in json.loads(gzip.decompress(reference))['rows']]
    all_cases=file('workload.json')['cases']
    batches=[file('workload.part%d.json'%i)['cases'] for i in range(4)]
    ck([len(q)for q in batches]==[128]*4 and Counter(map(serial,all_cases))==Counter(serial(y) for q in batches for y in q),'batch multiset')
    rows=[]
    for i,(ref,case) in enumerate(zip(gold['rows'],all_cases,strict=True)):
        ck(ref['index']==i and case['expected']['values']==[ref['return_u32']],'case status')
        if ref['return_u32']:continue
        nums=norm(ref['numeric_decimal'])
        x,d,t,dt,y,z=nums
        left=x.to_bytes(16,'big',signed=True)+struct.pack('>qQQ',d,t,dt)
        right=y.to_bytes(16,'big',signed=True)+struct.pack('>q',z)
        ck(left.hex()==case['arguments'][0]['bytes_hex']==ref['input_hex'] and right.hex()==ref['output_hex'],'values')
        ck([q['sha256'] for q in case['expected']['buffers']]==[h(left),h(right)],'record identity')
        origin=ref['origin']
        if origin.startswith('reference_vectors:'):ck(nums==cloud[int(origin.split(':')[1])],'reference')
        rows.append([origin,nums])
    summary=dict(commit=HEAD,index_sha256=INDEX,delta_files=len(inventory),delta_bytes=sum(r["size"]for r in inventory),
             hia_manifest_rows=len(manifest),manifest_sha256=h(base["SHA256SUMS"]),
             source_hia=h(base['candidate.core.json']),canonical_hia=h(base['candidate.canonical.core.json']),
             checks=checks,behavior_method=next(v['method'] for v in info['claims'] if v['claim']=='behavior_equivalence'),
             evaluation=ev['status'],code=ev['error']['code'],phase=ev['error']['phase'],submitted=info['workload']['submitted_records'],
             prepared=len(all_cases),native_executed=info['workload']['native_workload_cases_executed'],adopted=info['native']['adopted'],
             expected_numeric=len(rows),remaining_records=len(all_cases)-len(rows),source_vectors=h(reference))
    return dict(summary=summary,reference=cloud,golden=rows)
def run(data):
    r=data["summary"]
    ck((r["commit"],r["index_sha256"],r["delta_files"],r["delta_bytes"])==(HEAD,INDEX,174,3801042),'scope')
    ck(r["evaluation"]=="rejected" and r["phase"]=="verification" and r["code"]=="E_HIA_CLAIM_REQUIRED" and
       r["native_executed"]==0 and not r['adopted'] and r['submitted']==128,'finite execution')
    ck(r['checks']==dict(core_admission="proved",behavior_equivalence="proved",encoding_check="proved",lowering_refinement="unsupported")
       and r['behavior_method']=='canonical_core_identity','claims')
    original=data['reference']
    candidate=[q for k,q in data['golden']]
    ck(len(original)==3822 and len(candidate)==r['expected_numeric']==499,'sets')
    both={}
    kinds=Counter(k.split(':')[0]for k,v in data['golden'])
    for row in original+candidate:
        x,d,t,dt,y,z=row
        ck(abs(x)<=2**64 and abs(d)<=2**27 and 1<=t<=86400000000 and 1<=dt<2**64,'domain')
        ck(trunc(x*t+dt*d*F,t+dt)==y and trunc(y,F)==z,'independent integer reference')
        both[tuple(row[:4])]=(y,z)
    a,b=[set(tuple(row[:4]) for row in group) for group in (original,candidate)]
    tape=bytearray()
    for x,d,t,dt in sorted(both):
        y,z=both[x,d,t,dt]
        tape+=x.to_bytes(16,'big',signed=True)+struct.pack('>qQQ',d,t,dt)+y.to_bytes(16,'big',signed=True)+struct.pack('>q',z)
    out=dict(observation=r,origins=kinds,reference_rows=len(original),reference_distinct=len(a),
             golden_distinct=len(b),overlap=len(a&b),union=len(both),tape_sha256=h(tape),tape_bytes=len(tape))
    return out,tape
if __name__=='__main__':
    ap=ArgumentParser()
    ap.add_argument('--project',type=Path)
    ap.add_argument('--materialize',action='store_true')
    opt=ap.parse_args()
    if opt.project:
        x=reduce(opt.project)
        run(x)
        print(base64.b64encode(zlib.compress(serial(x),9)).decode())
    else:
        x=json.loads(zlib.decompress(base64.b64decode((P/'input400.b64').read_text())))
        out,raw=run(x)
        if opt.materialize:
            f=P/'states400.bin'
            if not f.exists():
                with f.open('xb')as file:file.write(raw)
            ck(f.read_bytes()==raw,'tape')
        print(json.dumps(out,indent=2,sort_keys=True))
