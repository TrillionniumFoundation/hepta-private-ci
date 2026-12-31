from pathlib import Path
import sys,hashlib,json
D=Path(__file__).resolve().parent
W=D.parent.parent/"work"/"joint_persist"
sys.path[:0]=[str(D),str(W/"source"),str(W.parent/"np")]

from contract import load,model,tasks,compact,equilibrium,np,need

def old():
    cells=load()
    for split,(base,n) in tasks.SPLITS.items():
        for j,scene in enumerate(tasks.HELDOUT_SCENARIOS if split=="heldout" else tasks.BASE_SCENARIOS):
            pairs=[tasks.episode(scene,base+100000*j+i,1) for i in range(n)]
            stream=np.array([x[:,0] for x,y in pairs])
            labels=np.array([int(y[-1]) for x,y in pairs])
            h,e=compact(cells,stream)
            if split=="heldout":
                previous=json.loads((D/"R2.json").read_text())["previous_heldout"][scene.name]
                for name,v in (("hcsn_fast",h[:,0]),("ewma_fast",e[:,0])):
                    need(int(np.sum(np.sign(v)==labels))*2==previous[name][0])
            yield split,j,stream,labels,h/equilibrium(cells),e*[1,-1,1,-1]
if __name__=="__main__":
    mats={}
    print("scales",equilibrium(load()))
    for split,j,seq,truth,h,e in old():
        for n,v in (("H",h),("E",e)):
            x,xf,y,ys=v.T
            row=[int(np.count_nonzero(np.sign(s)==truth)) for s in [x,xf,y,ys,*[x+k*y**3 for k in (1,2,4,8,12,16,24,32)]]]
            print(split,j,n,row)
        for k,val in zip("sthe",(seq,truth,h,e)):mats[f"{split}_{j}_{k}"]=val
    with (W/"development.npz").open("xb") as out:np.savez(out,**mats)
