"""Single-pass natural-language test. Inputs are projected, frozen and label-free."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_live import *
import process_blind as base
import process_place as place
import process_place_bounded as bounded
import process_place_window as window

TEST='647b897f45b1814634a9e2c85142d76b65c0f29a078f73b48b5a4bad0a88020d'
ADDED='bare guarded context directguard local memory linked swap bounded own swapped shift window owner shuffle delayed initial live causal_live directlive fixed isolated alternate relayed lax'.split()
NAMES=base.NAMES+ADDED
PAIRS=base.PAIRS+(
    'bare/online guarded/online guarded/bare guarded/short guarded/causal guarded/seed guarded/directguard '
    'context/policy context/selfedit linked/memory linked/swap bounded/local bounded/linked bounded/own bounded/swapped bounded/shift '
    'window/local window/bounded window/owner window/shuffle window/delayed window/policy '
    'live/initial live/policy live/seed live/short live/selfedit live/context live/retrieval live/blend '
    'live/directlive live/fixed live/isolated live/alternate live/relayed live/lax live/window '
    'causal_live/guarded causal_live/online causal_live/short causal_live/causal causal_live/seed live/causal_live').split()
TRIADS='policy/selfedit/short guarded/bare/online context/selfedit/short bounded/linked/local window/linked/local live/window/policy causal_live/causal/guarded'.split()
def check_roster():
    require(len(NAMES)==len(set(NAMES)) and len(PAIRS)==len(set(PAIRS)) and len(TRIADS)==len(set(TRIADS)))
    for k,x in [(2,PAIRS),(3,TRIADS)]:
        for case in x:require(len(set(case.split('/')))==k==len(case.split('/')) and set(case.split('/'))<=set(NAMES))
def prepare():
    check_roster()
    first,e,r=base.setup()
    p=first['online'].parser
    parent=p.w
    new,_=write(parent,p,e)
    coefs,note=local(parent,p,e)
    old=np.array([score(COEFS,k)for k in range(4096)])
    bare,info=compile_gate(freeze(coefs))
    control=np.where(np.isin(np.arange(4096),TARGETS),bare,old)
    require(np.array_equal(new>0,control>0))
    second=dict(bare=Gate(parent,p,e,bare,False),guarded=Gate(parent,p,e,new,False),
        context=Gate(parent,p,e,new,True),directguard=Gate(parent,p,e,control,False))
    init,early=tables()
    final,notes=updated()
    direct=[[score(w,k)for k in range(4096)]for w in (LIVE,LOC)]
    def predict(row,counts):
        out=base.infer(first,row,counts)
        out.update({k:m.predict(row)for k,m in second.items()})
        for k in ('local','memory','linked','swap'):out[k]=place.predict(row,k)
        for k in ('bounded','own','swapped','shift'):out[k]=bounded.predict(row,k)
        for k,m in zip(('window','owner','shuffle','delayed'),('bounded','own','swapped','shift')):
            out[k]=window.predict(row,m,1)
        out['initial']=gridlife(p,row,out,init)
        for k,donor,mode in (('live','window','both'),('fixed','window','fixed'),
             ('isolated',None,'both'),('alternate','owner','both'),('relayed','shuffle','both'),
             ('lax','window','lax')):
            out[k]=resolve(p,row,out,final,True,donor,mode)
        out['causal_live']=resolve(p,row,out,final,False,None)
        out['directlive']=resolve(p,row,out,direct)
        require(out['directlive']==out['live'] and out['directguard']==out['guarded'] and out['online']==out['short'])
        require(set(out)==set(NAMES))
        for values in out.values():
            require(len(values)==len(row['participants']) and all(len(y)==1+len(row['sentence_texts']) and all(type(t)is str and t.strip()for t in y)for y in values))
        verified=0
        for j in range(1,len(row['sentence_texts'])+1):
            cut=dict(row,sentence_texts=row['sentence_texts'][:j])
            z={k:m.predict(cut)for k,m in (('online',first['online']),('causal',first['causal']),
               ('guarded',second['guarded']),('bare',second['bare']))}
            z['causal_live']=resolve(p,cut,z,final,False,None)
            for k,y in z.items():require(y==[track[:j+1]for track in out[k]])
            verified+=len(row['participants'])
        return out,verified
    return predict,e,dict(search=digest(encode(r)),proposal=note['gate'],guard=digest(gate_blob()),
        banks=[g['bank'] for g in early+notes],vote=digest(np.packbits(new>0,bitorder='little').tobytes()))
def run(src,stats,dst,pin=TEST):
    require(not dst.exists())
    infer,e,log=prepare()
    counts=base.prior.load_counts(stats,base.COUNTS)
    raw=src.read_bytes()
    require(digest(raw)==pin)
    outputs={k:bytearray()for k in NAMES}
    n=m=p=checked=lines=0
    for row in map(json.loads,raw.splitlines()):
        n+=1;p+=len(row['participants']);lines+=len(row['sentence_texts'])
        m+=len(row['participants'])*len(row['sentence_texts'])
        values,v=infer(row,counts)
        checked+=v
        for k,a in values.items():
            outputs[k].extend((json.dumps(a,ensure_ascii=False,separators=(',',':'))+'\n').encode())
    if pin==TEST:require((n,m,p,lines,len(raw))==(50,1483,214,339,21798))
    require(checked==m)
    dst.mkdir(mode=0o700)
    hashes={}
    for k,b in outputs.items():
        path=dst/(k+'.jsonl')
        with path.open('xb')as f:f.write(b)
        hashes[k]=digest(path.read_bytes())
    seal=dict(program=digest(Path(__file__).read_bytes()),input=pin,outputs=hashes)
    with (dst/'seal.json').open('xb')as f:f.write(encode(seal))
    used='story_weights.py eventfield_native.py story_cell.py eventfield.b64 mq_synapse.py core_small.py lexical_projection.py lexical_head.json story_field.json story_organ.py story_self.py story_blind.py story_admitted.json process_field.py process_tracker.py process_search.py process_readout.py process_readout.json process_blind.py propara_prior.py process_guarded.py process_variants.py process_diagnose.py process_online.py process_life.py process_live.py process_place.py process_place_bounded.py process_place_window.py'.split()
    return dict(seal=digest((dst/'seal.json').read_bytes()),capture=seal,counts=base.COUNTS,
        paragraphs=n,entities=p,post=m,checked=checked,comparisons=PAIRS,triads=TRIADS,events=e.rows,calls=e.calls,
        files={k:digest((ROOT/k).read_bytes())for k in used},gpu=False,**log)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
