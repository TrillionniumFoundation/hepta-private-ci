"""Post-hoc information limits. No editing, threshold selection or model output."""
from signals import *
import re,unicodedata
def words(s):
    t=''.join(w for w in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(w))
    return re.findall(r'[^\W_]+',t)
def cues():
    out=defaultdict(list)
    for line in (D.parent/'fact_path/cues.txt').read_text().splitlines():
        if not line:continue
        v,a,b=line.split('|')
        for text,level in [(a,3),(b,1)]:
            for term in text.split(','):
                if not term:continue
                p=words(term)
                out[int(v[1:])].append((p,level+int(len(p)>1)))
    return out
def pulses(vocab,rules,question):
    t=words(question)
    hit=[]
    for r in rules:
        seen={}
        for seq,w in vocab[r]:
            for k in range(len(t)+1-len(seq)):
                if seq==t[k:k+len(seq)]:seen[k]=max(seen.get(k,0),w)
        hit.append(seen)
    # Only class cues, their order and co-occurrence. No raw strings, token offsets, identities or lengths retained.
    out=[]
    for i,d in enumerate(hit):
        left=min(d,default=10**6)
        h=max(d.values(),default=0)
        flags=[h>=1,h>=2,h>=3,h>=4,len(d)>1,
            any(set(d)&set(g) for j,g in enumerate(hit) if i!=j),
            bool(d and i and hit[i-1] and min(hit[i-1])>left),
            bool(d and i and hit[i-1] and min(hit[i-1])<left),
            bool(d and i+1<len(hit) and hit[i+1] and min(hit[i+1])>left),
            bool(d and i+1<len(hit) and hit[i+1] and min(hit[i+1])<left)]
        out.append(sum(int(z)<<j for j,z in enumerate(flags)))
    return tuple(out)
def inspect(z,truth,mask):
    cells=defaultdict(lambda:[0,0])
    for k,y,t in zip(z,truth,mask,strict=True):
        if t:cells[k][int(y>0)]+=1
    return dict(n=sum(sum(v) for v in cells.values()),classes=len(cells),mixed=sum(b*g>0 for b,g in cells.values()),
        floor=sum(min(b,g) for b,g in cells.values()),silent_protected_loss=sum(g for b,g in cells.values() if b),
        emission_protected_loss=sum(b for b,g in cells.values() if g))
def verify(root,tag):
    z,rows,n=public(root,tag)
    gold=feedback(root,tag,rows)
    preds=js(root/'mq_world_blind'/(tag+'_answers.json'))
    questions=js(root/'mq_world_input'/(tag+'_questions.json'))
    obs=[(support(c,'bound'),q) for c,q in zip(preds,questions,strict=True) if c['bound'][0]['agree']]
    vocab=cues()
    hints=[pulses(vocab,rs,q) for rs,q in obs]
    # Analyze equality classes only, never use a sequence as a behavioral key.
    old=[(a,w) for a,w,h in z]
    conflict=defaultdict(set)
    for label,y in zip(old,gold):conflict[label].add(int(y))
    result={}
    for part,mask in [('all',[True]*len(z)),('structural_conflict',[len(conflict[k])==2 for k in old]),
                      ('old_witness',[a==1483 for a,w,h in z])]:
        result[part]=dict(old=inspect(old,gold,mask),history=inspect(z,gold,mask),
                  history_cues=inspect(list(zip(z,hints)),gold,mask),
                  history_exact_relation_order=inspect([(x,r) for x,(r,q) in zip(z,obs)],gold,mask),
                  history_exact_relation_order_cues=inspect([(x,r,c) for x,(r,q),c in zip(z,obs,hints)],gold,mask))
    return result
if __name__=='__main__':
    assert (D/'TRANSFER.json').is_file()
    root=Path(sys.argv[1]).resolve()
    print(pack(dict(cue_file=sha((D.parent/'fact_path/cues.txt').read_bytes()),
         reports={t:verify(root,t) for t in ('dev','new')})).decode())
