"""Check fixed HIA source-level semantics, using independently satisfiable premises for every group."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from lift import B,Q,S,D,WIDTHS,WRITER,SOURCE,Block,terms,eq,bound,need,parse,polynomial,sources,Obligations


def writer(engine,raw):
    block=Block(parse(raw,writer=True)['entry'])
    need(not block.incoming and not block.stores,'writer has no memory effects')
    engine.check('write','QF_LIA',terms('old biased_delta')+block.defs,
        [bound('old',1,Q-1),bound('biased_delta',0,2*D),
         bound(f'(- (+ old biased_delta) {D})',1,Q-1)],
        block.claims+[eq('updated',f'(- (+ old biased_delta) {D})')])
    # Preconditions for edit_mass follow from the donor/receiver restrictions below.
    declarations=terms('donor receiver a b amount remaining active next_active')
    guards=[bound('donor',1,Q-1),bound('receiver',1,Q-1),
            bound('a',1,'(- donor 1)'),bound('b','(+ receiver 1)',Q-1),
            f'(<= (+ donor receiver) {Q})',f'(<= (+ a b) {Q})',
            bound('amount',1,D),'(<= amount (- donor a))','(<= amount (- b receiver))',
            f'(or (= amount {D}) (= amount (- donor a)) (= amount (- b receiver)))',
            bound('remaining','(- donor a)',Q-12),'(<= (- b receiver) remaining)',
            bound('active',2,151),
            eq('next_active','(- active (ite (= amount (- donor a)) 1 0) (ite (= amount (- b receiver)) 1 0))')]
    claims=[bound(f'(- {D} amount)',0,2*D),bound(f'(+ {D} amount)',0,2*D),
            bound('(- donor amount)',1,Q-1),bound('(+ receiver amount)',1,Q-1),
            eq('(+ (- donor amount) (+ receiver amount))','(+ donor receiver)'),
            eq('(+ (- (- donor amount) a) (- b (+ receiver amount)))',
               '(- (+ (- donor a) (- b receiver)) (* 2 amount))'),
            '(<= 0 (- remaining amount))',bound('next_active',0,'active'),
            f'(< (+ (div (- remaining amount) {D}) next_active) (+ (div remaining {D}) active))']
    engine.check('transfer','QF_LIA',declarations,guards,claims)
    declarations=terms('from_slot to_slot slots shared surplus deficit size active')+[
        '(define-fun same () Int (ite (< from_slot to_slot) from_slot to_slot))',
        '(define-fun both () Int (+ shared same))',
        '(define-fun excess () Int (+ surplus (- from_slot same)))',
        '(define-fun demand () Int (+ deficit (- to_slot same)))']
    guards=[f'(or (= size 12) (= size 151))',bound('slots',0,'(- size 1)'),bound('active',0,'size'),
            bound('from_slot',1,Q-1),bound('to_slot',1,Q-1),bound('shared','slots',Q),
            bound('surplus',0,Q),bound('deficit',0,Q),f'(<= (+ shared surplus from_slot) {Q})',
            f'(<= (+ shared deficit to_slot) {Q})']
    full=f'(and (= (+ slots 1) size) (= (+ both excess) {Q}) (= (+ both demand) {Q}))'
    claims=[bound('both','(+ slots 1)',Q),bound('excess','surplus',Q),bound('demand','deficit',Q),
            eq('(+ both excess)','(+ shared surplus from_slot)'),
            eq('(+ both demand)','(+ shared deficit to_slot)'),
            f'(=> {full} (and (= excess demand) (<= excess (- {Q} size))))',
            f'(=> {full} (<= (+ (div excess {D}) active) (+ 63 size)))']
    engine.check('balance','QF_LIA',declarations,guards,claims)


def setup(engine,code,n):
    pre=Block(code['entry'])
    need(not pre.incoming and not pre.stores,'length guard before access')
    engine.check(f'length{n}','QF_LIA',terms('len_w len_h len_dst')+pre.defs,
        [bound('len_'+key,0,S-1) for key in ['w','h','dst']],
        [eq('ok',f'(and (= len_w {8*n}) (= len_h {16*n}) (= len_dst 48))'),eq('start',0),eq('zero',0)])
    row=Block(code['row'])
    need(row.incoming==[('a','ww','iz'),('b','hh','jz'),('c','hh','jzh')] and not row.stores,'source loads')
    declarations=terms('k iz jz word_a word_b word_c')+row.defs
    guards=[bound('k',0,n-1),eq('iz','(* 8 k)'),eq('jz','(* 16 k)')]+[bound('word_'+v,0,S-1) for v in 'abc']
    claims=[eq('iz1','(* 8 (+ k 1))'),eq('jz1','(* 16 (+ k 1))'),eq('jzh','(+ jz 8)'),
            bound('iz',0,8*n-8),bound('jz',0,16*n-8),bound('jzh',0,16*n-8),
            '(=> valid (<= word_c 2))',
            eq('valid',f'(and (<= 1 word_a) (<= word_a {Q}) (<= (+ word_b (* {S} word_c)) {2*S}))')]
    engine.check(f'row{n}','QF_LIA',declarations,guards,row.claims+claims)
    mass=Block(code['check'])
    need(not mass.stores and not mass.incoming,'mass before publication')
    engine.check(f'mass{n}','QF_LIA',terms('sm')+mass.defs,[bound('sm',n,n*Q)],[eq('good',eq('sm',Q))])
    for label,name,value in [('badlength','lengthcode',1),('badentry','rangeerr',2),('badsum','sumerr',3)]:
        need(code[label]==[(name,'u32','const',[],value)],'clean rejection: '+label)


def accumulation(engine,code,n):
    at=next(i for i,row in enumerate(code['sum']) if row[0]=='a00')
    split=Block(code['sum'][:at])
    body=Block(code['sum'][at:])
    need(not (split.stores or split.incoming or body.stores or body.incoming),'no accumulation effects')
    limits=dict(x0=B-1,x1=B,y0=B-1,y1=B-1,y2=2**17)
    declarations=terms('x y z')+split.defs
    guards=[bound('x',1,Q),bound('y',0,S-1),bound('z',0,2),f'(<= (+ y (* {S} z)) {2*S})']
    claims=[bound(k,0,v) for k,v in limits.items()]+[eq(f'(+ x0 (* {B} x1))','x'),
            eq(f'(+ y0 (* {B} y1) (* {Q} y2))',f'(+ y (* {S} z))')]
    engine.check(f'split{n}','QF_LIA',declarations,guards,split.claims+claims)
    caps=[(B-1)**2,(2*B-1)*(B-1),(B-1)*((1<<17)+B),B*(1<<17)]
    # Split and accumulation are composed by universal substitution. All variables are integers.
    declarations=terms('x0 x1 y0 y1 y2 v0 v1 v2 v3 n x ii k')+body.defs
    guards=[bound(k,0,v) for k,v in limits.items()]
    guards.extend(bound('v'+str(i),0,f'(* k {cap})') for i,cap in enumerate(caps))
    guards.extend([bound('k',0,n-1),bound('n','k',f'(* k {Q})'),bound('x',1,Q),eq('ii','(* 8 (+ k 1))')])
    claims=[bound('s'+str(i),0,f'(* (+ k 1) {cap})') for i,cap in enumerate(caps)]
    claims.extend([eq('total','(+ n x)'),bound('total','(+ k 1)',f'(* (+ k 1) {Q})'),
                   eq('finish',eq('k',n-1)),
                   eq(f'(- {polynomial("s")} {polynomial("v")})',
                      f'(* (+ x0 (* {B} x1)) (+ y0 (* {B} y1) (* {Q} y2)))')])
    engine.check(f'products{n}','QF_NIA',declarations,guards,body.claims+claims,ring=True)
    # Prove by induction that normalized rows cannot push the true result outside the signed interval.
    engine.check(f'convex{n}','QF_NIA',terms('weight biased mass prefix'),
                 [bound('weight',1,Q),bound('biased',0,2*S),bound('mass',0,(n-1)*Q),
                  bound('prefix',0,f'(* {2*S} mass)')],
                 [bound('(+ prefix (* weight biased))',0,f'(* {2*S} (+ mass weight))')],ring=True)
    return [v*n for v in caps]


def rounding(engine,code,n,caps):
    result=Block(code['result'])
    need(not result.incoming and result.stores==list(zip(range(0,48,8),['d0','d1','d2','d3','tail','top'])),
         'exact result layout')
    decl=terms('g0 g1 g2 g3')+result.defs
    decl.extend([f'(define-fun raw () Int {polynomial("g")})',f'(define-fun integral () Int (+ d2 (* {B} d3)))',
                 f'(define-fun output () Int (+ tail (* {B} top)))',
                 f'(define-fun signed () Int (- output {S}))',f'(define-fun exact () Int (- raw {Q*S}))',
                 f'(define-fun twice () Int (* 2 (- (* signed {Q}) exact)))'])
    guards=[bound('g'+str(i),0,v) for i,v in enumerate(caps)]+[bound('raw',0,2*S*Q)]
    claims=[eq('success',0),eq('raw',polynomial('d')),eq('raw',f'(+ (* integral {Q}) residue)'),
            bound('residue',0,Q-1),eq('output','(+ integral inc)'),
            *[bound(x,0,B-1) for x in ['d0','d1','d2','tail']],bound('output',0,2*S),
            bound('twice',f'(- {Q})',Q),f'(=> (or (= twice {Q}) (= twice (- {Q}))) (= (mod signed 2) 0))']
    engine.check(f'round{n}','QF_LIA',decl,guards,result.claims+claims)


def run(repo,export=None):
    text,readers=sources(repo)
    engine=Obligations(export,timeout=15000)
    writer(engine,text)
    details={}
    for n in WIDTHS:
        code=parse(readers[n])
        setup(engine,code,n)
        caps=accumulation(engine,code,n)
        rounding(engine,code,n,caps)
        details[str(n)]=dict(source=SOURCE[n],caps=caps,upper_bound_bits=max(x.bit_length() for x in caps),
                             loop_passes=n,rank_bound=(Q-n)//D+n,
                             operations=dict(Counter(row[2] for block in code.values() for row in block)))
    return dict(writer=WRITER,readers=details,claims=sum(v['claims'] for v in engine.results.values()),
                solver=engine.engine.version,groups=engine.results,compiler_equivalence=False,task_effect=False)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('repo',type=Path)
    cli.add_argument('--export',type=Path)
    a=cli.parse_args()
    print(json.dumps(run(a.repo,a.export),indent=2,sort_keys=True))
