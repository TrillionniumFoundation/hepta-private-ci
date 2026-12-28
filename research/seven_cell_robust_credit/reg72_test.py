"""Synthetic framing, identity, order, value and independent recovery checks."""
from copy import deepcopy
from hashlib import sha256
import sys

from lineage_source import check,digest,wire
from reg72_contract import Q,PREFIX,Review,demo,dispatch,ids,replay


def simulate(batch):
    db=demo(batch)
    start=dispatch(batch,db)
    review=Review(batch,start)
    left,right,last,final=[],[],[],[]
    for j,k in enumerate(ids(batch)):
        a,b,d,c=db[k]
        prior=Q//3+j
        keep=a!=b
        pred=prior if keep else a*Q
        stamp,second,proof,head,key=[digest([k,v]) for v in range(5)]
        run="forecast."+digest([k,5])
        other="forecast."+digest([k,6])
        use="use."+digest([k,7])
        raw=PREFIX+bytes.fromhex(stamp+second)
        raw+=b"".join(((1+2*(a+h))*Q//8).to_bytes(8,"big") for h in (1,0,2))
        token=sha256(raw).hexdigest()
        estimate=(1+2*(a+b+d))*Q//8
        left.append([k,run,stamp,a*Q,prior,False,[token,other,raw.hex()]])
        right.append([k,other,token,a*Q,prior,False,[]])
        last.append([k,use,key,pred,prior,keep,[token,estimate,proof]])
        final.append([k,["sample."+k,a*Q,use,key,pred,prior,c*Q,keep],
                      [a,b,d,estimate,prior,run,other,proof],head,"kept" if keep else "used"])
    frames=[start]
    for stage,items in (("B",left),("B2",right),("C",last)):
        req=[stage,items]
        frames.extend([req,review.request(req,db)])
    frames.append(["done",final])
    check(replay(batch,db,frames)==digest(frames[-1]))
    return frames


def reject(batch,db,frames):
    changes=[
        ("ticket",[1,1,0,0],frames[1][1][1][0]),
        ("plan_digest",[1,1,0,6,0],digest(8)),
        ("payload",[1,1,0,6,2],"ff"),
        ("first_context",[1,1,0,2],digest(9)),
        ("second_id",[3,1,0,1],frames[1][1][0][1]),
        ("second_stage",[3,0],"B"),
        ("second_prior",[3,1,0,4],Q//2),
        ("first_label",[2,1,0,2],1-frames[2][1][0][2]),
        ("second_label",[4,1,0,2],1-frames[4][1][0][2]),
        ("reply_type",[4,1,0,2],bool(frames[4][1][0][2])),
        ("second_stamp",[4,1,0,1],digest(10)),
        ("order",[4,1],list(reversed(frames[4][1]))),
        ("estimate",[5,1,0,6,1],Q),
        ("c_value",[5,1,0,3],Q//2+11),
        ("use_before_choice",[5,1,0,5],not frames[5][1][0][5]),
        ("c_label",[6,1,0,2],1-frames[6][1][0][2]),
        ("recovered",[7,1,0,1,4],Q//2+11),
        ("cold_plan",[7,1,0,2,7],digest(11)),
        ("parent_id",[7,1,0,2,5],frames[3][1][0][1]),
        ("choice",[7,1,0,4],"unknown"),
        ("cold_label",[7,1,0,1,6],Q-frames[7][1][0][1][6]),
        ("duplicate_head",[7,1,0,3],frames[7][1][1][3]),
        ("missing",[7,1],frames[7][1][:-1]),
    ]
    caught=[]
    for name,path,value in changes:
        dst=deepcopy(frames)
        ptr=dst
        for p in path[:-1]:
            ptr=ptr[p]
        ptr[path[-1]]=value
        check(wire(dst)!=wire(frames))
        try:
            replay(batch,db,dst)
        except ValueError:
            caught.append(name)
    check(len(caught)==len(changes))
    return caught


if __name__=="__main__":
    reports=[]
    for i in (6,7,8):
        frames=simulate(i)
        reports.append(dict(batch=i,n=len(ids(i)),sha=digest(frames),refused=reject(i,demo(i),frames)))
    sys.stdout.buffer.write(wire(reports))
