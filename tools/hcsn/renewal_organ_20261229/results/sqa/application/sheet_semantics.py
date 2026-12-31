"""Training-only scoring. Separate from the input-only consumers."""
import argparse,hashlib,json,sys
from collections import Counter,defaultdict
from pathlib import Path
import importlib.util
def need(v):
    if not v:raise ValueError('training review')
def main(scorer,data,parent,child):
    z=Path(scorer).resolve()
    need(hashlib.sha256(z.read_bytes()).hexdigest()=='db0816028fc0205e52572244b057f459186534a8570c6d67608b6001d96350e3')
    spec=importlib.util.spec_from_file_location('isolated_review',z)
    mod=importlib.util.module_from_spec(spec)
    sys.modules['isolated_review']=mod;spec.loader.exec_module(mod)
    h={'initial':'b5af053383f648af99b6ba5194eedd4fcca514e5ae41c9c8bdfb36f3881c6fcc','g6':'650853a853472114838d4c3eb182a10d503e86e898868a5724b342f50c9b479e'}
    names=dict(initial=parent,g6=child)
    panel=dict(split='train',data=data,arms=names,sha256=h)
    score=mod.score(data,[panel],dict(initial='initial',final='g6',generations=['initial','g6']))
    episodes=mod.read_data(data,'train')
    preds=[mod.read_arm(episodes,Path(p).read_bytes(),h[k])[0]for k,p in names.items()]
    groups=defaultdict(lambda:[0]*4)
    total=0
    for d,x,y,(tab,_)in zip(episodes,*preds,mod.lines((Path(data)/'input.jsonl').read_bytes())):
        def shown(cells):
            return Counter(tab[a+1][b]for a,b in cells)
        last=0
        for k,(p,q,reference)in enumerate(zip(x,y,d.reference)):
            now=2*int(q==reference)+int(p==reference)
            def add(b):groups[b][now]+=1
            if p!=q:
                total+=1;add('changed')
                if not p:add('blank_to_selection')
                if not q:add('selection_to_blank')
                if shown(p)==shown(q):add('changed_equal_value_multiset')
                if {a for a,b in p}=={a for a,b in q}:add('same_rows_changed_coords')
                if {b for a,b in p}=={b for a,b in q}:add('same_columns_changed_coords')
                if k:
                    add('previous_'+('both_wrong','initial_only','child_only','both_correct')[last])
                else:add('first')
            else:add('unchanged')
            for n,s in [('initial',p),('g6',q)]:
                if not s:add(n+'_abstain')
                elif s!=reference and shown(s)==shown(reference):add(n+'_wrong_same_value_multiset')
                elif all(tab[i+1][j]==''for i,j in s):add(n+'_all_selected_blank_text')
            last=now
    expected=score['panels']['train']['pairs']['g6/initial']
    need(total==expected['output']['changed_turns']==501)
    need(groups['changed'][1:]==[27,161,0])
    return score,dict(scope='training only, post hoc',order=['both_wrong','loss','gain','both_exact'],groups=dict(groups))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('scorer');p.add_argument('data');p.add_argument('parent');p.add_argument('child')
    p.add_argument('--detail',action='store_true')
    a=p.parse_args();score,detail=main(a.scorer,a.data,a.parent,a.child)
    print(json.dumps(detail if a.detail else score,ensure_ascii=False,separators=(',',':')))
