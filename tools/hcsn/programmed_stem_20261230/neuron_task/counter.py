"""Post-design controlled input changes. None of these branches are sent to the GUI."""
from pathlib import Path
import argparse,json,sys,tempfile
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from neuron_task import events as E,check as K,compile as C


def variants():
    raw,metadata,_=E.packets()
    packets=[]
    for arm in ('value','wrong_target','wrong_check'):
        for op in range(7):
            slot=int(arm=='wrong_target')
            parity=(E.parity(op,slot,1,1)+int(arm=='wrong_check'))%10
            packet=bytearray(raw[:3*36*64])
            for lane,symbol in enumerate((op,slot,parity)):
                pos=(36*lane+24)*64
                packet[pos:pos+12*64]=E.panel(0,lane,2,symbol,'')
            packets.append(packet)
    return b''.join(packets),metadata[0]


def examine(native,write=False):
    frame,meta=variants()
    K.require(C.digest(frame)==native['source'])
    K.require(native['authority']=='DENY_ALL' and native['external_actions']==0)
    rt=native['runtime']
    K.require(rt['ticks']==rt['forced_abstention']==rt['arbitrary_tick_rejected']==rt['sparse_matches_drive']==63)
    K.require(not rt['authority_grants'])
    classes=native['classes']
    K.require([a[1] for z in classes for a in z]==E.readback(frame))
    detail={}
    for method in (0,1):
        answers=[]
        for idx,lanes in enumerate(classes):
            row=[v[method] for v in lanes]
            status=E.proposal(meta,row)
            K.require(status==('draft','target','check')[idx//7])
            if status=='draft':
                K.require(row[0]==idx)
                answers.append(E.OPS[row[0]])
        replay=E.decisions([meta]*21,classes,method,frame)
        K.require(replay[0]['status']=='draft' and all(t['status']=='duplicate' for t in replay[1:]))
        detail[E.METHODS[method]]=dict(reads=answers,wrong_target=7,wrong_check=7,duplicate=20)
    return K.save('COUNTER',write,stamp=K.lock(False),counter_sha256=C.digest(Path(__file__).read_bytes()),
                  native=native,outcomes=detail,ui_frames=0)


def run(work,write=False):
    native=C.native(work,(ROOT/'task.rs').read_bytes(),variants()[0])
    examine(native,write)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--source',type=Path)
    p.add_argument('--fetch',action='store_true')
    args=p.parse_args()
    if args.source or args.fetch:
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            here=Path(folder)
            C.init(here,args.source)
            run(here)
    else:
        examine(json.loads((ROOT/'COUNTER.json').read_bytes())['native'])
