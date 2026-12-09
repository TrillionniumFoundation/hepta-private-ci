"""Pure variable-topology values, normalized law weights and stopped envelopes."""

from fractions import Fraction as F

from common import require


def value(node, leaves, constant=lambda x:x, replacement=None):
    address = tuple(node["address"])
    if replacement is not None and address == replacement[0]:
        require(address, "The affected actor child cannot be the root itself")
        return replacement[1]
    if node["status"] == "delivered":
        require(not node.get("children") and node["preference"] == {"income":"0","beta":"1"},
                "STOP must remain absorbed with identity preference")
        return leaves[address]
    children = node["children"]
    require(children and node["status"] == "complete_active_prefix", "Incomplete actual stopped tree")
    mean = sum(value(child,leaves,constant,replacement) for child in children)/len(children)
    c,beta = F(node["preference"]["income"]),F(node["preference"]["beta"])
    require(c>=0 and beta>0 and node["preference_known_before_child_actions"], "Invalid or future-selected preference")
    return mean/(constant(beta)+constant(c)*mean)


def terminal_weights(node, weight=F(1)):
    if node["status"] == "delivered":
        return {tuple(node["address"]):weight}
    children = node["children"]
    require(children, "An active prefix cannot silently become an output")
    result = {}
    for child in children:
        for address, mass in terminal_weights(child,weight/len(children)).items():
            require(address not in result, "Duplicate complete output address")
            result[address]=mass
    require(sum(result.values(),F()) == weight, "Recursive stopped output law lost mass")
    return result


def first_leaf(node):
    """Fixed child0 path, independent of terminal value and remaining topology."""
    while node["status"] != "delivered":
        require(node["children"], "A first-child guard path is incomplete")
        node=node["children"][0]
    return tuple(node["address"])


def clusters(root):
    require(root["status"] == "complete_active_prefix" and len(root["children"]) == 4,
            "Four independent first-level clusters are required")
    result = [terminal_weights(child) for child in root["children"]]
    require(all(sum(row.values(),F()) == 1 for row in result), "A first cluster is not a probability measure")
    return result


def proper_risk_terms(measures,targets):
    """Exact U4 cross-cluster coefficients, with all target-target terms."""
    require(len(measures)==4 and all(row and all(w>0 for w in row.values())
            and sum(row.values(),F())==1 for row in measures),"Four normalized complete cluster measures required")
    require(targets and all(w>0 for _,w in targets) and sum(w for _,w in targets)==1,
            "The entire normalized target law is required")
    terms=[]
    for i in range(4):
        for j in range(i+1,4):
            terms.extend(("PP",a,b,wa*wb/6) for a,wa in measures[i].items() for b,wb in measures[j].items())
        terms.extend(("PQ",a,b,-wa*wb/2) for a,wa in measures[i].items() for b,wb in targets)
    terms.extend(("QQ",a,b,wa*wb) for a,wa in targets for b,wb in targets)
    return terms


def addresses(node):
    return [tuple(node["address"]),*(address for child in node.get("children",[]) for address in addresses(child))]


def bias_bounds(income,beta,branching):
    c,b = tuple(map(F,income)),tuple(map(F,beta))
    require(len(c)==len(b)==len(branching)==3 and all(x>=0 for x in c)
            and all(x>0 for x in b) and all(type(n)is int and n>=1 for n in branching),"Invalid stopped profile")
    # The child envelope must include immediate STOP's untransformed terminal
    # values as well as continuation. Restricting it to active nodes is wrong.
    terminal_low,terminal_high=F(1,2),F(1)
    child_lower=[None]*4;child_lower[3]=terminal_low
    active_lower,active_upper=[None]*3,[None]*3
    L,A,B=[None]*3,[None]*3,[F()]*4
    for d in range(2,-1,-1):
        lo,hi=child_lower[d+1],terminal_high
        active_lower[d]=lo/(b[d]+c[d]*lo)
        active_upper[d]=hi/(b[d]+c[d]*hi)
        child_lower[d]=min(terminal_low,active_lower[d])
        # For the current declared beta=1,c>=0 profile, STOP gives the upper
        # endpoint1. A different beta could make continuation exceed1.
        require(active_upper[d]<=terminal_high,"This stopped envelope requires beta+income>=1")
        L[d]=b[d]/(b[d]+c[d]*lo)**2
        A[d]=b[d]*c[d]/(b[d]+c[d]*lo)**3
        B[d]=L[d]*B[d+1]+A[d]*(hi-lo)**2/(4*branching[d])
    return {"active_lower":list(map(str,active_lower)),"active_upper":list(map(str,active_upper)),
            "stopped_child_lower":list(map(str,child_lower)),"stopped_child_upper":"1",
            "lipschitz":list(map(str,L)),"curvature_half":list(map(str,A)),
            "population_W_minus_expected_finite_tree_J_upper":list(map(str,B)),
            "root_bias_bound":str(B[0]),"bias_is_one_sided_nonnegative":True,
            "population_gradient_closeness_implied":False}


def child_anchor(depth,profile):
    require(1<=depth<=3,"Actor child depth outside its finite horizon")
    bounds=bias_bounds(profile["income"],profile["beta"],profile["primary_branching"])
    return (F(bounds["stopped_child_lower"][depth])+1)/2


def prefix_cost(node):
    """Actual fork execution tariff, not a flattened sum of per-path charges."""
    here = node.get("edge_action_fee",0)
    if node["status"] == "delivered":
        return here + node.get("extra_forced_stop_fee",0) + 50
    return here + sum(prefix_cost(child) for child in node["children"])
