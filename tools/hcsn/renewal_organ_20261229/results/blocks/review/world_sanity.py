import gzip,json,math,itertools,hashlib
from pathlib import Path
from collections import Counter,defaultdict
from statistics import median,mean
import sys
BLOBS={'MNIST':'7e00e84a2160dc79d2bcada7b6d9aa7480928da8','Random':'ebd1498c8fc068957039c6e9d17f17f0c76d7048','Version2':'683415a2ad61f5cc92c1123d87dd4bca5a8adc07'}
def originals(path):
    for g,pin in BLOBS.items():
        b=(path/(g+'.json.gz')).read_bytes()
        assert hashlib.sha1(b'blob %d\0'%len(b)+b).hexdigest()==pin
        for row in gzip.decompress(b).splitlines():
            if row.strip():yield g,json.loads(row)
def dist(a,b):return math.hypot(*(u-v for u,v in zip(a,b,strict=True)))
def freeze(state):return tuple(tuple(q)for q in state)
def score(path):
    by=defaultdict(Counter);seen=defaultdict(Counter);labels=defaultdict(set);xy=[];groups=defaultdict(Counter)
    for group,v in originals(path):
        s=v['side_length'];z=v['states'];n=len(z[0]);T=len(z)-1
        f=by[group];f.update(worlds=1,positions=T)
        acts=sorted((q for q in v['notes']if q['type']=='A0'),key=lambda a:a['start'])
        f['complete']+=tuple(q['start']for q in acts)==tuple(range(T))
        for kind,geom in {'trajectory':tuple(map(freeze,z)),'final':freeze(z[-1]),'initial':freeze(z[0]),'final_xyz':tuple(sorted(freeze(z[-1])))}.items():seen[group,kind][geom]+=1
        if 'rotations'in v:f['rotating_worlds']+=any(a!=b for a,b in zip(v['rotations'],v['rotations'][1:]))
        seqmoves=[]
        for a in acts:
            t=a['start'];old=z[t];new=z[t+1];m=len(a['notes'])
            D=[dist(p,q)/s for p,q in zip(old,new)]
            slot=max(range(n),key=D.__getitem__)
            valid=max(D)>0 and D.count(max(D))==1
            p=new[slot];q=old[slot]
            f.update(actions=1,examples=m,ambiguous=not valid,any_other=sum(x>0 for x in D)>1,secondary=sum(x>.05 for x in D)>1,
                secondary_gt1=sum(x>1 for x in D)>1,short_shift=max(D)<=1,no_op_tiny=max(D)<=.1,
                fixed_height=p[1]==q[1],same_height_as_start=abs(p[1]-s/2)<.05*s,slot_t=slot==t,slot_reverse=slot==n-t-1)
            if 'rotations'in v:f['rotation_changes']+=v['rotations'][t]!=v['rotations'][t+1]
            cones=[max(abs(c-d)for c,d in zip(p,o))/s for j,o in enumerate(old)if j!=slot]
            f['conflict_09']+=min(cones)<.9;f['overlap_1']+=min(cones)<1
            f['contact_only']+=.9<=min(cones)<1
            f['near_gt']+=min(dist(p,o)/s for j,o in enumerate(old)if j!=slot)<=1
            f['center']+=dist(p,[0,s/2,0])/s<=1
            f['far_source']+=slot==max(range(n),key=lambda j:math.hypot(old[j][0],old[j][2]))
            f['unused_first']+=slot==next((j for j in range(n)if j not in seqmoves),0)
            f['highest']+=slot==max(range(n),key=lambda j:old[j][1])
            f['first_slot']+=slot==0
            f['repeat_slot']+=slot in seqmoves
            seqmoves.append(slot)
            seen[group,'board'][freeze(old)]+=1
            seen[group,'geometry'][(freeze(old),freeze(new))]+=1
            for text in a['notes']:
                obs=(freeze(old),text,v['decoration'],s)
                labels[group,obs].add((slot,tuple(p)))
                seen[group,'raw'][obs]+=1
                seen[group,'text'][text]+=1
            vals=[]
            for j,w in enumerate(old):
                before=freeze(z[0])[j]
                if w==list(before):vals.append(j)
            f['initial_position_still']+=slot in vals
        f['unique_sources_all_steps']+=len(set(seqmoves))==len(seqmoves)
    for (g,a),b in seen.items():groups[g][a]=dict(unique=len(b),rows=sum(b.values()),repeated=sum(n>1 for n in b.values()),maximum=max(b.values()))
    for (g,_),items in labels.items():by[g]['same_input_labels_conflict']+=len(items)>1
    return dict(counts=by,repeats=groups)
if __name__=='__main__':print(json.dumps(score(Path(sys.argv[1])),sort_keys=True,indent=1))
