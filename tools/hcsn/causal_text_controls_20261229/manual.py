"""A fixed English byte predictor. It has no book reader, training method or mutable cache."""
import re
import numpy as np

# Authored relative strengths, not measured frequencies. No names or quotations.
GROUPS = {
    "determiner": [
        (75,"the"), (42,"a"), (13,"an this that his her their"),
        (8,"these those your my some all every any no each another such its our both many much"),
        (3,"either neither few enough several certain half next other same whole least last more most own"),
    ],
    "subject": [
        (38,"i he she it"), (27,"you they we"), (15,"what who there"),
        (9,"one something nothing everything anything someone somebody everybody nobody none anyone myself"),
        (5,"herself himself yourself ourselves itself themselves whichever whatever whoever which"),
    ],
    "object": [
        (20,"him me them"),(6,"mine yours ours hers theirs whom others"),
    ],
    "aux": [
        (40,"was is"),(18,"had would were be have are did do could"),
        (10,"can must should will has been am shall"),(5,"might may being does ought"),
    ],
    "link": [
        (60,"and"),(28,"but or"),(16,"as if when then so"),
        (9,"because than though while how why where whether"),
        (3,"although unless before after once until since while however even whenever"),
    ],
    "prep": [
        (54,"to of"),(30,"in for with"),(19,"at on by from"),
        (11,"about into up out down over under through between off before after without"),
        (5,"like among against across along behind beside above near beyond around inside outside towards"),
    ],
    "adverb": [
        (35,"not"),(15,"very now just again quite too still"),
        (7,"only really always here never well rather also indeed first soon little back far away"),
        (4,"hardly ever quickly suddenly slowly perhaps certainly almost already just yet nearly directly"),
        (3,"instead often sometimes together right later almost exactly quietly finally long quite plainly"),
    ],
    "say": [
        (40,"said"),(12,"say asked thought told replied answered"),
        (6,"heard cried began called exclaimed shouted whispered repeated saying speak spoke"),
        (3,"ask answer tell think know wonder meant continued replied talking talking called tried laughed"),
    ],
    "verb": [
        (12,"went go see looked got made came found saw make"),
        (6,"come look get take put give going want felt kept seem seemed began saw took done left"),
        (4,"ran started let turned stood set sat knew asked leave tell having thinking hear grew try"),
        (3,"kept use find given keep stop noticed drew read remember knew wish sit understand return"),
        (3,"jumped moved stopped hold doing write walk hold held understand sleep help wanted pass played"),
        (2,"turn want watch open gave waited reached coming took getting trying looking calling wondered"),
        (2,"feel brought happening happen walk asked run become learned took sat found decided turned"),
    ],
    "adjective": [
        (12,"little great good old very long new small first other"),
        (7,"large poor much young sure high strange dear nice last far different"),
        (4,"big bad short black white red green blue true right wrong next real glad afraid"),
        (3,"best pretty more clear beautiful close full dark fine happy sad ready important many"),
        (3,"quite low second hard sometimes best wide alone deep interesting quiet sorry kind"),
    ],
    "noun": [
        (9,"time way thing things head day people man house place hand word words"),
        (5,"face room eyes door moment voice child girl boy woman friend name question side end"),
        (4,"book hands world thought water story street night moment mind part minute work piece"),
        (3,"mother father children sister brother men feet school table ground tree year heart"),
        (3,"morning minutes mouth animal dog cat town country person home garden air sun point"),
        (3,"answer line window horse foot bed life reason sound light bit friends hours nose"),
        (2,"minute place round head sound number story reason hour right left letter picture"),
        (2,"city chair dog floor road box day wall back part sort shape bottom top people"),
    ],
    "number": [(5,"two three four five six seven eight nine ten hundred thousand")],
    "interjection": [(12,"oh yes no well ah please"),(4,"why dear perhaps really indeed now")],
}

# Multipliers over the generic lexicon, conditional on the last complete word.
TRANSITIONS = {
    "determiner":{"noun":7,"adjective":5,"number":3,"determiner":.12,"aux":.2},
    "subject":{"aux":8,"say":6,"verb":5,"adverb":2,"subject":.15,"determiner":.3},
    "aux":{"verb":5,"adverb":5,"adjective":3,"aux":1.6,"say":2},
    "noun":{"prep":4,"link":4,"aux":4,"verb":2.5,"say":2},
    "link":{"subject":5,"determiner":3,"adverb":2},
    "prep":{"determiner":5,"subject":2,"object":6,"noun":2},
    "adjective":{"noun":8,"link":2,"prep":2},
    "adverb":{"adjective":3,"verb":3,"say":2,"aux":2},
    "say":{"subject":6,"determiner":4,"object":3,"prep":2},
    "verb":{"determiner":3,"object":6,"prep":4,"adverb":2},
    "object":{"prep":4,"link":4,"adverb":2},
    "to":{"verb":7,"say":4,"determiner":3},
}
FOLLOW = {
    "a":"nrtlsidym","b":"ealruio","c":"hoaeikrt","d":"eioaruy",
    "e":"rdnstlmv","f":"oreitl","g":"heroiua","h":"eiaout",
    "i":"nstclrgd","j":"uoae","k":"eisno","l":"leiyoad",
    "m":"eaoiuy","n":"dgetoski","o":"unrfmwst","p":"leoaipr",
    "q":"u","r":"eioatsdy","s":"theoisau","t":"hieoartu",
    "u":"trsnldge","v":"eioua","w":"haoeir","x":"tpcie",
    "y":"oieas","z":"eia",
}
VOCAB={}
for group,tiers in GROUPS.items():
    for weight,tokens in tiers:
        for token in tokens.split():
            if token not in VOCAB or VOCAB[token][0]<weight:
                VOCAB[token]=(weight,group)


def compile_rules(previous):
    # Vocabulary prefix -> 26 possible letters or a word ending.
    tree={}
    factors=TRANSITIONS.get(previous,{})
    for word,(strength,group) in VOCAB.items():
        weight=strength*factors.get(group,1.)
        for i in range(len(word)+1):
            nxt=ord(word[i])-97 if i<len(word) else 26
            tree.setdefault(word[:i],np.zeros(27))[nxt]+=weight
    for vector in tree.values():
        vector/=vector.sum()
        vector.flags.writeable=False
    return tree


TABLE={k:compile_rules(k) for k in ("",*TRANSITIONS)}
LETTERS=re.compile(rb"[A-Za-z]+")
BASE=np.zeros(26)
for i,c in enumerate("etaoinshrdlucmfwypvbgkjqxz"):
    BASE[ord(c)-97]=1/(3+i)**1.15
BASE/=BASE.sum()
MISC={32:27,13:2,10:1,46:4,44:5,33:1,63:1,59:1,58:1,39:1,34:1,45:1,40:1,41:1,226:4}


def group_of(word):
    if word=="to":
        return "to"
    group=VOCAB.get(word,(0,""))[1]
    return group if group in TABLE else ""


def spelling(prefix):
    distribution=np.zeros(27)
    distribution[:26]=BASE
    if not prefix:
        return distribution
    ranking=FOLLOW[prefix[-1]]
    directed=np.zeros(26)
    for j,c in enumerate(ranking):
        directed[ord(c)-97]=1/(1+j)
    strength=.985 if prefix[-1]=="q" else .68
    distribution[:26]=(1-strength)*BASE+strength*directed/directed.sum()
    stop=(.05,.08,.17,.24,.27,.32,.33,.35)[min(len(prefix),8)-1]
    if prefix.endswith(("ing","ed","ly","er","es","tion","ers","ful","ness","est")):
        stop=.62
    if prefix[-1] in "qjv":
        stop=.01
    if prefix in ("th","sh","ch","wh","qu"):
        stop=.005
    distribution[:26]*=1-stop
    distribution[26]=stop
    return distribution


def token_end(prefix_length):
    e={32:75,13:5 if prefix_length<50 else 12,10:1,44:8,46:5,33:1,63:1,59:1,
       58:1,45:1,41:.5,39:.5,34:.5,226:4}
    return e


def predict(context):
    """Return normalized P(next byte | nonempty local prefix), never a logit."""
    if not isinstance(context,bytes) or not 1<=len(context)<=64:
        raise ValueError("prefix")
    dist=np.zeros(256)
    def add(table,mass=1.):
        scale=mass/sum(table.values())
        for k,v in table.items():
            dist[k]+=scale*v
    last=context[-1]
    if last==13:
        add({10:999,32:1})
    elif last==226:
        add({128:99,129:1})
    elif context.endswith(b"\xe2\x80"):
        add({152:12,153:21,156:30,157:27,147:2,148:6,166:2})
    elif last>=192 or (len(context)>=2 and context[-2]>=224 and 128<=last<192):
        dist[128:192]=1/64
    elif last in (46,33,63,44,59,58):
        add({32:74,13:7,10:1,226:16 if last!=44 else 6,41:1,34:1,46:1})
    elif context.endswith((b"\xe2\x80\x9d",b"\xe2\x80\x99")):
        add({32:50,13:9,44:2,46:2,226:2,115:15,116:10,109:4,114:3,108:4,118:2})
    elif 48<=last<=57:
        add({**{c:1 for c in range(48,58)},32:5,46:3,44:1,13:1,41:1,58:1})
    else:
        tokens=LETTERS.findall(context)
        continuing=(65<=last<=90 or 97<=last<=122)
        fragment=tokens.pop().decode().lower() if continuing else ""
        prev=group_of(tokens[-1].decode().lower()) if tokens else ""
        seq=spelling(fragment)
        lexical=TABLE[prev].get(fragment)
        if lexical is not None:
            mix=.85 if not fragment else .80 if len(fragment)<=2 else .75
            seq=mix*lexical+(1-mix)*seq
        extra=0.
        if not continuing:
            if last==10:
                extra=.26
                add({13:13,10:2,32:4,226:6,40:1},extra)
            elif last==32:
                extra=.064
                add({226:12,34:1,40:2,32:2,45:1,49:1},extra)
            else:
                extra=.10
                add(MISC,extra)
        if continuing:
            upper=.65 if len(fragment)>=2 and context[-2:].isupper() else .002
        else:
            opening=context.endswith((b"\xe2\x80\x9c",b"\xe2\x80\x98"))
            start=bool(re.search(rb"[.?!][ \t\r\n]+$",context))
            upper=.75 if opening or start else .27 if last==10 else .065
        dist[97:123]+=(1-extra)*(1-upper)*seq[:26]
        dist[65:91]+=(1-extra)*upper*seq[:26]
        add(token_end(len(context)),(1-extra)*seq[26])
    # Independent low-mass escape for unlisted punctuation and uncommon spellings.
    add(MISC,.005)
    dist[97:123]+=.006*BASE
    dist[65:91]+=.001*BASE
    dist+=.001/256
    return dist/dist.sum()
