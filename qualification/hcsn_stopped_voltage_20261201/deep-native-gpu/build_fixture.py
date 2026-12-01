import base64,hashlib,io,json
from pathlib import Path
import sys
import numpy as np
from scipy.interpolate import CubicSpline
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"deep-native-direct"))
from native_graph import BASE_LOSS,K,prices,graph
from study import S,SEEDS,BOUNDS,STARTS

def main():
    old=json.loads((HERE.parent/"deep-native-direct"/"results.json").read_text())
    x=np.linspace(0,1.8,1025)
    vals=np.column_stack(prices(x));spline=CubicSpline(x,vals,axis=0)
    probe=np.r_[np.linspace(.0003,1.75,340),np.random.default_rng(1139).uniform(.0001,1.75,400)]
    a,b,da,db=prices(probe,True)
    means=dict(grid=x,cubic=spline.c,probe=probe,probe_truth=np.column_stack([a,b,da,db]),K=K,
               base_loss=np.array(BASE_LOSS),S=S,bounds=BOUNDS,starts=np.array(STARTS))
    meta={}
    for seed in SEEDS:
        rng=np.random.default_rng(seed)
        theta=np.array([rng.uniform(.62,1.),rng.uniform(-.16,.16),rng.uniform(-1.58,-1.32),rng.uniform(.59,.89),rng.uniform(1.20,1.90)])
        sh=np.linspace(-1,1,194)[:-1]+rng.uniform(.001,.009)
        lph=graph(theta,sh);yh=rng.binomial(256,np.exp(lph))
        for n in (32,2048):
            y=np.random.default_rng(np.random.SeedSequence([seed,n])).binomial(n,np.exp(graph(theta,S)))
            id=f"{seed}_{n}";means[id+"_y"]=y;means[id+"_test"]=sh;means[id+"_held"]=yh;means[id+"_lph"]=lph
            def digest(a):return hashlib.sha256(a.astype("<i8").tobytes()).hexdigest()
            assert digest(y)==old["rows"][f"{seed}/{n}"]["train_count_sha256"]
            assert digest(yh)==old["rows"][f"{seed}/{n}"]["held_count_sha256"]
            meta[id]={"train_count_sha256":digest(y),"held_count_sha256":digest(yh)}
    output=io.BytesIO();np.savez_compressed(output,**means)
    (HERE/"fixture.npz").write_bytes(output.getvalue())
    (HERE/"count_hashes.json").write_text(json.dumps(meta,indent=2)+"\n")
    program=(HERE/"gpu_fit.py").read_text().replace('FIXTURE = ""','FIXTURE = "'+base64.b85encode(output.getvalue()).decode()+'"')
    (HERE/"provider_source.py").write_text(program)
    print(len(program),hashlib.sha256(program.encode()).hexdigest())
if __name__=="__main__":main()
