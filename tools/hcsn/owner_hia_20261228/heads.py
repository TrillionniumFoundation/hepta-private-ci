"""Actual F32 patch verification, signed HIA integer readouts, gate and delayed carry."""
import argparse
import ctypes as ct
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter_ns

import numpy as np
from stage import require,read,digest,quant,inputs,lane0,Q,B,D,HEADS,PARENT,NativeAffine
from decision import certify
from tools.hcsn.owner_tick_20261228.native import Native

CAP = 1<<20


def call(fn,*arrays):
    args=[]
    for a in arrays:
        require(a.dtype in ('<i8','<u8') and a.flags.c_contiguous and 0<a.nbytes<=CAP,'buffer')
        args += [a.ctypes.data,a.nbytes]
    require(fn(*args)==0,'native status')


class Owner:
    def __init__(self, folder, runtime):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        src=Path(__file__).resolve().with_name('owner.hepta')
        names=('owner_gate','owner_previous','owner_quant')
        core=assemble_program(src.read_bytes())
        dll=(Path(folder)/'owner.so').resolve()
        built=build_core(core,dll,kind='shared',backend='native',
                         foreign_buffer_exports=tuple((name,CAP) for name in names))
        cross=subprocess.check_output([sys.executable,'-B','-I','-c',
            'import sys,pathlib;sys.path.insert(0,sys.argv[1]);'
            'from hepta.hia_agent_assembly import assemble_program;'
            'print(assemble_program(pathlib.Path(sys.argv[2]).read_bytes()).sha256)',
            str(runtime.resolve()),str(src)],text=True,timeout=90).strip()
        require(built['ok'] and built['artifact_sha256']==digest(dll)
                and cross==core.sha256==built['core_sha256'],'owner build')
        self.report={k:built[k] for k in ('profile','target','core_sha256','object_sha256',
                     'implementation_sha256','artifact_sha256','machine_text_bytes','exports')}
        self.report.update(source_sha256=digest(src),second_core=cross)
        self.lib=ct.CDLL(str(dll))
        for name,n in zip(names,[2,3,2]):
            f=getattr(self.lib,name)
            f.argtypes=(ct.c_void_p,ct.c_uint64)*n
            f.restype=ct.c_uint64
        self.gemv=NativeAffine(folder)
        self.edit=Native(folder)

    def scores(self,h,W,b):
        w,v=quant(W),quant(b)
        require(h.shape==(4,D) and h.dtype=='<i8' and w.shape[1:]==(D,) and
                len(w)==len(v) and h.max()<=8*Q and h.min()>=-8*Q,'Q24')
        bound=int(abs(w).max())*int(abs(h).max())*D+int(abs(v).max())*Q
        require(bound < 1<<63,'integer bound')
        rows=np.column_stack((v,w))
        actual=np.empty((4,len(w)),dtype='<i8')
        for x,y in zip(h,actual):
            call(self.gemv._affine,rows,x,y)
        check=h@w.T+v*Q
        require(np.array_equal(actual,check),'Q48')
        out=np.empty_like(actual)
        call(self.lib.owner_quant,actual,out)
        require(np.array_equal(np.sign(check)*(abs(check)//Q),out),'head sign')
        return out

    def gate(self,base,child,labels):
        require(len(base)==len(child)==len(labels)==4 and set(labels)<={0,1},'gate shape')
        raw=np.column_stack((base,child,labels)).astype('<i8',order='C')
        result=np.empty(7,dtype='<u8')
        call(self.lib.owner_gate,raw,result)
        return certify(list(map(int,base)),list(map(int,child)),labels,result.tolist())

    def previous(self,scores,forecast):
        require(scores.shape==(4,28) and scores.dtype=='<i8' and
                np.all((scores>=-1024*Q)&(scores<=1024*Q)) and len(forecast)==8,'signals')
        new=np.column_stack((scores[:,8:12],scores[:,4:8]))
        state=np.array(forecast,dtype='<i8')
        prior=np.empty_like(new)
        call(self.lib.owner_previous,new,state,prior)
        expected=new.copy()
        expected[:,:4]=2*expected[:,:4]-Q
        require(np.array_equal(state,expected[-1]) and
                np.array_equal(prior,np.vstack((forecast,expected[:-1]))),'delayed read')
        return prior,state.tolist()


def publish(args,owner):
    folder,args_end=args.work,args.end
    end=args_end
    panel,target=inputs(args.repo)
    meta=read(folder/f'meta{end}.json')
    require(meta['end']==end and meta['state_file']==digest(folder/f'state{end}.npy')
            and meta['heads']==digest(folder/'heads.npz'),'frame binding')
    prior=None if end==4 else read(folder/f'commit{end-4}.json')
    require((prior is None and meta['initial_commit'] is None) or
            (prior and digest(folder/f'commit{end-4}.json')==meta['initial_commit']),'ancestry')
    with np.load(folder/'heads.npz',allow_pickle=False) as data:
        W=np.vstack([data[f'heads.{k}.weight'] for k in HEADS])
        b=np.concatenate([data[f'heads.{k}.bias'] for k in HEADS])
    with np.load(folder/f'body{end}.npz',allow_pickle=False) as data:
        q,h=data['q'],data['h']
        require(digest(h)==meta['hidden'] and digest(q)==meta['inputs'],'body inputs')
    result=[]
    for j,task in enumerate(panel):
        require(meta['repo_order'][j]==task['repo'] and np.array_equal(q[j],lane0(task,end)),'lane')
        before=None if prior is None else prior['rows'][j]
        parent=owner.scores(h[j],W,b)
        # Only at the end of the first four-input window do we create the candidate.
        s=sum(task['y'][:4]) if not before else before['successes']
        expected=target['rows'][s]
        patch=owner.edit.apply(W[8],b[8],s)
        raw=(args.patches/f'0.1B.s{s}.f32').read_bytes()
        explicit=np.r_[W[8]/np.float32(2),np.float32(.25+(s+1)/12)]
        require(patch.tobytes()==explicit.tobytes()==raw and digest(patch)==expected['patch'],'patch identity')
        candidate=owner.scores(h[j],patch[None,:-1],patch[-1:])[:,0]
        qualify=None if end==4 else before['qualify']
        if end==8:
            q0=[before['parent'][-1][8],*parent[:3,8].tolist()]
            q1=[before['candidate'][-1],*candidate[:3].tolist()]
            qualify=owner.gate(q0,q1,task['y'][4:8])
        adopted=bool(end>8 and qualify['decision'])
        active=expected['weight_sha256'] if adopted else PARENT
        if adopted:
            chosen_W,chosen_b=W.copy(),b.copy()
            chosen_W[8]=patch[:-1]
            chosen_b[8]=patch[-1]
            installed=owner.scores(h[j],chosen_W,chosen_b)
            require(np.array_equal(installed[:,8],candidate) and np.array_equal(
                np.delete(installed,8,axis=1),np.delete(parent,8,axis=1)), 'adopted generation')
        else:
            installed=parent
        previous,forecast=owner.previous(installed,[0]*8 if not before else before['forecast'])
        result.append(dict(repo=task['repo'],successes=s,patch=expected['patch'],
            proposed=expected['weight_sha256'],parent=parent.tolist(),candidate=candidate.tolist(),
            qualify=qualify,active=active,scores=installed.tolist(),previous=previous.tolist(),
            forecast=forecast))
    report=dict(end=end,script=digest(Path(__file__)),gate=digest(Path(__file__).with_name('decision.py')),
                meta=digest(folder/f'meta{end}.json'),state_file=meta['state_file'],
                state_sha256=meta['state_sha256'],heads=meta['heads'],rows=result,
                builds=dict(owner=owner.report,edit=owner.edit.report,heads=owner.gemv.report))
    with (folder/f'commit{end}.json').open('x') as fp:
        json.dump(report,fp,sort_keys=True,allow_nan=False)
    print(json.dumps(dict(end=end,committed=len(result))))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('repo','runtime','patches','work'):
        p.add_argument(key,type=Path)
    p.add_argument('end',type=int,choices=(4,8,12,16))
    args=p.parse_args()
    with tempfile.TemporaryDirectory(dir=args.work) as tmp:
        publish(args,Owner(tmp,args.runtime))
