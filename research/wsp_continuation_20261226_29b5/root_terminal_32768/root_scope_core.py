"""Public-price scope and conservative fixed-mixture evidence for root guards.

No model, evaluation-law, world-id, sampling, or deployment interface exists.
The caller must bind the original initial-state and parent-action semantics.
"""
from fractions import Fraction as F
from decimal import Context, Decimal, ROUND_FLOOR, Overflow, Underflow, InvalidOperation, DivisionByZero
import math

PRICE_LOW=float(.03)
PRICE_HIGH=float(.12)
MEAN_BET_FRACTIONS=(F(1,16),F(1,8),F(1,4),F(1,2),F(3,4),F(7,8),F(15,16))
TAIL_BET_FRACTIONS=(F(1,32),F(1,16),F(1,8),F(1,4),F(1,2),F(3,4))
BET_FRACTIONS=MEAN_BET_FRACTIONS
MEAN_TARGET=F(1,10000)
TAIL_TARGET=F(1,10)
COORDINATE_ALPHA=F(1,10000)


def public_price_scope(public):
    """Predicate reads one public price only; invalid input keeps parent."""
    if type(public) is not dict:
        return False
    prices=public.get('read_price')
    if type(prices) is not list or len(prices)!=6:
        return False
    first=prices[0]
    if type(first) is not float or not math.isfinite(first):
        return False
    return first<PRICE_LOW or first>PRICE_HIGH


def source_support_check(generator):
    """Finite price alphabet plus original draw rule proves the scope claim."""
    train=generator['train_domain']['prices'];ood=generator['ood_domain']['prices']
    assert train==[.03,.12] and ood==[.01,.18]
    assert all(type(x) is float and math.isfinite(x) for x in train+ood)
    assert all(not public_price_scope({'read_price':[x]*6}) for x in train)
    assert all(public_price_scope({'read_price':[x]*6}) for x in ood)
    return {'train_price_words':[x.hex() for x in train],
            'ood_price_words':[x.hex() for x in ood],
            'lower_word':PRICE_LOW.hex(),'upper_word':PRICE_HIGH.hex(),
            'scope_false_on_entire_declared_IID_price_support':True,
            'scope_true_on_entire_declared_OOD_price_support':True,
            'depends_on_original_draw_membership_property':True,
            'no_world_id_or_cohort_tag_read_by_predicate':True}


def root_difference(parent_action,proposed_side,endpoint_probability,scope):
    """Exact mean difference and a root-only lower bound on parent tail mass.

    endpoint_probability is an evaluation input, never a policy-rule input.
    Non-SUBMIT roots need no endpoint probability. A scope-false candidate is
    identical to the parent over the entire trajectory.
    """
    if type(scope) is not bool:
        raise ValueError('scope must be a bool')
    if type(parent_action) is not int or parent_action not in range(6):
        raise ValueError('parent action')
    if parent_action not in (4,5):
        if endpoint_probability is not None:
            raise ValueError('unneeded endpoint input')
        return F(),F()
    if type(endpoint_probability) not in (int,F):
        raise ValueError('exact probability required')
    p=F(endpoint_probability)
    if not 0<=p<=1:
        raise ValueError('probability range')
    tail=(1-p) if parent_action==5 else p
    if not scope:return F(),tail
    if type(proposed_side) is not int or proposed_side not in (4,5):
        raise ValueError('terminal side')
    return (proposed_side-parent_action)*(4*p-2),tail


class ConservativeMixture:
    """Directed Decimal lower envelope of a fixed positive test mixture.

    Under E[X_i|past] <= target, exact component products are nonnegative
    supermartingales. The computed value is below their equally weighted
    mixture at every step, including component caps. No float is accepted as
    an exact observation. This computes evidence, not sampling provenance.
    """
    def __init__(self,lower,upper,target,alpha=COORDINATE_ALPHA,precision=80,
                 bet_fractions=MEAN_BET_FRACTIONS):
        if any(type(x) not in (int,F) for x in (lower,upper,target,alpha)):
            raise ValueError('exact arguments')
        self.lower,self.upper,self.target,self.alpha=map(F,(lower,upper,target,alpha))
        if not self.lower<self.target<self.upper or not 0<self.alpha<1:
            raise ValueError('coordinate domain')
        if type(precision) is not int or precision<40:
            raise ValueError('decimal precision')
        if type(bet_fractions) is not tuple or not bet_fractions:
            raise ValueError('nonempty fixed bet tuple required')
        if any(type(c) not in (int,F) or not 0<c<1 for c in bet_fractions):
            raise ValueError('exact interior bet fraction required')
        self.bet_fractions=tuple(map(F,bet_fractions))
        if len(set(self.bet_fractions))!=len(self.bet_fractions):
            raise ValueError('distinct fixed fractions required')
        self.context=Context(prec=precision,rounding=ROUND_FLOOR,Emin=-999999,Emax=999999)
        for signal in (Overflow,Underflow,InvalidOperation,DivisionByZero):self.context.traps[signal]=True
        self.threshold=F(1)/self.alpha
        self.cap=F(len(self.bet_fractions))*self.threshold
        # The frozen real contract has integral cap/threshold; reject a caller
        # that would require an unqualified ambient-context conversion.
        if self.cap.denominator!=1 or self.threshold.denominator!=1:
            raise ValueError('integral evidence threshold required')
        self.cap_decimal=Decimal(self.cap.numerator)
        self.values=[Decimal(1) for _ in self.bet_fractions]
        self.count=0

    def update(self,value):
        if type(value) not in (int,F):raise ValueError('exact observation required')
        value=F(value)
        if not self.lower<=value<=self.upper:raise ValueError('observation range')
        ratio=(value-self.lower)/(self.target-self.lower)
        next_values=[]
        for i,c in enumerate(self.bet_fractions):
            factor=1-c+c*ratio
            assert factor>0
            factor_low=self.context.divide(Decimal(factor.numerator),Decimal(factor.denominator))
            product_low=self.context.multiply(self.values[i],factor_low)
            next_values.append(min(self.cap_decimal,product_low))
        total=Decimal(0)
        for part in next_values:total=self.context.add(total,part)
        evidence=self.context.divide(total,Decimal(len(next_values)))
        # Commit only after every conversion, product and sum has succeeded.
        # The caller must still abort a real study on any arithmetic error.
        self.values=next_values
        self.count+=1
        return evidence

    def evidence_lower(self):
        total=Decimal(0)
        for value in self.values:total=self.context.add(total,value)
        return self.context.divide(total,Decimal(len(self.values)))

    def passed(self):return self.evidence_lower()>=Decimal(self.threshold.numerator)

    def record(self):
        return {'count':self.count,'target':str(self.target),'alpha':str(self.alpha),
                'threshold':str(self.threshold),'component_lower':[str(x) for x in self.values],
                'mixture_lower':str(self.evidence_lower()),'passed':self.passed(),
                'component_cap':str(self.cap),'rounding':'Decimal ROUND_FLOOR',
                'bet_fractions':[str(c) for c in self.bet_fractions],
                'precision':self.context.prec,'external_provenance_verified':False}


def exact_mixture(values,lower,target,bet_fractions=MEAN_BET_FRACTIONS):
    """Tiny qualification oracle, not the streaming production path."""
    lower,target=F(lower),F(target)
    products=[]
    for c in bet_fractions:
        result=F(1)
        for x in values:result*=1-c+c*(F(x)-lower)/(target-lower)
        products.append(result)
    return sum(products,F())/len(products)
