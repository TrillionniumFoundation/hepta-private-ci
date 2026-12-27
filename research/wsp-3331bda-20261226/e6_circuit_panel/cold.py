"""Post-confirmation witness search only on one rejected compact trial."""
from short import *
from challenge import tilt,fit_optimal
from feasibility import optimum,check as check_alternative
import copy


def main():
    idx=NAMES.index('adam')
    ref=make_parent(idx)[0]
    held=worlds.sample(TEST,96,'compact-independent')
    q=controls(ref,TAKE,86,82)
    front,info,_=initial(ref,SHIFT+idx,q,24,82)
    calibration=assemble(front,q,TAKE)
    obs=output(ref,SHIFT+idx,calibration)
    original=read(AREA/'short_adam.json')['detail']['small86']
    assert sha256(canonical(calibration)).hexdigest()==original['controls']
    item=head(front,obs)
    assert sha256(canonical(item['network'])).hexdigest()==original['digest']
    state=original['pair'][0][0]
    t=trace(held,item)
    v=effective(ref['network'])
    x=t.x[state]
    h=design(ref['network'],[[x[:85]]])[0,0]
    start=float(h@(2*v[1]-v[2]))
    factor=1 if start>0 else -1
    targets,dr,mask=tilt(ref,obs,info,t,state)
    print('start',start,t.world[state],t.act[state],flush=True)
    rows=[]
    for cut in (1.e-3,1.e-5,1.e-6,1.e-7):
        for preserve in (True,False):
            tg=copy.deepcopy(targets)
            if not preserve:
                for z in tg:z.direction*=0
            shift,size=optimum(ref,info,tg,factor*dr,range(4),cut)
            if size<1.e-15:continue
            for rate in (.9999,.75,.5,.25):
                if np.max(abs(shift))*rate>.75:continue
                model=replace(ref,joined(ref['network'])+shift*rate)
                alt,end,miss,impact=fit_optimal(model,obs,mask,x,factor)
                rows.append([cut,preserve,rate,end,max(map(abs,miss))])
                if max(map(abs,miss))>=1. or start*end>=0:continue
                report=check_alternative(ref,alt,info,obs,held,calibration)
                print('compatible',report,flush=True)
                write('cold.json',dict(trials=rows,before=start,after=end,
                    state=state,world=int(t.world[state]),source=mask,alternate=report))
                return
    print('no candidate',rows[-6:])
    write('cold.json',dict(trials=rows,before=start,state=state,world=int(t.world[state])))


if __name__=='__main__':main()
