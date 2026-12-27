"""Only existing observations enter the corresponding full-read encoders."""
from pathlib import Path
import sys,hashlib,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"v10/generation"))
from sensors import np,observation,encode,read,SCENES
from request import ROOT,restore,extract
WEIGHTS=ROOT/"stratified.npz"
COUNTS=(4096,2048,2048,2048)

def sensory(packet,enc,j):
    feature=extract(packet)[0] if j==1 else encode(packet,j,True)
    return read(enc[j],feature[None])[0]

def collect(dest):
    rng=np.random.default_rng(81017)
    enc=restore(WEIGHTS)[1][1]
    for split,n in enumerate(COUNTS):
        y=rng.integers(4,size=(n,4))
        seeds=171000000+split*100000+np.arange(n)
        signals=[]
        for label,seed in zip(y,seeds):
            packet=observation(label,int(seed),split==3)
            signals.append([sensory(packet,enc,j) for j in range(4)])
        np.savez(dest/(str(split)+".npz"),y=y,s=np.array(signals),seed=seeds)
        print(split,n,flush=True)

if __name__=="__main__":
    collect(Path(sys.argv[1]))
