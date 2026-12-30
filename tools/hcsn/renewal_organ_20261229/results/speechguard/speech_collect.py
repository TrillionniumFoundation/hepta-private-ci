"""Read verified frozen local assets and emit only anonymous aggregate statistics.
Run in a clean private directory. No path, per-item or per-group results are emitted.
"""
from pathlib import Path
import hashlib,json,os,sys
from contextlib import redirect_stdout
from io import StringIO
for name in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
sys.path.insert(0,str(Path(__file__).resolve().parent))
from speech_policy import aggregate,check,KEYS,COST,QUERY,TICKS

PIN='a709dce59deccfc125b9ad2fb6b73c511ae3331f1d7bbbae20127b8582a5ec6d'
BANK='174ad7d133fc4d9f97217adb9947739a62875e607e93d3d814622985e5390390'
SCRIPT='736f88283764ef1d090f29920e310079665b98b143c7e8ee2d09f26df360476d'

def run(scriptdir,root,out):
    check(hashlib.sha256((scriptdir/'command_route.py').read_bytes()).hexdigest()==SCRIPT,'source')
    sys.path.insert(0,str(scriptdir))
    import command_route as r
    check(r.file_sha(out/'seal.json')==PIN,'bad route pin')
    m=json.loads((out/'seal.json').read_bytes())
    check(m['origin']==BANK and r.src()==m['source'],'source or bank mismatch')
    check(r.file_sha(out/'routes.npz')==m['tables'] and r.file_sha(out/'votes.npz')==m['votes'],'weights or votes')
    # Same validation path as command_route.evaluate, then new anonymous arithmetic.
    with r.bank.read(root,BANK) as f,r.np.load(out/'votes.npz',allow_pickle=False) as v:
        y=f['testing_truth'];who=f['testing_who'];keep=f['keep']
        check(len(y)==len(who)==len(keep)==4107 and int(keep.sum())==3999,'shape')
        raw={k:v[k] for k in v.files}
        check(all(len(p)==4107 for p in raw.values()),'votes')
        full=aggregate(raw,y,who,range(len(y)))
        unique=aggregate(raw,y,who,[i for i,x in enumerate(keep) if x])
    return dict(pin=PIN,bank=BANK,source=SCRIPT,cost=COST,bit_hundredths=QUERY,ticks=TICKS,
                full=full,unique=unique)

if __name__=='__main__':
    try:
        with redirect_stdout(StringIO()):res=run(*map(Path,sys.argv[1:]))
    except Exception as e:
        raise SystemExit('collection aborted: '+type(e).__name__) from None
    print(json.dumps(res,sort_keys=True,separators=(',',':')))
