"""Freeze 32 date/label/producer-stratified rows before any new model outputs."""
import os,sys,json,hashlib,io,gzip,collections,importlib.util
from pathlib import Path
import numpy as np
os.umask(0o077)
SHA=lambda b:hashlib.sha256(b).hexdigest()
PACK=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
SOURCE='0f24be9610e2a9d1874c5edccb56dfae4341274d631a7d6566885c47d9773f25'
MERGED='8158b1401ffff610e3fd720e4f2d442775a9b4f3d324b1f45f910e22f74bf21b'
PANEL=['f4d4724c28bb2a3e4af53b7e4ff44af027df5718252a2eaaba190ff235bb53ea','3620228dfce035b4881ad0cdd42f300d9dc8f44ab41ffd104d7e331d80cab175']
def pin(p,expected):
    b=p.read_bytes();assert SHA(b)==expected,str(p.name);return b
def file_sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
    cfg=json.load(sys.stdin);cache=Path(cfg['cache']);root=Path(cfg['workspace']);out=Path(cfg['output'])
    protocol=json.loads(Path(cfg['protocol']).read_bytes());model=protocol['model']
    assert file_sha(Path(cfg['base']))==model['base_sha256']
    original=pin(Path(cfg['adapter']),model['adapter_sha256']);candidate=pin(Path(cfg['candidate']),model['candidate_sha256'])
    assert len(original)==len(candidate)==9988 and original[:6912]==candidate[:6912]and original[9984:]==candidate[9984:]
    assert original!=candidate
    a=np.load(io.BytesIO(pin(root/'private.npz',SOURCE)),allow_pickle=False);ids=a['ix'];phases=a['part'];dates=a['day'];labels=a['y'][:,0]
    doc=json.loads(pin(cache/'merged/merged.json',MERGED));slots=[s for d in doc['days']for s in d['slots']]
    manifests=[];origin={};rows={};blocks={}
    for producer,folder in enumerate([cache,cache/'merged']):
        m=json.loads(gzip.decompress(pin(folder/'panel1248.gz',PANEL[producer])))
        assert m['meta']['base']==model['base_sha256']and m['meta']['adapter']==model['adapter_sha256']
        assert m['inputs']==file_sha(folder/'inputs.json')and m['source']==file_sha(folder/'launch.py')
        for r in m['rows']:
            i=int(r['slot']);assert i not in rows;rows[i]=r;origin[i]=producer
        for name,digest in m['blocks']:blocks[(producer,name)]=(folder/name,digest)
        manifests.append(m)
    assert set(rows)==set(ids.tolist())
    selected=[]
    def rank(i):return SHA(f'R18-chain32/{phases[i]}/{dates[i]}/{int(ids[i])}'.encode())
    for phase,n in [('B',8),('C',8),('F',16)]:
        where=np.where(phases==phase)[0];daylist=np.unique(dates[where]);assert len(daylist)<=n
        counts=collections.Counter();frequency=collections.Counter(int(labels[i])for i in where)
        for turn in range(n):
            day=daylist[turn%len(daylist)];pool=[int(i)for i in where if dates[i]==day and i not in selected]
            chosen=min(pool,key=lambda i:(counts[int(labels[i])],frequency[int(labels[i])],rank(i)))
            selected.append(chosen);counts[int(labels[chosen])]+=1
    for producer in [0,1]:
        if any(origin[int(ids[i])]==producer for i in selected):continue
        possible=[]
        for i in range(len(ids)):
            if origin[int(ids[i])]!=producer or i in selected:continue
            matches=[j for j,k in enumerate(selected)if phases[k]==phases[i]and dates[k]==dates[i]]
            if matches:possible.append((rank(i),i,matches))
        _,i,matches=min(possible)
        replace=max(matches,key=lambda j:rank(selected[j]));selected[replace]=i
    selected=sorted(selected,key=lambda i:int(ids[i]));assert len(selected)==len(set(selected))==32
    contract=cache/'merged/public_tick_contract.py'
    pin(contract,'55917dd1a1f158b9ef927d70b0c9f1f9d8d7065eddba0cf01f2307df7ad7a24d')
    spec=importlib.util.spec_from_file_location('chain_source_contract',contract);c=importlib.util.module_from_spec(spec);sys.modules[spec.name]=c;spec.loader.exec_module(c)
    frozen=[];needed={int(ids[i])for i in selected};activations={}
    for (producer,name),(path,digest)in blocks.items():
        data=pin(path,digest)
        with np.load(io.BytesIO(data),allow_pickle=False)as b:
            for j,slot in enumerate(b['ix']):
                if int(slot)in needed:
                    assert int(slot)not in activations
                    activations[int(slot)]=(b['Z'][j].copy(),b['S'][j].copy(),b['H'][j].copy())
    for i in selected:
        slot=int(ids[i]);state=slots[slot]['state'];q=a['raw'][i];anchor=int(a['anchor'][i])
        assert q[-1,0]==0
        history=[c.TickGroup(int(t)+anchor,((int(b),int(s)),),())for t,b,s in q]
        rebuilt=c.model_state(history);assert PACK(rebuilt)==PACK(state)
        frozen.append(dict(row=int(i),slot=slot,phase=str(phases[i]),date=str(dates[i]),label=int(labels[i]),
             producer=origin[slot],state=rebuilt,state_sha=SHA(PACK(rebuilt)),token_batch_sha=rows[slot]['h']))
    out.mkdir(parents=True,exist_ok=False,mode=0o700)
    np.savez(out/'reference.npz',ix=np.array([r['slot']for r in frozen]),
        Z=np.stack([activations[r['slot']][0]for r in frozen]),S=np.stack([activations[r['slot']][1]for r in frozen]),
        H=np.stack([activations[r['slot']][2]for r in frozen]),output=np.array([rows[r['slot']]['z']for r in frozen],dtype='<f4'))
    summary={}
    for phase in 'BCF':
        r=[z for z in frozen if z['phase']==phase]
        summary[phase]=dict(rows=len(r),dates=len({z['date']for z in r}),labels=dict(sorted(collections.Counter(str(z['label'])for z in r).items())),
                           producers=dict(collections.Counter(str(z['producer'])for z in r)))
    selection=dict(source_sha=SOURCE,manifest_sha=MERGED,panel_sha=PANEL,protocol_sha=file_sha(Path(cfg['protocol'])),
        base_sha=model['base_sha256'],adapter_sha=model['adapter_sha256'],candidate_sha=model['candidate_sha256'],
        reference_sha=file_sha(out/'reference.npz'),rows=frozen,coverage=summary)
    (out/'selection.json').write_bytes(PACK(selection))
    public=dict(selection_sha=file_sha(out/'selection.json'),reference_sha=selection['reference_sha'],coverage=summary,
        base_sha=model['base_sha256'],adapter_sha=model['adapter_sha256'],candidate_sha=model['candidate_sha256'],
        candidate_changed_f32_words=int(np.count_nonzero(np.frombuffer(original[6912:9984],'<u4')!=np.frombuffer(candidate[6912:9984],'<u4'))))
    (out/'coverage.json').write_bytes(PACK(public));print(json.dumps(public,separators=(',',':')))

if __name__=='__main__':main()
