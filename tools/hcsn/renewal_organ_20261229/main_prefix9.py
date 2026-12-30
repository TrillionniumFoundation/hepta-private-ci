"""Offline exact eligibility replay. No owner, model, platform driver or cloud operation."""
from pathlib import Path
from hashlib import sha1,sha256
from collections import Counter
from fractions import Fraction
import sys,json,base64,ast,itertools
BASE='research/ndu_portfolio_continuation_20261229/natural_inputs/compute_choice_prefix_fraction_v1'
COMMIT='4a7ab4e339eb57cb34ab05e382aa68b0bb58290f'
MANIFEST='3315b809a334c03339e8a15e80210ffea35012f218256099a168eca21d47b038'
def sha(x):return sha256(x).hexdigest()
def need(x):
    if not x:raise ValueError('compute prefix mismatch')
def blob(root,rel):
    p=Path(rel)
    need(not p.is_absolute() and '..'not in p.parts)
    q=root/p
    need(not q.is_symlink()and q.resolve().is_relative_to(root.resolve()))
    return q.read_bytes()
def inventory(root):
    raw=blob(root,'PUBLICATION_MANIFEST_V1.json')
    need(sha(raw)==MANIFEST)
    entries=json.loads(raw)['files']
    paths=set()
    types=Counter()
    hashes=set()
    size=len(raw)
    for row in entries:
        n=Path(row['relative_path']).relative_to(BASE)
        t=blob(root,n)
        need(sha(t)==row['sha256'] and len(t)==row['bytes'] and n not in paths)
        need(sha1(b'blob %d\0'%len(t)+t).hexdigest()==row['git_blob_sha1'])
        if n.suffix=='.py':ast.parse(t)
        if n.suffix=='.json':json.loads(t)
        paths.add(n)
        types[n.suffix]+=1
        hashes.add(row['git_blob_sha1'])
        size+=len(t)
    need(len(entries)==283 and len(hashes)==206)
    d=root/'public_actual'
    def obj(n):return json.loads(blob(d,n))
    packet=obj('transport/PACKET.json')
    need(len(set(row['relative_path']for row in packet['files']))==len(packet['files'])==173)
    for row in packet['files']:
        need(blob(d,row['relative_path'])==base64.b64decode(row['data_b64'],validate=True))
    need(sha(base64.b64decode(packet['run_b64'],validate=True))==packet['run_sha256'])
    sources=obj('source_root/SOURCE_FREEZE_EXECUTION_V1.json')
    delivery=obj('delivery_manifest.json')
    for rows,key,p in [(sources['basis'],'path',d),(sources['files'],'relative_path',d/'source_root'),
                       (delivery['originals'],'member',d)]:
        need(len(rows)==len({row[key]for row in rows}))
        for row in rows:
            t=blob(p,row[key])
            need(sha(t)==row['sha256'] and len(t)==row['bytes'])
    need(len(sources['basis'])==141 and len(sources['files'])==10 and len(delivery['originals'])==190)
    return dict(files=284,unique=207,bytes=size,extensions_except_manifest=types,
                delivered=190,basis=141,active=10,packet=173)
def check_algebra(q):
    # Exhaust paired support with losses exactly zero or one.
    atoms=list(itertools.product((Fraction(0),Fraction(1)),repeat=4))
    plans=q.all_plans()
    result=Counter()
    retained=Counter()
    by_name={p['key']:p for p in plans}
    for a,b in itertools.combinations_with_replacement(atoms,2):
        r=q.prefix_bounds(q.fixture([a,b]),plans)
        pair=[q.prefix_bounds(q.fixture([x]),plans)for x in (a,b)]
        sets=[set(x['retained_keys'])for x in pair]
        kept=set(r['retained_keys'])
        need(kept.issuperset(sets[0]|sets[1]))
        retained[len(kept)]+=1
        result['extra']+=int(len(kept)>len(sets[0]|sets[1]))
        result['pairs']+=1
        for i,s in enumerate(r['pairwise_bounds']):
            lo,hi=q.f(s['generation_difference_lower']),q.f(s['generation_difference_upper'])
            targets=[x['pairwise_bounds'][i]for x in pair]
            need(lo==min(q.f(v['generation_difference_lower'])for v in targets))
            need(hi==max(q.f(v['generation_difference_upper'])for v in targets))
            start,end=s['short'],s['long']
            gain=[sum(1-y for y in x[start:end])/8 for x in (a,b)]
            need(q.f(s['terminal_delta_min'])==min(gain)and q.f(s['terminal_delta_max'])==max(gain))
            for j,(x,y)in enumerate(zip(by_name['copy_video'+str(start)]['steps'],
                                        by_name['copy_video'+str(end)]['steps'])):
                need(y['fee_rate_ticks']-x['fee_rate_ticks']==s['fee_delta_ticks'][j])
            result['comparisons']+=1
    return dict(total=result,retained=retained)
def main(root):
    inv=inventory(root)
    d=root/'public_actual'
    tail=Path('research/ndu_portfolio_continuation_20261229/natural_inputs')
    sys.path[:0]=[str(d/'source_root/science_repo'/tail),str(d/'basis_repo'/tail)]
    from shared_capture_compute_choice_v1 import qualify_prefix_bounds as q
    saved=json.loads(blob(d,'results/QUALIFICATION.json'))
    check=dict(records=[])
    q.run(check,lambda:None)
    need(check['records']==saved['records'] and len(check['records'])==20)
    need(all(r['passed']for r in check['records']))
    counts=Counter(r['kind']for r in check['records'])
    need(counts==dict(positive=8,rejection=12))
    need(saved['actual_owner_route_qualified']==False and saved['authority']=='DENY_ALL')
    result=dict(inventory=inv,source=sha(Path(__file__).read_bytes()),commit=COMMIT,tests=counts,
        exact_replay=True,additional=check_algebra(q),owner_execution=False,model_calls=0)
    need(inventory(root)==inv)
    return result
if __name__=='__main__':print(json.dumps(main(Path(sys.argv[1])),sort_keys=True,indent=1))
