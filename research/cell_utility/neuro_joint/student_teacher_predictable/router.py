"""One peer exchange at event 32. Subsequent evidence is always local and prospective."""
import numpy as np

from . import arms as x

check,N,B,P,K = x.check,x.N,x.PREFIX,x.PEOPLE,len(x.RATES)
LOCAL,STEP = "local_32","local_1"
ROUTES = ("community","random","sorted")
DEGREES = (1,3,7,15)
MAIN = "community_15"
SHUFFLE = "random_15"
FIXED = tuple(f"fixed_{k}" for k in x.RATES)
METHODS = FIXED+(LOCAL,STEP)+tuple(f"{name}_{d}" for name in ROUTES for d in DEGREES)
ANCHOR = FIXED[x.FIX]
MODEL = x.MODE
BYTES = x.codec.ARCHIVE_BYTES


def project(raw):
    check(len(raw)==P*N)
    idx = np.frombuffer(raw,dtype=np.uint8).reshape(P,N)
    check(np.isin(idx,x.ALPHABET).all())
    return np.searchsorted(x.ALPHABET,idx)


def packet(symbols):
    check(symbols.shape==(B,) and ((0<=symbols)&(symbols<5)).all())
    h = tuple(map(int,np.bincount(symbols,minlength=5)))
    return x.codec.pack(MODEL,h,0)


def restore(data):
    h,first = x.codec.unpack(MODEL,data)
    check(sum(h)==B and first==0)
    return h


def broadcast(prefix,communities,permutation):
    check(prefix.shape==(P,B) and sorted(communities)==[k//16 for k in range(P)])
    check(sorted(permutation)==list(range(P)))
    frames = [packet(history) for history in prefix]
    check(all(len(raw)==BYTES for raw in frames))
    histories = np.array([restore(v) for v in frames],dtype=np.int64)
    score = histories@x.weights()[x.FIX]
    routes = dict(community=sorted(range(P),key=lambda j:(communities[j],j)),
                  random=list(permutation),sorted=sorted(range(P),key=lambda j:(int(score[j]),j)))
    tables,bills = {},{}
    for name,order in routes.items():
        for degree in DEGREES:
            key = f"{name}_{degree}"
            groups = np.array(order).reshape(-1,degree+1)
            # Process each receiver with only the actual peer packets available to it.
            extra = np.zeros_like(histories)
            for ids in groups:
                for j in ids:
                    for peer in ids:
                        if peer!=j:
                            extra[j] += restore(frames[peer])
            check((extra.sum(axis=1)==degree*B).all())
            tables[key] = extra
            bills[key] = dict(payload_all=P*(P-1)*BYTES,used=P*degree*BYTES,
                              required=P*(P-1 if name=="sorted" else degree)*BYTES,
                              group_order=x.digest(bytes(order)),messages_used=P*degree)
    return tables,bills


def arms(prior,local,peer):
    # Prior affects the selected alternative only, never the evidence sum.
    values = prior[None,None,:]+local
    if peer is not None:
        values = values+peer[:,None,:]
    return (values@x.weights().T).argmax(axis=2)


def selected(indices,peers):
    check(indices.shape==(P,N))
    h = np.eye(5,dtype=np.int64)[indices]
    before = h.cumsum(axis=1)-h
    prior = np.asarray(x.PRIOR,dtype=np.int64)
    result = {name:np.full((P,N),i,dtype=np.int64) for i,name in enumerate(FIXED)}
    result[LOCAL] = np.repeat(arms(prior,before[:,::B],None),B,axis=1)
    result[STEP] = arms(prior,before,None)
    check((result[LOCAL][:,:B]==x.FIX).all() and (result[STEP][:,0]==x.FIX).all())
    for name,extra in peers.items():
        later = arms(prior,before[:,B::B],extra)
        initial = np.full((P,1),x.FIX,dtype=np.int64)
        result[name] = np.repeat(np.concatenate((initial,later),axis=1),B,axis=1)
    check(tuple(result)==METHODS)
    return result


def decisions(indices,chosen):
    check(indices.shape==chosen.shape==(P,N) and ((0<=chosen)&(chosen<K)).all())
    increments = x.weights()[chosen,indices]
    running = increments.cumsum(axis=1)
    crossed = running>x.TARGET
    stops = np.where(crossed.any(axis=1),1+crossed.argmax(axis=1),0)
    check((stops[stops>0]>B).all())
    return stops,running


def simulate(raw,communities,permutation):
    indices = project(raw)
    peers,bills = broadcast(indices[:,:B],communities,permutation)
    schedules = selected(indices,peers)
    records = {}
    for name,chosen in schedules.items():
        stops,running = decisions(indices,chosen)
        first_after = np.bincount(chosen[:,B],minlength=K)
        usage = np.bincount(chosen.ravel(),minlength=K)
        check(int(usage.sum())==P*N and int(first_after.sum())==P)
        records[name] = dict(first=stops.tolist(),first_after=first_after.tolist(),all_steps=usage.tolist(),
                             choices=x.digest(chosen.astype(np.uint8).tobytes()),scores=x.digest(running.astype("<i8").tobytes()))
    return dict(input=x.digest(raw),records=records,exchange=bills)
