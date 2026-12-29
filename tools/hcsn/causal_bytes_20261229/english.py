"""A handwritten byte field. No token frequencies or lexica loaded from a corpus."""
from collections import Counter, defaultdict
import numpy as np

# Relative masses are design decisions. A word listed twice takes the larger mass.
VOCAB = {
    1100: """the""",
    620: """of and to a""",
    400: """in it i that was""",
    320: """he she you as for is with on""",
    240: """be had his her at by they but this not""",
    180: """from were all we there one so have what or said would are which if out no my up me""",
    130: """their when then about them into him very did do could now like an only will some can more
again down little how just been know who see first well much time your any two other go
before should back must than way its over after has think even here good came made""",
    87: """say went going get where come old make day never looked long man might thought these take
off himself still great too may most nothing asked being right through such own while
quite last began got large many once away under us something though tell thing why let
head seemed herself our every yes always does another eyes look those ever found sure put
am upon next sir left soon people better tried want moment round enough hear against tree
because told room night stood face each mind hand perhaps""",
    54: """almost least three house knew new world things words yet set ran really without sat heard
voice hands rather small end keep find name used felt feet turned saw young half can't
don't didn't won't couldn't she's he's i'm i'd it's that's wasn't isn't aren't i'll you're
i've we'll you've you'd there's they'd hadn't wouldn't called side both give part read
seen wait high towards understand cried looking getting same happy poor full help men door
girl boy woman father mother children child family replied started bit far place held near
course till word hard further question myself please low late air open speak among across
few passed shook wall talk answer saying water best suppose try until took gone ready
inside size light sometimes doing everything nobody suddenly wish mean""",
    32: """gave around turn anything table white black taken morning tea walking dear believe garden
making road mouth trouble sit second rest stay speaking truth big present led fell arms
middle form whole often change neither book walked behind fast quickly sent close step
idea together live five four slowly red run knows sound ten tall fall ought easy reason
years hope brought true opened earth known remember certainly friend play short matter
town feel doesn't haven't hasn't shouldn't you'll what's let's how's unless girls says
listen wanted running nearly liked moved talking else indeed pretty walk others whether
front wondering meet thinking themselves grew year""",
    18: """east west north south captain king queen doctor gentleman miss lady madam sister brother
baby dog horse cat mouse bird birds fish hat clock drink eat bread knife cake bottle food
kitchen window chair coat hair glass shoes empty books bank business ill strange quiet
afraid feeling closed outside foot top money sun moon wind story picture sea boat key sky
line caught bad game nurse fire alone ago life minute wood music hill river ahead stop
dark watch begin doubt leave clearly show comes use falls waiting trying followed notice
expect explain unable carry bottom ground follow glad six seven eight nine eleven twelve
hundred days anyone wonder point call son kind case home cold means learn evening ask
exactly crying piece met sitting watching country hall seem neck chance sleep ride letter
happened fact able animal work lived main school friends floor women free decided paper
beyond""",
    10: """move send none arm done turning wide prove stopped early need standing cut corner fine
lost return laugh received past drove taking sorry grow grand lie covered hold dropped
coming dry eye hurt stand using remark shouted worse bring sudden land clear meant jumped
begun trees heart legs already drew stranger grown larger entered news capital tired
straight particularly funny makes deal angry kept pushed bed laughter pleased care drop
seems less""",
    6: """absent accept act afternoon age agree allow anybody anxious appear arrive asleep attention
authority avoid awake awful ball bear beautiful become beginning beside between blue body
born box break breathe bright broken build busy buy calm careful certain chapter clean
cloud colour company complete court cross crown cry dance deep different difficult
direction discover distance dream dress drive ear easily finish fly forget gold grant
grass green group guess hang happen heavy hide hot hours hungry hurry important impossible
information instead jump knee language lay leg lose loud love message mice noise object
offer order page pay pocket power pull remain rise seat sign simple sing slow smile start
street strong teach thank thousand throw touch train travel visit warm write wrong add
choose check claim repeat state memory proof value number model system shape test result
mistake problem error search sight cannot""",
}

def vocabulary():
    words = {}
    for weight,group in VOCAB.items():
        for word in group.split():
            words.setdefault(word,weight)
    for verb in """ask answer act arrive believe begin bring call care change check close come
continue cross cry dance decide dream drink drive drop eat end enter expect explain feel fall
fill find fly follow get give go grow happen hear help hold hurry jump keep know laugh lay learn
leave like listen live look love make mean mention move need notice open pass play pull put read
remember repeat reply return run say see seem send sit sleep smile speak stand start stay stop
take talk tell think throw try turn use visit wait walk want watch wish wonder work write""".split():
        stem = verb[:-1] if verb.endswith('e') else verb
        if verb in 'begin drop get put run sit stop'.split():
            stem+=stem[-1]
        words.setdefault(stem+'ing',8)
        if verb not in 'begin bring come drink drive eat feel fall find fly get give go grow hear hold keep know lay leave make mean put read run say see send sit sleep speak stand take tell think throw write'.split():
            words.setdefault(verb[:-1]+'ied' if verb in ('cry','hurry','reply','try') else stem+'ed',7)
    for noun in """animal arm ball bird book boy car chair chapter cloud day door dream ear eye
field friend garden girl hand hat head hour house idea letter line minute month name page picture
place question road room sound step thing tree voice way week window word world year""".split():
        words.setdefault(noun+'s',10)
    return words

def unit(v):
    return v/v.sum()


def dist(chars):
    x=np.zeros(256)
    for c,w in chars.items():
        x[ord(c) if isinstance(c,str) else c]+=w
    return unit(x)


def chars(letters):
    return dist(Counter(letters))


SPACE=dist({' ':75,',':7,'.':4,13:7,226:2,33:1,63:1,59:.7,58:.6,10:1,45:.5,34:.5,39:.6})
SPELL=chars('aaaaaaaaabccddddeeeeeeeeeeeeffgghhhhhhiiiiiiiijkllllmmnnnnnnnoooooooopprrrrrrsssssstttttttttuuuvwwxyyz')
INITIAL=chars('aaaaaaaabbbccccddddeeffffgghhhhhhhiiiiiiijllmmmmnnnoooooopppprrssssssssstttttttttttttuuuwww'+'wwwwwxy')
CAP=chars('AAAAAABCCDEFGHHHHHIIIIIIIIJKLMNNOPQRS'+'SSSSTTTTTTTTTUVWWWWWXYZ')
BEGIN=.81*INITIAL+.125*CAP+.065*dist({226:61,13:6,'(':7,'"':5,39:3,'-':3,'_':8,10:3,'*':4})
JOINS=dist({'s':6,'t':7,'d':2,'l':3,'m':2,'v':2,'r':2})


def after(b):
    if b==13: return .996*chars('\n')+.004*BEGIN
    if b==10: return .63*BEGIN+.21*dist({13:9,10:1})+.16*CAP
    if b==226: return dist({128:990,129:4,130:3,131:3})
    if b==128: return dist({153:30,156:24,157:25,148:14,152:3,147:1,166:2,162:1})
    if b in (156,152): return .70*CAP+.24*INITIAL+.06*BEGIN
    if b==153: return .86*JOINS+.14*SPACE
    if b==148: return .67*BEGIN+.25*CAP+.08*SPACE
    if b==157: return .88*SPACE+.12*BEGIN
    if b in b'.!?': return dist({32:42,13:17,10:3,226:29,34:3,39:2,')':2,'.':2})
    if b in b',;:': return dist({32:70,13:9,10:2,226:14,34:3,39:2})
    if b in b'0123456789': return .5*chars('0123456789')+.5*SPACE
    if b in (39,34): return .44*BEGIN+.32*JOINS+.24*SPACE
    if b==32: return BEGIN
    return .54*BEGIN+.29*SPACE+.17*SPELL


class Field:
    def __init__(self,d):
        pre=defaultdict(Counter)
        suf=defaultdict(Counter)
        vocab=vocabulary()
        # Internal apostrophes can be ASCII or U+2019 in the emitted distribution.
        for w,m in sorted(vocab.items()):
            for i in range(1,len(w)+1):
                c=w[i:i+1]
                pre[w[:i]][c]+=m
                for j in range(1,min(4,i)+1):
                    suf[w[i-j:i]][c]+=m**.41
        def transitions(h):
            v=np.zeros(256)
            for c,m in sorted(h.items()):
                if not c: v+=m*SPACE
                elif c=="'":
                    v[226]+=.78*m
                    v[39]+=.22*m
                else: v[ord(c)]+=m
            return unit(v)
        fallback=.73*SPELL+.27*SPACE
        def tail(w):
            p=fallback
            for k in range(1,min(len(w),4)+1):
                s=w[-k:]
                if s not in suf: continue
                h=suf[s]
                u=sum(h.values())
                a=u/(u+(28 if k==1 else 15))
                p=(1-a)*p+a*transitions(h)
            return p
        table=[]
        for b in range(256):
            c=chr(b).lower()
            table.append(tail(c) if b<128 and c.isalpha() else after(b))
        priority=[(sum(h.values())**.7,'p',w) for w,h in pre.items()]
        priority+=[(1.4*sum(h.values())**.87,'s',w) for w,h in suf.items() if len(w)>1]
        self.index={}
        for _,tag,w in sorted(priority,key=lambda e:(-e[0],e[1],e[2]))[:d-256]:
            p=tail(w)
            if tag=='p':
                h=pre[w]
                u=sum(h.values())
                # Preserve an open-vocabulary escape for inflections and unknown words.
                a=.82*u/(u+18)
                p=a*transitions(h)+(1-a)*p
            self.index[tag,w]=len(table)
            table.append(p)
        if len(table)!=d: raise ValueError('incomplete field')
        self.vocab=len(vocab)
        # Full support for all bytes, including unrecognized text or arbitrary binaries.
        p=.9945*np.stack(table)+.004*(.65*SPELL+.35*SPACE)+.0015/256
        if not np.allclose(p.sum(axis=1),1,rtol=0,atol=1e-13):
            raise ValueError('mass')
        z=np.log(p)
        self.y=z-z.mean(axis=1,keepdims=True)
        self.bias=np.log(.6*BEGIN+.25*SPELL+.145*SPACE+.005/256)
        self.bias-=self.bias.mean()

    def encode(self,data):
        word=''
        last=b''
        out=[]
        for b in data:
            last=(last+bytes([b]))[-3:]
            if 65<=b<=90 or 97<=b<=122:
                word=(word+chr(b).lower())[-32:]
                i=self.index.get(('p',word))
                if i is None:
                    for width in range(min(4,len(word)),1,-1):
                        i=self.index.get(('s',word[-width:]))
                        if i is not None: break
                out.append(i if i is not None else b)
            else:
                if b==39 or last==b'\xe2\x80\x99':
                    word+="'"
                elif b not in (226,128):
                    word=''
                out.append(b)
        return np.asarray(out,dtype=np.int32)
