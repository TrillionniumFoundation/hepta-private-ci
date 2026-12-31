"""Construct two finite HIA libraries by multi-query PFT projection in the byte state basis."""
from pathlib import Path
import sys,math,json,struct,zlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from consume import check,digest,np,State,START,FORM,MAGIC,MAX,unpack,relabel,ALLOW
from vocabulary import DIALECT,SOURCES
from control import read,K,project
PFT='d95fb6cbf7faed5cd97f593ed7d80dfc4d918e54'
def upstream(folder):
    pins=json.loads((D/'TOOLS.json').read_bytes())
    for name,(sha,_) in pins.items():
        check(digest((folder/'parameter_field'/name).read_bytes())==sha,'PFT')
    sys.path.insert(0,str(folder))
    from parameter_field import completion_readout as api
    check(Path(api.__file__).resolve()==(folder/'parameter_field/completion_readout.py').resolve(),'path')
    return api

def training(c):
    pairs=[]
    for role,source in enumerate(SOURCES):
        check([len(source),digest(source)]==ALLOW[role][:2],'author pin')
        h=State(c)
        for target in source+b'\0':
            pairs.append((h.address(role),target))
            h.push(target)
    check(len(pairs)==len(dict(pairs))==1096,'nonunique feature')
    return pairs

def project_two(c,api):
    pairs=training(c)
    n=len(pairs)
    mid=sum(k[0]<5 for k,_ in pairs)
    eye=np.eye(n)
    split=np.zeros((128,n))
    log=[]
    coord=digest(b''.join(k for k,_ in pairs))
    for start,stop in ((0,mid),(mid,n)):
        kw=dict(query_ids=range(start,stop),coordinate_id=coord,protected_basis=eye[:start].T,
                max_update_norm=math.ceil(math.sqrt(127*128*(stop-start))),max_protected_drift=0.)
        labels=[v for k,v in pairs[start:stop]]
        a,b,m=api.completion_margin_patch(split,eye[start:stop],labels,128.,**kw)
        out=api.apply_completion_patch(split,a,b,expected_field_sha256=m['base_field_sha256'])
        check(np.array_equal(out[:,:start],split[:,:start]) and not np.any(out[:,stop:]),'preservation')
        check(m['rank']==stop-start and m['materialized_protected_change_norm']==0.,'rank')
        check(np.array_equal(out,out.astype('<i2')),'round trip')
        split=out
        cols=out[:,:stop].astype('<i2')
        check(np.array_equal(np.argmax(cols,axis=0),[v for _,v in pairs[:stop]]),'class')
        check(np.count_nonzero(cols==127)==stop and np.count_nonzero(cols==-1)==127*stop,'scores')
        log.append((pairs[:stop],cols,dict(dimension=n,active=stop,rank=m['rank'],hold=start,
            identity=coord,norm=m['materialized_update_frobenius_norm'],drift=m['materialized_protected_change_norm'],
            interpolation=m['selected_score_interpolation_error'])))
    for hidden,labels,opt in [(eye[:1].repeat(2,axis=0),[11,12],{}),(eye[:1],[11],dict(protected_basis=eye[:1].T)),
                               (eye[:1],[11],dict(max_update_norm=100.))]:
        try:api.completion_margin_patch(np.zeros_like(split),hidden,labels,128.,query_ids=range(len(labels)),coordinate_id=coord,**opt)
        except ValueError as e:yielded=str(e)
        else:raise ValueError('missing refusal')
        log[1][2].setdefault('negative',[]).append(yielded)
    return log

def envelope(c,pairs,W):
    # Keys are the physical-read state history, not the target column.
    tokens={relabel(c,s):role for role,group in enumerate(DIALECT)
            if role<=pairs[-1][0][0] for s in group}
    check(len(tokens)==4*(pairs[-1][0][0]+1),'alias collision')
    aliases=b''.join(struct.pack('<8sB',k,v) for k,v in sorted(tokens.items()))
    lines=b''.join(k+bytes([int(col.argmax())]) for (k,_),col in zip(pairs,W.T))
    body=zlib.compress(aliases+np.frombuffer(lines,'u1').reshape(-1,11).T.tobytes(),9)
    code=FORM.pack(MAGIC,len(body),len(tokens),len(pairs))+body
    check(len(code)<=MAX,'compressed size '+str(len(code)))
    return code

def build(folder,receiver):
    api=upstream(folder)
    (obj,hashes),out,c,meta=read()
    m,b,_,_,_=obj
    check(meta['matrix']=='45f6bb4964d893728cacabea5ac85a1ef9a0c80b05569fd6e3fa507121eec890','STY2')
    page=b[37].ravel()
    original=page.copy()
    before,prior=project(obj,None,37)
    check(np.array_equal((prior>0).ravel(),page) and K.sha(before)==hashes['blocks.37.out.weight'],'QBF1')
    base=np.packbits(page,bitorder='little').tobytes()
    check(base[:4]==b'QBF1' and not any(base[START:]) and len(base)==START+MAX,'tail')
    info=dict(previous=meta['target'],original_matrix=K.sha(before),original_page=K.sha(page),upstream=PFT)
    versions=[]
    for i,(pairs,W,result) in enumerate(project_two(c,api),5):
        code=envelope(c,pairs,W)
        page[:]=np.unpackbits(np.frombuffer(base[:START]+code.ljust(MAX,b'\0'),'u1'),bitorder='little')
        full,y=project(obj,None,37)
        signs=(y>0).astype('u1').ravel()
        check(np.array_equal(page,signs),'projection')
        restored=signs.copy()
        restored[START*8:]=0
        check(np.array_equal(restored,original),'legacy projection')
        dictionary,index,table=unpack(np.packbits(signs,bitorder='little').tobytes())
        check(np.array_equal(table,W) and list(index)==[k for k,v in pairs],'read')
        change=before!=full
        result.update(version=i,weight=digest(W.tobytes()),matrix=K.sha(full),target=K.sha(b),aliases=len(dictionary),
                      program=len(code),program_id=digest(code),page=K.sha(signs),scores=K.sha(y),minimum=float(abs(y).min()),
                      bits=int((signs!=(prior>0).ravel()).sum()),columns=int(change.any(axis=0).sum()),
                      scalars=int(change.sum()),distance=float(np.linalg.norm(full.astype('f8')-before)))
        versions.append(result)
        receiver(i,full,result,signs,b[34].ravel())
        before=full
        prior=y
    info['versions']=versions
    return info
