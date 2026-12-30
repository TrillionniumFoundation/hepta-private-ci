"""Fixed process_life.py readout extraction. No training data referenced here."""
from pathlib import Path
import os,sys,tempfile,hashlib,json
from collections import namedtuple
HERE=Path(__file__).resolve().parent
PINS={"core_small.py":"571a0e8c50446892df68325a2208d1962fdec2da653b3ee0d224990dd7985da1","eventfield_build.py":"451c9ad2fe18ba701ffc76d13b54c6793446eaeb69bc380bb816ba53ccdfef7b","eventfield_native.py":"8eb88a3b6b84d733a541a887ff248377e9dc1d5978801f34a1ad09b9cd93a61a","lexical_projection.py":"5c872e5d1f6f06c1833d7c86643119f57069f8d63872214ec958cc9b80e608dc","mq_synapse.py":"0fdc9e515acfd043ab09ac510059df23e4ae96313dab3024bc6594626d32ff41","process_diagnose.py":"f54673657f544851cfea4ea2147e0dcd8d6e788c2d7512c2036049cb18baa42a","process_field.py":"c6206a3daa119db726db855db39c88ed558778a46e01ceed94afa6424f3632c5","process_guarded.py":"5ca44a309e2bb651e17c66325c94134919b94f1f55d1696c97754ccb68bf30b2","process_life.py":"63cfdc620eecf4f83453400c7cb7e763d10ea777988ebedeeb54e03d2aff5245","process_life_train.py":"1232d7400f273c9d3750e5fad86a6d6b58b7bd55e300db84eaf548fd15b1a1a0","process_online.py":"4b22fad5b96c58e7135257c18d91755839383f1005185a8ceb6b295f667e7a02","process_place.py":"40947fca805916b16c8c9e7b870a74aaabe64acdeca14b492008876000cbd7c7","process_place_bounded.py":"357fcbd39cd40b99e101816046ba42a0eb6ac7106b60eaaa4d01f3bf08d067bf","process_place_window.py":"51576898b633756d8da5cf910d9f6c809b2df360ed5317d3208fcb29e584d8fb","process_readout.py":"bb9c584589f3b31ae178eae902a37acd808b7af7c4a4bb715a9ecc0bee603e71","process_search.py":"d0be3c3715f22a34f1837714cbc0042a5e5282eaff6e19eb8dedc68d377fb496","process_tracker.py":"feb0ec1873eb04dffd809b288f91b96a3445cae907bf5cdc120f9c7369948d0f","process_variants.py":"c330513b0c0a596df196d781acab02b915e9a62f62724f8ba1de702c99588ad5","story_blind.py":"e033606e736760af641f4097dc1571a2dde59cccdb4632186576e03f40050b2a","story_cell.py":"364e34b45c157390b7a4804b13453de42b9ccdd0c1c168f88ff7620d2025ec40","story_organ.py":"be88ebf2466a78fb6b29bfc73266119a226a2c69099e2ae07f434999a6da7269","story_self.py":"7e72f75038682656550838ea4456f361df742f402ac7c61c74ca95f6331be04b","story_weights.py":"81cb78131249a0fbd65a1c1a821272487dd004cca4455de3056b366f83a4ff52","story_admitted.json":"1285074ffedf516e216d8ea950ac8f1d67f91fa781300e1054917f108f2cc582","lexical_head.json":"ef004a07432382da2a611a1abd567219f83782cebd816dacee8cf0a4e206a781","eventfield.b64":"8c0e1fe4a61828aa8344f3ee21f577db79f00675fd9cc2e37d019616e7d786ee","process_readout.json":"9c08ea931e4ad0a9ce990460317c9d0b227d78f1eb790d6828f083b3dff9ddae"}
E=(20,4,6,2,-18,-8,4,6,12,6,-2,-9)
L=(14,6,10,2,2,2,2,-12,6,2,2,-9)
def digest(b):return hashlib.sha256(b).hexdigest()
def dot(w,x):return sum(v for j,v in enumerate(w)if x>>j&1)
def setup(root):
    if not __debug__:raise RuntimeError('no -O')
    for k,h in PINS.items():
        if digest((root/k).read_bytes())!=h:raise ValueError(k)
    sys.path.insert(0,str(root))
    os.environ['TMPDIR']=tempfile.tempdir=str(HERE)
    for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[k]='1'
    import process_life as life
    import process_place_window as donor
    assert E==life.E and L==life.L
    old,p,eng=life.start(root/'story_admitted.json',root/'lexical_head.json',root/'eventfield.b64')
    prior,_=life.grid(root/'process_readout.json')
    models=dict(online=life.Gate(old,p,eng,prior,False),policy=life.Gate(old,p,eng,prior,True),
       selfedit=life.Tracker(p,eng,life.variant(old,63),True),causal=life.Tracker(p,eng,life.variant(old,63),False))
    heads,notes=life.tables()
    return life,donor,p,models,heads

def capture(ctx,row,retro=False):
    life,donor,p,models,heads=ctx
    out={k:m.predict(row) for k,m in models.items()}
    if retro:out['window']=donor.predict(row,'bounded')
    src='window'if retro else None
    actual=life.gridlife(p,row,out,heads,retro,src)
    log=[]
    class Collect:
        def __init__(self,slot):self.slot=slot
        def __getitem__(self,idx):
            if not self.slot:log.append([idx,None])
            else:log[-1][1]=idx
            return 1
    v=life.gridlife(p,row,out,(Collect(0),Collect(1)),retro,src)
    result=[]
    n=0
    for i,name in enumerate(row['participants']):
        seq=(None,*p.extract(tuple(row['sentence_texts']),name))
        group=[]
        for t,item in enumerate(seq):
            e,l=log[n]
            n+=1
            q=v[i][t]
            assert (q=='?')==(l is None)
            baseline='-'if dot(E,e)<0 else q if l and dot(L,l)>0 else '?'
            assert baseline==actual[i][t]
            group.append((e,l,q,baseline,item))
        result.append(group)
    assert n==len(log)
    return result
