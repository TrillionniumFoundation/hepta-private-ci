"""Lexical events and the seven explicit signed-weight decision fields."""
import math,re,sys,json,unicodedata,itertools,base64,hashlib
from pathlib import Path
from functools import lru_cache
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
ROLES={
 'source':(
 'first direct after_verb marked early relation distance ordinal in_reference possessive repeated one',
 (16,6,8,6,6,-10,-18,-4,-8,-4,4,-7)),
 'anchor':(
 'after nearest spatial first marked last quantity preoccupied directional_forwards named tail one',
 (10,8,10,-2,6,4,-20,-6,6,4,2,-9)),
 'orientation':(
 'before_anchor adjacent relation edge_anchor compound corner after_action before_object adverb remote opposite_side one',
 (6,6,6,8,4,4,4,-14,-16,-8,-10,-7)),
 'vertical':(
 'spatial stack_layer placed_on height on_top under lift flat up_down vertical_word horizontal one',
 (6,10,8,6,8,6,4,-20,-6,6,-4,-13)),
 'offset':(
 'towards ref on_edge block_count gap adjacent horizontal vertical exact halfway far one',
 (2,8,4,10,6,6,2,4,2,-10,-4,-7)),
 'corner':(
 'boundary both corner table without_ref center next_to other_anchor absolute slot_specific distance one',
 (6,2,10,8,6,4,-12,-8,4,-6,-6,-7)),
 'between':(
 'multi between gap either aligned relative distance equal near pair both one',
 (6,16,4,2,-6,-6,-4,8,2,4,4,-13))}
def mask(*x):
    if len(x)!=11:raise ValueError('bad arity')
    return 2048+sum(int(bool(v))<<i for i,v in enumerate(x))
def dot(v,k):
    return sum(x for j,x in enumerate(v)if (k>>j)&1)
def digest(b):return hashlib.sha256(b).hexdigest()
def build(roles=ROLES):
    from process_life import frozen,compile_gate
    o={}
    for key,(names,w)in roles.items():
        raw=frozen(w,names.split())
        m=json.loads(raw);m['scan']={}
        for n in (24,30,38):
            a,p=compile_gate(raw,n)
            if p['margin']<.9 or any(dot(w,k)!=z for k,z in enumerate(a.tolist())):raise ValueError('field')
            m['scan'][str(n)]=p
        o[key]=m
    return (json.dumps(o,sort_keys=True,indent=1)+'\n').encode()
def read(path):
    import struct
    u=json.loads(path.read_bytes())
    if set(u)!=set(ROLES):raise ValueError('keys')
    g={}
    for k,p in u.items():
        w=p['coefficients']
        if p['names']!=ROLES[k][0].split()or len(w)!=12:raise ValueError('features')
        g[k]=[dot(w,i)for i in range(4096)]
        if not all(digest(struct.pack('<4096h',*g[k]))==p['scan'][str(n)]['sha']for n in (24,30,38)):
            raise ValueError('mismatch')
    return g
NAMES=('adidas','bmw','burger','coke','esso','heineken','hp','mcdonalds','mercedes','nvidia',
       'pepsi','shell','sri','starbucks','stella','target','texaco','toyota','twitter','ups')
EXTRA=('adidas addidas addidas adiddas adias','bmw','burger burgerking burgar king bk','cola coca coke cocacola','esso eeso exxon',
       'heineken heiniken heinken heinekin heniken','hp hewlett packard','mcdonald mcdonalds mcdonaldsi mcdonalds mcd mcdonals macdonalds mcdonalda',
       'mercedes benz mercedesbenz mercedez mercedees','nvidia nvida nvideia nivida nividia nvidea invidia','pepsi pepsicola pepsie',
       'shell shells','sri sir srl','starbucks starbuck starbuscks','stella artois stellas','target targets targetted','texaco taxaco',
       'toyota toyata toyoto','twitter twiter tweeter bird','ups')
ALIASES={name:i for i,s in enumerate(EXTRA)for name in s.split()}
NUM='zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty'.split()
ORD='zero first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth twentieth'.split()
MARK={'block','box','cube','number','symbol','logo','digit','piece','square','tile','brick','no','marked','labeled','says','labelled'}
VERBS={'take','get','drop','place','move','position','put','lay','shift','slide','lift','set','relocate','push','align','drag','bring','grab','transfer','stack','put','pick','pull','add','rest','make','reposition','turn','moving','placing','rotate','stacking','use','placeing'}
LINK={'of','on','onto','at','to','beneath','by','beside','under','over','below','above','touching','next','against','behind','between','from','touches','meets','touch','with','besides','below','top','near','alongside','between','than','past','bordering','directly'}
UNITS={'spaces','space','blocks','inches','inch','block','squares','boxes','tiles','box','units','unit','length','lengths','width','widths','positions','steps','spot','spots','step','distance','places','place','cubes','times'}
VECTORS={'right':(1,0),'rightmost':(1,0),'east':(1,0),'eastern':(1,0),'left':(-1,0),'leftmost':(-1,0),'west':(-1,0),'western':(-1,0),
    'below':(0,-1),'under':(0,-1),'underneath':(0,-1),'beneath':(0,-1),'down':(0,-1),'south':(0,-1),'bottom':(0,-1),'lower':(0,-1),'front':(0,-1),'toward':(0,-1),
    'north':(0,1),'top':(0,1),'above':(0,1),'up':(0,1),'upper':(0,1),'behind':(0,1),'back':(0,1),'rear':(0,1),'higher':(0,1),'over':(0,1),
    'northeast':(1,1),'northwest':(-1,1),'southeast':(1,-1),'southwest':(-1,-1)}
del VECTORS['toward']
def count(x):
    if x in ORD:return ORD.index(x)
    if x in NUM:return NUM.index(x)
    if re.fullmatch(r'[0-9]{1,3}(st|nd|rd|th)?',x):return int(re.match('[0-9]+',x).group())
def tokens(s):
    s=unicodedata.normalize('NFKC',s).casefold().replace('’',"'")
    s=re.sub(r"\b([a-z0-9]+)'s\b",r"\1 's",s)
    for pat,v in ((r'\b(?:coca|coco)[ -]?cola\b','coke'),(r'\b(?:burger|burgar) +king\b','burger'),
                  (r'\b(?:stella) +artois\b','stella'),(r'\bmercedes[ -]?benz\b','mercedes'),
                  (r'\b(?:mc|mac) *donald[ ]*(?:s|\x27s)?\b','mcdonalds'),
                  (r'\bh[ .-]+p\b','hp'),(r'\bb[ .-]+m[ .-]+w\b','bmw'),(r'\bu[ .-]+p[ .-]+s\b','ups'),
                  (r'\bs[ .-]+r[ .-]+i\b','sri'),(r'\b(?:left|right)(?=hand|side|edge|corner)',r'\g<0> ')):
        s=re.sub(pat,v,s)
    return tuple(re.findall(r"'s|[0-9]+(?:st|nd|rd|th)?|[a-z]+|[,;.!?]",s))
def distance(t,i):
    if i<0 or i>=len(t):return False
    x=t[i]
    if count(x)is None:return False
    l=t[i-1]if i else '';r=t[i+1]if i+1<len(t)else''
    return (r in UNITS and (r not in MARK or l not in VERBS|MARK))or r in ('away','degrees','clockwise','rows','more')
def identities(t,kind,n):
    r=[]
    for i,x in enumerate(t):
        if kind=='digit':
            q=count(x)
            if q is not None and 1<=q<=n:r.append((i,q-1))
        if kind=='logo' and x in ALIASES and ALIASES[x]<n:r.append((i,ALIASES[x]))
    return r
if __name__=='__main__':sys.stdout.buffer.write(build())
