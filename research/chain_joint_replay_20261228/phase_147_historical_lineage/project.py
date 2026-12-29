"""Project already recorded answers and opaque identities. No input snippets, fitting, or scoring model."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy
from zipfile import ZipFile

H=lambda b:sha256(b).hexdigest()
PIN={
 'stage96/history127/pins.json':'2df6495ed308ca5315506e2f3c20c0b5bd6c6e930584054d71fb7837a78a0a90',
 'stage96/history127/private_pins.json':'d1906f0a279b9904239e7506ddfb7a8e55e5b3255d86b641004b5bc79dd60b3c',
 'stage96/history127/projection127.json':'060510289b4484107ac95be35745b8e7d94b6099dbbc549cdaa14fd47b0d6064',
 'stage96/history127/extract127.py':'4d132f8ec039768f721aaa84a2ceb1e69a3837216ae3a83d32c22b94f9fd6135',
 'stage2/lexical/inspect_inputs.py':'282c7e909bc674d8199008e2c729ad3cbe9951260017bd6869fe6079a0b6b6ca',
 'stage2/lexical/bags.xz':'fc46fbb9a1786107dc852b85e99fb73f4f316456dd8cbabfc10c7900363cde76',
 'stage4/xfer/scope.tsv':'a9015d0d908a8acbf576c490c973bdee745270b6b3480389a533ba77bf6ba12b',
 'stage7/prereg/holdout.py':'0a82122c5478d3e408e54276f77bd623d5dd7bf0c1cfd830f11ef6b9f7902473'}
ZIP={
 2:'741d18a19f7cef203165be0c291c9b136b0d04bdd666b2b4e5294ca63424f4c7',
 4:'267df688a42f63546df3ea624b15ecd56ad96091371455337a43d2334c289179',
 7:'cf4ff9b5bb2d5088aace6c0b118628f6f764477c0c76ee9ff4c762a12e6cb8e7'}
FIELDS=['path_sha256','blob','text_sha256','legacy_sha256','bag']


def need(ok,label):
    if not ok:
        raise ValueError(label)


def get(root):
    def check(p,d):
        b=(root/p).read_bytes()
        need(H(b)==d,'input '+p)
        return b
    files={p:check(p,d) for p,d in PIN.items()}
    history='stage96/history127/'
    load=lambda name:json.loads(files[history+name])
    local=load('pins.json')
    files.update({p:check(p,d) for p,d in local.items()})
    for stage,names in [(2,['lexical/'+f for f in ['index.tsv.xz','bags.xz','paired_rows.tsv.xz',
            'paired_files.tsv.xz','index_report.json','controls.json','controls.json.receipt.json','lexical.json']]),
            (4,['stage4/xfer/scope.tsv']),(7,['stage7/prereg/holdout.py'])]:
        p=f'deliverables/Chain_Hepta_Stage{stage}_20261227.zip'
        check(p,ZIP[stage])
        with ZipFile(root/p) as z:
            for key in names:
                need(z.read(key)==files['stage2/'+key if stage==2 else key],'archive mismatch')
    preserved=load('projection127.json')
    # Reuse the original read-only stream decoder, not any worker or model source.
    a=runpy.run_path(str(root/history/'extract127.py'))['old'](files)
    need(all(v==preserved['consumer'][k] for k,v in a.items()),'earlier projection')
    plan,rows,record=runpy.run_path(str(root/'stage2/lexical/inspect_inputs.py'))['get_inputs']()
    need(record==json.loads(files['stage2/lexical/index_report.json']),'counts')
    archival=list(csv.DictReader(files['stage4/xfer/scope.tsv'].decode().splitlines(),delimiter='\t'))
    need(len(archival)==81,'separate archive')
    for r in archival:
        r['legacy_sha256']=r['vector_sha256']
    windows=plan['windows']+['archive81']
    sets=[[r for r in rows if r['part']==i] for i in range(7)]+[archival]
    shared={name:{field:{r[field] for r in subset} for field in FIELDS if field in subset[0]}
            for name,subset in zip(windows,sets) if name!='consumer'}
    by_key={f:Counter(r[f] for r in sets[4]) for f in FIELDS}
    refs=[]
    idx={}
    for r,(file,hits) in zip(sets[4],a['rows'],strict=True):
        need(file==idx.setdefault(r['file'],len(idx)),'file order')
        # One-way tag for *historical testing* only, no prospective v1 ID is inferred.
        tag=H(json.dumps([a['historical'],r['path_sha256'],r['blob'],r['start'],r['length'],
                          r['text_sha256'],r['legacy_sha256']],separators=(',',':')).encode())
        masks={k:sum(1<<i for i,f in enumerate(FIELDS) if f in s and r[f] in s[f]) for k,s in shared.items()}
        refs.append([file,hits,tag,[masks[name] for name in shared],by_key['bag'][r['bag']]])
    need(len(refs)==len(set(r[2] for r in refs))==190,'identity')
    overlap={k:{f:len(set(by_key[f])&v) for f,v in item.items()} for k,item in shared.items()}
    s=json.loads(files['stage11/prospective/status.json'])
    b=preserved['later']
    known=sorted({x['commit'] for x in s['prior_references']}|{b['public']})
    need(b['stops']==['NO_CLOSED_PRIOR','NO_DESIGN','NO_EXTERNAL_WINDOWS'],'missing evidence')
    need((b['primary'],b['reference'])==('quadratic3','lexical3'),'registered pair')
    need(s['prospective_tasks_admitted']==0 and not s['independently_authenticated'] and len(known)==17,'no admitted tasks')
    order=[name+str(g) for g in (1,2,3) for name in ('quadratic','lexical')]
    pairs=[[f,''.join(y[b['arms'].index(arm)] for arm in order)] for f,y in b['rows']]
    return dict(inputs=PIN,archive={str(i):pin for i,pin in ZIP.items()},already_observed_commits=known,
        first=dict(arms=a['arms'],rows=refs,window_order=list(shared),bits=FIELDS,
             unique_by_key={f:len(c) for f,c in by_key.items()},common_unique=overlap),
        later=dict(arms=order,rows=pairs,groups=b['groups'],filters_reported=b['filters'],
             verified_projection_only=True,query_set_digest=b['queries'],original_pins={
              name:v for name,v in load('private_pins.json').items() if name in
              ['phase_63_test_sources/truth.json','phase_63_test_sources/forecast.json']}),
        eligibility='HISTORICAL_ONLY',latest_independent_streams_observed=0)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2])
    print(json.dumps(get(ap.parse_args().root),sort_keys=True,separators=(',',':')))
