"""Prospective preference-profile admission; no CE backend or LP is invoked."""
from dataclasses import dataclass
from fractions import Fraction as Q
ACTIONS=("text","image","audio","video","STOP")
MAX_NODES=128
MAX_EDGES=2048
MAX_BITS=1024
def require(ok,message):
    if not ok: raise ValueError(message)
def rational(x):
    require(type(x) is Q and max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=MAX_BITS,
            "A bounded exact Fraction, never bool or float")
    return x
def name(x):
    require(type(x) is str and 0<len(x)<=128 and x.isascii(),"Bounded ASCII symbolic key")
    return x
@dataclass(frozen=True)
class Node:
    key:str
    rank:int
    budget:int
    kappa:Q
    gamma:Q
    cash:Q
    actions:tuple=ACTIONS
@dataclass(frozen=True)
class Edge:
    source:str
    action:str
    successor:object
    probability:Q
    reward:Q
    discount:Q
    physical_cost:int
@dataclass(frozen=True)
class Profile:
    original_law_sha256:str
    root_kappa:Q
    roots:tuple
    nodes:tuple
    edges:tuple
@dataclass(frozen=True)
class Plan:
    kind:str
    clock_conflicts:tuple
    risk_clocks:tuple
    edge_exponents:tuple
    physical_terminal_objective_without_reward_augmentation:bool
    current_eta1_terminal_numerical_profile:bool
    original_artifact_admission_performed:bool=False
    recursive_utility_evaluated:bool=False
    optimizer_or_neural_optimality_claimed:bool=False
def validate(profile):
    require(type(profile) is Profile,"Exact new Profile type")
    s=profile.original_law_sha256
    require(type(s) is str and len(s)==64 and all(c in "0123456789abcdef" for c in s),"External law identity")
    require(rational(profile.root_kappa)>=0,"Nonnegative root risk")
    require(type(profile.nodes) is tuple and 0<len(profile.nodes)<=MAX_NODES,"Immutable bounded nodes")
    require(type(profile.edges) is tuple and 0<len(profile.edges)<=MAX_EDGES,"Immutable bounded edges")
    require(type(profile.roots) is tuple and 0<len(profile.roots)<=MAX_NODES,"Immutable roots")
    nodes={}
    for n in profile.nodes:
        require(type(n) is Node and name(n.key) not in nodes,"Unique immutable Node")
        require(type(n.rank) is int and 1<=n.rank<=MAX_NODES,"Strict finite-horizon rank")
        require(type(n.budget) is int and 0<=n.budget<=2**32-1,"Physical budget")
        require(rational(n.kappa)>=0 and rational(n.gamma)>0,"Risk and positive monotone scale")
        rational(n.cash)
        require(type(n.actions) is tuple and 0<len(n.actions)<=5 and len(set(n.actions))==len(n.actions)
                and all(type(a) is str and a in ACTIONS for a in n.actions),"Explicit legal menu")
        nodes[n.key]=n
    roots={}
    for item in profile.roots:
        require(type(item) is tuple and len(item)==2,"Immutable root entry")
        h,p=item;require(type(h) is str and h in nodes and h not in roots and rational(p)>0,"Positive unique root")
        roots[h]=p
    require(sum(roots.values())==1,"Root law exactly normalized")
    mass={};adj={h:set() for h in nodes}
    for e in profile.edges:
        require(type(e) is Edge and type(e.source) is str and e.source in nodes,"Exact Edge and known source")
        n=nodes[e.source]
        require(type(e.action) is str and e.action in n.actions,"Unknown or illegal action rejected")
        require(0<rational(e.probability)<=1,"Positive conditional model mass, not observations")
        rational(e.reward);require(rational(e.discount)>=0,"Nonnegative continuation discount")
        require(type(e.physical_cost) is int and 0<=e.physical_cost<=n.budget,"Legal pathwise cost")
        mass[e.source,e.action]=mass.get((e.source,e.action),Q())+e.probability
        if e.successor is None:
            require(e.discount==0,"Terminal continuation is zero; full reward paid once")
        else:
            require(type(e.successor) is str and e.successor in nodes,"Known public successor")
            child=nodes[e.successor]
            require(child.rank<n.rank and child.budget==n.budget-e.physical_cost,"Acyclic budget transition")
            require(e.action!="STOP" and e.discount>0,"Continuing edge has positive discount")
            adj[e.source].add(e.successor)
    require(set(mass)=={(h,a) for h,n in nodes.items() for a in n.actions}
            and all(p==1 for p in mass.values()),"Full declared conditional kernels")
    reached=set(roots);front=list(roots)
    while front:
        h=front.pop()
        for k in adj[h]-reached:reached.add(k);front.append(k)
    require(reached==set(nodes),"No uncovered public decision state")
    return nodes,roots

def implicit_affine(h,discount_rate,running,kappa):
    for x in (h,discount_rate,running,kappa):rational(x)
    require(h>0 and discount_rate>=0 and kappa>=0,"Declared affine implicit driver")
    gamma=1/(1+h*discount_rate)
    return gamma,gamma*h*running

def classify(profile):
    nodes,roots=validate(profile)
    if profile.root_kappa==0 and all(n.kappa==0 for n in nodes.values()):
        return Plan("risk_neutral_affine_requires_different_objective",(),(),(),False,False)
    if profile.root_kappa<=0 or any(n.kappa<=0 for n in nodes.values()):
        return Plan("mixed_zero_positive_risk_not_supported_by_this_transform",(),(),(),False,False)
    lam={h:n.kappa/n.gamma for h,n in nodes.items()}
    conflicts=[];powers=[]
    for h in roots:
        if lam[h]!=profile.root_kappa:
            conflicts.append(("root",h,profile.root_kappa,lam[h]))
    for i,e in enumerate(profile.edges):
        if e.successor is None:continue
        desired=nodes[e.source].kappa*e.discount
        power=desired/lam[e.successor];powers.append((i,power))
        if power!=1:conflicts.append(("edge",i,e.successor,desired,lam[e.successor]))
    compatible=not conflicts
    running_zero=all(nodes[e.source].cash+nodes[e.source].gamma*e.reward==0
                     for e in profile.edges if e.successor is not None)
    current=(compatible and profile.root_kappa==1
        and all(n.kappa==n.gamma==1 and n.cash==0 and n.actions==ACTIONS for n in nodes.values())
        and all((e.discount==1 and e.reward==0) if e.successor is not None
                else -1<=e.reward<=1 for e in profile.edges))
    return Plan("exponential_clock_compatible" if compatible else "nonlinear_child_moment_powers",
        tuple(conflicts),tuple((h,lam[h]/profile.root_kappa) for h in sorted(nodes)),tuple(powers),
        compatible and running_zero,current)

def affine_interval(node,ce_enclosure):
    require(type(node) is Node and rational(node.gamma)>0,"Positive affine aggregator")
    rational(node.cash)
    require(type(ce_enclosure) is tuple and len(ce_enclosure)==2,"Backend supplies exact enclosure")
    lo,hi=map(rational,ce_enclosure);require(lo<=hi,"Ordered CE enclosure")
    return node.cash+node.gamma*lo,node.cash+node.gamma*hi

@dataclass(frozen=True)
class IntegerPlan:
    original_law_sha256:str
    denominator:int
    rows:tuple
    physical_policy_exactly_unchanged:bool=True
    actual_HIA_execution_performed:bool=False

def exact_integer_table(profile,rows):
    from math import gcd
    nodes,_=validate(profile)
    require(all(n.actions==ACTIONS for n in nodes.values()),"Exact five-action ABI order")
    require(type(rows) is tuple and len(rows)==len(nodes),"Complete immutable public table")
    probabilities={};denominator=16
    for row in rows:
        require(type(row) is tuple and len(row)==2,"Immutable public row")
        key,values=row
        require(type(key) is str and key in nodes and key not in probabilities,"Known unique public state")
        require(type(values) is tuple and len(values)==5,"Five immutable probabilities")
        require(all(rational(p)>=Q(1,16) for p in values) and sum(values)==1,"Exact floor simplex")
        probabilities[key]=values
        for p in values:
            denominator=denominator//gcd(denominator,p.denominator)*p.denominator
            require(denominator<=2**32-16,"Exact common denominator exceeds declared uint32 ABI")
    result=[]
    for key in sorted(nodes):
        weights=tuple(p*denominator for p in probabilities[key])
        require(all(x.denominator==1 for x in weights),"Exact integer conversion")
        counts=tuple(x.numerator for x in weights)
        require(sum(counts)==denominator and all(16*x>=denominator for x in counts),"ABI mass and floor")
        result.append((key,counts))
    return IntegerPlan(profile.original_law_sha256,denominator,tuple(result))
