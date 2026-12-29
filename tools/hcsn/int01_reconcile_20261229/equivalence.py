"""Integer decomposition linking the exact Rust temporal kernel to the HIA Q61 contract."""
import argparse
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.path.insert(0,str(HERE.parent/'int01_proof_20261229'))
from solver import Obligations,need,sha
from edge_job import GATE,UPSTREAM,source
from endpoints import F,H,S,T,OUT

INTEGRAL='ec346a6b615a683e60dffb864ba601b8c87626d8ab419650d650f7abfe1bbab6'
A=1<<102
I=1<<127


def integer(x):
    return f'(- {-x})' if isinstance(x,int) and x<0 else str(x)


def bound(x,lo,hi):
    return f'(and (<= {integer(lo)} {x}) (<= {x} {integer(hi)}))'


def variables(symbols,**definitions):
    return [f'(declare-const {v} Int)' for v in symbols.split()]+[
        f'(define-fun {k} () Int {v})' for k,v in definitions.items()]


def sign(remainder,numerator):
    return f'(and (=> (>= {numerator} 0) (>= {remainder} 0)) (=> (<= {numerator} 0) (<= {remainder} 0)))'


def terms(engine):
    # Positive clock epochs leave the single largest unsigned dt as a scalar-only endpoint.
    engine.check('clock','QF_LIA',variables('t0 t1'),[bound('t0',1,S-1),bound('t1','(+ t0 1)',S-1)],
                 [bound('(- t1 t0)',1,S-2)])
    ds=variables('x d t e',drive=f'(* {F} d)',den='(+ t e)',delta='(- x drive)',
                 num='(* t delta)',average='(+ (* t x) (* e drive))')
    guards=[bound('x',-S,S),bound('d',-H,H),bound('t',1,T),bound('e',1,S-1)]
    claims=[bound('drive',-S,S),bound('den',2,2*S-1),bound('delta',-2*S,2*S),
            bound('num',1-A,A-1),'(= average (+ num (* den drive)))',
            bound('average',f'(- (* {S} den))',f'(* {S} den)')]
    engine.check('arithmetic','QF_NIA',ds,guards,claims,ring=True)
    # Rust signed quotient and remainder: take Euclidean magnitudes and restore the sign.
    ds=variables('num den k r',mag='(ite (< num 0) (- num) num)',
                 quotient='(ite (< num 0) (- k) k)',remainder='(ite (< num 0) (- r) r)')
    guards=[bound('num',1-A,A-1),bound('den',2,2*S-1),'(>= k 0)',bound('r',0,'(- den 1)'),
            '(= mag (+ (* k den) r))']
    claims=['(= num (+ (* quotient den) remainder))',sign('remainder','num'),
            bound('remainder','(- 1 den)','(- den 1)'),bound('quotient',1-A,A-1),
            bound('quotient',-I,I-1),bound('remainder',-I,I-1)]
    engine.check('rust_division','QF_NIA',ds,guards,claims,ring=True)
    ds=variables('drive den q r',base='(+ drive q)',num='(+ (* q den) r)',
                 full='(+ (* drive den) num)')
    guards=[bound('drive',-S,S),bound('q',1-A,A-1),bound('r','(- 1 den)','(- den 1)'),bound('den',2,2*S-1)]
    claims=['(= full (+ (* base den) r))',bound('base',1-2*A,2*A-1),bound('base',1-I,I-2)]
    engine.check('substitution','QF_NIA',ds,guards,claims,ring=True)
    ds=variables('base den r',value='(+ (* base den) r)',
                 corrected='(ite (and (> base 0) (< r 0)) (- base 1) (ite (and (< base 0) (> r 0)) (+ base 1) base))',
                 rem='(+ r (* (- base corrected) den))')
    guards=[bound('base',1-2*A,2*A-1),bound('den',2,2*S-1),bound('r','(- 1 den)','(- den 1)')]
    claims=['(= value (+ (* corrected den) rem))',sign('rem','value'),bound('rem','(- 1 den)','(- den 1)'),
            bound('corrected',-I,I-1),bound('(- corrected base)',-1,1)]
    for name,branch in [('decrement','(and (> base 0) (< r 0))'),
                        ('increment','(and (< base 0) (> r 0))'),
                        ('unchanged','(not (or (and (> base 0) (< r 0)) (and (< base 0) (> r 0))))')]:
        engine.check(name,'QF_NIA',ds,guards+[branch],claims,ring=True)
    ds=variables('a b ra rb den',value='(+ (* a den) ra)')
    guards=['(>= den 1)','(= value (+ (* b den) rb))',
            *[bound(v,'(- 1 den)','(- den 1)') for v in ('ra','rb')],sign('ra','value'),sign('rb','value')]
    engine.check('unique_signed_quotient','QF_NIA',ds,guards,['(= a b)','(= ra rb)'],ring=True)
    ds=variables('q den r',value='(+ (* q den) r)')
    guards=['(> den 0)',bound('r','(- 1 den)','(- den 1)'),sign('r','value'),
            bound('value',f'(- (* {S} den))',f'(* {S} den)')]
    engine.check('bounded_state','QF_NIA',ds,guards,[bound('q',-S,S)],ring=True)
    ds=variables('state',mag='(ite (< state 0) (- state) state)',
                 projection=f'(ite (< state 0) (- (div mag {F})) (div mag {F}))',
                 r=f'(- state (* projection {F}))')
    claims=[bound('projection',-H,H),bound('projection',-(1<<63),(1<<63)-1),
            bound('r',1-F,F-1),sign('r','state')]
    engine.check('projection','QF_LIA',ds,[bound('state',-S,S)],claims)
    # These two different states collapse to the same Q24, yet yield different projections next time.
    for name,t,e,x,d in [('memory',T,T//3,F+F//3,0),('prediction',30001,1,F+(4*F)//30001,-3)]:
        f=lambda v:f'(div (+ (* {t} {v}) {integer(d*F*e)}) {t+e})'
        ds=variables('x',other='(+ x 1)',next0=f('x'),next1=f('other'))
        engine.check(name+'_witness','QF_LIA',ds,[f'(= x {x})'],
                     ['(= (mod x 2) 0)',f'(= (div x {F}) 1)',f'(= (div other {F}) 1)',
                      f'(= next0 {F-1})',f'(= next1 {F})',f'(= (div next0 {F}) 0)',f'(= (div next1 {F}) 1)'])


def prove(repo,later=None,export=None):
    gate=(repo/'tools/hcsn/int01_owner_20261229/vm_gate.rs').read_bytes()
    need(sha(gate)==GATE,'gate')
    info=json.loads((OUT/'JOB.json').read_text())
    need(info['integrate_sha256']==INTEGRAL and info['gate_sha256']==GATE,'exact function')
    if later:
        constants,integral,_=source(repo,later)
        need(sha(integral.encode())==INTEGRAL and 'const F: i128 = 1_i128 << FRACTION_BITS;' in constants,
             'upstream source')
    engine=Obligations(export,timeout=8000)
    terms(engine)
    return dict(groups=engine.results,claims=sum(x['claims'] for x in engine.results.values()),
                solver=engine.engine.version,rust=UPSTREAM,arithmetic=INTEGRAL,gate=GATE,
                automatic_rust_semantics=False,process_semantics=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo',type=Path)
    parser.add_argument('--later',type=Path)
    parser.add_argument('--export',type=Path)
    args=parser.parse_args()
    print(json.dumps(prove(args.repo,args.later,args.export),sort_keys=True,indent=2))
