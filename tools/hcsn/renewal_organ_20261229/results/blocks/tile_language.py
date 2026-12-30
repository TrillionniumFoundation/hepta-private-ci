"""Closed bilingual proposal gate for Tile Lab. No command implies external permission."""
import sys,math,hashlib,re,unicodedata
from dataclasses import dataclass
from pathlib import Path
import numpy as np
FIELDS='move commit cancel undo redo amend pending undoable redoable blocked unique one'.split()
PROGRAMS=('stage','replace','commit','cancel','undo','redo')
# Six independent conjunction heads. The bias is odd; a missing required cue costs two;
# a conflicting command or an unresolved negative costs four.
ROWS=(
( 2,-4,-4,-4,-4,-4,-4, 0, 0,-4, 2,-3),
( 2,-4,-4,-4,-4, 2, 2, 0, 0,-4, 2,-7),
(-4, 2,-4,-4,-4,-4, 2, 0, 0,-4, 0,-3),
(-4,-4, 2,-4,-4,-4, 2, 0, 0,-4, 0,-3),
(-4,-4,-4, 2,-4,-4,-4, 2, 0,-4, 0,-3),
(-4,-4,-4,-4, 2,-4,-4, 0, 2,-4, 0,-3))
def spec(b):
    gesture=list(map(bool,b[:5]))
    edit,pending,undo,redo,stop,unique=b[5:11]
    if stop or sum(gesture)!=1:return 'reject'
    g=gesture.index(True)
    if g==0:
        if not unique or edit!=pending:return 'reject'
        return 'replace'if edit else'stage'
    if edit:return 'reject'
    if g<=2:return ('commit','cancel')[g-1] if pending else'reject'
    if pending or not (undo,redo)[g-3]:return 'reject'
    return ('undo','redo')[g-3]
def choose(s):
    positive=np.flatnonzero(s>0)
    return PROGRAMS[int(positive[0])]if len(positive)==1 else'reject'

class Heads:
    def __init__(self,blocks,hcsn):
        sys.path[:0]=[str(blocks),str(hcsn)]
        import world_coords as coords
        x=np.arange(4096,dtype=np.int64)
        bits=(x[:,None]>>np.arange(12))&1
        inp=np.column_stack([x%64,x//64,x*0,x*0])
        target=bits@np.asarray(ROWS,dtype='i8').T
        evidence={}
        for scale,(w,d)in coords.SPECS.items():
            # Same five-tick pulse carrier as the coordinate readout. No training samples.
            v=coords.syn.pulses().astype('f8')
            G=np.zeros((6,41),dtype='f8')
            for a in range(12):
                j,k=divmod(a,6)
                G[:,10*j+k]=np.array(ROWS)[:,a]*math.sqrt(d)/(v[j]-v[-1])
            G[:,-1]=-G.sum(axis=1);G=G.astype('<f4')
            y=coords.state(inp,w,d)@G.T*np.float32(d**-.5)
            z=coords.state(inp,w,d,forget=True)@G.T*np.float32(d**-.5)
            assert np.array_equal(np.rint(y),target)and not np.rint(z).any()
            self.gate=np.rint(y).astype('<i2')
            self.erased=np.rint(z).astype('<i2')
            evidence[scale]=dict(sha256=hashlib.sha256(G.tobytes()).hexdigest(),worst=float(np.max(abs(y-target))),
                margin=float(np.min(abs(y[2048:]))),verified=int(y.size),erased_positive=int((self.erased>0).sum()))
        assert all(spec(bits[k])==choose(self.gate[k])for k in range(2048,4096))
        self.evidence=evidence
    def read(self,bits,arm='weights'):
        b=list(map(int,bits))
        assert len(b)==12 and b[11]==1 and set(b)<={0,1}
        if arm=='no_negation':b[9]=0
        if arm=='no_referent':b[10]=1
        if arm=='reset':b[6:9]=[0,0,0]
        addr=sum(z<<i for i,z in enumerate(b))
        if arm=='logic':return spec(b)
        return choose((self.erased if arm=='erase'else self.gate)[addr])

SOURCES={'leftmost':'leftmost','far left':'leftmost','left most':'leftmost','furthest left':'leftmost',
    'rightmost':'rightmost','far right':'rightmost','right most':'rightmost','furthest right':'rightmost',
    'topmost':'topmost','highest':'topmost','uppermost':'topmost','bottommost':'bottommost','lowest':'bottommost',
    '最左侧':'leftmost','最左边':'leftmost','最靠左':'leftmost','最左':'leftmost','最右侧':'rightmost','最右边':'rightmost',
    '最靠右':'rightmost','最右':'rightmost','最上面':'topmost','最上方':'topmost','最高':'topmost','最上边':'topmost',
    '最下面':'bottommost','最下方':'bottommost','最低':'bottommost','最下边':'bottommost'}
DIR={'up':'up','upward':'up','upwards':'up','down':'down','downward':'down','downwards':'down',
 'left':'left','right':'right','右':'right','左':'left','上':'up','下':'down'}
NUM={n:i for i,t in enumerate([('zero','零','0'),('one','一','1'),('two','二','两','2'),('three','三','3'),('four','四','4')])for n in t}
ORD='zero one two three four'.split()
def choice(v):return '(?:'+'|'.join(map(re.escape,sorted(v,key=len,reverse=True)))+')'
N=choice(NUM);S=choice(SOURCES);D=choice(DIR)
# Only lexical slots are populated by regular patterns. Selection and control scope are read by the six heads.
EN1=r'(?:please |kindly |please, |could you please )?(?:move|shift|slide|drag|nudge|push) (?:the )?('+S+r') (?:block|tile|square|cube) '
EN2=r'(?:please )?(?:move|shift|slide|drag|nudge|push) (?:the )?(?:block|tile|square|cube) (?:on the |at the )?('+S+r') '
MEASURE='('+N+r') (?:spaces?|cells?|squares?|steps?|places?)'
WAY=r'(?:to the )?('+D+r')'
CN1=r'(?:请|请你|帮我|麻烦你|麻烦|请帮我)?(?:把|将|让)?('+S+r')(?:的|那|那个|的那)?(?:方块|块|积木|方格|格子|那块积木|个方块)'
CN2=r'(?:向|朝|往)?('+D+r')(?:边|面|方)?(?:挪动|移动|滑动|拖动|平移|挪|移|推|拖)?('+N+r')(?:个)?(?:格|步|格子)'
CONTROL={
 'commit':('apply','apply it','apply the move','confirm the move','go ahead with this move','confirm','confirm it',
           '确认','确认移动','确认这次移动','执行这一步','就这样移动','确定应用'),
 'cancel':('discard','discard it','cancel','cancel the move','drop this draft','never mind','cancel this move',
           '取消','取消这次移动','不要了','取消刚才的提议','丢弃草稿','算了'),
 'undo':('undo','undo it','undo that','undo the last move','take back that move','put it back',
          '撤销','撤回','撤回刚才的移动','撤销上一步','回到上一步'),
 'redo':('redo','redo it','redo that','redo the last move','restore that move','重做','恢复上一步','重做刚才的移动')}
VOC={v:k for k,a in CONTROL.items()for v in a}
NEG=('do not ','never ',"don't ",'not ','请不要','千万别','不要','不许','别','不准')
AMEND=('instead, ','instead ','actually, ','actually ','change it to ','change that to ','改为','改成','还是','换成')
def normalize(text):
    s=' '.join(unicodedata.normalize('NFKC',text).casefold().replace('’',"'").split())
    if s[-1:]in ('.','。','!'):s=s[:-1].strip()
    return s
def stripword(text,choices):
    for q in choices:
        if text.startswith(q):return text[len(q):].strip(),True
    return text,False

def motion(text,implied):
    for p in [EN1,EN2,r'()']:
        for pat,rev in [(MEASURE+' '+WAY,True),(WAY+r' (?:by )?'+MEASURE,False)]:
            m=re.fullmatch(p+pat,text)
            if m:
                s,a,b=m.groups()
                if rev:a,b=b,a
                return SOURCES.get(s,implied),DIR[a],NUM[b]
    for prefix in [CN1,'()']:
        for extra in [r'(?:移动|挪动|平移|挪|移)?','']:
            m=re.fullmatch(prefix+extra+CN2,text)
            if m:
                s,a,b=m.groups();return SOURCES.get(s,implied),DIR[a],NUM[b]
    return None

@dataclass(frozen=True)
class Reading:
    signal:str=''
    source:str=''
    direction:str=''
    n:int=0
    amendment:bool=False
    blocked:bool=True
    def canonical(self):
        return 'Move the '+self.source+' block '+ORD[self.n]+' '+('space'if self.n==1 else'spaces')+' '+self.direction+'.'

def parse(text,pending=None):
    t=normalize(text)
    if len(t)>180 or not t:return Reading()
    if t in VOC:return Reading(signal=VOC[t],blocked=False)
    # An explicit "not X, instead Y" retracts only X. No general negation cancellation.
    if t.count(',')==1:
        left,right=map(str.strip,t.split(','))
        first,neg=stripword(left,NEG)
        a=motion(first,None)if neg else None
        corr,amend=stripword(right,AMEND)
        if a and a[0]and amend:
            b=motion(corr,a[0])
            if b and b[0]and b[2]and a!=b:
                return Reading('move',*b,pending is not None,False)
            return Reading()
    t,amend=stripword(t,AMEND)
    t,neg=stripword(t,NEG)
    if t in VOC:return Reading(signal=VOC[t],amendment=amend,blocked=neg)
    m=motion(t,pending if amend else None)
    if m and m[0]and m[2]:return Reading('move',*m,amend,neg)
    return Reading()

def unique(src,b):
    if src not in ('leftmost','rightmost','topmost','bottommost'):return False
    vals=[(x if src=='rightmost'else-x if src=='leftmost'else z if src=='topmost'else-z)for x,z in b]
    return vals.count(max(vals))==1
def features(v,view,held=False):
    en=view['enabled']
    return tuple(v.signal==x for x in FIELDS[:5])+(v.amendment,en['commit'],en['undo'],en['redo'],
            v.blocked or (held and v.signal=='commit'),unique(v.source,view['board']),True)
