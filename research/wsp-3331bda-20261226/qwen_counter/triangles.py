"""Sharp bounds within the five available prefix-agreement margins at one horizon."""
from pathlib import Path
from itertools import product
import json,sys
from counter import HERE,sha,encode


def triangles(n,a,b,c):
    """Distances: base-single, base-joint, single-joint. Return counts of
    single-only divergence, joint-only divergence, propagation, all-distinct.
    """
    for w in range(min(a+c-b,b+c-a,a+b-c)+1):
        if ((a+b+c-w)%2) or a+b+c-w>2*n:
            continue
        x=(a+c-b-w)//2
        y=(b+c-a-w)//2
        z=(a+b-c-w)//2
        assert min(x,y,z,w)>=0 and x+y+z+w<=n
        yield x,y,z,w


def overlap(n,x,y):
    return max(0,x+y-n),min(x,y)


def cases(n,b,l,u,lb,ub):
    """No lower/upper comparison needed. Pair triplets arbitrarily within the
    base==joint and base!=joint strata separately. A third and a fourth distinct
    symbol can be chosen when neither base nor joint is required.
    """
    groups=[]
    def save(lo,hi):
        assert 0<=lo<=hi<=n
        return [lo,hi]
    for L,U in product(triangles(n,l,b,lb),triangles(n,u,b,ub)):
        lx,ly,lz,lw=L
        ux,uy,uz,uw=U
        same=n-b
        row={}
        for k,x in [('lower',L),('upper',U)]:
            for name,t in zip(['cancelled','joint_only','retained','third'],x,strict=True):
                row[k+'_'+name]=save(t,t)
        row['cancel_either']=save(max(lx,ux),min(same,lx+ux))
        row['cancel_both']=save(*overlap(same,lx,ux))
        row['joint_novel']=save(max(0,b-lz-uz),b-max(lz,uz))
        row['only_joint']=save(*overlap(b,ly,uy))
        for name,x,z,w,other_x,other_z in [
                ('upper_hidden_by_lower',ux,uz,uw,lx,lz),
                ('lower_hidden_by_upper',lx,lz,lw,ux,uz)]:
            a0,a1=overlap(same,x,same-other_x)
            b0,b1=overlap(b,z+w,other_z)
            row[name]=save(a0+b0,a1+b1)
        eq_min=max(0,ly+uy-b,lz+uz-b)
        eq_max=min(ly,uy)+min(lz,uz)+min(lw,uw)
        row['single_disagreement']=save(abs(lx-ux)+b-eq_max,min(same,lx+ux)+b-eq_min)
        groups.append(row)
    if not groups:
        raise ValueError('inconsistent margins')
    return {k:[min(g[k][0] for g in groups),max(g[k][1] for g in groups)] for k in groups[0]}


def infer(data):
    out={}
    for phase in ('off','on'):
        pairs=data['analysis'][phase]['pairs']
        out[phase]={}
        for t in (16,64,128):
            def d(k):
                stats=pairs[k]['split']
                assert sum(v['n'] for v in stats.values())==40
                if t==128:
                    return 40-stats.get('identical',{}).get('n',0)
                return sum(v['first'+str(t)] for v in stats.values())
            inputs=[d(k) for k in ('base_both','base_lower','base_upper','lower_both','upper_both')]
            out[phase][str(t)]=dict(distances=inputs,bounds=cases(40,*inputs))
    return dict(sha256=sha(encode(data)),prefix=out)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    result=infer(json.loads((HERE/'counter.json').read_bytes()))
    dest=HERE/'triangles.json'
    if '--generate' in sys.argv:
        dest.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    assert json.loads(dest.read_bytes())==result
    print(json.dumps(result['prefix']['on'],indent=2))
