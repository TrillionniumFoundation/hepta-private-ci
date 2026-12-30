"""Fixed English relation coefficients. No labels, case IDs or requested keys."""
import re,unicodedata
from collections import defaultdict,Counter
from functools import lru_cache
def norm(s):
    s=unicodedata.normalize('NFKD',s.casefold())
    return ' '.join(re.findall(r'[^\W_]+',''.join(x for x in s if not unicodedata.combining(x))))
LEX={
'1037':'manager|director|managed|manages|managing|leadership',
'106':'job|profession|occupation|career|living|work as|type of work|professional field',
'108':'employ|employer|work for|worked for|works for|working for|employed|company',
'112':'founder|founded|established|founding|founders|started|establishment|creator|created|originator|initiated',
'1308':'officeholder|holds|hold|office|position|occupied|holder',
'136':'genre|style|category|type of music|kind of music',
'140':'religion|religious|belief|faith|worldview|worship|spiritual|practices|beliefs',
'1412':'speaks|speak|language|languages|spoken|fluent|communicate',
'159':'headquarter|headquarters|headquartered|head office|main office|based|main base|h q|hq',
'169':'chief executive|ceo|executive officer|runs|leader',
'170':'created|creation|creator|originator|designed|inventor|invented|creators|conceived',
'175':'performed|performer|singer|sung|sang|sings|artist|recorded|musician|performs|band|performers',
'176':'made|manufacturer|manufactured|maker|produced|makes|manufacturing|manufactures|company',
'178':'developer|developed|developing|built|programmed|designed|developers|created',
'19':'birthplace|place of birth|born|birth|native city|birth location',
'20':'died|death|passed away|die|passing|demise|last breath|deceased',
'26':'wife|husband|spouse|spouses|partner|married|marry|marriage|wed',
'27':'citizenship|citizen|citizens|nationality|national|passport|native country|from|nationalities|country|nation',
'286':'coach|head coach|coaches|coached|coaching|trainer',
'30':'continent|landmass|continental',
'35':'head of state|president|monarch|king|queen|ruler|leader|state leader',
'36':'capital|capital city|seat of government|administrative center',
'364':'original language|filmed|language|dubbed|spoken|dialogue',
'37':'official language|officially|language|languages|spoken|speak|official tongue|official languages|tongue',
'40':'children|child|son|daughter|offspring|father|mother',
'407':'language|written|originally|tongue|published|original language',
'413':'position|positions|role|field position|playing position|player|play as|plays as|played as|athlete',
'449':'broadcast|broadcaster|aired|channel|network|airing|shown|televised|station|tv network|broadcasted',
'488':'chairperson|chairman|chair|chairs|chairwoman|presiding|president',
'495':'origin|originated|originate|originates|originating|origins|from|country|nation|homeland|began|first played|created|come from|started|invented',
'50':'author|wrote|written|authored|authors|writer|pen|penned|novelist|book',
'6':'prime minister|head of government|government leader|chancellor|premier|government|leader',
'641':'sport|sports|discipline|athletic|athlete|game|sporting',
'69':'university|college|school|studied|attend|attended|graduate|graduated|education|educated|alma mater|institution',
'740':'formed|founded|formation|formed in|founded in|started|established|origin|based',
'800':'known for|notable|famous|best known|work|works|achievement|renowned',
'937':'work|works|worked|working|employment|workplace|based|active|career|location'}
WEAK=set('leader|work|worked|athlete|government|country|origin|nation|from|company|created|started|language|spoken|written|based|office|founded|location|position|role|officially|artist|originally|published|type|games'.split('|'))

class Parser:
    def __init__(self,names,table,parent):
        self.alias=defaultdict(set)
        self.start=defaultdict(list)
        self.parent=parent
        for node,r in table:self.start[node].append(r)
        for s,strings in names.items():
            for text in strings:
                n=norm(text)
                if len(n)>=2 and s in self.start:self.alias[n].add(s)
        self.longest=max(len(n.split()) for n in self.alias)
        self.lex={('P'+k):[(t,(3 if t in WEAK else 10)+(t.count(' ')*4)) for t in v.split('|')] for k,v in LEX.items()}
        adjusted={
            'P937':'work|workplace|occupation|working|worked|work location|city of employment|employment|profession|carry out|work in|career|professionally|work city|professional activities|work based',
            'P37':'language|languages|official|spoken|native tongue|officially recognized|lingua franca|speak',
            'P19':'delivered|birth town|birth city|born in|brought into the world|give birth|come into the world',
            'P35':'leader|ruler|leader of|presides|head of state|presidency|national leader|presidential|head of the state',
            'P36':'capital|capital city|city is the capital|seat of power|center of government|administrative capital',
            'P170':'creation|created|create|creator|designer|inventor|designed|produced|came up with',
            'P112':'founded|founder|found|establish|founded by|established by|co founded',
            'P27':'citizen of|nationality of|citizenship of|citizen|nationality|country of citizenship',
            'P6':'government|political leader|head of the government|prime minister|chancellor',
            'P159':'located|headquarters|situated|based|located in|base of operations',
            'P413':'position|role|playing position|position of|which position|what position'}
        for k,v in adjusted.items():self.lex[k].extend((w,12+w.count(' ')) for w in v.split('|'))
    @lru_cache(maxsize=6000)
    def options(self,u):
        def extend(src,path,seen):
            for r in sorted(self.start.get(src,())):
                target=self.parent.get((src,r))
                if target is None:continue
                new=path+(r,)
                if len(new)>=2:yield new
                if len(new)<4 and target not in seen:
                    yield from extend(target,new,seen|{target})
        return tuple(extend(u,(),{u}))
    def parse(self,q):
        tokens=norm(q).split()
        eligible={}
        for i in range(len(tokens)):
            for j in range(i+1,min(len(tokens),i+self.longest)+1):
                name=' '.join(tokens[i:j])
                for s in self.alias.get(name,()):
                    previous=eligible.get(s,(0,0,0))
                    if len(name)>previous[0]:eligible[s]=len(name),i,j
        if not eligible:return None
        longest=max(row[0] for row in eligible.values())
        ranked=[]
        for node,(n,i,j) in eligible.items():
            if n!=longest:continue
            line=' '+' '.join(tokens[:i]+['entity']+tokens[j:])+' '
            activation={}
            for key,pairs in self.lex.items():
                hits=[(w,line.index(' '+t+' ')) for t,w in pairs if ' '+t+' ' in line]
                if hits:
                    strength=max(w for w,pos in hits)
                    first=min(pos for w,pos in hits if w==strength)
                    activation[key]=(strength,first)
            for path in self.options(node):
                strength=-5*(len(path)-2)
                strength+=sum(activation.get(r,(0,0))[0] for r in set(path))
                strength-=8*(len(path)-len(set(path)))
                r=path[-1]
                if r in activation and activation[r][1]<24:strength+=4
                if r=='P495' and ' country ' in line:strength+=1
                ranked.append((strength,node,path))
        if not ranked:return None
        best=max(r[0] for r in ranked)
        ids={(node,path) for w,node,path in ranked if w==best}
        return ids.pop() if len(ids)==1 else None
