"""Replay every Q48 transition in the original interpreter and sample the word packer."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

from energy import (ARMS,HERE,N,SCALE,anchor,centered,check,clamp,hints,np,row,sha)
from evaluate_matched import recover,normalized_frames
from controller import Control,PACK,PACK_HASH,basis
from energy import cache_model

WRAPPER='24621c3c82c5a32d8763a627e8c74d036241fa8dc0d92d0d4bdf0282b94ddaea'


def probe(program,pack,q):
    from hepta.hia_program_runtime import execute_program
    v=(1<<64)+int(q)
    high,low=divmod(v,1<<24)
    args=[low,high,low,high]
    result=execute_program(program,'pack_weight',args,max_steps=1024,max_heap_bytes=0,max_call_depth=1)
    word=pack(*args)
    expected=np.array([np.longdouble(q)/np.longdouble(SCALE)],dtype='<f4').view('<u4')[0]
    check(result['status']=='returned' and result['values']==[word] and word==int(expected),'word')
    return word,result['steps']


def run(repo,weights,inputs,private,receipt):
    import ctypes as C
    sys.path.insert(0,str(repo.resolve()))
    sys.path.insert(0,str(HERE.parent/'int01_qpair_20261229'))
    import qpair
    from tools.hcsn.analytic_q42_20261229.evaluate import build
    from tools.hcsn.standalone_20261228.hcsn import dct_modes
    from hepta.hia_program import verify_program
    from hepta.hia_agent_assembly import assemble_program
    check(sha(Path(qpair.__file__).read_bytes())==WRAPPER and sha(PACK.read_bytes())==PACK_HASH,'programs')
    info,values,z,_,y,p=recover(inputs,private,receipt)
    frames=normalized_frames(values,z)
    B,gram=basis(cache_model(weights),dct_modes)
    check(gram==info['gram'],'basis')
    control=Control(dct_modes)
    start=row([1.]*12)[0]
    lanes=[start]*3
    previous=np.zeros(3)
    grid=sha256()
    transcript=sha256()
    masses=sha256()
    signed=sha256()
    count=ticks=0
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        api=qpair.Coupled(repo,folder)
        owner,artifact=build(PACK,folder/'pack.so')
        program=verify_program(assemble_program(PACK.read_bytes()))
        check(program.sha256==artifact['core_sha256'] and artifact==info['native']['pack'] and
              api.rinfo==info['native']['read'] and api.winfo==info['native']['write'],'backend')
        pack=owner.pack_weight
        pack.argtypes=[C.c_uint64]*4
        pack.restype=C.c_uint64
        for j in range(N):
            x=p[j,:,:12]
            b=p[j,:,19]
            for lead in range(3):
                mass=row(np.maximum(z[j,lead,12:24],2.**-80))[0]
                lanes[lead]=api.move(lanes[lead],mass)
                result=api.read(lanes[lead],centered(x[lead]))
                check(.5+result/SCALE==b[lead],'issued b')
                signed.update(np.asarray(result,dtype='<i8').tobytes())
            q=np.asarray(lanes,dtype='<u8')
            masses.update(q.tobytes())
            desired=control.start(j,hints(x,b,previous),frames[j],b,q,B)
            raw=np.ascontiguousarray(np.rint(desired*SCALE),dtype='<i8')
            grid.update(raw.tobytes())
            for i,weights_i in enumerate(raw.reshape(12,1025)):
                index=(12*j+i)%1024
                for k in ([index,1024] if j==0 else [index]):
                    word,steps=probe(program,pack,weights_i[k])
                    count+=1
                    ticks+=steps
                    transcript.update(struct.pack('<IIII',j,i,k,word))
            # The sealed analytical branch descriptors suffice to advance the
            # controller. No neural state or unobserved label is used in this check.
            m=z[j,:,24:40]
            f=z[j,:,40:72].reshape(3,4,8).transpose(1,0,2)
            control.pending=(b,m,z[j,:,80],f,z[j,:,76:80])
            control.mix(p[j,:,17],p[j,:,20:23],p[j,:,27:32])
            mask=np.full(3,not anchor(j))
            control.close(j,y[j],mask)
            previous=np.where(mask,y[j]-b,0.)
            if j%100==0 or j+1==N:print('VM',j+1,file=sys.stderr,flush=True)
        check(dict(api.stats)==info['native']['updates'],'update count')
        api.stats.clear()
        for i,v in enumerate(lanes):lanes[i]=api.move(v,start)
        check(lanes==[start]*3 and dict(api.stats)==info['native']['restore'],'restore')
        evidence=api.evidence()
    for name,details in [('masses',masses),('native',signed),('word_grid',grid)]:
        check(details.hexdigest()==info['digest'][name],name)
    check(count==12*N+12 and evidence['counts']['reads']==3*N,'coverage')
    return dict(receipt=sha(receipt.read_bytes()),source=sha(Path(__file__).read_bytes()),
                restored=3,evidence=evidence,program=artifact,grid=grid.hexdigest(),wrapper=WRAPPER,
                packed_rows=12*N,vm_pack_calls=count,vm_pack_steps=ticks,all_packed_words_in_vm=False,
                all_credit_transitions_in_vm=True,word_sample=transcript.hexdigest(),
                reran_backbone=False,production=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for key in ('repo','weights','inputs','private','receipt'):cli.add_argument(key,type=Path)
    args=cli.parse_args()
    print(json.dumps(run(args.repo,args.weights,args.inputs,args.private,args.receipt),indent=2,sort_keys=True,allow_nan=False))
