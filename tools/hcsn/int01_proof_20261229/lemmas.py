"""Composition lemmas for the exact integer interpretation of the source program."""
from equations import *

def compose(vc):
    # Input algebra, size of the biased numerator and exit from the five-limb accumulator.
    guard=[rng('t',1,T),rng('e',1,M-1),rng('a',0,2*M),rng('b',0,2*M)]
    defs=declare(['t','e','a','b'])+[define('W','(+ t e)'),define('N','(+ (* t a) (* e b))')]
    vc.check('biased_weighted_bound','QF_NIA',defs,guard,[rng('W',2,MAX),
        rng('N',0,f'(* {2*M} W)'),rng('N',0,(1<<130)-1),
        eq(f'(- N (* {M} W))',f'(+ (* t (- a {M})) (* e (- b {M})))')],ring=True)
    vc.check('no_discarded_bits','QF_LIA',declare(['L','C','N']),
             [rng('N',0,(1<<130)-1),'(>= L 0)','(>= C 0)',eq('N',f'(+ L (* {B**5} C))')],
             [eq('C',0),eq('N','L'),eq(f'(div N {1<<130})',0),eq('(div N 1)','N')])
    vc.check('split_monotone','QF_LIA',declare(['lo','hi']),[rng('lo',0,'hi'),rng('hi',0,M-1)],
             [f'(<= (div lo {B}) (div hi {B}))'])
    # Two nonnegative Euclidean decompositions define the same quotient at adjacent cuts.
    vc.check('cut_unique','QF_NIA',declare(['p','a','b','r','s']),
             ['(> p 0)',rng('r',0,'(- p 1)'),rng('s',0,'(- p 1)'),eq('(+ (* a p) r)','(+ (* b p) s)')],
             [eq('a','b'),eq('r','s')])
    vc.check('seed','QF_LIA',declare(['W']),[rng('W',2,MAX)],[eq('0','(+ (* 0 W) 0)'),rng(0,0,'(- W 1)')])
    # Q never needs more than 66 bits. The bound follows from the original numerator.
    vc.check('prefix_quotient_bound','QF_NIA',declare(['P','Q','R','W','N']),
             [rng('W',2,MAX),rng('N',0,f'(* {2*M} W)'),rng('P',0,'N'),rng('R',0,'(- W 1)'),
              eq('P','(+ (* Q W) R)')],[rng('Q',0,2*M)])
    vc.check('scaled_prefix_le_total','QF_NIA',declare(['P','s','l','N']),
             [rng('s',1,1<<130),rng('l',0,'(- s 1)'),'(>= N 0)',eq('N','(+ (* P s) l)')],
             [rng('P',0,'N')])
    defs=declare(['Q','R','W','bit'])+[define('P','(+ (* Q W) R)'),define('U','(+ (* 2 R) bit)')]
    guard=[rng('W',2,MAX),rng('R',0,'(- W 1)'),rng('bit',0,1),rng('Q',0,2*M)]
    vc.check('shift_below_twice','QF_LIA',declare(['W','R','bit']),guard[:3],
             [rng('(+ (* 2 R) bit)',0,'(- (* 2 W) 1)')])
    for g in (0,1):
        defs2=defs+[define('nextQ',f'(+ (* 2 Q) {g})'),define('nextR',f'(- U (* W {g}))')]
        vc.check('canonical_update_'+str(g),'QF_NIA',defs2,guard+['(>= U W)' if g else '(< U W)'],
                 [eq('(+ (* 2 P) bit)','(+ (* W nextQ) nextR)'),rng('nextR',0,'(- W 1)')],ring=True)
    # Signed quotient from the biased floor Q and nonnegative R. This is truncation toward zero.
    for neg in (False,True):
        defs=declare(['Q','R','W'])+[define('Z',f'(+ (* (- Q {M}) W) R)'),
            define('corr',f'(ite (and (< Q {M}) (> R 0)) 1 0)'),define('X',f'(- (+ Q corr) {M})'),
            define('left','(- Z (* X W))')]
        guard=[rng('Q',0,2*M),rng('W',2,MAX),rng('R',0,'(- W 1)'),
               f'(< Q {M})' if neg else f'(>= Q {M})']
        claims=['(< Z 0)','(<= X 0)','(<= left 0)','(> left (- W))'] if neg else [
                '(>= Z 0)','(>= X 0)','(>= left 0)','(< left W)']
        vc.check('toward_zero_'+('negative' if neg else 'nonnegative'),'QF_NIA',defs,guard,claims,ring=True)


def bit_lemmas(vc):
    z='(_ bv0 64)'
    def bv(n):
        return f'(_ bv{n} 64)'
    defs=declare(['x','y'],'(_ BitVec 64)')
    claims=[eq(f'(= (bvor x y) {z})',f'(and (= x {z}) (= y {z}))'),
            eq('(bvnot x)',f'(bvsub {bv(M-1)} x)'),
            eq(f'(bvor (bvshl x {bv(32)}) (bvand y {bv(B-1)}))',
               f'(bvadd (bvshl x {bv(32)}) (bvand y {bv(B-1)}))')]
    for shift in [1,5,32]:
        claims.append(eq(f'(bvand x {bv((1<<shift)-1)})',f'(bvurem x {bv(1<<shift)})'))
    for shift in sorted({*range(32),32}):
        claims.append(eq(f'(bvlshr x {bv(shift)})',f'(bvudiv x {bv(1<<shift)})'))
    for shift in [5,27,32]:
        claims.append(eq(f'(bvshl x {bv(shift)})',f'(bvmul x {bv(1<<shift)})'))
    octets=[f'((_ extract {63-8*i} {56-8*i}) x)' for i in range(8)]
    expr=octets[-1]
    for x in reversed(octets[:-1]):
        expr=f'(concat {x} {expr})'
    claims.append(eq(expr,'x'))
    vc.check('bit_and_byte_refinements','QF_BV',defs,[],claims)


def glue(p,vc):
    # Independent width and unsigned encoding lemmas for the two external representations.
    for width in (64,128):
        modulus=1<<width
        middle=modulus//2
        defs=declare(['x','u'])+[define('word',f'(mod x {modulus})'),
                                  define('signed',f'(ite (>= u {middle}) (- u {modulus}) u)')]
        vc.check('two_complement_'+str(width),'QF_LIA',defs,
                 [rng('x',f'(- {middle})',middle-1),rng('u',0,modulus-1)],
                 [eq('x',f'(ite (>= word {middle}) (- word {modulus}) word)'),
                  eq('u',f'(mod signed {modulus})')])
    defs=declare(['h','l'])+[define('raw',f'(+ (* h {M}) l)')]
    vc.check('split_signed_high','QF_LIA',defs,[rng('h',0,M-1),rng('l',0,M-1)],[
        eq(f'(+ (* {M} (ite (< h {M//2}) h (- h {M}))) l)',
           f'(ite (< raw {M*M//2}) raw (- raw {M*M}))')])
    loads=[ins for block in p.code.values() for ins in block if ins.op=='buffer.load.u64.be']
    stores=[ins for block in p.code.values() for ins in block if ins.op=='buffer.store.u64.be']
    need(len(loads)==5 and len(stores)==3 and all(i in p.code['decode'] for i in loads)
         and all(i in p.code['roundout'] for i in stores),'only allowed accesses')
    def coverage(operations,size):
        lanes=[]
        for row in operations:
            start=p.ops[row.args[1]].imm
            need(start is not None and 0<=start and start+8<=size,'buffer range')
            lanes.append(f'(ite {rng("index",start,start+7)} 1 0)')
        return '(+ '+' '.join(lanes)+')'
    vc.check('byte_footprint','QF_LIA',declare(['index']),[rng('index',0,39)],[
        eq(coverage(loads,40),1),eq(coverage(stores,24),'(ite (< index 24) 1 0)')])
    # The exact limit on the drive and exact scale relate the biased product to signed Q61.
    defs=declare(['X','d','t','e'])+[define('W','(+ t e)'),define('a',f'(+ X {M})'),
        define('b',f'(* (+ d {H}) {F})'),define('N','(+ (* t a) (* e b))')]
    vc.check('input_to_numerator','QF_NIA',defs,
             [rng('X',f'(- {M})',M),rng('d',f'(- {H})',H),rng('t',1,T),rng('e',1,M-1)],
             [rng('a',0,2*M),rng('b',0,2*M),eq(f'(- N (* {M} W))',f'(+ (* t X) (* e d {F}))')],ring=True)
    # Mean and signed correction meet the exact specification, including negative fractions.
    for neg in [False,True]:
        defs=declare(['Q','W','R'])+[define('N','(+ (* Q W) R)'),define('Z',f'(- N (* {M} W))'),
             define('A',f'(+ Q (ite (and (< Q {M}) (> R 0)) 1 0))'),define('X',f'(- A {M})')]
        guard=[rng('W',2,MAX),rng('R',0,'(- W 1)'),rng('Q',0,2*M),f'(< Q {M})' if neg else f'(>= Q {M})']
        # Positive magnitude quotient inequalities characterize truncation without division by a variable.
        numerator='(- Z)' if neg else 'Z'
        signed='(- X)' if neg else 'X'
        vc.check('quotient_spec_'+str(int(neg)),'QF_NIA',defs,guard,[
            f'(>= {signed} 0)',f'(<= (* W {signed}) {numerator})',
            f'(< {numerator} (* W (+ {signed} 1)))',rng('X',f'(- {M})',M)],ring=True)
