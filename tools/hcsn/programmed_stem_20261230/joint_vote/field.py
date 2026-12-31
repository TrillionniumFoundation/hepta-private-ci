"""Three sources and a physically encoded agreement head on the 1B grid edition."""
from pathlib import Path
import sys,ctypes as ct,hashlib,importlib.util,struct,json
import numpy as np
D6=Path(__file__).resolve().parent
E6=D6.parent
sys.path[:0]=[str(E6/'joint_grid'),str(E6/'joint_export')]
from grid import Gate,sha,prepare,truth,writer,model,new,record
import grid_model
PIN='d18f4668c58beb6ab841b127cb50946bf2b66339cfc3a47ace46ef3cd3a83ad7'
OFFSET=71008
HEADER=struct.Struct('<4sHH')
END=OFFSET+(HEADER.size+24)*8
KINDS=[0,1,1,0,2,0,0,1]

def project_scores(pft):
    path=pft/'margin_readout.py'
    assert sha(path.read_bytes())==PIN
    spec=importlib.util.spec_from_file_location('mr',path)
    mr=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mr)
    old=np.zeros((3,8))
    eye=np.eye(8)
    def step(w,j,label,budget):
        left,right,diag=mr.minimum_margin_patch(w,eye[:,j],label,3.,protected_basis=np.delete(eye,j,1),max_update_norm=budget)
        y=mr.apply_margin_patch(w,left,right,expected_field_sha256=diag['base_field_sha256'])
        assert diag['materialized_f64_protected_score_drift_fro']==0
        assert np.array_equal(np.delete(w,j,1),np.delete(y,j,1))
        return y
    try:step(old,0,KINDS[0],2.44)
    except ValueError as err:assert 'budget' in str(err)
    else:raise AssertionError('budget')
    for order in (range(8),reversed(range(8))):
        w=old.copy()
        for j in order:w=step(w,j,KINDS[j],2.45)
        assert np.array_equal(w,3*np.eye(3)[:,KINDS]-1)
        assert np.array_equal(w,w.astype('i1'))
    try:mr.minimum_margin_patch(np.ones((2,1))*1e16,np.ones(1),0,3.,max_update_norm=2.2)
    except ValueError as err:assert 'materialized' in str(err)
    else:raise AssertionError('rounded budget')
    return w.astype('i1')

class Agreement:
    def __init__(self,work,build):
        _,n=prepare((work/'deps').resolve())
        from hepta import hia_agent_assembly
        ir=hia_agent_assembly.assemble_program((D6/'decision.hepta').read_text())
        obj=n.emit_program_machine(ir,foreign_buffer_exports=(('winner',1<<20),))
        self.pins=[ir.sha256,sha(obj.object_bytes)]
        assert self.pins==['b8cdf1c6857bdaaf61a7a6232745d8f9e698b7f8c15f46b08de68a47d565958a',
                          '21b1f67b46a874a46e742e46ef45960dadb7c2bc5f79c593a332eba37771ae7f']
        out=build/'vote.so'
        n.compile_program_machine(obj,program=ir,output=out,linker='ld')
        lib=ct.CDLL(str(out.resolve()))
        self.feature=lib.agreement
        self.feature.argtypes=[ct.c_uint64]*3
        self.feature.restype=ct.c_uint64
        self.winner=lib.winner
        self.winner.argtypes=[ct.c_uint64,ct.c_void_p,ct.c_size_t]
        self.winner.restype=ct.c_uint32
    @staticmethod
    def widen(w):
        assert w.shape==(3,8) and w.min()>=-1 and w.max()<=2
        return (w.astype('<i8')+1).astype('<u8').tobytes()
    def test(self,w):
        raw=self.widen(w)
        assert self.winner(8,raw,len(raw))==99 and self.winner(0,raw,191)==99
        assert [self.winner(i,raw,len(raw)) for i in range(8)]==KINDS
        for a in range(5):
            for b in range(5):
                for c in range(5):
                    obs=(a,b,c)
                    ref=next((v for v in obs if v and obs.count(v)>=2),0)
                    key=self.feature(a,b,c)
                    selected=self.winner(key,raw,len(raw))
                    assert (0,a,b)[selected]==ref
        return raw

def write6(work,folder,table,w):
    before,packet,manifest=writer(work,folder,table,[1]*7)
    assert before['matrix']==grid_model.MATRIX
    (m,b,q,inv,c),hashes=grid_model.load()
    old=b[34].ravel().copy()
    assert not old[OFFSET:].any()
    raw=HEADER.pack(b'AGR1',999,1999)+w.tobytes()
    b[34].ravel()[OFFSET:END]=np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little')
    phys,y=model.project((m,b,q,inv,c),None,34)
    bits=(y>0).astype('u1').ravel()
    assert np.array_equal(b[34].ravel(),bits)
    m_id=sha(phys)
    new(folder/(m_id+'.f32'),phys.tobytes())
    new(folder/(m_id+'.u8'),bits.tobytes())
    p=np.fromfile(folder/(before['matrix']+'.f32'),'<f4').reshape(2560,2560)
    v=np.fromfile(folder/(m_id+'.f32'),'<f4').reshape(2560,2560)
    assert sha(p)==before['matrix'] and sha(v)==m_id
    diff=p.view('<u4')!=v.view('<u4')
    cols=diff.any(0)
    support=int(cols.sum())
    norm=float(np.sqrt(np.sum((p.astype('f8')-v)**2)))
    bak=p[:,cols].copy()
    p[:,cols]=v[:,cols]
    assert sha(p)==m_id
    p[:,cols]=bak
    assert sha(p)==before['matrix']
    r=np.fromfile(folder/(m_id+'.u8'),'u1')
    assert sha(r)==sha(bits) and np.array_equal(old[:OFFSET],r[:OFFSET]) and not r[END:].any()
    actual=np.packbits(r[OFFSET:END],bitorder='little').tobytes()
    assert actual==raw
    weights=np.frombuffer(actual[HEADER.size:],'i1').reshape(3,8)
    assert np.array_equal(np.argmax(weights,axis=0),KINDS)
    assert np.all(np.diff(np.sort(weights,axis=0)[-2:],axis=0)==3)
    meta=dict(page=sha(r),matrix=m_id,image=sha(b),low=float(np.min(abs(y))),reserve=71680-END,
              program=raw.hex(),fields=24,score_norm_squared=int(np.sum(weights.astype(int)**2)),
              columns=support,scalars=int(diff.sum()),f32_norm=norm,flips=int(np.count_nonzero(old!=bits)))
    packet['page']=meta['page']
    return (dict(before,**meta),packet,manifest),weights,r
