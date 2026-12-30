"""Run the pinned, isolated local review application on seven synthetic phrases."""
from pathlib import Path
from hashlib import sha256
import argparse
import json
import sys
import numpy as np
import cell_workbench as cell
import second_reader
import edge_sql as sq

HERE=Path(__file__).resolve().parent
PHRASES=("add this song to my playlist","book a table for two","what is the weather today",
         "play jazz","rate this book five stars","find a painting","show me movie showtimes")
check=sq.require


def digest(a):
    return sha256(np.asarray(a,dtype="<i8").tobytes()).hexdigest()


def verify():
    for line in (HERE/"SHA256SUMS").read_text().splitlines():
        expected,rel=line.split("  ",1)
        check(sha256((HERE/rel).read_bytes()).hexdigest()==expected,"release: "+rel)


def process(engine,co):
    n=co.shape[1]
    states=np.empty((n,4,21,4),dtype="<i8")
    for i in range(n):
        prior=None
        for t in range(4):
            prior=cell.advance(engine,co[:,i,t],prior)
            for g,(state,r) in enumerate(prior):
                states[i,t,g*7:g*7+7,:]=np.array([state[:7],state[7:14],r[:7],r[7:14]]).T
    return states


def main(backend,desk):
    verify()
    engine=cell.h.CarryAssembly()
    pairs=[(i,j) for i in range(7) for j in range(7)]
    text=[PHRASES[i] for pair in pairs for i in pair]
    with np.load(HERE/"stable_clock.npz",allow_pickle=False) as z:
        p={k:z[k] for k in z.files}
    with np.load(HERE/"0.1B.npz",allow_pickle=False) as weights:
        check(sha256(weights["manifest"].tobytes()).hexdigest()==p["parent"].item(),"stem")
    with np.load(HERE/"intent.npz",allow_pickle=False) as f:
        for name,n,shift in [("half",14,14),("combine",7,7)]:
            expected=[(i,i+shift,cell.S//2,cell.S//2,0) for i in range(n)]+[(0,)*5]*(20-n)
            check(np.array_equal(f[name],expected),"ballot")
    co,last,priority,raw=cell.encode(text,HERE,p)
    ref=process(engine,co)
    sql=sq.android_process() if backend=="android" else sq.run_local
    # Use the SQLite state for the latent readout; HIA remains the oracle.
    got=np.asarray(sql(sq.recurrence(co)),dtype="<i8")
    order=np.array([(i,t+1,j) for i in range(len(pairs)) for t in range(4) for j in range(21)])
    check(got.shape==(len(order),7) and np.array_equal(got[:,:3],order),"order")
    states=got[:,3:].reshape(ref.shape)
    check(np.array_equal(ref,states),"integer state drift")
    b=states[:,-1,:,0]/cell.Q
    y=last+24**-.5*((3*(b-.375))@p["out"].T+p["bias"])
    decoded=cell.decode(y,p)
    check(np.array_equal(decoded,np.rint(raw*32)),"symbol drift")
    truth=cell.route(engine,decoded,priority,HERE)
    rows=sql(sq.ballot(decoded,priority))
    check(len(rows)==len(pairs) and all(i==row[0] for i,row in enumerate(rows)),"readback")
    saved=[tuple(row[1:]) for row in rows]
    check(np.array_equal(saved,truth),"different route")
    votes=[second_reader.support(line,k) for line,k in zip(text,np.asarray(saved).ravel())]
    check(all(votes) and saved==pairs,"synthetic meaning")
    receipts=[]
    if desk:
        import qt_intent
        receipts=qt_intent.run_batch(saved,layout=desk)
        check(len(receipts)==len(pairs) and all(
            r["verified"] and not r["external_effect"] and tuple(r["observed"])==v
            for v,r in zip(pairs,receipts)),"Qt receipt")
    return dict(engine=engine.backend,backend=backend,python=list(sys.version_info[:2]),
                numpy=np.__version__,hia_calls=engine.calls,rows=len(rows),distinct_phrases=len(PHRASES),
                intermediate_scalar_comparisons=int(ref.size),symbols=int(decoded.size),
                state_sha256=digest(states),symbol_sha256=digest(decoded),draft_sha256=digest(saved),
                coefficient_sha256=digest(co),zero_mismatch=True,ordered_correct=len(pairs),
                layout=desk,confirmed_qt_rows=len(receipts),sqlite_reopens=2,
                synthetic_only=True,service_actions=0,production_admission=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--backend",choices=("local","android"),default="local")
    p.add_argument("--desk",choices=("desktop","narrow"))
    a=p.parse_args()
    print(json.dumps(main(a.backend,a.desk),sort_keys=True))
