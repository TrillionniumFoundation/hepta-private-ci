"""Project two output rows in the real language readout, store both prior and child."""
from slot_bind import *
from mass_edit import source,codes,digest
LOCK='1fc568f429657f04002f249c7cb65eb3d7d2ce2131592aa022abe8c5bde3f373'
ROWS=[2,9]
def run(d,bank,storage,dev,pin):
    raw=(storage/'mass_store.json').read_bytes()
    need(sha(raw)==LOCK,'weights')
    ledger=dev.read_bytes()
    need(sha(ledger)==pin,'selection')
    choices=json.loads(ledger)
    catalog=json.loads(raw)['models']
    lex=Extension()
    packed={};report={};global_codes={}
    for size in ('0.1B','0.5B','1B'):
        H,_=source(bank,size,lex.M)
        Q,R=np.linalg.qr(H.T,mode='reduced')
        singular=np.linalg.svd(R,compute_uv=False)
        need(singular[-1]>.05,'invertible')
        rec=catalog[size]
        f=storage/rec['file']
        need(sha(f.read_bytes())==rec['sha256'],'origin')
        with np.load(f,allow_pickle=False)as z:
            parent=z['selected'];base=z['after']
        need(np.array_equal(codes(H,parent),base)and not base[199:].any(),'replay')
        digest0=digest(parent)
        packed['prior_'+size]=parent[ROWS]
        reports={}
        for arm in ('both','english','loose','all'):
            values=choices[arm]['values']
            table=adjust(base,values)
            target=(table-base).astype(float)/16
            move=Q@np.linalg.solve(R.T,target[:,ROWS])
            actual=parent.copy()
            actual[ROWS]=(parent[ROWS].astype(float)+move.T).astype('<f4')
            drift=H@(actual[ROWS].astype(float)-parent[ROWS]).T-target[:,ROWS]
            protected=target[:,ROWS]==0
            realized=codes(H,actual)
            need(np.array_equal(realized,table)and np.max(abs(drift))<1e-5,'quantization')
            need(np.array_equal(global_codes.setdefault(arm,realized),table),'cross-size')
            packed[arm+'_'+size]=actual[ROWS]
            reports[arm]=dict(rows=ROWS,weights=digest(actual),prior=digest0,code=digest(table),
                edited=int(np.count_nonzero(actual!=parent)),aliases=sum(v>0 for v in values),
                norm=float(np.linalg.norm(move)),response_error=float(abs(drift).max()),
                protected_error=float(abs(drift[protected]).max()),smallest=float(singular[-1]),
                largest=float(singular[0]))
            actual[ROWS]=packed['prior_'+size]
            need(digest(actual)==digest0,'rollback')
        report[size]=reports
    out=d/'slot_heads.npz'
    with out.open('xb')as pack:np.savez_compressed(pack,**packed)
    with np.load(out,allow_pickle=False)as f:
        need(sorted(f.files)==sorted(packed)and all(digest(f[k])==digest(v)for k,v in packed.items()),'reload')
    save(d,'slot_write.json',dict(selection=pin,sha256=sha(out.read_bytes()),
        size=out.stat().st_size,arms=report))
