"""Construct a table tree and relational operators from typed roles."""
from collections import Counter,defaultdict
from rq_slots import words
from r4q_ir import expr,clause,plan,validate,Outside
from r4q_lex import delta,positions,relationship,VALUE_PREFIX,BOUND,GENERIC,ENTITY,LIMIT_WORDS,root
from r2q_rank import locate_slots
from sheet_split import check
EXTREME={
  1:set('largest most highest oldest latest greatest best biggest maximum max heaviest longest newest fastest tallest richest farthest'.split()),
  2:set('smallest least lowest youngest earliest fewest minimum min lightest shortest slowest worst cheapest'.split()),
  4:set('summation sum combined total'.split()),5:set('average mean avg'.split())
}
NUMBERS={x:i for i,x in enumerate('zero one two three four five six seven eight nine ten eleven twelve'.split())}
TERMS={'age','year','number','name','day','salary','title','amount','count','score','price','date'}
def first(items,fallback=1000):return min(items,default=fallback)
def cue(xs):return sorted(set(xs))
def best(scores,keys):
    return min(keys,key=lambda j:(-scores[j],j),default=None)
class Solver:
    def __init__(self,frame,field,head,mode='clock'):
        self.x=x=frame;self.f=field;self.g=g=x.graph;self.head=head;self.mode=mode
        self.w=w=x.w;self.r=r=x.r
        self.loc=locate_slots(x.data,head.bank,mode)
        self.agg,self.ops=head.run(self.loc[2],mode)
        self.cnt=bool(x.count)and self.agg[3]>0
        self.nt=len(w);self.ask=field.ask
        self.nearby={j:[(s,e,k)for s,e,k in x.column[j]if not set(range(s,e))&x.inside]for j in g.cs}
        self.ext=[(i,v)for i,key in enumerate(w)for v,labels in EXTREME.items()if key in labels and i not in x.inside]
        self.quantity=bool(self.ext)or self.cnt
        self.start=first(i for i,y in enumerate(w)if y in BOUND and i>0)
        self.columns={};self.names=defaultdict(list)
        for j in g.cs:
            for i,e,t in self.nearby[j]:
                if t=='named':self.names[i].append(j)
        self.entities={j for j in g.cs if 'entity'in g.facts[j]}
        self.explicit=x.explicit
        self.first_table=first(x.edge[i]for i in self.explicit)
        self.tables=Counter()
        for i in g.ts:
            role=max((v for s,e,v in x.table[i]),key=lambda v:{'named':3,'alias':2,'fuzzy':1}[v],default=None)
            self.tables[i]=self.ask('table',[role,'explicit_table'if i in self.explicit else None,
                'first'if x.edge[i]==self.first_table<1000 else None])
        self.order_hint=x.order[0]if x.order else self.nt+1
        self.relative=self.relation()
        self.filters,self.having=self.conditions()
        self.filtered={k for a,k,op,v in self.filters}
    def relation(self):
        w=self.w;x=self.x
        # Extreme applied to a count of another entity.
        many=any(w[i]in ('most','fewest','least')and(i==0 or w[i-1]!='at')for i,z in self.ext)
        count_ranking=self.cnt and any(v in (1,2)and not(i and w[i-1]=='at')for i,v in self.ext)
        return many or count_ranking
    def proximity(self,j,pos):
        t=self.g.owner[j]
        active=self.x.table[t]
        return min([min(abs(pos-s),abs(pos-e))for s,e,k in active if k=='named']or [100])
    def conditions(self):
        g=self.g;x=self.x;w=self.w
        pools={s:(e,choices,mark)for s,(e,choices,mark)in x.ground.items()}
        for i,key in enumerate(w):
            if i not in x.inside and key.isdigit()and i and w[i-1]not in LIMIT_WORDS and len(key)<=9:
                if set(w[max(i-4,0):i])&VALUE_PREFIX:pools[i]=(i+1,[],None)
        for i,key in enumerate(w):
            if key in NUMBERS and i and w[i-1]in ('least','most','than','above','over','under','below'):
                pools[i]=(i+1,[],None)
        outs=[];having=[]
        for s,(e,choices,mark)in sorted(pools.items()):
            key=w[s];num=e==s+1 and key.isdigit()and len(key)<=9
            prev=w[max(0,s-6):s];rel=relationship(w,s,self.head,self.mode)
            if key in NUMBERS:num=True;key=str(NUMBERS[key])
            if num and int(key)<=100:
                noun=s+1<len(w)and (w[s+1].endswith('s')or any(s+1==self.x.edge[i]for i in self.explicit))
                linking=bool(set(prev)&{'had','have','having','has','with','there','more','least','less','fewer'})
                quantity=bool(set(prev)&{'age','salary','year','length','cost','size','time','price','rank','score','rating','weight','height','speed'})
                if (noun or linking and rel!=2)and not quantity and (rel!=2 or linking):
                    having.append(clause(0,rel,int(key),3))
                    continue
            if num and not choices and not set(prev)&VALUE_PREFIX:continue
            cand={};spell={}
            for score,j,v,seq in choices:
                if j in g.owner and (j not in cand or cand[j]<score):
                    cand[j]=score;spell[j]=v
            if num and set(prev)&VALUE_PREFIX:
                for j in g.cs:
                    if g.ty[j]in ('number','time')and self.nearby[j]and j not in cand:
                        cand[j]=40;spell[j]=int(key)
            scores={}
            for j,basic in cand.items():
                t=g.owner[j]
                dist=first(abs(s-end)for k,end,name in self.nearby[j]if end<=s)
                opposite=first(k-e for k,end,name in self.nearby[j]if k>=e)
                close=dist<=4 or opposite<=2
                f=list(g.facts[j])
                if t in self.explicit:f.append('explicit_table')
                if self.proximity(j,s)<4:f.append('qualified')
                if basic>45:f.append('literal')
                if close:f.append('near')
                if dist<=1:f.append('attached')
                if any(tag=='named'and 0<=s-end<6 for k,end,tag in self.nearby[j]):f.append('named')
                if dist<opposite:f.append('before')
                if rel!=2 and g.ty[j]=='number':f.append('quantifier')
                if 'id'in g.facts[j]and 'id'in prev:f.append('asked_id')
                if 'id'in g.facts[j]and num and not close:f.append('incompatible')
                if num and g.ty[j]=='text'and rel!=2:f.append('cold')
                if num and 1000<=int(key)<=2500 and set(g.cc[j][0])&{'year','date','season'}:f.append('attached')
                scores[j]=self.ask('predicate',f)+min(24,max(0,(basic-48)//4))
            j=best(scores,scores)
            if j is None:continue
            if num and scores[j]<45:continue
            if not num and e==s+1 and key in {'name','id','number','year','title','total','new','first','last','other','any','have','yes','no','a','one','by'}and not set(prev)&VALUE_PREFIX:continue
            if not num and any(u in ('older','younger','after','before')for u in prev)and s>0 and w[s-1]not in ('after','before'):rel=2
            if not num and g.ty[j]=='text'and rel in (3,4)and not set(prev)&{'after','before','over','under'}:rel=2
            if g.ty[j]=='number'and num:spell[j]=int(key)
            try:choice=clause(j,rel,spell[j])
            except Outside:continue
            if choice in outs:continue
            outs.append(choice)
            self.tables[g.owner[j]]+=self.ask('table',['literal'])
        return outs[:4],having[:2]
    def column(self,j,channel='select',at=None):
        x=self.x;g=self.g;t=g.owner[j]
        f=list(g.facts[j]);entries=self.nearby[j];scores=[]
        if t in self.explicit:f.append('explicit_table')
        elif x.table[t]:f.append('implicit_table')
        if j in self.filtered:f.append('filtered')
        if 'id'in g.facts[j]and ('id'in self.r or 'identifier'in self.r):f.append('asked_id')
        if not entries:
            if j in self.entities and {'who','whose','name'}&set(self.w):f.append('subject')
            else:f.append('cold')
            return self.ask(channel,f),1000,1000
        for s,e,kind in entries:
            z=f+[kind,delta(self.head.bank,self.w,s,self.mode)]
            if s<self.start:z.append('projection')
            if s<5:z.append('first')
            if s>=self.order_hint:z.append('ordered')
            if self.proximity(j,s)<=3:z.append('near')
            if self.proximity(j,s)<=1:z.append('attached')
            if x.group and any(0<s-k<=4 for k in x.group):z.append('grouped')
            if at is not None:
                d=min(abs(s-at),abs(e-at))
                if d<=2:z.append('near')
                if 0<=s-at<=3:z.append('attached')
            if kind=='named'and e-s>=2:z.append('direct')
            power=self.ask(channel,z)
            if at is not None:power-=min(36,4*abs(s-at))
            elif channel=='select':power-=min(22,s)
            scores.append((power,s,e))
        return max(scores,key=lambda x:(x[0],-x[1]))
    def pick(self,channel,key=None,numeric=False,subset=None):
        g=self.g
        options=[j for j in g.cs if (not numeric or g.ty[j]=='number')and (subset is None or j in subset)]
        if not options:return 0
        scores={j:self.column(j,channel,key)[0]for j in options}
        return best(scores,options)
    def candidates(self):
        g=self.g;w=self.w;x=self.x
        self.columns={j:self.column(j)for j in g.cs}
        choices=sorted(g.cs,key=lambda j:(-self.columns[j][0],self.columns[j][1],j))
        if not choices:return []
        projected=[];used=set()
        for j in choices:
            v,s,e=self.columns[j]
            if projected and (v<34 or s>=self.order_hint or s>=1000 or s>=self.start and 'and'not in w[max(0,s-2):s]):continue
            if projected and (set(range(s,e))&used or j in self.filtered):continue
            if projected and not any(s==i and k=='named'for i,h,k in self.nearby[j]):continue
            if projected and not ('and'in w or ','in x.text or self.x.group):continue
            if projected and abs(s-projected[0][0])>12:continue
            if 'id'in g.facts[j]and projected and 'id'not in self.r:continue
            projected.append((s,j));used.update(range(s,e))
            if len(projected)==4:break
        return [j for s,j in sorted(projected)]

    def tie(self,selected,root,t,linked):
        x=self.x;g=self.g
        if t in selected:return ()
        choices=[]
        for s in sorted(selected):
            for steps in g.paths(s,t):
                if any(g.owner[b]in selected for a,b in steps):continue
                if len(selected)+len(steps)>4:continue
                signals=[]
                for a,b in steps:
                    u,v=g.owner[a],g.owner[b]
                    signals.append('hop')
                    if b in g.primary or a in g.primary:signals.append('foreign')
                    if v in x.explicit:signals.append('explicit_table')
                    if g.ty[b]!=g.ty[a]:signals.append('cold')
                    if len(g.arcs[v])>=2:signals.append('junction')
                    if self.nearby[a]or self.nearby[b]:signals.append('near')
                if len(steps)==1:signals.append('direct')
                val=self.ask('route',signals)if linked else -len(steps)
                choices.append((-val,steps))
        return min(choices)[1]if choices else ()
    def tree(self,essential,linked=True):
        g=self.g;x=self.x
        root=best(self.tables,essential or self.explicit or g.ts)
        if root is None:return [],[]
        selected={root};edges=[]
        optional=set(self.explicit)-essential
        for target in sorted(essential|optional,key=lambda t:(t not in essential,-self.tables[t],t)):
            if target in selected:continue
            if target in optional:
                # Avoid counting an incidental table-name fragment twice.
                if any(set(g.tnames[target][0])<set(g.tnames[j][0])for j in selected):continue
                if len(g.tnames[target][0])==1 and set(g.tnames[target][0])<=GENERIC:continue
                if target not in self.explicit:continue
                if self.tables[target]<44:continue
            route=self.tie(selected,root,target,linked)
            if target in optional and len(route)>2:continue
            for a,b in route:
                selected.add(g.owner[b]);edges.append([a,b])
        return selected,edges
    def group_column(self,at,fields):
        g=self.g;x=self.x
        hits=[t for t in self.explicit if at<=x.edge[t]<=at+4]
        ids=[j for j in fields if not hits or g.owner[j]in hits]
        if hits:
            t=min(hits,key=lambda i:x.edge[i])
            fresh={c for c in g.db.ids[t]if any(i>=at and i<=at+4 and kind=='named'for i,e,kind in self.nearby[c])}
            if fresh:return self.pick('group',at,subset=fresh)
            primary=[c for c in g.db.ids[t]if c in g.primary]
            if primary:return primary[0]
        if ids and not self.x.group:
            t=g.owner[ids[0]]
            keys=[c for c in g.db.ids[t]if c in g.primary]
            if len(self.explicit)>1 and keys and 'entity'in g.facts[ids[0]]:return keys[0]
            return ids[0]
        return self.pick('group',at)
    def construct(self,links=True):
        x=self.x;w=self.w;g=self.g
        selected=self.candidates()
        if not selected:return None
        proj=[expr(0,j)for j in selected];order=[];limit=x.limit[0]if x.limit else None;group=[]
        distinct=x.distinct
        aggregates=[(i,z)for i,z in self.ext if not(i and w[i-1]=='at')and not(z==4 and self.cnt)]
        average=any(z==5 for i,z in aggregates)
        groupat=x.group[-1]if x.group else 0
        count=self.cnt or 'count'in w
        hinted=bool(x.count and 'and'in w[:first(x.count)]and first(x.count)>2)
        if hinted and not x.group:groupat=0
        main_fields=list(selected)
        if count and not self.relative and not average:
            ci=0
            if distinct:
                ci=selected[0];distinct=False
            agg=expr(3,ci,bool(ci))
            if x.group or hinted:
                j=self.group_column(groupat,main_fields)
                if j:group=[j]
                clean=[c for c in main_fields if self.columns[c][0]>=43 and c not in self.filtered and self.columns[c][1]<first(x.count)]
                if j and len(self.explicit)<2:clean=[j]
                if not clean and j:clean=[j]
                if clean and first(x.count)<min(groupat,self.columns[clean[0]][1]):proj=[agg]+[expr(0,j)for j in clean[:2]]
                else:proj=[expr(0,j)for j in clean[:2]]+[agg]
            else:proj=[agg]
        if self.relative:
            group=[self.group_column(groupat,selected)]
            direction='asc'if any(z==2 for i,z in aggregates)else'desc'
            order=[direction,3,0,0];limit=limit or 1
        elif aggregates:
            i,kind=aggregates[0]
            key=self.pick('order',i,numeric=True)
            if not key:key=selected[0]
            if kind in (4,5)or len(aggregates)>=2 or key==selected[0]and len(selected)==1 and not x.order:
                fields=[]
                for a,op in aggregates[:4]:
                    c=self.pick('order',a,numeric=True)or key
                    entry=expr(op,c)
                    if entry not in fields:fields.append(entry)
                proj=fields
                if x.group:
                    j=self.group_column(groupat,selected);group=[j]
                    if j and j not in [a[1]for a in proj]:
                        proj=([expr(0,j)]+proj)if self.columns[j][1]<i else proj+[expr(0,j)]
            else:
                order=['desc'if kind==1 else'asc',0,key,0]
                limit=limit or 1
                reduced=[v for v in proj if v[1]!=key]
                if reduced:proj=reduced
        if self.having:
            if not group:group=[self.group_column(groupat,selected)]
            if not count:proj=[expr(0,j)for j in selected[:2]]
        if x.order:
            pos=x.order[0]
            if 'alphabetically'in w or 'alphabetical'in w:key=selected[0]
            else:key=self.pick('order',pos)
            if key:
                desc='descending'in w or 'decreasing'in w or 'reverse'in w
                order=['desc'if desc else'asc',0,key,0]
                if len(proj)>1:
                    alt=[v for v in proj if v[1]!=key or self.columns[key][1]<pos]
                    if alt:proj=alt
        group=[j for j in group if j]
        for a,j,z in proj:
            if j:self.tables[g.owner[j]]+=self.ask('table',['projection'])
        necessary={g.owner[c]for a,c,z in proj if c}
        necessary.update(g.owner[c]for c in group)
        necessary.update(g.owner[c]for c in self.filtered)
        if order and order[2]:necessary.add(g.owner[order[2]])
        tables,edges=self.tree(necessary,links)
        if not tables:return None
        def inside(j):return not j or g.owner[j]in tables
        proj=[k for k in proj if inside(k[1])]
        if not proj:return None
        filters=[k for k in self.filters if inside(k[1])]
        if order and not inside(order[2]):order=[]
        if group and not inside(group[0]):group=[]
        try:return validate(plan(tables,edges,proj,filters,distinct,group,self.having if group else [],order,limit),g.s)
        except Outside:return None
def collapse(p,frame,solver):
    if not p or len(p['t'])==1:return p
    g=frame.graph;t=best(solver.tables,p['t'])
    owner=lambda j:not j or g.owner[j]==t
    cols=[z for z in p['s']if owner(z[1])]
    if not cols:cols=[expr(0,solver.pick('select',subset=g.db.ids[t]))]
    w=[z for z in p['w']if owner(z[1])];group=[j for j in p['g']if owner(j)]
    order=p['o']if p['o']and owner(p['o'][2])else []
    return plan([t],[],cols,w,p['d'],group,p['h']if group else [],order,p['l'])
