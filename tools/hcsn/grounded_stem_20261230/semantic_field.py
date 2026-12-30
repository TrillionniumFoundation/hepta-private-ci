"""Explicit functional evidence. No labels or exemplar addresses in the relation field."""
from functools import lru_cache
import re
from desktop_expand import STRICT,title

# Sources identify why a relation was admitted. Only literal host tokens are
# rewritten. No learned embeddings, ID lookup or hidden inference service.
SOURCES=('manual','seen-0003','seen-0004')
RULES=(
 ('seen-0003','effects','fx'),('seen-0003','clockwise','cw'),('seen-0003','counterclockwise','ccw'),
 ('seen-0003','automatically','auto'),('seen-0003','vertical','vertically'),
 ('seen-0003','horizontal','horizontally'),('seen-0003','similarity','similarities'),
 ('seen-0003','discard','delete'),('seen-0003','cropped','crop'),
 ('seen-0004','playback','play pause'),('seen-0004','website','webpage'),
 ('seen-0004','web page','webpage'),('seen-0004','link','hyperlink'),
 ('seen-0004','start','begin'),('seen-0004','back','previous'),('seen-0004','redo','redoes'),
 ('seen-0004','append','add'),('seen-0004','preserve','keep'),
 ('manual','effect','effects'),('manual','remove','delete'),('manual','erase','delete'),
 ('manual','create','new'),('manual','insert','add'),('manual','plus','add'),
 ('manual','minus','subtract'),('manual','options','settings'),('manual','preferences','settings'),
 ('manual','configure','settings'),('manual','search','find'),('manual','locate','find'),
 ('manual','reload','refresh'),('manual','stop','halt'),('manual','duplicate','copy'),
 ('manual','directory','folder'),('manual','exit','quit'),('manual','restore','reset'),
 ('manual','fullscreen','full screen'),('manual','zoom in','magnify'),
 ('manual','print preview','preview print'),('manual','move forward','next'),
 ('manual','return','back'),('manual','centre','center'),('manual','colour','color'),
 ('manual','grey','gray'),('manual','favourite','favorite'),('manual','customize','customise'),
 ('manual','maximize','maximise'),('manual','minimize','minimise'),
 ('manual','synchronize','sync'),('manual','information','info'),('manual','picture','image'),
 ('manual','document','file'),('manual','sound','audio'),('manual','help','assistance'),
 ('manual','fit to window','fit window'),('manual','raise','increase'),('manual','lower','decrease'),
 ('manual','bigger','larger'),('manual','smaller','reduce'),('manual','enable','activate'),
 ('manual','disable','deactivate'),('manual','select all','choose all'),
 ('manual','switch on','turn on'),('manual','switch off','turn off'))
# Single word mappings form equivalence groups. Phrases rewrite left to right.
TYPES={
 'toggle button':{'toggle button'},'window button':{'push button','button'},
 'button':{'push button','toggle button','button','push button menu'},
 'menu item':{'menu item','radio menu item','check menu item'},'menu':{'menu'},
 'tab':{'page tab'},'dropdown':{'combo box'},'combo box':{'combo box'},
 'checkbox':{'check box','check menu item'},'radio button':{'radio button','radio menu item'},
 'option':{'menu item','check menu item','radio menu item','radio button','list item'},
 'list item':{'list item','table cell'},'settings item':{'list item','tree item'},
 'tree item':{'tree item','table cell'},'label':{'label','static'},'link':{'link'},
 'tool':{'toggle button','push button','button'},'text field':{'text','entry'},
 'slider':{'slider'},'heading':{'heading'},'icon':{'icon','image','toggle button','push button'}}
TYPE=re.compile(r'^(?:the |a |an )?('+'|'.join(sorted(TYPES,key=len,reverse=True))+
    r') (?:for|that|to|with|showing|listing|identifying|used|which|displaying|allowing|controlling)\b')
FILL=set('a an the of and or which on for to from with in into onto in by at as your this that these '
         'those current all its it their is are can using use used ctrl alt option command panel control '
         'workbench available level operation property section already selection selected'.split())
CONTRAST=(('next','previous'),('forward','back'),('left','right'),('up','down'),('top','bottom'),
          ('first','last'),('more','less'),('increase','decrease'),('horizontal','vertical'),
          ('enable','disable'),('start','stop'),('show','hide'),('open','close'),('undo','redo'),
          ('zoom in','zoom out'),('clockwise','counterclockwise'),('foreground','background'))
def stem(w):
    if len(w)<=3:
        return w
    if w.endswith('ies') and len(w)>5:
        w=w[:-3]+'y'
    elif w.endswith(('xes','ches','shes','sses')) and len(w)>5:
        w=w[:-2]
    elif w.endswith('s') and not w.endswith(('ss','us','is')):
        w=w[:-1]
    if w.endswith('ing') and len(w)>5:
        w=w[:-3]
    elif w.endswith('ed') and len(w)>4:
        w=w[:-2]
    if len(w)>3 and w[-1]==w[-2] and w[-1] not in 'sl':
        w=w[:-1]
    return w[:-1] if len(w)>3 and w.endswith('e') else w


FILL={stem(w) for w in FILL}
COMMAND={'open','switch','save','toggle','reload','zoom','flip','discard','stop','automatically','rotate','launch','select','close','copy','export','import','search','print'}



def normalize(s):
    return ' '.join(re.findall(r'\w+',title(s).replace('_',' ')))


ALIAS={}
PHRASES=[]
for source,phrase,dest in RULES:
    if source not in SOURCES or phrase==dest:
        raise ValueError('unknown relation provenance')
    a=[stem(w) for w in phrase.split()]
    b=[stem(w) for w in dest.split()]
    if len(a)==len(b)==1:
        x=ALIAS.get(a[0],a[0])
        y=ALIAS.get(b[0],b[0])
        for k in tuple(ALIAS):
            if ALIAS[k]==x:
                ALIAS[k]=y
        ALIAS[a[0]]=ALIAS[b[0]]=y
    else:
        PHRASES.append((re.compile(r'(?<!\w)'+re.escape(phrase)+r'(?!\w)'),dest))


@lru_cache(maxsize=16384)
def terms(s,aliases):
    s=normalize(re.sub(r'\s*\((?:ctrl|shift|alt|cmd)[^)]*\)\s*',' ',s,flags=re.I))
    if aliases:
        for replace,dest in PHRASES:
            s=replace.sub(dest,s)
    return tuple(ALIAS.get(t,t) if aliases else t for w in s.split() if (t:=stem(w)) not in FILL)


@lru_cache(maxsize=8192)
def context(q):
    v=normalize(q)
    m=TYPE.match(v)
    kind=m[1] if m else None
    trigger=(bool(m) or v.split(' ',1)[0] in COMMAND) and not any(c in q for c in "\"“”'‘’:")
    active=v[m.end():].strip() if m else v
    return kind,trigger,active


def conflicting(query,label):
    q=' '+normalize(query)+' '
    c=' '+normalize(label)+' '
    for a,b in CONTRAST:
        left,right=' '+a+' ',' '+b+' '
        if ((left in q and right not in q and right in c and left not in c)
            or (right in q and left not in q and left in c and right not in c)):
            return True
    return False


def row(q,node,aliases=True):
    label,role,_,old=node
    kind,trigger,active=context(q)
    words=terms(active,aliases)
    keys=terms(label,aliases)
    shared=set(words)&set(keys)
    n=len(shared)
    full=bool(keys) and set(keys)<=set(words)
    typed=kind is not None
    compatible=typed and role in TYPES[kind]
    endpoint=-1 if kind=='menu' else 0
    anchor=bool(keys and words and keys[endpoint]==words[endpoint])
    if not typed and trigger:
        trigger=bool((full and (n>=2 or len(words)<=2 or anchor or words[0] in {'toggl','switch'}))
                     or (n>=2 and anchor))
    bits=(0,trigger,n>=1,n>=2,n>=3,full,anchor,compatible,typed and not compatible,
          conflicting(active,label))
    return tuple(old)+tuple(map(int,bits))


def dictionary_row(q,node,dictionary):
    label,role,_,old=node
    pair=dictionary.get(title(q))
    direct=bool(pair and tuple(pair)==(title(label),role))
    return tuple(old)+(int(direct),)+(0,)*9


# First nine bits exactly reproduce Strict64 including the state veto.
# Added columns are dictionary, syntax, 1/2/3 common tokens, complete
# label, endpoint token, matching type, wrong type, conflicting modifier.
ZERO=(0,)*9
REL=(0,1536,512,256,128,512,64,128,-4096,-4096)
WEIGHTS=(ZERO[:-1]+(-4096,)+(2048,)+(0,)*9, STRICT+(0,)*10,
         ZERO[:-1]+(-4096,)+REL, ZERO+REL)
D=len(WEIGHTS[0])
