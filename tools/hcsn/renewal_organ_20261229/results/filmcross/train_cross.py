"""Training-only feasibility check for a recombination experiment. This
design never opens dev/test, qtypes or target columns. It reports counts
and a candidate-selection commitment but no individual example."""
import sys,os,hashlib,json
from pathlib import Path
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from structure_training import checked,program,need,unpack,verify,sha,TRAIN
TR='618b143fcc651426bab082fd783d2bf8320b5d8067c60fe20c1d6987253485f0'
FORM='41643e0114149558471051a779642554143ad2d6e2280b48e18e415c33b95642'
PIN='5b053e990b45237d8d708092cc37d501d1a558f784666a81ee658b25d15abebe'
DICT='9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661'
def stage(source,training,forms,schedule,dictionary,anchors):
    pins=json.loads(checked(anchors,PIN))
    classes=dict(zip(checked(forms,FORM).decode().splitlines(),program(schedule),strict=True))
    rows=checked(training,TR).splitlines();need(len(rows)==288)
    known=defaultdict(set);templates=defaultdict(set)
    catalog={row.partition('\t')[2] for row in checked(dictionary,DICT).decode().splitlines()}
    need(len(catalog)==43234)
    for raw in rows:
        topic,template=unpack(json.loads(raw))
        known[topic].add(classes[template]);templates[template].add(topic)
    # Reject even distinct words for a topic if the same associated path
    # appears in the 288 previous training rows. Require a different topic
    # witnessing the exact desired template among those rows.
    candidates=defaultdict(lambda:defaultdict(list));coverage={};alltrain=set()
    for h,n in enumerate(TRAIN,1):
        data=verify(source,pins,f'{h}-hop/vanilla/qa_train.txt')
        seen=set();unique_missing=set();missing=0;good=0;total=0
        for i,row in enumerate(data.splitlines()):
            pos=row.index(b'\t');need(pos>0)
            topic,t=unpack(row[:pos].decode('utf8'));path=classes[t];total+=1
            seen.add(topic);alltrain.add(topic)
            if topic not in catalog:
                unique_missing.add(topic);missing+=1;continue
            if topic not in known or path in known[topic] or not (templates.get(t,set())-{topic}):continue
            key=hashlib.sha256(b'MetaQA-train-cross-v1\0'+f'{h}:{i}'.encode()).digest()
            candidates[h][topic].append((key,i,path));good+=1
        need(total==n)
        coverage[h]=dict(n=n,unique_topics=len(seen),rows_without_exact_catalog_entry=missing,
                         distinct_missing=len(unique_missing),eligible_rows=good,
                         eligible_distinct_topics=len(candidates[h]))
    # Maximum one title per probe, at most 32 topics for each hop. Bipartite
    # augmenting paths, in fixed order, fit the largest balanced subpanel.
    def assign(size):
        selected={}
        def reserve(slot,used):
            h=slot[0]
            subjects=sorted(candidates[h],key=lambda topic:min(candidates[h][topic])[0])
            for t in subjects:
                if t in used:continue
                used.add(t)
                if t not in selected or reserve(selected[t],used):
                    selected[t]=slot;return True
            return False
        for i in range(size):
            for h in (1,2,3):
                if not reserve((h,i),set()):return
        return selected
    for size in range(32,-1,-1):
        match=assign(size)
        if match is not None:break
    picked=sorted((min(candidates[h][t])[0],h,min(candidates[h][t])[1])for t,(h,_)in match.items())
    need(len(picked)==3*size and len({(h,i)for _,h,i in picked})==3*size)
    identity=sha(b''.join(f'{h}:{i}\n'.encode()for _,h,i in picked))
    return dict(protocol='train_cross_preparation_only',program=sha(Path(__file__).read_bytes()),
        bank_topics=len(known),bank_templates=len(templates),coverage=coverage,training_unique_topics=len(alltrain),
        training_topics_missing_from_catalogue=len(alltrain-catalog),balanced_per_hop=size,
        proposed_rows=len(picked),selection_sha256=identity)
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==7)
    print(json.dumps(stage(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
