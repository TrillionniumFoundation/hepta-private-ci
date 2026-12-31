import runpy,tempfile
from pathlib import Path
d=Path.cwd()
m=runpy.run_path("history_av_id.py")
np=m["np"]
rng=np.random.default_rng(1702419)
configs=[(b,a,r,k,h)for b,a,r in ((6,2,3),(8,4,2),(8,2,4),(12,3,4),(6,2,6))for k,h in ((1,2),(2,2),(1,3))]
with tempfile.TemporaryDirectory(dir=d)as tmp:
    sensors=m["tap"]["Sensors"](d/"cross32.so",d/"integer_clock.so",Path(tmp))
    for scale in (0.,1.2):
        groups=[]
        for i in range(72):
            lag=rng.uniform(-.25,2.25)
            z=[sensors.emit(m["tap"]["flow"]["synthetic"](rng,lag+scale*rng.normal())[1])for _ in range(2)]
            series=[]
            for item in z:
                c=[m["tap"]["observe"](item,j)["clock"] for j in range(-4,5)]
                series.append([(m["signal"](q),m["direction"](q))for q in c])
            for left,right in (series,series[::-1]):
                for j,(l,_)in enumerate(left):
                    for k in ((j,4)if j!=4 else (4,)):
                        r,dots=right[k]
                        groups.append((l,r,dots,k,0 if k!=4 else 1 if j==4 else 2))
        print("challenge",scale,flush=True)
        for params in configs:
            summary=np.zeros((3,7),np.int64)
            for l,r,dots,k,idx in groups:
                gate,mask,w=m["select"](l,r,dots,params)
                old=m["sign"](dots[4])
                new=m["read"](dots,w)
                summary[idx]+=[1,int(not gate),int(old<new),int(old>new),int(not gate and not (mask>>k)&1),int(not gate and mask.bit_count()==1),int(old>0)]
            print(params,summary.tolist(),flush=True)
