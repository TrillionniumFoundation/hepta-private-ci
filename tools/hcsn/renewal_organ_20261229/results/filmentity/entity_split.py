"""Finite-observation upper bounds. No test split, official question types or
answer strings. Priors: uniform catalogue, or visible train question prefixes
weighted by counts, with the frozen manual prototype route as reference."""
from collections import Counter,defaultdict
from pathlib import Path
import sys,os,json,io,hashlib,zipfile,math
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from entity_alias import TABLE,BANK,digest,check
from structure_training import verify,unpack,TRAIN,program
PINS='5b053e990b45237d8d708092cc37d501d1a558f784666a81ee658b25d15abebe'
FORMS='41643e0114149558471051a779642554143ad2d6e2280b48e18e415c33b95642'
def aliases(root):
    names=root/'kb_entity_dict.txt';bank=root/'kb_entity.npz'
    check(digest(bank)==BANK and digest(names)==TABLE)
    table={int(i):term for i,term in (x.split('\t')for x in names.read_text().splitlines())}
    label={};witness={}
    with zipfile.ZipFile(bank)as z:
        def item(key):
            x=np.load(io.BytesIO(z.read(key)),allow_pickle=False,max_header_size=1024)
            check(x.dtype.str=='<f8'and x.ndim==2 and x.shape[1]==20)
            return x.tobytes()
        for path in z.namelist():
            b=item(path);d=hashlib.sha256(b).digest()
            if d in witness:check(item(witness[d])==b)
            else:witness[d]=path
            label[table[int(path[7:-4])]]=d
    check(len(label)==43234 and len(witness)==40799)
    return label
def top(c,k):
    return sum(n for _,n in c.most_common(k))
def ceiling(weight,classes):
    observed=defaultdict(Counter);with_path=defaultdict(Counter)
    by_s=defaultdict(Counter);by_z=defaultdict(Counter)
    for (name,p),n in weight.items():
        z=classes[name]
        observed[z][name,p]+=n;with_path[z,p][name]+=n
        by_s[name][p]+=n;by_z[z][p]+=n
    n=sum(weight.values())
    chosen=Counter();ambiguous=0;rest=0.
    for group in observed.values():
        count=Counter()
        for (name,p),v in group.items():count[name]+=v
        chosen['topic_only']+=top(count,1)
        chosen['topic_only_top10']+=top(count,10)
        chosen['joint_only']+=top(group,1)
        ambiguous+=len(count)>1
    for group in with_path.values():
        chosen['topic_given_manual_route']+=top(group,1)
        chosen['topic_given_manual_route_top10']+=top(group,10)
        denom=sum(group.values())
        rest+=sum(v*math.log2(denom/v)for v in group.values())
    chosen['path_only']=sum(top(g,1)for g in by_z.values())
    chosen['path_given_true_subject']=sum(top(g,1)for g in by_s.values())
    check(chosen['joint_only']<=min(chosen['path_only'],chosen['topic_only']))
    check(chosen['topic_only']<=chosen['topic_given_manual_route']<=n)
    check(chosen['path_only']<=chosen['path_given_true_subject']<=n)
    return dict(n=n,distinct_subjects=len(by_s),distinct_observations=len(observed),
                ambiguous_observations=ambiguous,distinct_subject_path_pairs=len(weight),
                subject_conditional_bits_with_route=rest/n,max_correct=dict(chosen))
def run(entity,source,pins_path,forms,routes):
    labels=aliases(entity)
    check(digest(pins_path)==PINS and digest(forms)==FORMS)
    pins=json.loads(pins_path.read_bytes())
    routed=dict(zip(forms.read_text().splitlines(),program(routes),strict=True))
    train=Counter();stats={}
    for h,n in enumerate(TRAIN,1):
        per_hop=Counter()
        for row in verify(source,pins,f'{h}-hop/vanilla/qa_train.txt').splitlines():
            split=row.index(b'\t')
            name,t=unpack(row[:split].decode('utf8'))
            check(name in labels)
            per_hop[name,routed[t]]+=1
        check(sum(per_hop.values())==n)
        stats[str(h)]=ceiling(per_hop,labels)
        train.update(per_hop)
    stats['all']=ceiling(train,labels)
    # Additional finite reference: all catalogue items and all path strings
    # paired independently, with no restriction to nonempty graph answers.
    m=len(set(routed.values()));a=len(set(labels.values()));b=len(labels)
    uniform=dict(n=b*m,subjects=b,paths=m,distinct_signals=a,
          correct_subject_oracle_path=a*m,correct_path_from_subject_audio=b,
          correct_joint_from_subject_audio=a)
    return dict(program=digest(Path(__file__)),train_rules=digest(Path(__file__).with_name('structure_training.py')),
                alias_rules=digest(Path(__file__).with_name('entity_alias.py')),
                prior='visible train sample frequency only; no utterance audio, question type or answer labels',
                train=stats,uniform_product=uniform)
if __name__=='__main__':
    os.umask(0o077);check(len(sys.argv)==6)
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
