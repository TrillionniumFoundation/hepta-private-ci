"""Reuse the six-state patch, never expose first-frame output to the reader."""
from pathlib import Path
import argparse
import json
import numpy as np
import compact_memory as cm
import language_cell as lang

HERE=Path(__file__).parent


def run(stem,source,patch,seal):
    proof=json.loads((HERE/'compact_memory.json').read_text())
    cm.check(cm.forge.sha(patch)==proof['replay']['patch_sha256'],'changed memory')
    with np.load(patch,allow_pickle=False) as z:
        cm.check(z['parent'].item()==cm.PARENT,'parent')
        p={k:z[k] for k in z.files if k!='parent'}
    lines=lang.fixture(source/'seq.in')
    events,_=lang.encode(lines,*lang.lexicon())
    events[:,:,14:]=1.
    # Retain the original 32 x 32 separation probes used by body(). Exclude
    # all 1025 rows from every benchmark count. No new row is compiled.
    anchor=cm.protocol()[0][:1025]
    body,_,info=cm.body(stem,np.concatenate([anchor,events]))
    x=body[1025:].astype(float)
    symbols=np.rint(events[:,:,:14]*32).astype('i8')
    t=cm.normalized(x)@p['time'].T
    engine=cm.h.CarryNative()
    first,_=cm.native(engine,t[:,0])
    second,_=cm.native(engine,t[:,1],first)
    rows={}
    predictions={}
    for mode in ['exact','q21','q20','q19','codec70','codec69','reset','shuffle']:
        kind=mode if mode not in ('reset','shuffle') else 'codec70'
        packet,widths=cm.encode_state(first,kind)
        if mode=='reset':
            packet=bytes(len(packet))
        if mode=='shuffle':
            packet=packet[9:]+packet[:9]
        before=engine.calls
        prior,_=cm.decode_state(engine,packet,widths,kind)
        actual,_=cm.native(engine,t[:,1],prior)
        b=actual[0][:,0]/cm.Q
        y=x[:,1]+cm.CFG.effective_residual_scale*((3*(b-.375))@p['out'].T+p['bias'])
        codes,current,_=cm.read(y,p)
        words=np.rint(codes).astype('i8')
        overflow=cm.count((words<0)|(words>=cm.LEVELS))
        words=np.clip(words,0,cm.LEVELS-1)
        recovered=np.zeros_like(symbols)
        for j,group in enumerate(cm.GROUPS):
            for i,k in enumerate(group):
                recovered[:,0,k]=(words[:,j]//32**(len(group)-i-1))%32
        recovered[:,1]=np.rint(current).astype('i8')
        votes,calls=lang.hia(recovered/32.)
        labels=lang.argmax(votes).astype('u1')
        predictions[mode]=labels.tolist()
        rows[mode]=dict(bits=sum(widths),padded_bytes=len(packet)//len(lines),
            out_of_domain_before_clip=overflow,
            changed_terminal_words=cm.count(second[0][:,0]!=actual[0][:,0]),
            changed_terminal_carries=cm.count(second[1][:,0]!=actual[1][:,0]),
            terminal_calls=engine.calls-before,reduction_calls=calls,
            wrong_symbols=cm.count(recovered!=symbols),
            both_exact=cm.count((recovered==symbols).all((1,2))),
            labels_changed=cm.count(labels!=predictions['exact']),prediction_sha256=cm.sha(labels))
    with seal.open('x') as f:
        json.dump(predictions,f,separators=(',',':'))
        f.write('\n')
    labels=np.array([lang.NAMES.index(y) for y in lang.fixture(source/'label')])
    for mode,values in json.loads(seal.read_text()).items():
        rows[mode]['correct']=cm.count(labels==values)
    return dict(input=lang.SRC,corpus_previously_evaluated=True,
                script=cm.forge.sha(Path(__file__)),parent=cm.PARENT,
                patch=cm.forge.sha(patch),predictions=cm.forge.sha(seal),
                input_shape=events.shape,body=info,total_terminal_calls=engine.calls,
                results=rows,authorized=False)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for k in ('stem','source','patch','seal','out'):
        ap.add_argument(k,type=Path)
    args=ap.parse_args()
    stats=run(args.stem,args.source,args.patch,args.seal)
    with args.out.open('x') as f:
        json.dump(stats,f,indent=2)
        f.write('\n')
    print([(k,r['both_exact'],r['correct']) for k,r in stats['results'].items()])
