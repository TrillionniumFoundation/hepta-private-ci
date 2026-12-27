"""Replay the frozen point estimates and change the certificates only."""
from actions_safe import *


def table(t,p):
    result=summary(t,p['points'])
    result.update(hypotheses=p['sizes'],cap=p['max_cap'])
    return result


def main():
    held=worlds.sample(SECOND,96,'new-real-front')
    cfg=make_parent(0)[0]
    q=all_designs(cfg)['early128']
    x=columns(cfg,q)[1]
    aggregate={}
    for index,name in enumerate(NAMES):
        ref=make_parent(index)[0]
        front,info=old_front(ref,index,q,x)
        obs=output(ref,index,probes(SEEDS[0],52))
        item=head(front,obs)
        t=trace(held,item)
        sensor=Projection(*info)
        old=read(AREA/('fixed_'+name+'.json'))
        rows=old['rows']
        a=proof(sensor,obs,t,False)
        b=proof(sensor,obs,t,True)
        g,alt=audit(t,a,ref)
        audit(t,b,ref)
        arr=np.asarray(rows)
        assert np.array_equal(arr[:,0],t.world) and np.array_equal(arr[:,2],t.act)
        assert np.all(arr[:,4]<=g+1.e-12)
        images=[verify_projection(sensor,ref,t.x[j:j+48])for j in range(0,len(g),48)]
        measure=dict(previous=old['result'],true=summary(t,(g,alt)),
                     independent=table(t,a),shared=table(t,b),max_hidden=max(i[0]for i in images),
                     min_guard=min(i[1]for i in images))
        aggregate[name]=measure
        new=[]
        for k in range(len(rows)):
            new.append([int(alt[k]),float(g[k]),int(a['points'][1][k]),float(a['points'][0][k]),
                      int(b['points'][1][k]),float(b['points'][0][k])])
        print(name,[measure[s]['worlds']for s in ('previous','independent','shared')],flush=True)
        write('revised_'+name+'.json',new)
    write('fixed.json',aggregate)


if __name__=='__main__':main()
