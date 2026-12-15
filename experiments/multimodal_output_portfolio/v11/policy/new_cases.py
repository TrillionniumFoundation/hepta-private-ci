from observations import *

def fresh(folder):
    rng=np.random.default_rng(81018)
    enc=restore(WEIGHTS)[1][1]
    for shift in (0,1):
        y=rng.integers(4,size=(4096,4))
        s=np.zeros((len(y),4,4))
        for i,row in enumerate(y):
            raw=observation(row,181000000+1000000*shift+i,bool(shift))
            for j in range(4):
                if (i>>j)&1:
                    s[i,j]=sensory(raw,enc,j)
        np.savez(folder/("extra%d.npz"%shift),s=s,y=y)
        print("prepared",shift,flush=True)

if __name__=="__main__":
    fresh(Path(sys.argv[1]))
