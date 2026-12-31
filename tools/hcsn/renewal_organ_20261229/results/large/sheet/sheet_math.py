"""Typed non-evaluating worksheet calculus. Static features, integer rank and selection only."""
from __future__ import annotations
import collections,datetime as dt,functools,re,itertools,math,statistics,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sheet_control import calculate,weights
from sheet_store import bounds,same
from sheet_input import normalized_value
from openpyxl.utils import get_column_letter as letter,column_index_from_string as column
ARMS=('raw','near','mute','language','reset','reverse','eager','unguarded','guard','main','limit')
N_SRC=6
CAP_COLS=96
MAX_UNITS=7000000
NONE='missing'
def number(v):
    if type(v) in (int,float):return float(v)
    if isinstance(v,str)and len(v)<36 and re.fullmatch(r'[+-]?\d+(?:\.\d+)?',v.strip()):return float(v)
    return None
def string(v):
    if v is None:return ''
    return str(v).strip()
def key(v):return string(v).casefold()
def literal(v):
    if v is None or v=='':return None
    try:return normalized_value(v)
    except (ValueError,TypeError,OverflowError):return None
def words(u):return re.findall(r'[a-z]+',u)
def ranges(text):
    for m in re.finditer(r'(?<!\w)\$?([A-Za-z]{1,2})\$?(\d{1,6})\s*:\s*\$?([A-Za-z]{1,2})\$?(\d{1,6})(?!\w)',text):
        a,b,c,d=m.groups()
        yield (int(b),column(a.upper()),int(d),column(c.upper()))
def choose(text,pat):return int(bool(re.search(r'\b(?:'+pat+r')\b',text)))
def digits(x):return ''.join(re.findall('[0-9]+',x))
def nonnumbers(x):return re.sub(r'[0-9]+','',x).strip()
def sqnorm(x):return ' '.join(x.split())
def shape_valid(v):return type(v)in (int,float,dt.date,dt.datetime,dt.time,bool) or (isinstance(v,str)and len(v)<4096)
def scalar(a,b,kind):
    if kind=='days'and isinstance(a,dt.date)and isinstance(b,dt.date)and type(a)is type(b):
        return (a-b).days
    if kind=='hours'and isinstance(a,dt.time)and isinstance(b,dt.time):
        return (a.hour-b.hour)+(a.minute-b.minute)/60
    a,b=number(a),number(b)
    if a is None or b is None:return
    if kind=='minus':return a-b
    if kind=='ratio'and b:return a/b
    if kind=='add':return a+b
    if kind=='times':return a*b
    if kind=='minimum':return min(a,b)
    if kind=='maximum':return max(a,b)
    if kind=='change'and b:return a/b-1
def agg(vals,kind):
    v=[q for q in vals if q is not None]
    f=[q for q in map(number,v)if q is not None]
    if kind=='count':return len(f)
    if kind=='counta':return len(v)
    if kind=='distinct':return len(set(map(key,v)))
    if not f:return
    if kind=='sum':return sum(f)
    if kind=='mean':return sum(f)/len(f)
    if kind=='minimum':return min(f)
    if kind=='maximum':return max(f)
    if kind=='median':return statistics.median(f)
def groups(t):
    rows=collections.defaultdict(list)
    for s,a in t['targets']:
        r,c=bounds(a);rows[(s,c)].append((r,a))
    return {k:sorted(v)for k,v in rows.items()}
def project(t):
    db={}
    for name,sheet in t['sheets'].items():
        bag=collections.defaultdict(dict)
        for a,v in sheet.items():
            r,c=bounds(a)
            if shape_valid(v):bag[c][r]=v
        db[name]=bag
    return db
class Scene:
    """Ranking data has no access to target reference, task ID, row order in corpus or file name."""
    def __init__(self,t):
        self.t=t
        self.db=project(t)
        self.by=groups(t)
        text=t['instruction'];self.text=text.casefold().replace('’',"'")
        self.ref=collections.Counter()
        for m in re.finditer(r'(?i:\bcolumn(?:s)?\s+)([A-Z]{1,2})\b|(?<!\w)\$?([A-Z]{1,2})\$?\d+(?!\w)|\b([A-Z]{1,2}):\3\b',text):
            self.ref[column(next(x for x in m.groups()if x))]+=1
        self.ranges=list(ranges(text))[:7]
        self.quotes=list(dict.fromkeys(v.strip()for v in re.findall(r"""(?:["“])([^\n"”]{1,32})["”]""",text)if v.strip()))[:10]
        self.roles={v:choose(self.text,p)for v,p in {
            'maximum':'max(?:imum)?|largest|highest|latest|greatest','minimum':'min(?:imum)?|smallest|lowest|earliest',
            'counta':'counta|nonempty|nonblank','mean':'mean|average|averaging','median':'median','distinct':'unique|distinct',
            'minus':'subtract\\w*|difference\\w*|minus|decrease\\w*','ratio':'quotient|divide\\w*|ratio\\w*|percentage\\w*',
            'times':'multiply\\w*|product\\w*|multiplied','change':'change|increase|decrease','add':'add|addition|plus',
            'days':'day\\w*|difference','hours':'hours|time','prefix':'before|left|first|beginning|start\\w*|prefix',
            'suffix':'after|right|last|end\\w*|suffix','lower':'lowercase|lower','upper':'uppercase|upper|capital\\w*',
            'numbers':'digits?|numbers?|numeric\\w*','letters':'letters?|alphabet\\w*|non-numeric',
            'length':'length|characters?|len','trim':'trim\\w*|whitespace|spaces?',
            'tally':'occurrences?|repeats?|frequenc\\w+|repeated','running':'running|cumulative|so far|until|previous|earlier',
            'lookup':'lookups?|vlookup|xlookup|corresponding|lookup|matching','repeat':'duplicate\\w*|repeat\\w*|first occurrence',
            'filter':'remove\\w*|delet\\w*|filter\\w*|keep\\w*|exclude\\w*','blank':'empty|blanks?','last':'last|below|recent',
            'forward':'forward|above|previous|preceding|fill|down','descending':'descending|largest|highest|decreasing',
            'ascending':'ascending|smallest|lowest|increasing','rank':'rank\\w*','day':'day\\w*','month':'month\\w*','year':'year\\w*',
            'sum':'sum\\w*|total\\w*','count':'count\\w*','join':'merge\\w*|concatenat\\w*|combine\\w*|join\\w*',
            'round':'round\\w*','copy':'copy\\w*|paste\\w*|transfer\\w*|duplicate\\w*',
            'same':'equal\\w*|same|identical|compare\\w*','keep':'keep\\w*|include\\w*|contain\\w*','row':'rows?','replace':'replac\\w*',
            'yes':'yes|no','first':'first|initial','horizontal':'across|horizontal|rows?','match':'match\\w*|found'
        }.items()}
        self.units=0
    def source(self,s,c,rows):
        table=self.db[s]
        lo,hi=rows[0],rows[-1]
        eligible=[]
        for k,u in table.items():
            if k==c:continue
            overlap=any(lo<=r<=hi for r in u)or False
            strength=min(4,self.ref[k]*2)+int(k==c-1)*3+int(k==c+1)+int(overlap)*2-min(4,abs(c-k)//2)
            eligible.append((strength,k))
        return sorted(eligible,key=lambda v:(-v[0],abs(v[1]-c),v[1]))[:N_SRC]
    def produce(self,s,c,group):
        rows=[r for r,a in group];start,end=min(rows),max(rows)
        size=len(rows);tab=self.db[s];t=tab.get(c,{})
        old=[t.get(r)for r in rows]
        valid=[i for i,a in enumerate(old)if a is not None]
        src=self.source(s,c,rows)
        roles=self.roles
        def gen(fam,name,base,values,bonus=0):
            self.units+=size
            if self.units>MAX_UNITS:raise OverflowError('operations')
            v=tuple(map(literal,values))
            if len(v)!=size:raise ValueError('shape')
            new=sum(x is not None and not same(x,y)for x,y in zip(v,old))
            if not new and (name not in ('prune','filter')or not valid):return
            hits=sum(same(old[i],v[i])for i in valid)
            nonempty=sum(x is not None for x in v)
            # Disallow exact suggestions with no changed values. Full-column deletes require a separate signal.
            if not any(not same(x,y)for x,y in zip(v,old)):return
            if nonempty==0 and name not in ('prune','filter'):return
            yield fam,name,base+bonus,hits,len(valid),nonempty,v
        def seq(u,fn):
            for r in rows:
                x=u.get(r)
                if x is None:yield None;continue
                try:yield fn(x)
                except (TypeError,ValueError,IndexError,ArithmeticError):yield None
        def stat(v,method=''):
            for k,f in [('sum','sum'),('mean','mean'),('maximum','extremes'),('minimum','extremes'),('count','count'),('counta','count'),('distinct','keep'),('median','mean')]:
                out=[agg(u,k)for u in v];bonus=5*roles[k]+(2 if method=='range'else 0)
                if k in ('counta','median','distinct'):bonus-=2
                yield from gen(f,k,1,out,bonus)
        if size<=4:
            for r1,c1,r2,c2 in self.ranges:
                if r1<=r2 and c1<=c2 and 1<=(r2-r1+1)*(c2-c1+1)<=16000:
                    v=[tab.get(k,{}).get(r)for r in range(r1,r2+1)for k in range(c1,c2+1)if (k!=c or r not in rows)]
                    yield from stat([v]*size,'range')
            if sum(r<start for r in t)>=2:yield from stat([[x for r,x in t.items()if r<start]]*size,'above')
        if src:
            yield from stat([[tab[k].get(r)for _,k in src if k<c]for r in rows])
        if t and (roles['blank']or roles['forward']):
            v=[];cur=None;target_set=set(rows)
            for r in sorted(set(rows)|set(t)):
                if t.get(r)is not None:cur=t[r]
                if r in target_set:v.append(cur)
            yield from gen('fill','forward',1,v,6*roles['forward']+2*roles['blank'])
        for pref,k in src:
            u=tab[k];a=[u.get(r)for r in rows];data=[x for x in a if x is not None]
            b=min(4,pref)
            yield from gen('fill','copy',b-2,a,3*roles['copy'])
            if size<=4:
                yield from stat([[x for x in u.values()if x is not None]]*size)
            if not data:continue
            if any(isinstance(x,str)for x in data):
                specs={
                  'upper':lambda x:string(x).upper(),'lower':lambda x:string(x).lower(),
                  'trim':lambda x:sqnorm(string(x)),'numbers':lambda x:digits(string(x)),
                  'letters':lambda x:nonnumbers(string(x)),'length':lambda x:len(string(x)),
                  'words':lambda x:len(string(x).split()),'compact':lambda x:string(x).replace(' ',''),
                  'proper':lambda x:string(x).title(),'numeric':lambda x:number(digits(string(x))),
                  'email':lambda x:re.search(r'\b\S+@\S+\.\S+\b',string(x))[0]}
                for nm,fn in specs.items():
                    q=roles.get(nm,0)if nm!='numeric'else roles['numbers']
                    yield from gen('parse',nm,b-3,seq(u,fn),q*5)
                for sep in [' ',',','-','/','_','@',':','(',')','.','\n',';','|']+self.quotes[:3]:
                    if not sep or not any(sep in string(x)for x in data[:20]):continue
                    extra=4*int(sep in self.quotes)
                    for nm,i in [('prefix',0),('suffix',-1),('second',1)]:
                        v=seq(u,lambda x:string(x).split(sep)[i].strip())
                        yield from gen('parse',nm,b-1,v,5*roles.get(nm,0)+extra)
                    if roles['replace']or roles['filter']:
                        yield from gen('parse','trim',b-2,seq(u,lambda x:string(x).replace(sep,'').strip()),extra)
                for n in [int(x)for x in re.findall(r'\b([1-9]|[12]\d)\s*(?:letters?|digits?|characters?)\b',self.text)][:3]:
                    for nm,fn in [('prefix',lambda x:string(x)[:n]),('suffix',lambda x:string(x)[-n:])]:
                        yield from gen('parse',nm,b+3,seq(u,fn),5*roles[nm])
            if any(type(x)in (dt.datetime,dt.date)for x in data):
                for name in ['day','month','year']:
                    yield from gen('calendar',name,b,seq(u,lambda x:getattr(x,name,None)),5*roles[name])
            if any(number(x)is not None for x in data):
                values=sorted((number(x)for x in data if number(x)is not None),reverse=not roles['ascending'])
                rank={}
                for pos,x in enumerate(values):rank.setdefault(x,pos+1)
                yield from gen('sort','rank',b-1,[rank.get(number(x))for x in a],6*roles['rank'])
                for p in [0,1,2]:
                    yield from gen('math','round',b-4,seq(u,lambda x:round(number(x),p)),7*roles['round'])
                cumulative=list(itertools.accumulate(number(x)or 0 for x in a))
                yield from gen('sum','running',b-3,cumulative,8*roles['running'])
            seen=collections.Counter(map(key,data));n=collections.Counter();uniq={}
            counts=[]
            for x in data:uniq.setdefault(key(x),x)
            for x in a:
                n[key(x)]+=1
                counts.append(n[key(x)]if x is not None else None)
            yield from gen('count','tally',b-1,[seen[key(x)]if x is not None else None for x in a],4*roles['tally']+2*roles['count'])
            yield from gen('count','occurrence',b-2,counts,5*roles['running'])
            values=list(uniq.values())
            yield from gen('keep','distinct',b-2,values[:size]+[None]*max(0,size-len(values)),6*roles['distinct'])
            forward={};last=None
            for r in rows:
                if u.get(r)is not None:last=u[r]
                forward[r]=last
            yield from gen('fill','forward',b-2,[forward.get(r)for r in rows],5*roles['forward'])
        # Explicitly bounded cross-column candidates.
        for (w,k),(b,j)in itertools.permutations(src[:4],2):
            u=tab[k];v=tab[j];z=min(3,(w+b)//3)
            values=[(u.get(r),v.get(r))for r in rows]
            if any(x is not None and y is not None for x,y in values):
                if any((number(x)is not None and number(y)is not None)or isinstance(x,(dt.date,dt.time))for x,y in values):
                    for op in ['minus','ratio','times','change','days','hours','add']:
                        if op in ('add','times')and k>j:continue
                        fam='calendar'if op in ('days','hours')else'math'
                        yield from gen(fam,op,z-1,[scalar(x,y,op)for x,y in values],7*roles[op]+int(k>j and op in ('minus','days','hours')))
                if any(isinstance(x,str)or isinstance(y,str)for x,y in values):
                    for sep in list(dict.fromkeys([' ','',', ','-']+[t for t in self.quotes if len(t)<=3]))[:6]:
                        out=[(string(x)+sep+string(y)).strip()if x is not None or y is not None else None for x,y in values]
                        yield from gen('join','join',z-2,out,3*roles['join']+2*int(k<j)+3*int(sep in self.quotes))
                if roles['same']or roles['yes']or roles['match']:
                    cond=[key(x)==key(y)for x,y in values]
                    yield from gen('lookup','same',z-2,cond,6*roles['same'])
                    for yes,no in [('Yes','No'),('YES','NO'),('Y','N'),(1,0)]:
                        yield from gen('lookup','same',z-3,[yes if e else no for e in cond],5*roles['yes'])
            if size<=4000:
                # Grouped totals by a visible key.
                groups=collections.defaultdict(list)
                for r,x in u.items():
                    if r in v:groups[key(x)].append(v[r])
                if len(groups)<len(u):
                    for kind in ('sum','mean','minimum','maximum'):
                        lookup={q:agg(a,kind)for q,a in groups.items()}
                        fam=kind if kind in ('sum','mean')else'extremes'
                        yield from gen(fam,kind,z-3,[lookup.get(key(x))for x,_ in values],4*roles[kind])
        if size<=3000:
            for w,k in src[:3]:
                u=tab[k];keys=set(key(u.get(r))for r in rows)-{''}
                if not keys:continue
                for nm,table in list(self.db.items())[:4]:
                    for j,v in list(table.items())[:14]:
                        if nm==s and j in (k,c):continue
                        support={};totals=collections.Counter()
                        for r,x in sorted(v.items()):
                            q=key(x)
                            if q in keys:support.setdefault(q,r);totals[q]+=1
                        if not support:continue
                        coverage=4*len(support)//len(keys)
                        a=[key(u.get(r))for r in rows]
                        yield from gen('count','tally',coverage-1,[totals[x]for x in a],roles['count']*3)
                        if roles['yes']or roles['match']:
                            for yes,no in [('Yes','No'),('YES','NO'),(1,0)]:
                                yield from gen('lookup','match',coverage-2,[yes if x in support else no for x in a],roles['yes']*5)
                        for j2,col in list(table.items())[:14]:
                            if j2==j or (nm==s and j2 in (k,c)):continue
                            vals=[col.get(support.get(x))for x in a]
                            yield from gen('lookup','lookup',coverage-2,vals,3*roles['lookup']+int(j2==j+1)+int(nm!=s))
        # Claimed scalar or short aggregate. Identify data source by geometry, keys or local operator hints.
        if size<=1000:
            for pref,j in src[:4]:
                status=tab[j]
                for k in list(dict.fromkeys([j]+[p for w,p in src]))[:5]:
                    output=tab[k]
                    if len(status)>20000:continue
                    values={};indices=collections.defaultdict(list)
                    for r,x in status.items():indices[key(x)].append(output.get(r))
                    for q,vals in indices.items():
                        u=[v for v in map(number,vals)if v is not None]
                        values[q]=(len(vals),sum(u),max(u)if u else None,min(u)if u else None,sum(u)/len(u)if u else None)
                    for score,col in src[:4]:
                        if col in (j,k):continue
                        text=[key(tab[col].get(r))for r in rows]
                        n=sum(q in values for q in text)
                        if not n:continue
                        for pos,fam,op in [(0,'count','count'),(1,'sum','sum'),(2,'extremes','maximum'),(3,'extremes','minimum'),(4,'mean','mean')]:
                            if pos==0 and k!=j:continue
                            if pos!=0 and k==j:continue
                            bias=3*n//size+3*roles[op]+2*int(col==c-1)+3*roles['lookup']
                            yield from gen(fam,op,bias,[values.get(q,(0,0,None,None,None))[pos]for q in text])
                    if size==1:
                        for needle in self.quotes[:6]:
                            needle=needle.casefold()
                            if needle not in values:continue
                            for pos,fam,op in [(0,'count','count'),(1,'sum','sum'),(2,'extremes','maximum'),(3,'extremes','minimum'),(4,'mean','mean')]:
                                if (pos==0)!=(k==j):continue
                                yield from gen(fam,op,5+4*roles[op]+int(bool(self.ref[k])),[values[needle][pos]])
        if valid:
            # Row filters are shared across output columns by construction; only declared cells are affected.
            def copied(ids):return [t.get(r)for r in ids[:size]]+[None]*max(0,size-len(ids))
            for k,u in list(tab.items())[:14]:
                bonus=min(4,self.ref[k]*2)
                nonempty=[r for r in rows if r in u]
                if nonempty and len(nonempty)<size:
                    yield from gen('prune','prune',bonus,copied(nonempty),4*roles['blank']+2*roles['filter'])
                unique={}
                for r in rows:unique.setdefault(key(u.get(r)),r)
                yield from gen('prune','prune',bonus-3,copied(list(unique.values())),7*roles['repeat'])
                for quote in self.quotes[:5]:
                    term=quote.casefold()
                    if not any(term in key(u.get(r))for r in rows):continue
                    for retain in (False,True):
                        select=[r for r in rows if (term in key(u.get(r)))==retain]
                        yield from gen('keep'if retain else'prune','filter',bonus+1,copied(select),3*roles['filter']+3*(retain==bool(roles['keep'])))
                if nonempty and size>=2:
                    def order(r):
                        q=number(u.get(r))
                        return (0,q)if q is not None else(1,key(u.get(r)))
                    for header in [0,1]:
                        ids=rows[:header]+sorted([r for r in rows[header:]if r in u],key=order,reverse=bool(roles['descending']))+[r for r in rows[header:]if r not in u]
                        yield from gen('sort','order',bonus,copied(ids),2*(roles['ascending']or roles['descending']))

def filters(scene,s,rows,signal):
    """Select a single survivor permutation shared by every addressed column."""
    if signal['prune']<=0 and signal['keep']<=0:return
    u=scene.text;db=scene.db[s];h=scene.roles
    starts=rows[0];width=len(rows)
    if not (2<=width<=2000 and h['filter']and h['row']):return
    alts=[]
    def option(dep,mask,val):
        if not mask or len(mask)>=width:return
        buy=signal['prune'] if val=='remove'else signal['keep']
        if buy<=0:return
        p=dep+min(buy,12)
        alts.append((p,tuple(mask)))
    desired='keep' if choose(u,'keep\\w*|retain\\w*|show only|leave only')else'remove'
    for k,t in list(db.items())[:32]:
        bonus=min(6,3*scene.ref[k])
        active=[r for r in rows if key(t.get(r))]
        if len(active)==0:continue
        if h['blank']:
            option(5+bonus,active,'remove')
        if h['repeat']:
            seen={}
            for r in rows:seen.setdefault(key(t.get(r)),r)
            option(6+bonus,list(seen.values()),'remove')
        for lex in scene.quotes:
            needle=lex.casefold().strip()
            if needle in ('',' ','-')or len(needle)>24:continue
            exact=[r for r in rows if key(t.get(r))==needle]
            block=[r for r in rows if needle in key(t.get(r))]
            for matched,extra in [(set(exact),4),(set(block),1)]:
                if not matched:continue
                if desired=='keep':ids=[r for r in rows if r in matched or r==1]
                else:ids=[r for r in rows if r not in matched]
                option(4+extra+bonus,ids,desired)
        if choose(u,'zero|zeros|0'):
            active=[r for r in rows if number(t.get(r))!=0]
            option(4+bonus,active,desired)
    if choose(u,'entirely|completely|all|whole')and h['blank']:
        mask=[r for r in rows if any(key(t.get(r)) for t in db.values())]
        option(11,mask,'remove')
    if not alts:return
    alts=sorted(alts,key=lambda p:-p[0])
    if alts[0][0]<13:return
    if len(alts)>1 and any(alt[0]==alts[0][0] and alt[1]!=alts[0][1]for alt in alts[1:]):return
    q=list(alts[0][1]);return q+[None]*(len(rows)-len(q))
def row_edit(scene,signal):
    if len(scene.by)>32:return {}
    per=collections.defaultdict(list)
    for (s,c),pairs in scene.by.items():per[s].append((c,pairs))
    if len(per)!=1:return {}
    s=next(iter(per));cols=per[s]
    if not cols:return {}
    rows=[r for r,_ in cols[0][1]]
    if rows!=list(range(min(rows),max(rows)+1)):return {}
    if not all(rows==[r for r,_ in pairs]for c,pairs in cols):return {}
    keep=filters(scene,s,rows,signal)
    if not keep:return {}
    result={}
    for c,pairs in cols:
        t=scene.db[s].get(c,{})
        for (r,a),q in zip(pairs,keep):
            v=t.get(q)
            if not same(v,t.get(r)):result[s,a]=v
    return result

def rank(prop,arm,h,sz):
    fam,kind,base,hits,seen,n,vs=prop
    amount=h[fam]
    agreement=0
    support=seen>0 and hits*5>=4*seen
    if arm!='language'and seen:
        agreement=round(12*(2*hits-seen)/seen)
        if support:agreement+=min(12,3*hits)
        if fam in ('prune','sort','keep')and not support:agreement=0
    high=amount>=5 and base>=0
    qualified=high or (support and (hits>=2 or (amount>0 and base>=0)))
    score=base+amount+agreement+int(n==sz)
    if arm=='language':qualified=high
    if arm=='mute':qualified=support and hits>=2
    if arm=='eager':qualified=True
    if arm=='unguarded'and (amount<0 or score<10):qualified=False
    if arm in ('reset','reverse','main','guard'):
        if arm=='guard':
            qualified=(amount>=5 and seen>0 and support and hits>=2 and base>=0)
        elif not seen:
            qualified=amount>=5 and base>=0
        else:
            qualified=(hits>=1 and support and amount>=0)or(high and not hits and base>=4)
        if qualified and support:
            score+=8+2*min(hits,8)
        elif amount<0:qualified=False
    return (score,hits,n)if qualified else None

def propose(t,engine=None,table=None,observer=None):
    """All arms have the identical declared interface. Exact-state costs are auditable in the caller."""
    out={k:{}for k in ARMS};traces={k:collections.Counter()for k in ARMS}
    if len(groups(t))>CAP_COLS:return out,traces
    signals={a:calculate(t['instruction'],a,engine,table)for a in ('main','reset','reverse','mute')}
    signals['language']=signals['eager']=signals['guard']=signals['unguarded']=signals['main']
    cell=t['kind'].casefold().startswith('cell')
    for muted in [False,True]:
        scene=Scene(dict(t,instruction=''if muted else t['instruction']))
        active=['mute']if muted else['language','eager','unguarded']+(['main','guard','reset','reverse']if cell else[])
        if not muted and not cell:
            for arm in ['main','reset','reverse']:
                out[arm]=row_edit(scene,signals[arm]);traces[arm]['row']=int(bool(out[arm]))
        for (s,c),pairs in scene.by.items():
            if not muted:
                tab=scene.db[s]
                for r,addr in pairs:
                    val=tab.get(c-1,{}).get(r)
                    if val is not None:out['near'][(s,addr)]=val
            best={k:None for k in active}
            for p in scene.produce(s,c,pairs):
                if observer and not muted:observer(s,c,pairs,p)
                for arm in active:
                    price=rank(p,arm,signals[arm],len(pairs))
                    if price is None:continue
                    if best[arm]is None or price>best[arm][0]:best[arm]=(price,p)
            for arm in active:
                if best[arm]is None:continue
                price,p=best[arm]
                fam,kind,base,hits,seen,n,vs=p
                traces[arm][fam]+=1
                for (_,address),v in zip(pairs,vs):
                    if arm in ('main','guard','reset','reverse')and address in t['sheets'][s]:continue
                    # Unknown candidate cells do not delete existing values. Only a row-drop operation may erase.
                    if v is not None or (fam in ('keep','prune')and kind in ('prune','filter')):
                        out[arm][(s,address)]=v
    finite={q:v for q,v in out['main'].items()if not same(v,t['sheets'][q[0]].get(q[1]))}
    if len(finite)<=64:
        out['limit']=finite
        traces['limit'].update(traces['main'])
    return out,traces
def predict(t,engine=None,table=None,mode='main'):
    return propose(t,engine,table)[0][mode]
