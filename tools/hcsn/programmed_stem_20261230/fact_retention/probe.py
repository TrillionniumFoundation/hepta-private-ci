"""Replay terminal weights in memory and exercise the concrete ambiguity and separation witnesses."""
from pathlib import Path
import sys,json,zlib,base64
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from split import decoder
from cell import resume,raw,read,active,encode
from stream import VALID,pack
def archive(name):return json.loads(zlib.decompress(base64.b64decode((D/(name+'.z.base64')).read_bytes())))
def bad(f,*args):
    try:f(*args)
    except ValueError:return
    raise AssertionError('invalid input accepted')
def test():
    primary=json.loads((D/'HEADS.json').read_bytes())
    count=0
    scores=[]
    for stream,arms in primary.items():
        for method,weights in arms.items():
            data=raw(weights['F32'])
            m,y=read(data)
            scores.append(float(abs(y).min()))
            k=weights['slots']
            answer=resume(data,k)
            for a,d in [(0,2),(2047,4),(971,3),(1483,4)]:
                assert answer(a%16,a//16,d)==active(m,encode(a,d,k))
            bad(answer,2,0,2)
            bad(answer,0,1,2)
            bad(answer,0,0,1)
            bad(answer,1,0,5)
            bad(resume,bytes([data[0]^1])+data[1:],k)
            count+=1
    receipts=archive('AUDIT')
    pulses=[e for name,streams in receipts.items() for method,log in streams.items() if method!='commitments'
            for row in log['batches'] for e in row['edits']]
    saved=0
    for name in ['SPLIT','REFINE']:
        extra=archive(name)
        for scenario,record in extra.items():
            data=raw(record['head']['F32'])
            emit,markers=decoder(data)
            saved+=1
            if scenario=='dev_new':
                assert emit(1483,3)==emit(1483,16387)==0
            if scenario=='new_dev':
                assert markers[971]==2 and emit(971,1027)==0 and emit(971,1025)==1
            bad(emit,1483,-1)
            bad(emit,1483,32768)
            bad(emit,2,0)
    print(pack(dict(terminal_heads=count,split_heads=saved,ordinary_proposals=len(pulses),
          rejected=sum(e['kind']=='rejected' for e in pulses),actual_min_abs=round(min(scores),6),
          smallest_after_proposal=min(e['min_abs'] for e in pulses),
          changed_score_outside_column=max(e['outside_column_max'] for e in pulses),
          changed_score_without_flip=max(e['unchanged_sign_max_drift'] for e in pulses),
          colliding={'address':1483,'observations':[3,16387],'blocked_both':True},
          separated={'address':971,'observations':[1025,1027],'output':[1,0]})).decode())
if __name__=='__main__':
    assert __debug__
    test()
