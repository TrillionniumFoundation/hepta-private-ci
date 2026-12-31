"""Hand-assigned 512 x 16 sign control. No formula evaluation. See SHEET_PLAN_ZH."""
from pathlib import Path
import sys,re,json,hashlib,functools,unicodedata
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from sheet_split import check,sha,canonical
LABELS='idle sum mean count extremes math lookup keep prune parse join fill sort calendar block boundary'.split()
# Sparse categorical lexical synapses. No labels, learned optimizer or question identifiers.
GROUPS=[
'',
'sum sums summing total totals totaling totalling subtotal sumifs sumif sumproduct combined aggregate',
'average averages averaging averageif averageifs mean median',
'count counts counting counted countif countifs counta countblank frequency frequencies numberof occurrences occurrence repeated repeats',
'min minimum lowest smallest max maximum highest largest minimums maximums longest shortest recent',
'subtract subtracting subtraction minus difference differences deduct divide divided divisor ratio rate multiply multiplying multiplied product percentage percentages plus percent quotient round',
'lookup lookups vlookup hlookup xlookup find finding search searching match matches matching matched index compare comparing retrieve retrieving corresponding crossreference',
'unique distinct list filter filtering filtered keep include containing contains criteria select isolate',
'remove removing removal deletes delete deleting deleted drop discard eliminate exclude duplicates duplicate nonblank blank blanks clear',
'extract extracted extracting split separate separating parse parsing trim trimming substring character characters string strings left right mid delimiter delimited digits letters capitalize uppercase lowercase firstword replace replacing removed',
'concat concatenate concatenation combining combine combines merge merging append joining join joined textjoin',
'copy copies copied copying populate filled fill filling forward paste pasting insert inserting inserted move moving moved replicate transpose transfer',
'sort sorted sorting order ascending descending reorder arrange ordering rank ranking',
'weekday weeknum workday date dates time times month months year years day days hour hours minutes duration today deadline elapsed',
'not never avoid except without excludeonly cannot dont',
'but however rather instead'
]
LEX={word:j for j,group in enumerate(GROUPS) for word in group.split()}
def packets():
    words=[]
    for s in range(32):
        old,inv=s&15,s>>4
        for e in range(16):
            echo=e==old
            if e==15:n,k,w,b=0,0,0,0
            elif e==14:n,k,w,b=16|old,0,0,0
            elif e==0:n,k,w,b=s,0,0,0
            else:
                n,k=e,e
                w=12 if inv else (2 if echo else 6)
                b=inv
            words.append((n<<11)|(k<<7)|(w<<2)|(b<<1)|int(k!=0))
    return words
def weights():
    return (np.unpackbits(np.array(packets(),dtype='>u2').view(np.uint8)).reshape(512,16).astype('<f4')*2-1).astype('<f4')
def digest():
    return dict(bits=sha(weights().tobytes()),lex=sha(canonical(LEX)),hia=sha((ROOT/'sheet_control.hepta').read_bytes()))
def events(sentence):
    text=unicodedata.normalize('NFKC',sentence).casefold().replace("don't",'dont')
    for w in re.findall(r"[a-z]+|[.!?;]",text):
        if w in '.!?;':yield 15
        elif w in LEX:yield LEX[w]
        else:yield 0
class Native:
    """HIA v9 official register interpreter, CPU. No native code generation assumed."""
    def __init__(self,deps):
        deps=Path(deps).resolve()
        c=json.loads((ROOT/'compiler.json').read_bytes())
        check(c['repository']=='TrillionniumFoundation/Hepta'and c['commit']=='632c7a928a762b2de842fed56f4d658ad07ff675','compiler')
        for name,oid in c['files'].items():
            b=(deps/name).read_bytes()
            check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid,name)
        sys.path.insert(0,str(deps))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_runtime import _Machine
        self.program=assemble_program((ROOT/'sheet_control.hepta').read_text())
        self.machine=_Machine
        self.steps=self.invoked=self.calls=0
        self.reset()
        self.run=functools.lru_cache(maxsize=65536)(self._one)
        for key,module in sys.modules.copy().items():
            if key.startswith('hepta.'):check(Path(module.__file__).resolve().is_relative_to(deps),'module')
    def reset(self):self.vm=self.machine(self.program,1000000,4096,None,256)
    def _one(self,func,a,b):
        if self.vm.steps>999000:self.reset()
        v=self.vm.steps
        out=self.vm.invoke(self.vm.functions[func],(a,b))[0]
        self.steps+=self.vm.steps-v
        self.invoked+=1
        return out
    def __call__(self,func,a,b):
        self.calls+=1
        return self.run(func,a,b)
    def details(self):
        return dict(hia_program=self.program.sha256,calls=self.calls,distinct=self.invoked,steps=self.steps)
def calculate(text,mode='coupled',engine=None,matrix=None):
    ev=list(events(text))
    check(len(ev)<4096,'text cap')
    if mode=='mute':ev=[]
    if mode=='reverse':ev.reverse()
    if matrix is None:key=packets()
    else:
        check(matrix.shape==(512,16)and np.isfinite(matrix).all()and (matrix!=0).all(),'matrix')
        key=[int(v)for v in np.packbits(matrix>0,axis=1).view('>u2').ravel()]
    state=0;history=[0]*16
    for e in ev:
        if mode=='reset':state=0
        at=state*16+e
        if engine is not None:
            value=engine('address',state,e)
            check(value==at,'address')
            at=value
        word=key[at]
        state=word>>11
        k=(word>>7)&15
        if word&1:
            h=history[k]
            amount=(word>>2)&31
            after=h+(amount<<16 if word&2 else amount)
            if engine is not None:
                new=engine('append',h,word)
                check(new==after,'trace')
                after=new
            history[k]=after
    return {k:max(-24,min(20,(h&65535)-(h>>16)))for k,h in zip(LABELS,history)}