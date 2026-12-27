"""Unpriced score comparisons and scenario-specific storage estimates."""
from .score import HERE, QUOTAS, STUDENTS, RULES, check
from hashlib import sha256
from base64 import b64decode
import numpy as np
import zlib
import json


def entry(raw,fees,i,k):
    # Cost columns are active blocks, billed labels and bytes, unique and
    # linked labels, potential binding traffic and end-of-stream storage.
    outcomes=raw[:,i,k,:].tolist()
    data=[]
    student=k//2
    for r in fees[:,i,:]:
        extra=int(r[6]) if student>=2 else 0
        data.append([*r[:5].tolist(),extra,int(r[10+student])])
    return [QUOTAS[i],STUDENTS[student],RULES[k%2],outcomes,data]


def top(raw,fees,mask,columns,protected):
    permitted=mask[:,None]&np.isin(np.arange(12),columns)[None,:]
    if protected:
        permitted&=(raw[:,:,:,1]==0).all(axis=0)
    if not permitted.any():
        return None
    objective=raw[:,:,:,0].min(axis=0)
    best=int(objective[permitted].max())
    ties=np.argwhere(permitted&(objective==best))
    i,k=ties[0]
    return [best,len(ties),*entry(raw,fees,int(i),int(k))]


def summarize(raw,fees):
    q=np.asarray(QUOTAS)
    actors=(q>0).sum(axis=1)
    totals=q.sum(axis=1)
    result={}
    options={"all":range(12),"current":[0,1],"H":[2,3],"pooled_backoff_price":[9],
             "split_backoff_price":[11],"current_price":[1],"H_price":[3],"current_pure":[0]}
    for key,allowed in options.items():
        result[key]={}
        for mode in ("exact","upto"):
            eligible=totals==12 if mode=="exact" else totals<=12
            rows=[]
            for protected in (False,True):
                rows.append([top(raw,fees,eligible&(actors==n),list(allowed),protected)
                             for n in (1,2,3)])
            result[key][mode]=rows
    result["focal"]=[[entry(raw,fees,QUOTAS.index(x),k) for k in range(12)]
                      for x in ((6,4,2),(8,2,2),(6,0,6))]
    for label,j in (("pooled",9),("H",3),("current",1)):
        left=raw[:,:,11,0].min(axis=0)
        right=raw[:,:,j,0].min(axis=0)
        delta=left-right
        result["paired_"+label]=[
            [int((delta[actors==n]>0).sum()),int((delta[actors==n]==0).sum()),
             int((delta[actors==n]<0).sum()),int(delta[actors==n].sum())] for n in (1,2,3)]
    return result


def extract():
    packet=(HERE/"actions.json").read_bytes()
    scores=json.loads((HERE/"scores.json").read_bytes())
    check(scores["source"]==sha256(packet).hexdigest())
    actions=json.loads(packet)["conditions"]
    output={}
    for intent in sorted({key.split("/")[0] for key in actions}):
        raw=[]
        fees=[]
        for order in ("forward","reverse"):
            key=intent+"/"+order
            digest,encoded=scores["conditions"][key]
            data=zlib.decompress(b64decode(encoded,validate=True))
            check(sha256(data).hexdigest()==digest)
            row=np.frombuffer(data,dtype="<i4").reshape(len(QUOTAS),12,4)
            check(np.all(row[:,:,0]==5*row[:,:,3]-row[:,:,2]))
            meters=zlib.decompress(b64decode(actions[key]["meters"],validate=True))
            check(sha256(meters).hexdigest()==actions[key]["invoice_hash"])
            fee=np.frombuffer(meters,dtype="<u4").reshape(len(QUOTAS),16)
            check(np.all(fee[:,3]<=fee[:,1]) and np.all(fee[:,4]<=fee[:,3]))
            raw.append(row)
            fees.append(fee)
        output[intent]=summarize(np.asarray(raw),np.asarray(fees))
    return output


if __name__=="__main__":
    print(json.dumps(extract(),sort_keys=True,separators=(",",":")))
