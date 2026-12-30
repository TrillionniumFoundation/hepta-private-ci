"""Closed TRAIN-only replay: python3 -I -B blank_route_check.py WORLD_TRAIN_DIR BLOCKS_DIR HCSN_DIR"""
from pathlib import Path
from collections import Counter,defaultdict
import os,sys,json,math,hashlib,random
os.environ['OPENBLAS_NUM_THREADS']='1'
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import blank_path as bp

def minimum(p,q,r):
    """Independent swept distance. Min of maximum of six affine forms,
    attained at an interval boundary or pairwise intersection."""
    a,b,c=(x-y for x,y in zip(p,r))
    u,v,w=(y-x for x,y in zip(p,q))
    if u==w==0:
        return max(abs(a),abs(c),max(0,min(b,b+v),min(-b,-b-v)))
    x=(a,b,c,-a,-b,-c);s=(u,v,w,-u,-v,-w)
    best=min(max(abs(a),abs(b),abs(c)),max(abs(a+u),abs(b+v),abs(c+w)))
    for i in range(6):
        for j in range(i):
            if s[i]==s[j]:continue
            t=(x[j]-x[i])/(s[i]-s[j])
            if 0<t<1:best=min(best,max(abs(a+t*u),abs(b+t*v),abs(c+t*w)))
    return best

def clear(path,obs,threshold):
    for p,q in zip(path,path[1:]):
        for r in obs:
            if any(min(p[k],q[k])-r[k]>=threshold or r[k]-max(p[k],q[k])>=threshold for k in range(3)):continue
            if minimum(p,q,r)<threshold-1e-10:return False
    return True

def check(row,before,result,mode):
    b=row['board'];s=row['side']
    if not result['accepted']:
        assert result['command']is None and not result['path'] and bp.consume(row,result)==b
        return
    i,*p=result['command'];path=result['path']
    assert path[0]==b[i] and path[-1]==p and i==before[0] and [p[0],p[2]]==[before[1],before[3]]
    obs=[q for j,q in enumerate(b)if j!=i]
    if mode!='slide':
        assert len(path)==4 and path[1][1]==path[2][1]<=511/128
        assert path[0][::2]==path[1][::2]and path[2][::2]==path[3][::2]
    d=s if mode=='contact'else .9*s
    assert clear(path,obs,d)
    assert all(q[1]<path[0][1]+1e-10 or max(abs(q[k]-path[0][k])for k in (0,2))>=d-1e-10 for q in obs)
    floor=s/2 if row['decoration']=='blank'else min(q[1]for q in b)
    tol=1e-10 if mode=='contact'else 1/128+1e-10
    assert abs(p[1]-floor)<=tol or any(abs(p[1]-q[1]-s)<=tol and max(abs(p[k]-q[k])for k in (0,2))<=1/128+1e-10 for q in obs)
    if mode=='contact':assert abs(before[2]-p[1])<=1/128+1e-10
    else:assert before==result['command']
    return dict(full_sweep_clear=clear(path,obs,s),straight_conflict=not clear([b[i],p],obs,d),
                travel_in_edges=sum(math.dist(p,q)for p,q in zip(path,path[1:]))/s)

def experiment(seq,generate):
    totals=defaultdict(Counter);compare=defaultdict(Counter)
    def one(row,gold,record):
        base,top,exact=generate(row)
        arms={'raw':(base,None),'slide':(base,'slide'),'lift':(base,'lift'),
              'visible':(top,'lift'),'seated':(exact,'contact')}
        rowbits={}
        for arm,(cmd,mode)in arms.items():
            c=totals[record+'/'+arm]
            c['n']+=1
            c['changed_source']+=cmd[0]!=base[0]
            c['slot_first']+=cmd[0]==gold['slot']and gold['valid']
            if mode:
                r=bp.transport(row,cmd,mode);extra=check(row,cmd,r,mode)
                if not r['accepted']:
                    c['refused']+=1;c['refusal_'+r['reason']]+=1
                    rowbits[arm]=(False,row['board']);continue
                c.update(extra)
                c['y_adjusted']+=abs(r['command'][2]-cmd[2])>1e-10
                cmd=r['command']
            i,*p=cmd;b=row['board'];s=row['side']
            collision=any(j!=i and max(abs(x-y)for x,y in zip(q,p))<.9*s for j,q in enumerate(b))
            src=i==gold['slot']and gold['valid'];hit=gold['valid']and math.dist(p,gold['point'])<=s
            c.update(accepted=1,source=src,target=hit,joint=src and hit,clear_joint=src and hit and not collision,collision=collision,
                     under_another=any(j!=i and q[1]>b[i][1]+.5*s and max(abs(q[k]-b[i][k])for k in (0,2))<.45*s for j,q in enumerate(b)))
            rowbits[arm]=(src and hit,[p if i==j else q for j,q in enumerate(b)])
        for x,y in [('visible','raw'),('visible','lift'),('lift','slide'),('seated','visible')]:
            a,b=rowbits[x][0],rowbits[y][0]
            compare[x+'/'+y].update(won=a and not b,lost=b and not a,both=a and b)
    for world in seq:
        for step in world['steps']:
            for r in step['rows']:one(r,step['gold'],'independent')
        if not world['complete']:continue
        for arm,ix,mode in [('raw',0,None),('slide',0,'slide'),('lift',0,'lift'),('visible',1,'lift'),('seated',2,'contact')]:
            c=totals['rollout/'+arm];b=world['initial']
            successes=0;accept=0
            for step in world['steps']:
                r=dict(step['rows'][0],board=b);g=step['gold'];s=r['side']
                base,top,exact=generate(r)
                cmd=(base,top,exact)[ix]
                c['n']+=1;c['changed_source']+=cmd[0]!=base[0]
                c['slot_first']+=cmd[0]==g['slot']and g['valid']
                if mode:
                    tr=bp.transport(r,cmd,mode);extra=check(r,cmd,tr,mode)
                    if not tr['accepted']:
                        c['refused']+=1;c['refusal_'+tr['reason']]+=1
                        assert bp.consume(r,tr)==b
                        continue
                    c.update(extra);cmd=tr['command']
                i,*p=cmd
                collision=any(j!=i and max(abs(x-y)for x,y in zip(q,p))<.9*s for j,q in enumerate(b))
                src=i==g['slot']and g['valid'];hit=g['valid']and math.dist(p,g['point'])<=s
                c.update(accepted=1,source=src,target=hit,joint=src and hit,clear_joint=src and hit and not collision,collision=collision,
                    under_another=any(j!=i and q[1]>b[i][1]+.5*s and max(abs(q[k]-b[i][k])for k in (0,2))<.45*s for j,q in enumerate(b)))
                successes+=int(src and hit);accept+=1
                b=[p if i==j else q for j,q in enumerate(b)]
            gap=[math.dist(p,q)/s for p,q in zip(b,step['after'])]
            count=len(world['steps'])
            c.update(worlds=1,all_steps=successes==count,all_accepted=accept==count,final_no_refusal=max(gap)<=1 and accept==count,
                     nearby_final_objects=sum(x<=1 for x in gap),objects=len(gap))
    return dict(aggregate=totals,pairs_independent=compare)

def synthetic():
    # All fixtures in SI. Heights equal half an edge.
    s=.1524
    def run(board,q,mode):
        r=dict(board=[[s*y for y in a]for a in board],side=s,decoration='blank')
        cmd=[0]+[s*y for y in q]
        t=bp.transport(r,cmd,mode);check(r,cmd,t,mode);return t['reason']
    examples={}
    for tag,b,q in [
          ('middle_barrier',[(-2,.5,0),(0,.5,0)],(2,.5,0)),
          ('strict_contact',[(-2,.5,0),(0,.5,1)],(2,.5,0)),
          ('near_touch',[(-2,.5,0),(0,.5,.95)],(2,.5,0)),
          ('loaded_source',[(-2,.5,0),(-1.99,1.5,0)],(2,.5,0)),
          ('occupied',[(-2,.5,0),(2,.5,0)],(2,.5,0)),
          ('floating',[(-2,.5,0),(2,.5,0)],(0,1.5,0)),
          ('covered_goal',[(-2,.5,0),(2,.5,0),(2,2.5,0)],(2,1.5,0)),
          ('ceiling',[(-2,.5,0),(0,26,0)],(2,.5,0)),
          ('no_movement',[(-2,.5,0),(0,.5,0)],(-2,.5,0))]:
        examples[tag]={m:run(b,q,m)for m in ['slide','lift','contact']}
    rng=random.Random(935222);trials=12500
    for _ in range(trials):
        p,q,r=([rng.randrange(-10,11)/4 for _ in range(3)]for _ in range(3))
        assert bp.crosses(p,q,r,1)==(minimum(p,q,r)<1-1e-10)
    return dict(fixed=examples,segment_pairs=trials,seed=935222)

def main(root,blocks,hcsn):
    sys.path[:0]=[str(blocks),str(hcsn)]
    import world_parser,world_data
    g=world_parser.read(blocks/'role_direct.json');direct=world_parser.direct
    def generate(row):
        if row['decoration']=='blank':
            return direct(bp.blank_plan(row,g)),direct(bp.top_plan(row,g)),direct(bp.top_plan(row,g,strict=True))
        cmd=direct(world_parser.plan(row,g,'field'))
        return cmd,cmd,cmd
    a=dict(controls=synthetic())
    for key in ('Random','Version2','MNIST'):
        data=list(world_data.group_rows(root,key,'train'))
        a[key]=experiment(data,generate)
    a['sha256']={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in
      [Path(__file__),HERE/'blank_shape.py',HERE/'blank_path.py',blocks/'world_parser.py',blocks/'world_roles.py',blocks/'world_data.py',blocks/'role_direct.json']}
    return a
if __name__=='__main__':print(json.dumps(main(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
