"""Table-grounded spans. Fixed English lexicon, no per-question rules."""
from collections import defaultdict,Counter
from functools import lru_cache
import re,unicodedata,math
from rq_control import LEX
from sheet_split import check
BLOCK=set(('a an the of and or in on at as after under with it for into to from by was were is are be has had have that than which who what why how when where when there if no not all me name give show list show get did does do many more less above total number where same between only over before below each you these this unknown other his he she its between year one first type time any both represented played next last for during row team count country').split())|set(LEX)
NOISE=set('the a an of who what where when how which to me did was is are on in while and give show please were for that one'.split())
SYN=[
 ('who','name person player playername athlete driver winner artist singer candidate director author'),
 ('where','location venue place site city country region field'),
 ('when','date year time released season start day'),
 ('date','year day'),
 ('team','club franchise'),
 ('country','nation nationality'),
 ('state','province region'),
 ('score','result point points'),
 ('number','no num'),
 ('win','winner victory'),
 ('lose','loss loser'),
 ('name','title'),
 ('rank','place position pos'),
 ('round','rd week'),
 ('played','game match'),
 ('average','avg'),
 ('division','league'),
 ('population','people inhabitants'),
 ('place','position rank location'),
 ('percentage','percent'),
 ('club','team'),
 ('school','university college'),
 ('year','season date')
]
ALIAS=defaultdict(set)
for w,g in SYN:ALIAS[w].update(g.split())
@lru_cache(4096)
def stem(w):
    if len(w)>4 and w.endswith('ies'):return w[:-3]+'y'
    if len(w)>3 and w.endswith('s')and not w.endswith(('ss','us','is')):return w[:-1]
    return w
def words(t):
    t=unicodedata.normalize('NFKC',str(t)).casefold()
    return tuple(re.findall(r'[^\W_]+',t))
def span_text(z):
    return ''.join(z)
def columns(table):
    headers=table['header'];types=table['types'];rows=table['rows']
    check(1<=len(headers)<=128 and len(types)==len(headers)and all(len(x)==len(types)for x in rows),'schema')
    check(set(types)<={'real','text'}and len(rows)<=5000,'data')
    hh=list(map(words,headers));bb=[set(map(stem,h))-NOISE for h in hh]
    values=defaultdict(dict)
    for row in rows:
        for j,x in enumerate(row):
            h=span_text(words(x))
            if not h or len(h)>180:continue
            rec=values[h].setdefault(j,{})
            rec.setdefault(str(x).lower(),x)
    return hh,bb,types,values
def locate(w,hh,bb):
    k=len(w)
    full=defaultdict(list);align=[[]for _ in hh]
    heads=defaultdict(list)
    for j,h in enumerate(hh):
        if h:heads[span_text(h)].append(j)
    for i,x in enumerate(w):
        u=stem(x)
        for j,h in enumerate(bb):
            if u in h:
                align[j].append((i,i+1,30+int(25/max(1,len(h)))))
            elif ALIAS.get(x,set())&h:
                align[j].append((i,i+1,17 if x in ('who','where','when')else 23))
        phrase=''
        for b in range(i,min(k,i+10)):
            phrase+=w[b]
            for j in heads.get(phrase,()):
                score=90+min(10,3*(b-i))
                if i==b and x in NOISE:score=15
                full[i,b+1].append(j)
                align[j].append((i,b+1,score))
    return full,align
def compact(w,values,full):
    spans=[]
    for i in range(len(w)):
        s=''
        for b in range(i,min(i+18,len(w))):
            s+=w[b]
            if len(s)>180:break
            if s not in values:continue
            if b==i and (s in BLOCK or len(s)==1 and not s.isdigit()):continue
            if (i,b+1)in full and not s.isdigit():continue
            if any(a<=i and b<z for a,z in full):continue
            spans.append((i,b+1,s))
    used=set();out=[]
    for i,b,s in sorted(spans,key=lambda r:(r[0]-r[1],-len(r[2]),r[0])):
        if used.intersection(range(i,b)):continue
        used.update(range(i,b));out.append((i,b,s))
    return sorted(out),used
def panel(w,spans):
    events=[];positions=[];tokens=[]
    at={i:b for i,b,s in spans}
    i=0
    while i<len(w):
        if i in at:
            positions.append(len(events));events.append(15);tokens.append(i);i=at[i];continue
        events.append(LEX.get(w[i],0));tokens.append(i);i+=1
    return events,positions,tokens
def near(a,b,i,j,global_mode):
    if global_mode:return 8
    if b<=i:return max(-8,35-7*(i-b))
    if j<=a:return max(-8,16-6*(a-j))
    return -50
def rank(w,hh,bb,types,values,align,spans,used,global_mode):
    # Selection and condition slots use disjoint indices.
    clean=lambda a,b:all(n not in used for n in range(a,b))
    filt=[[(a,b,p)for a,b,p in xs if clean(a,b)]for xs in align]
    bins=[];risk=Counter()
    for i,b,s in spans:
        options=[]
        for j,vals in values[s].items():
            a=max([0]+[power+near(lo,hi,i,b,global_mode)for lo,hi,power in filt[j]])
            if len(vals)>1:risk['value_alias']+=1
            for v in vals.values():
                q=48+a+min(24,4*(b-i-1))+min(16,len(s))
                options.append((q,j,v))
        opts=sorted(options,key=lambda x:(-x[0],x[1],str(x[2])))
        if len(opts)>1 and opts[0][0]-opts[1][0]<12:risk['condition_tie']+=1
        bins.append(opts)
    cols=[];used_col=set()
    for idx,opts in sorted(enumerate(bins),key=lambda x:-x[1][0][0]):
        choices=[(p,j,v)for p,j,v in opts if j not in used_col]
        if not choices:
            risk['repeat_column']+=1;continue
        p,j,v=choices[0];used_col.add(j);cols.append((idx,j,v,p))
    pos=[]
    for j,xs in enumerate(filt):
        if j in used_col:continue
        scores=[]
        for a,b,p in xs:
            bias=0 if global_mode else (14-min(17,a))
            scores.append(p+bias)
        cov=len(bb[j]&set(map(stem,w)))
        if cov:scores.append(17+int(35*cov/max(1,len(bb[j]))))
        pos.append((max([0]+scores),j))
    if not pos:
        risk['all_used']+=1
        if not cols:return [],[],risk
        idx,j,v,p=cols.pop()
        pos.append((0,j))
    return sorted(pos,key=lambda e:(-e[0],e[1])),sorted(cols),risk
def prepared(table,q):
    hh,bb,ty,vals=table;w=words(q)
    check(0<len(w)<=512,'text')
    full,align=locate(w,hh,bb)
    spans,used=compact(w,vals,full)
    events,positions,tokens=panel(w,spans)
    def policy(flat):return rank(w,hh,bb,ty,vals,align,spans,used,flat)
    return w,ty,events,positions,tokens,policy(False),policy(True)
def compile_query(data,profile,mode,head):
    w,types,events,positions,tokens,primary,flat=data
    sel,conds,risk=flat if profile=='flat'else primary
    if not sel:return None,['no_column']
    risk=set(risk)
    agg,op=head.run(events,mode)
    agg[0]=1
    kind=max(range(6),key=agg.__getitem__)
    if profile=='literal':kind=0;op={}
    output=[]
    for idx,col,val,_ in conds:
        v=op.get(positions[idx],0)
        if v and types[col]!='real':
            risk.add('text_order');v=0
        output.append([col,v,val])
    if not output:risk.add('no_condition')
    if len(output)>4:risk.add('long')
    if any(z in w for z in ('except','not','either','nor','between','or','without')):risk.add('unsupported')
    if kind in (1,2,4,5):
        eligible=[(p,j)for p,j in sel if types[j]=='real']
        if not eligible or eligible[0][0]+34<sel[0][0]:
            risk.add('aggregate_type');kind=0
        else:sel=eligible
    val,j=sel[0]
    if val<80:risk.add('weak_selection')
    if len(sel)>1 and val-sel[1][0]<18:risk.add('selection_tie')
    return [j,kind,sorted(output)],sorted(risk)
