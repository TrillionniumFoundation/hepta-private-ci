"""Change coordinates, not the source payload. Attack the column-write cost of a new reader."""
from pathlib import Path
import sys,hashlib,json,zlib
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from seven import frozen,K,END,STOP,RAW,signal,sparse,project,require,freeze
RESERVE=3156*8
LIMIT=35840
N=STOP-END
FREES=(np.arange(END,71680),np.r_[RESERVE:LIMIT,END:71680])
def orders(free):
    lanes=(free//28)%128
    counts=np.bincount(lanes,minlength=128)
    priority=np.lexsort((np.arange(128),-counts))
    return np.concatenate([free[lanes==i] for i in priority]),counts[priority]
def pattern(mode,bits):
    raw=np.packbits(bits,bitorder='little').tobytes()
    if mode.endswith('zip'):raw=zlib.compress(raw,9)
    payload=np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little')
    if mode=='straight':
        loc=FREES[0][:len(payload)]
        return loc,payload,128,0
    positions,capacity=orders(FREES[mode.startswith('both')*1])
    rank=int(np.searchsorted(capacity.cumsum(),len(payload)))+1
    require(rank<=128,'full')
    loc=positions[:len(payload)]
    require(len(loc)==len(payload) and len(np.unique(loc))==len(loc),'overlap')
    return loc,payload,rank,int(capacity[:rank-1].sum())

def decode(old,field,mode,loc):
    a=field.copy()
    a.ravel()[loc]=0
    require(np.array_equal(a,old),'outside')
    data=np.packbits(field.ravel()[loc],bitorder='little').tobytes()
    if mode.endswith('zip'):
        stream=zlib.decompressobj()
        raw=stream.decompress(data,879)
        require(stream.eof and not stream.unused_data and not stream.unconsumed_tail,'stream')
        require(zlib.compress(raw,9)==data,'representation')
    else:raw=data
    require(len(raw)==878 and K.sha(raw)==RAW,'reader identity')
    out=old.copy()
    out.ravel()[END:STOP]=np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little')
    return out

def compare(edition,out=None):
    obj,_=frozen.load(edition)
    b=obj[1];old=b[34].copy()
    parent,previous=project(obj,None,34)
    require(not old.ravel()[FREES[1]].any(),'reserve occupied')
    original=signal()
    results=[]
    straight=None
    for mode in ['straight','tail','both','tail_zip','both_zip']:
        loc,payload,bound,less=pattern(mode,original)
        b[34]=old
        b[34].ravel()[loc]=payload
        columns,values=sparse(obj,old,b[34])
        direct=parent.copy()
        direct[:,columns]=values
        compiled,scores=project(obj,None,34)
        field=(scores>0).astype('u1')
        require(K.sha(direct)==K.sha(compiled) and np.array_equal(field,b[34]),'mobility')
        recovered=decode(old,field,mode,loc)
        if straight is None:straight=field.copy()
        require(np.array_equal(recovered,straight),'consumer view')
        reverse,ab=sparse(obj,field,old)
        direct[:,reverse]=ab
        require(K.sha(direct)==K.sha(parent),'undo')
        if out is not None and mode=='both':
            out.mkdir(parents=True,exist_ok=True)
            freeze(out/'channel34.f32',compiled.tobytes())
            freeze(out/'channel34.u8',field.tobytes())
            freeze(out/'view34.u8',recovered.tobytes())
        stable=np.ones(field.size,bool)
        stable[loc]=False
        actual=int((compiled.view('u4')!=parent.view('u4')).sum())
        changed_lanes=len(columns)//20
        trials=[loc[0],loc[len(loc)//2],loc[-1],0,44336]
        for i in trials:
            bad=field.copy()
            bad.ravel()[i]^=1
            try:decode(old,bad,mode,loc)
            except (ValueError,zlib.error):continue
            raise ValueError('unexpected acceptance')
        results.append(dict(mode=mode,width=len(payload),rank=bound,one_less_capacity=less,
                   changed_lanes=changed_lanes,columns=len(columns),column_bytes=values.nbytes,
                   changed_values=actual,old_score_drift=float(abs(previous-scores).ravel()[stable].max()),
                   minimum=float(abs(scores).min()),edition=edition,rejected=len(trials),
                   mapping=K.sha(loc.astype('<i8')),image=K.sha(b),matrix=K.sha(compiled),
                   physical_read=K.sha(field),canonical_view=K.sha(recovered),undo=K.sha(direct)))
    return results

if __name__=='__main__':
    print(json.dumps({ed:compare(ed,Path(sys.argv[1])/ed if len(sys.argv)>1 else None)
                      for ed in ['parent','linked']},sort_keys=True,indent=1))
