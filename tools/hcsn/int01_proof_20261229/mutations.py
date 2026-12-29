"""Single source changes. Counterexamples must be SAT, without relying on the published source pin."""
from equations import *
from solver import Obligations


def bit(k):
    return lambda program,checker:verify_front(program,checker,positions=[k])


CASES=[
    ('drive_boundary','compare.le(v38,v39)','compare.lt(v38,v39)',verify_guards,'guard_priority'),
    ('state_decode','bool.or(v25,v29)','bool.and(v25,v29)',verify_guards,'guard_priority'),
    ('state_bias','int.add.wrap(v61,v67)','int.add.wrap(v61,v66)',verify_guards,'unsigned_bias'),
    ('multiply_limb','int.mul.checked(v71,v79)','int.mul.checked(v71,v80)',verify_product,'full_product_ring'),
    ('wrong_selector','select(v237,v209,v235)','select(v237,v208,v235)',bit(130),'prefix_130'),
    ('last_branch','compare.eq(v224,v219)','compare.eq(v224,v220)',bit(1),'prefix_001'),
    ('incoming_bit','int.add.checked(v243,v242)','int.add.checked(v243,v219)',verify_body,'remainder_shift'),
    ('low_borrow','compare.lt(v257,v222)','compare.le(v257,v222)',verify_body,'borrow_and_select'),
    ('compare_reversed','compare.eq(v272,v219)','compare.eq(v272,v220)',verify_body,'borrow_and_select'),
    ('quotient_step','int.add.checked(v278,v277)','int.add.checked(v278,v219)',verify_body,'quotient_shift'),
    ('rounded_state','bool.and(v306,v305)','bool.or(v306,v305)',verify_round,'two_signed_truncations'),
    ('projection','bool.and(v322,v323)','bool.or(v322,v323)',verify_round,'two_signed_truncations'),
]
REJECT=[
    ('counter','{"value":130}','{"value":129}',verify_product,'seed constants'),
    ('overflow','int.add.checked(v82,v66)','int.add.checked(v82,v81)',verify_product,'u64 intermediate'),
    ('write_overlap','v335:usize = const() {"value":8}','v335:usize = const() {"value":7}',verify_round,'write order and return'),
    ('wrong_wire','roundout(v203,v280,v284,v288','roundout(v203,v284,v280,v288',bit(1),'iteration transfer'),
]


def run(text):
    report={}
    for tag,a,b,method,expected in CASES+REJECT:
        need(text.count(a)==1,('mutation site',tag))
        changed=text.replace(a,b)
        program=Program(changed)
        vc=Obligations()
        try:
            method(program,vc)
        except ValueError as err:
            reason=err.args[0]
            smt=any(tag==x[0] for x in CASES)
            if smt:
                need(reason==(expected,['sat','sat']),('wrong failing obligation',tag,reason))
            else:
                need((reason[0] if isinstance(reason,tuple) else reason)==expected,('unexpected reason',tag,reason))
            report[tag]=dict(instruction=a,replacement=b,detected=expected,smt_counterexample=smt)
        else:
            raise ValueError(('mutation escaped',tag))
    return report
