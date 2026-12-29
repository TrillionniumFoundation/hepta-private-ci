"""Offline HCSN CPU inference. Choose the task explicitly. Does not invoke a tool."""
import argparse
import json
from pathlib import Path
import numpy as np
from .model import Stem
from ..standalone_20261228.hcsn import DEMO,MODES,PINS,require
from ..intent77_20261228.infer import Early


def motion(root,size,frames):
    from research.hcsn_motion2_20261228.stream import MotionStream
    from research.hcsn_motion2_20261228.motion2 import LABELS
    require(type(frames) is list and 128<=len(frames)<=65536,'expected 128..65536 six-axis frames')
    stream=MotionStream(root/'patch',size)
    out=[]
    for i,frame in enumerate(frames):
        require(type(frame) is list and len(frame)==6 and
                all(type(v) in (int,float) for v in frame),'six numeric components')
        rec=stream.update(i,frame)
        if rec:
            rec['class_name']=LABELS[rec['class_id']-1]
            out.append(rec)
    return dict(windows=out,hop=64,unscored_trailing_frames=(len(frames)-128)%64)


def main(root=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('size',choices=PINS,nargs='?',default='0.1B')
    parser.add_argument('--root',default=Path.cwd() if root is None else root,type=Path)
    tasks=parser.add_mutually_exclusive_group()
    tasks.add_argument('--events',type=Path,help='JSON array, defaults to the four-step example')
    tasks.add_argument('--domain',nargs='+',help='English four-domain lexical read + full trunk')
    tasks.add_argument('--intent',nargs='+',help='English 77-way early intent readout')
    tasks.add_argument('--motion',type=Path,help='six numbers per frame as a JSON array, 50 Hz')
    parser.add_argument('--mode',choices=MODES,default='first')
    parser.add_argument('--successes',type=int,choices=range(5),
                        help='apply a physical PRED row from the HIA edit bank')
    parser.add_argument('--stream',default='demo')
    parser.add_argument('--resume',type=Path)
    parser.add_argument('--save',type=Path)
    parser.add_argument('--signals',action='store_true',help='include the complete event readouts')
    a=parser.parse_args()
    result=dict(size=a.size,research_only=True,executes_actions=False,authority=False)
    try:
        if a.motion or a.intent or a.domain:
            require(not (a.save or a.resume or a.successes is not None or a.stream!='demo' or a.signals),
                    'state and prediction edits apply only to event streams')
        if a.motion or a.intent:
            require(a.mode=='first','early heads have their own fixed weights')
        if a.intent:
            require(1<=len(a.intent)<=64 and all(1<=len(s.strip())<=4096 for s in a.intent),'utterance length')
            result.update(task='intent77',early=True,results=list(Early(a.root,a.size).classify(a.intent)))
        elif a.motion:
            result.update(task='motion_v2',early=True,**motion(a.root,a.size,json.loads(a.motion.read_bytes())))
        else:
            model=Stem(a.root,a.size,a.mode,a.successes)
            if a.domain:
                result.update(task='domain',early=False,**model.text(a.domain))
            else:
                events=DEMO if a.events is None else json.loads(a.events.read_bytes())
                info=model.events(events,a.stream,a.resume,a.save)
                if not a.signals:
                    info['last']={name:values[-1] for name,values in info.pop('signals').items()}
                result.update(task='events',early=False,**info)
        print(json.dumps(result,allow_nan=False,indent=2))
    except (OSError,TypeError,ValueError,ArithmeticError,KeyError) as e:
        parser.error(str(e))
