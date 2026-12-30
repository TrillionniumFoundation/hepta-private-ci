"""Label-independent single-question reranker. No source IDs in decision weights."""
from collections import defaultdict
from functools import lru_cache
import mq_orbit_single as core

# Generic answer categories. A property can have multiple possible ranges.
TYPES={
 'person': '1037 112 1308 169 170 175 178 26 286 35 40 488 50 6',
 'organization': '108 112 170 175 176 178 449 69',
 'geography': '159 19 20 27 30 36 495 740 937',
 'country': '27 495',
 'locality': '159 19 20 36 740 937',
 'language': '1412 364 37 407',
 'faith': '140', 'genre': '136', 'job':'106', 'role':'413',
 'sport':'641', 'work':'800', 'continent':'30',
}
HEADS={
 'person':'person individual man woman human people',
 'organization':'company corporation employer business firm institution university college school broadcaster network organization organisation',
 'country':'country nation citizenship nationality homeland',
 'geography':'place location territory region area',
 'locality':'city town village capital birthplace',
 'language':'language languages tongue', 'faith':'religion faith creed',
 'genre':'genre style', 'job':'job occupation profession livelihood vocation',
 'role':'position role', 'sport':'sport discipline', 'work':'work achievement',
 'continent':'continent landmass',
}
EXTRA={
 '1037':'manages the team|team manager',
 '106':'line of work|earn a living|does for a living|do for a living|vocation|professional occupation',
 '108':'employed by|employer of|working for|works at|payroll|hires',
 '112':'cofounder|co founders|co founder|set up|founding member|founding father',
 '1308':'holds the title|occupies the office|held by|office holder',
 '136':'musical category|music genre|literary genre|form of music',
 '140':'religious affiliation|belief system|denomination|religious views|creed|religious beliefs',
 '1412':'can speak|able to speak|converse in|speaks fluently',
 '159':'main branch|head office|corporate headquarters|head offices|principal office|based out of',
 '169':'company chief|executive director|chief executive officer|runs the company',
 '170':'brought to life|responsible for creating|devised|came up with|conceived by',
 '175':'vocalist|vocalists|recording artist|sings the song|sung by|performed by|music group',
 '176':'built by|made by|manufactured by|fabricated|production company',
 '178':'development team|developed by|programmer|software developer',
 '19':'birth city|born and raised|birth place|city of birth|town of birth|came into the world',
 '20':'whereabouts at death|death place|place of death|death location|city of death|lost their life|died in',
 '26':'significant other|life partner|other half|tied the knot|married to|wed to|marital partner',
 '27':'national citizenship|passport of|citizen in|national of|nationality held|citizenship in',
 '286':'head trainer|coached by|team coach|manager of the team',
 '30':'continental region|part of the world|land mass',
 '35':'head of the state|heads the state|reigning monarch|president of|state president',
 '36':'national capital|capital of|capital city of|seat of its government',
 '364':'language of the film|language of the movie|original audio|language of production|filmed in',
 '37':'state language|national language|officially spoken|officially used|official tongue',
 '40':'offspring of|child of|daughter of|son of',
 '407':'written in|originally published in|language of the book',
 '413':'plays as|position on the field|on field position|field role',
 '449':'aired on|broadcast on|television network|screened on|television channel|transmitted by',
 '488':'chairperson of|board chair|chairs the board|chair of',
 '495':'originates from|originated in|country of origin|home country|comes from|native to',
 '50':'penned by|written by|wrote the book|book writer',
 '6':'head of the government|heads the government|serves as prime minister|government chief',
 '641':'athletic discipline|kind of sport|participates in|plays professionally',
 '69':'educated at|went to school|graduated from|studied at|attend school|educational institution|alma mater',
 '740':'formation place|place of formation|started out|formed at|first came together',
 '800':'most notable work|best remembered for|most famous for|well known for|noted for',
 '937':'city of work|work based|based professionally|professional activity|professional life|place of employment|location of work|works in|worked in'
}
FIELDS=('legacy','allocation','radial','bag','expanded','type','nominal')
MIX={
 'rank_cover':(1,0,0,0,0,0,0),
 'allocation':(1,1,0,-1,0,0,0),
 'radial':(1,0,1,-1,0,0,0),
 'types':(1,0,0,0,0,1,1),
 'extra':(1,0,-1,0,1,0,0),
 'grammar':(1,0,1,-1,0,1,1),
 'primary':(1,0,0,-1,1,1,1),
 'tempered':(2,0,0,-1,1,1,1),
}

def anchor(tokens,parser):
    spans={}
    for i in range(len(tokens)):
        for j in range(i+1,min(len(tokens),i+parser.longest)+1):
            name=' '.join(tokens[i:j])
            for src in parser.alias.get(name,()):
                if len(name)>spans.get(src,(0,))[0]:spans[src]=(len(name),i,j)
    return spans

def category(tokens):
    # Only an initial interrogative licenses an answer-type preference.
    k=next((i for i,w in enumerate(tokens[:4]) if w in ('where','who','whom','which','what')),None)
    if k is None:return None,None
    w=tokens[k]
    if w=='where':return 'geography',None
    if w in ('who','whom'):return 'person',None
    for j in range(k+1,min(k+7,len(tokens))):
        v=tokens[j]
        if v in ('the','a','an','is','are','was','were','does','do','did','name','of','its','their','his','her','main','national','original','official','professional','religious','musical','current','political','first'):
            continue
        h=next((k for k,s in HEADS.items() if v in s.split()),None)
        return h,j
    return None,None

def type_score(expected,relation):
    if expected is None:return 0
    def has(k):return relation[1:] in TYPES[k].split()
    if has(expected):return 6
    if expected in ('country','locality','continent') and has('geography'):return 0
    if expected=='person' and has('organization'):return 0
    if expected=='organization' and has('person'):return 0
    return -4

def align(path,hits,which):
    @lru_cache(None)
    def place(i,left,right):
        if i==len(path):return 0
        best=place(i+1,left,right)
        for row in hits.get(path[i],()):
            side,near,far=row[:3];score=row[which]
            if score and near>=(left if side==0 else right):
                candidate=score+place(i+1,far if side==0 else left,right if side==0 else far)
                best=max(best,candidate)
        return best
    return place(0,0,0)

def allocation(path,hits):
    @lru_cache(None)
    def place(i,used):
        if i==len(path):return 0
        best=place(i+1,used)
        for row in hits.get(path[i],()):
            mask=row[5];score=row[3]
            if score and not (used&mask):best=max(best,score+place(i+1,used|mask))
        return best
    return place(0,0)

class Grammar:
    def __init__(self,parser):
        self.parser=parser
        self.index=defaultdict(dict)
        for r,lex in parser.lex.items():
            for phrase,w in lex:
                term=tuple(phrase.split())
                best=max(w,self.index[term].get(r,(0,0))[0])
                self.index[term][r]=(best,best)
        for k,words in EXTRA.items():
            r='P'+k
            for phrase in words.split('|'):
                term=tuple(phrase.split())
                u,w=self.index[term].get(r,(0,0))
                self.index[term][r]=(u,max(w,11+2*(len(term)-1)))
        self.maxlen=max(map(len,self.index))
    def features(self,tokens,left,right):
        sent=tokens[:left]+['__']+tokens[right:]
        expected,head=category(sent)
        strongest=0;roles=set();hits=defaultdict(list)
        for i in range(len(sent)):
            for j in range(i+1,min(i+self.maxlen,len(sent))+1):
                entries=self.index.get(tuple(sent[i:j]))
                if not entries:continue
                mask=((1<<(j-i))-1)<<i
                side,near,far=(0,left-j,left-i) if j<=left else (1,i-left-1,j-left-1)
                for r,(w,new) in entries.items():
                    hits[r].append((side,near,far,w,new,mask))
                    if head is not None and i<=head<j and new>=10:
                        if new>strongest:roles=set();strongest=new
                        if new==strongest:roles.add(r)
        return hits,expected,roles
    def options(self,question,actions,parent):
        tokens=core.normal(question).split()
        spans=anchor(tokens,self.parser)
        pool=core.ranked(question,self.parser)
        fs={};features={};images={}
        read=core._Local(parent)
        for q,base in pool.items():
            s,path=q
            if s not in fs:fs[s]=self.features(tokens,*spans[s][1:])
            hits,expected,roles=fs[s]
            bag=sum(max((x[3] for x in hits.get(r,())),default=0) for r in set(path))
            bonus=type_score(expected,path[-1])
            role=(4 if path[-1] in roles else -2) if roles else 0
            features[q]=(base,allocation(path,hits),align(path,hits,3),bag,
                         align(path,hits,4),bonus,role)
            images[q]=core.image(read,actions,q,'cover')
        return features,images
    def infer(self,question,actions,parent):
        features,images=self.options(question,actions,parent)
        return decisions(features,images)

def decisions(features,images):
    results={}
    for name,w in MIX.items():
        val={q:sum(x*y for x,y in zip(vector,w,strict=True)) for q,vector in features.items()}
        results[name]=core.decide(val,images,'feasible')[0]
    a,b=results['primary'],results['tempered']
    results['guarded']=a if a is not None and a==b else results['rank_cover']
    results['agree']=a if a==b else None
    return results
