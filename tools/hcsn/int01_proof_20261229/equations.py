"""Integer refinement of the parsed instructions. Every checked operation needs a range argument."""
from ssa import *


def eq(x,y):
    return f'(= {x} {y})'


def rng(x,lo,hi):
    return f'(and (<= {lo} {x}) (<= {x} {hi}))'


def define(x,val,sort='Int'):
    return f'(define-fun {x} () {sort} {val})'


def declare(names,sort='Int'):
    return [f'(declare-const {x} {sort})' for x in names]


def limbs(values):
    return '(+ '+' '.join(f'(* {B**j} {v})' for j,v in enumerate(values))+')'


def codes(i,j):
    return [f'v{x}' for x in range(i,j+1)]


def window(p,name,i,j):
    picked=[a for a in p.code[name] if a.dest!='_' and i<=int(a.dest[1:])<=j]
    need([a.dest for a in picked]==codes(i,j),'complete range')
    return picked


class Terms:
    """Define the actual parsed SSA expressions. OR abstraction is allowed in zero-tests only."""
    def __init__(self,rows,cuts=None):
        self.defs=[]
        self.safe=[]
        self.stores=[]
        self.const={}
        self.seen=[]
        self.cuts=cuts or {}
        for row in rows:
            self.emit(row)

    def emit(self,row):
        k,op,args=row.dest,row.op,row.args
        self.seen.append(row.line)
        if op=='const':
            self.const[k]=row.imm
            expr=str(row.imm)
        elif op in ('int.add.checked','int.sub.checked','int.mul.checked'):
            sym={'int.add.checked':'+','int.sub.checked':'-','int.mul.checked':'*'}[op]
            expr=f'({sym} {args[0]} {args[1]})'
        elif op in ('int.add.wrap','int.sub.wrap'):
            sym='+' if op=='int.add.wrap' else '-'
            expr=f'(mod ({sym} {args[0]} {args[1]}) {M})'
        elif op in ('int.shr.checked','int.shl.checked'):
            count=self.const.get(args[1])
            if count is None:
                need(k=='v241' and args[1]=='v240' and 'shift' in self.cuts,'specialized shift')
                count=self.cuts['shift']
                self.safe.append(eq(args[1],count))
            need(0<=count<64,'shift count')
            sym='div' if op=='int.shr.checked' else '*'
            expr=f'({sym} {args[0]} {1<<count})'
        elif op=='bit.and':
            mask=self.const[args[1]]
            need(mask in (1,31,B-1),'low mask')
            expr=f'(mod {args[0]} {mask+1})'
        elif op=='bit.not':
            expr=f'(- {M-1} {args[0]})'
        elif op=='bit.or':
            if k=='v318':
                need(args==('v317','v310'),'non-overlap proof site')
                self.safe.extend([eq('(mod v317 4294967296)',0),rng('v310',0,B-1)])
                expr=f'(+ {args[0]} {args[1]})'
            else:
                need(k in ['v303','v304','v321'],'zero predicate OR')
                expr=f'(ite (and (= {args[0]} 0) (= {args[1]} 0)) 0 1)'
        elif op=='select':
            expr=f'(ite {args[0]} {args[1]} {args[2]})'
        elif op.startswith('compare.') or op.startswith('bool.'):
            pre={'eq':'=','ne':'distinct','lt':'<','le':'<=','and':'and','or':'or'}[op.split('.')[1]]
            expr=f'({pre} {args[0]} {args[1]})'
        elif op=='buffer.store.u64.be':
            self.stores.append(args)
            return
        elif op=='buffer.len':
            expr={'v0':'n','v1':'m'}[args[0]]
        elif op=='buffer.load.u64.be':
            need(args[0]=='v9' and self.const[args[1]] in range(0,40,8),'load')
            expr=['hi','lo','raw','tau','dt'][self.const[args[1]]//8]
        else:
            raise ValueError(op)
        self.defs.append(define(k,expr,'Bool' if row.sort=='bool' else 'Int'))
        if row.sort in INTEGERS and op not in ('const','buffer.len','buffer.load.u64.be'):
            self.safe.append(rng(k,0,(1<<WIDTH[row.sort])-1))


def verify_guards(p,vc):
    # Branch targets and their exact edge substitutions are independently checked.
    transfers=[
        ('entry','decode',['v0','v1']),
        ('decode','drive',['v10','v12','v14','v16','v18','v20']),
        ('drive','tau',['v31','v32','v33','v38','v35','v36']),
        ('tau','elapsed',codes(41,46)),
        ('elapsed','product',codes(52,57))]
    names=['n','m','hi','lo','raw','tau','dt']
    defs=declare(names)
    safe=[]
    conditions=[]
    for j,(src,dest,wanted) in enumerate(transfers,1):
        condition,edges=p.edges[src]
        need(edges==[(dest,wanted),('bad'+str(j),[])],'guard binding')
        terms=Terms(p.code[src])
        defs.extend(terms.defs)
        safe.extend(terms.safe)
        for dst,actual in zip(p.args[dest],wanted,strict=True):
            if p.types[dst] in INTEGERS:
                defs.append(define(dst,actual))
        conditions.append(condition)
        err='bad'+str(j)
        ret=p.edges[err]
        need(len(p.code[err])==1 and ret==(None,[(None,[p.code[err][0].dest])]) and
             p.code[err][0].imm==j,'status path')
    guard=[rng(v,0,M-1) for v in names]
    defs.extend([define('X',f'(+ (* {M} (ite (< hi {M//2}) hi (- hi {M}))) lo)'),
                 define('D',f'(ite (< raw {M//2}) raw (- raw {M}))')])
    valid=['(and (= n 40) (= m 24))',rng('X',f'(- {M})',M),rng('D',f'(- {H})',H),rng('tau',1,T),rng('dt',1,M-1)]
    def chain(predicates):
        out='0'
        for j,k in reversed(list(enumerate(predicates,1))):
            out=f'(ite {k} {out} {j})'
        return out
    claims=safe+[eq(c,v) for c,v in zip(conditions,valid,strict=True)]+[eq(chain(conditions),chain(valid))]
    vc.check('guard_priority','QF_LIA',defs,guard,claims)
    a=Terms(window(p,'product',66,78))
    defs+=a.defs
    claims=a.safe+[eq(f'(+ X {M})',limbs(codes(71,73))),eq('v63',f'(+ D {H})'),
                   eq(f'(* v63 {F})',limbs(['v66','v76','v78'])),rng('v73',0,2),rng('v63',0,2*H),
                   eq('v64','tau'),eq('v65','dt'),eq('v61','hi'),eq('v62','lo')]
    claims+=[rng(k,0,B-1) for k in ['v71','v72','v73','v76','v78']]
    vc.check('unsigned_bias','QF_LIA',defs,guard+conditions,claims)
    need([p.ops[k].args[1] for k in ['v12','v14','v16','v18','v20']]==['v11','v13','v15','v17','v19'] and
         [p.ops[k].imm for k in ['v11','v13','v15','v17','v19']]==[0,8,16,24,32],'read offsets')
    return set(a.seen)


def verify_front(p,vc,*,positions=range(1,131)):
    # All legal counter values. No data limb is instantiated.
    rows=window(p,'divide',219,242)+window(p,'divide',290,290)
    names=codes(205,209)
    guard=[rng(v,0,B-1) for v in names]
    cond,edges=p.edges['divide']
    need(edges[0]==('roundout',['v203','v280','v284','v288','v274','v275','v276'])
         and edges[1]==('divide',['v203','v224']+codes(205,212)+['v280','v284','v288','v274','v275','v276']),
         'iteration transfer')
    for k in positions:
        t=Terms(rows,{'shift':(k-1)%32})
        defs=declare(names)+[define('N',limbs(names)),define('v204',k)]+t.defs
        i,r=divmod(k-1,32)
        lower=limbs(names[:i]) if i else '0'
        above=limbs(names[i+1:]) if i<4 else '0'
        defs.extend([define('prior',f'(+ (* {B>>(r+1)} {above}) (div v241 2))'),
                     define('suffix',f'(+ {lower} (* {B**i} (mod {names[i]} {1<<r})))'),
                     define('nextPrefix','(+ (* 2 prior) v242)')])
        claims=t.safe+[eq('v224',k-1),eq('v226',(k-1)//32),eq('v238',names[(k-1)//32]),rng('v242',0,1),
                       eq(cond,'true' if k==1 else 'false'),
                       eq('N',f'(+ (* {1<<(k-1)} nextPrefix) suffix)'),
                       rng('suffix',0,(1<<(k-1))-1),rng(f'(+ (* {1<<(k-1)} v242) suffix)',0,(1<<k)-1),
                       eq('N',f'(+ (* {1<<k} prior) (* {1<<(k-1)} v242) suffix)')]
        vc.check(f'prefix_{k:03d}','QF_LIA',defs,guard,claims)
    return set(t.seen)


def verify_body(p,vc):
    unit=window(p,'divide',219,223)
    a=Terms(unit+window(p,'divide',243,254))
    old=codes(216,218)
    new=['v245','v249','v253']
    defs=declare(old+['v242'])+[define('R',limbs(old))]+a.defs
    guard=[rng(v,0,B-1) for v in old]+[rng('v242',0,1),rng('R',0,MAX-1)]
    vc.check('remainder_shift','QF_LIA',defs,guard,a.safe+[eq('v254',0),eq(limbs(new),'(+ (* 2 R) v242)')]+
             [rng(v,0,B-1) for v in new])
    b=Terms(unit+window(p,'divide',255,277))
    den=codes(210,212)
    selected=codes(274,276)
    trial=['v258','v264','v270']
    defs=declare(den+new)+[define('W',limbs(den)),define('U',limbs(new))]+b.defs
    guard=[rng(k,0,B-1) for k in den+new]+[rng('W',2,MAX),rng('U',0,'(- (* 2 W) 1)')]
    claims=b.safe+[eq('v273','(>= U W)'),eq('v277','(ite (>= U W) 1 0)'),
                   eq(limbs(trial),f'(+ (- U W) (* {B**3} v272))'),
                   eq(limbs(selected),'(- U (ite (>= U W) W 0))'),
                   rng(limbs(selected),0,'(- W 1)')]+[rng(k,0,B-1) for k in selected]
    vc.check('borrow_and_select','QF_LIA',defs,guard,claims)
    c=Terms(unit+window(p,'divide',278,289))
    q=codes(213,215)
    qnew=['v280','v284','v288']
    defs=declare(q+['v277'])+[define('Q',limbs(q))]+c.defs
    guard=[rng(k,0,B-1) for k in q]+[rng('Q',0,2*M),rng('v277',0,1)]
    claims=c.safe+[eq('v289',0),eq(limbs(qnew),'(+ (* 2 Q) v277)')]+[rng(v,0,B-1) for v in qnew]
    vc.check('quotient_shift','QF_LIA',defs,guard,claims)
    return set(a.seen+b.seen+c.seen)


def verify_round(p,vc):
    t=Terms(p.code['roundout'])
    need(t.stores==[('v291','v334','v316'),('v291','v335','v318'),('v291','v336','v333')]
         and [t.const[k] for k in ['v334','v335','v336']]==[0,8,16]
         and p.ends['roundout']=='ret(v337)' and t.const['v337']==0,'write order and return')
    for k,target in [('v303','v304'),('v304','v305'),('v321','v323')]:
        need([i.dest for i in p.code['roundout'] if k in i.args]==[target],'zero-test use')
        if target!='v304':
            need(p.ops[target].op=='compare.ne' and p.ops[target].args==(k,'v298') and
                 t.const['v298']==0,'only zero test')
    q=codes(292,294)
    r=codes(295,297)
    defs=declare(q+r)+[define('Q',limbs(q)),define('R',limbs(r))]+t.defs
    defs.extend([define('A',limbs(['v310','v313','v315'])),define('signedX',f'(- A {M})'),
                 define('signedP',f'(ite (< signedX 0) (- (div (- signedX) {F})) (div signedX {F}))')])
    guard=[rng(v,0,B-1) for v in q+r]+[rng('Q',0,2*M),rng('R',0,MAX-1)]
    claims=t.safe+[eq('A',f'(+ Q (ite (and (< Q {M}) (> R 0)) 1 0))'),
                   rng('A',0,2*M),eq('v324',f'(and (< A {M}) (distinct (mod A {F}) 0))'),
                   eq('v331',f'(+ signedP {H})'),rng('signedP',f'(- {H})',H),
                   eq(f'(+ (* v316 {M}) v318)',f'(mod signedX {M*M})'),eq('v333',f'(mod signedP {M})')]
    vc.check('two_signed_truncations','QF_LIA',defs,guard,claims)
    return set(t.seen)


def verify_product(p,vc):
    rows=window(p,'product',79,202)
    c={k:p.ops[k].imm for k in codes(66,70)}
    need(list(c.values())==[0,1,32,B,B-1] and p.ops['v202'].imm==130,'seed constants')
    end=p.edges['product']
    need(end[0] is None and len(end[1])==1,'one loop entry')
    dest,args=end[1][0]
    need(dest=='divide' and args[:2]==['v60','v202'] and args[10:]==['v66']*6,'seed state')
    num=args[2:7]
    den=args[7:10]
    # The unrestricted carries below are algebraic witnesses. No arithmetic on arbitrary
    # machine words is assumed to be exact before the separate bounds checks.
    bounds={k:(v,v) for k,v in c.items()}
    for k in ['v71','v72','v73','v76','v78']:
        bounds[k]=(0,B-1)
    bounds.update(v64=(1,T),v65=(1,M-1))
    defs=declare(['v64','v65','v71','v72','v73','v76','v78'])+[define(k,v) for k,v in c.items()]
    splits=[]
    ranges={}
    j=0
    while j<len(rows):
        row=rows[j]
        dest,op=row.dest,row.op
        if op=='const':
            need(dest=='v202','only counter constant')
            j+=1
            continue
        x,y=row.args
        _,a=bounds[x]
        _,b=bounds[y]
        if op=='bit.and':
            nxt=rows[j+1]
            need(c[y]==B-1 and nxt.op=='int.shr.checked' and nxt.args==(x,'v68'),'exact split pair')
            high=nxt.dest
            bounds[dest]=(0,B-1)
            bounds[high]=(0,a//B)
            splits.append([dest,high,x])
            # z = low + B*high is a consequence of euclidean_split.
            defs+=declare([high])+[define(dest,f'(- {x} (* {B} {high}))')]
            j+=2
            continue
        need(op in ('int.add.checked','int.mul.checked'),'product operation')
        sym='+' if op=='int.add.checked' else '*'
        limit=(a+b) if sym=='+' else a*b
        need(0<=limit<M,('u64 intermediate',dest,limit))
        bounds[dest]=(0,limit)
        ranges.setdefault((sym,a,b,limit),[]).append(dest)
        defs.append(define(dest,f'({sym} {x} {y})'))
        j+=1
    need(len(splits)==30 and all(bounds[v][1]<B for v in num+den),'normal limbs')
    vc.check('euclidean_split','QF_LIA',declare(['z']),[rng('z',0,M-1)],
             [eq('z',f'(+ (mod z {B}) (* {B} (div z {B})))'),rng(f'(mod z {B})',0,B-1),
              rng(f'(div z {B})',0,B-1)])
    # Each range template is universal in the pair of actual operand bounds.
    for j,((sym,a,b,limit),sites) in enumerate(ranges.items()):
        vc.check(f'product_range_{j:02d}','QF_NIA' if sym=='*' else 'QF_LIA',declare(['x','y']),
                 [rng('x',0,a),rng('y',0,b)],[rng(f'({sym} x y)',0,limit)])
    lost=['v102','v120','v134','v158','v176','v190']
    x=limbs(codes(71,73))
    y=limbs(['v66','v76','v78'])
    vc.check('full_product_ring','QF_NIA',defs,[],[
        eq(f'(+ {limbs(num)} (* {B**5} (+ {" ".join(lost)})))',f'(+ (* v64 {x}) (* v65 {y}))'),
        eq(limbs(den),'(+ v64 v65)')],ring=True)
    return set(i.line for i in rows),dict(split_pairs=splits,
        limits=[dict(op=sym,x=a,y=b,upper=end,sites=sites) for (sym,a,b,end),sites in ranges.items()],
        discarded=lost,num=num,den=den,maximum=max(b[1] for k,b in bounds.items() if k not in ('v64','v65')))
