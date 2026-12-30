"""Recompute every finite resource curve using only anonymous counting certificates."""
from pathlib import Path
from collections import Counter
import json,sys,hashlib
from math import prod
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import mq_prefix_test

def verify(ok):
    if not ok:raise ValueError('certificate mismatch')

def forest(hist):
    # Independent preorder skip/take DP, not recursive subtree convolution.
    flat=[];depth=Counter();roots=0;ends=0
    def emit(t,h):
        nonlocal ends
        weight,children=t
        verify(weight>=0 and (weight>0 or children))
        if weight:
            depth[str(h)]+=weight
            ends+=1
        i=len(flat);flat.append(None)
        for ch in children:emit(ch,h+1)
        flat[i]=(weight,len(flat))
    for shape,n in hist:
        verify(n>0);roots+=n
        for _ in range(n):emit(shape,0)
    size=len(flat)
    D=[[0]*(size+1) for _ in range(size+1)]
    for i in reversed(range(size)):
        w,skip=flat[i]
        for b in range(1,size+1):
            D[i][b]=max(D[skip][b],w+D[i+1][b-1])
    return D[0],dict(depth),ends,roots

def blocks(hist):
    size=Counter();need=Counter();choices=[0]
    for row,count in hist:
        verify(count>0 and len(row) in (1,3) and min(row)>=0)
        if len(row)==1:
            a,=row
            value=[0,a];need['1']+=a*count
        else:
            a,b,w=row
            verify(a<=b and w>0)
            value=[0,b,a+b+w];need['1']+=(a+b)*count;need['2']+=w*count
        size[str(len(value)-1)]+=count
        for _ in range(count):
            old=choices
            choices=[max(old[j-k]+x for k,x in enumerate(value) if 0<=j-k<len(old))
                     for j in range(len(old)+len(value)-1)]
    return choices,dict(size),dict(need)

def audit():
    raw=(root/'mq_bound_receipt.json').read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    verify(digest=='350a94a45cf3d48a2a4c0d545e9c8ac82aff9aa6424ddd725b90dd9a5f0b78e3')
    a=json.loads(raw);p=a['proof']
    verify(hashlib.sha256(json.dumps(p,sort_keys=True,separators=(',',':')).encode()).hexdigest()
           ==a['before_grade_sha256'])
    parser=p['parse']['parser']
    verify(parser['unique']+parser['tie']+parser['no_source']==7200)
    for q in p['parse']['tie_disposition'].values():
        verify(q['same_known']+q['distinct_known']+q['unknown']==parser['tie'])
        verify(q['distinct_known']<=q['any_known_conflict']<=q['distinct_known']+q['unknown'])
    out={};entries=0
    for name,n in [('english',7200),('structured',2400),('combined',9600)]:
        item=p[name];out[name]={}
        for tag in ('old','new'):
            s=item[tag];b=s['worst'];minimum=s['consistent_minimum']
            c,depth,leaves,k=forest(s['anonymous_forest'])
            verify(c==b['known_budget_curve'] and depth==s['suffix_counts'])
            entries+=len(c)
            verify(sum((1+int(i))*v for i,v in depth.items())==s['remaining_per_occurrence'])
            verify(c[-1]==s['gaps']==s['parsed']-s['fixed'])
            verify(c[0]==0 and all(x<=y for x,y in zip(c,c[1:])))
            verify(len(c)-1==b['prefixes']==b['context_bound'] and b['curve_exact'])
            verify(k==b['first_keys']==minimum['lower']==sum(minimum['direct'].values()))
            verify(minimum['existential_tight'] and minimum['direct'].get('0',0)==minimum['reuse_last_key'])
            verify(leaves==b['distinct_ends']==s['contexts'])
            count=prod(p['fresh_budget_base']-len(c)+1+leaves-j for j in range(leaves))
            verify((count-1).bit_length()==b['answer_bits_lower'])
            out[name][tag]=dict(mandatory_refusals=n-s['fixed'],all_traversable_min=k,
                all_guaranteed=len(c)-1,gain=[c[min(i,len(c)-1)] for i in (1,10,50,100,200,400)])
            if name!='combined':
                t=a['endpoint_scores'][name+'/'+tag]
                verify(t['known_correct']+t['known_wrong']==s['fixed'])
                verify(t['known_correct']==t['three_actions']['full'])
                verify(t['completion_upper']==t['known_correct']+s['gaps']-t['forced_conflict_lower'])
                verify(0<=t['mixed_classes']<=t['forced_conflict_lower']<=t['mixed_rows']<=s['gaps'])
                out[name][tag]['endpoint_upper']=t['completion_upper']
        gain=item['expansion'];cost=gain['subset_optimum'];curve,sizes,need=blocks(gain['anonymous_blocks'])
        verify(curve==cost['coverage'] and sizes==cost['component_sizes'] and need==gain['requirements_by_size'])
        verify(len(curve)-1==cost['support']<=gain['all_trace_support'])
        verify(curve[-1]==gain['newly_complete']==item['new']['fixed']-item['old']['fixed'])
        entries+=len(curve)
        out[name]['archived_gain']=dict(total=curve[-1],complete_keys=cost['support'],
            all_keys=gain['all_trace_support'],gain=[curve[i] for i in (1,10,20,30,40,50,55)])
    for key in ('old','new'):
        for field in ('fixed','parsed','gaps','remaining_per_occurrence'):
            verify(p['combined'][key][field]==p['english'][key][field]+p['structured'][key][field])
    return dict(input_receipt=digest,checked_budget_points=entries,summary=out,independent=mq_prefix_test.main())

if __name__=='__main__':
    print(json.dumps(audit(),separators=(',',':'),sort_keys=True))
