"""Independent Pstar first, then optional qualified qplus on the same saved tree."""
from dataclasses import dataclass
from fractions import Fraction as F
import math
import numpy as np
from positive_midpoint import compile_positive_midpoint
from score_math import leaf_mass

Q=1<<52
DENOMINATOR=Q**4
PHYSICAL=("physical_p0","physical_pt","physical_pit")
ARMS=("baseline","edited")
NAMES=PHYSICAL+tuple(a+"_actor_"+str(i) for a in ARMS for i in range(3))
SHAPES=((10,),(10,10),(10,10))+((10,3),(10,10,3),(10,3))*2
FLOAT_TOLERANCE=2e-13


def need(ok,name):
    if not bool(ok):raise ValueError(name)


def exact(value):
    return str(value.numerator)+"/"+str(value.denominator)


@dataclass(frozen=True)
class Node:
    weights:tuple
    total:int
    counts:tuple
    alpha:int
    p_float:tuple
    q_float:tuple
    cache_index:int


def illegal_slots(nodes,include_counts):
    for arm in ARMS:
        for name,slot in ((arm+"_actor_1",1),(arm+"_actor_2",2)):
            need(all(n.weights[slot]==0 and (not include_counts or n.counts[slot]==0)
                     for n in nodes[name]),"fixed_illegal_slots")


def pstar_input(data,row,ledger):
    """Exact normalization is independent of the new compiler, including its rejection."""
    cache,nodes={},{}
    with ledger.phase("Pstar_node_normalization"):
        for name,shape in zip(NAMES,SHAPES):
            values=data[name+"_probability"][row]
            need(values.shape==shape and values.dtype==np.dtype("<f8"),"node_layout:"+name)
            these=[]
            for vector in values.reshape(-1,shape[-1]):
                ledger.count("Pstar_node_visits")
                key=vector.tobytes(order="C")
                if key not in cache:
                    p=tuple(F.from_float(float(x)) for x in vector)
                    raw_total=sum(p,F(0))
                    need(all(0<=x<=1 for x in p) and raw_total>0,"Pstar_positive_finite_total")
                    normalized=tuple(x/raw_total for x in p)
                    total=math.lcm(*(x.denominator for x in normalized))
                    weights=tuple(int(x*total) for x in normalized)
                    need(sum(weights)==total,"Pstar_exact_normalization")
                    cache[key]=Node(weights,total,(),0,tuple(float(x) for x in normalized),(),len(cache))
                    ledger.count("Pstar_normalization_cache_misses")
                    ledger.count("Pstar_ratio_conversions",len(vector))
                else:ledger.count("Pstar_normalization_cache_hits")
                these.append(cache[key])
            nodes[name]=tuple(these)
        illegal_slots(nodes,False)
    return nodes


def compile_input(data,row,ledger,observe):
    """Only qplus uses the compiler; observer retains every completed node before a failure."""
    cache,nodes,hits={},{},{}
    for name,shape in zip(NAMES,SHAPES):
        values=data[name+"_probability"][row]
        need(values.shape==shape and values.dtype==np.dtype("<f8"),"node_layout:"+name)
        these,reused=[],[]
        for position,vector in enumerate(values.reshape(-1,shape[-1])):
            ledger.q_active_node=dict(family=name,position=position,local_input=row)
            ledger.count("logical_node_requests")
            key=(Q,vector.tobytes(order="C"));hit=key in cache
            if hit:
                ledger.count("cache_hits");node=cache[key]
            else:
                ledger.count("cache_misses");probability=tuple(float(x) for x in vector)
                ledger.count("compile_attempts")
                with ledger.phase("compile_only"):table=compile_positive_midpoint(probability,Q)
                ledger.count("compile_returns")
                with ledger.phase("fresh_node_checks"):
                    p=tuple(F.from_float(x) for x in probability);raw_total=sum(p,F(0))
                    pstar=tuple(x/raw_total for x in p)
                    w,t,c=table["weights"],table["total_weight"],table["counts"]
                    need(tuple(F(x,t) for x in w)==pstar and sum(w)==t,"independent_exact_normalization")
                    need(sum(c)==Q and all(type(x) is int and 0<=x<=Q for x in c)
                         and all((x>0)==(y>0) for x,y in zip(c,w)),"all_support_and_integer_mass")
                    k=sum(x>0 for x in w);alpha=Q if k==1 else max(1,Q-k)
                    cumulative=0.0;positive_width=True
                    for weight,mass in zip(w,table["mass"]):
                        previous=cumulative;cumulative+=mass
                        positive_width &= (cumulative>previous) if weight else (cumulative==previous)
                    need(all(F(x,Q)>=F(alpha,Q)*y for x,y in zip(c,pstar))
                         and tuple(F.from_float(x) for x in table["mass"])==tuple(F(x,Q) for x in c)
                         and cumulative==1.0 and positive_width,"local_domination_dyadic_and_positive_cumulative_mass")
                    need(table["schema"]=="hepta.positive-support-midpoint.binary64-ratio.v1"
                         and table["grid_size"]==Q and len(c)==shape[-1],"component_profile")
                    node=Node(w,t,c,alpha,tuple(float(x) for x in pstar),table["mass"],len(cache))
                    ledger.count("fresh_node_named_checks",4)
                    for key_name in ("ratio_conversions","integer_divisions","integer_boundary_count"):
                        ledger.count("compiler_"+key_name,table["work"][key_name])
                    cache[key]=node
            observe(name,position,node,hit)
            these.append(node);reused.append(hit);ledger.count("qplus_completed_nodes")
        nodes[name]=tuple(these)
        hits[name]=np.asarray(reused,dtype=np.bool_).reshape(shape[:-1])
    illegal_slots(nodes,True)
    need(sum(len(v) for v in nodes.values())==261,"logical_nodes_per_input")
    ledger.q_active_node=None
    return nodes,hits,len(cache)


def paths(nodes,arm):
    p0=nodes["physical_p0"][0];pt=nodes["physical_pt"];pi=nodes["physical_pit"]
    a0=nodes[arm+"_actor_0"];at=nodes[arm+"_actor_1"];ai=nodes[arm+"_actor_2"]
    for i in range(10):yield ((p0,i),(a0[i],0))
    for action in (0,2):
        for i in range(10):
            for j in range(10):yield ((p0,i),(a0[i],1),(pt[i],j),(at[10*i+j],action))
    for i in range(10):yield ((p0,i),(a0[i],2),(ai[i],0))
    for i in range(10):
        for j in range(10):yield ((p0,i),(a0[i],2),(ai[i],1),(pi[i],j))


def conditional_total(nodes,arm):
    p0=nodes["physical_p0"][0];pt=nodes["physical_pt"];pi=nodes["physical_pit"]
    a0=nodes[arm+"_actor_0"];at=nodes[arm+"_actor_1"];ai=nodes[arm+"_actor_2"]
    total=F(0)
    for i in range(10):
        t=sum((F(pt[i].weights[j],pt[i].total)*
               F(at[10*i+j].weights[0]+at[10*i+j].weights[2],at[10*i+j].total)
               for j in range(10)),F(0))
        image=F(ai[i].weights[0],ai[i].total)+F(ai[i].weights[1],ai[i].total)*F(sum(pi[i].weights),pi[i].total)
        branch=F(a0[i].weights[0],a0[i].total)+F(a0[i].weights[1],a0[i].total)*t+F(a0[i].weights[2],a0[i].total)*image
        total+=F(p0.weights[i],p0.total)*branch
    need(total==1,"exact_Pstar_conditional_total")


def layout(nodes,arm,attribute):
    def family(name):
        shape=SHAPES[NAMES.index(name)]
        return np.asarray([getattr(n,attribute) for n in nodes[name]],dtype=np.float64).reshape((1,)+shape)
    return leaf_mass([family(n) for n in PHYSICAL],
                     [family(arm+"_actor_"+str(i)) for i in range(3)])[0]


def pstar_reconstruct(nodes,arm,ledger):
    values,support=[],[];max_error=F(0);underflow=0
    with ledger.phase("Pstar_exact_path_reconstruction"):
        conditional_total(nodes,arm)
        for edges in paths(nodes,arm):
            pn=pd=1
            for node,slot in edges:pn*=node.weights[slot];pd*=node.total
            p=F(pn,pd);pf=float(p);error=abs(F.from_float(pf)-p)
            need(math.isfinite(pf) and error<=F(1,1<<53),"Pstar_recorded_F64_cast_scope")
            underflow+=int(pn>0 and pf==0);max_error=max(max_error,error)
            values.append(pf);support.append(pn>0);ledger.count("exact_Pstar_leaf_values")
        need(len(values)==320,"Pstar_all_320_leaves")
        ledger.count("arm_input_laws")
    with ledger.phase("independent_floating_path_layout_check"):
        error=float(np.abs(np.asarray(values)-layout(nodes,arm,"p_float")).max())
        need(error<=FLOAT_TOLERANCE,"Pstar_vector_formula_layout_agreement")
        ledger.count("independent_path_layout_comparisons")
    return np.asarray(values),np.asarray(support,dtype=np.bool_),dict(
        exact_Pstar_total="1/1",Pstar_leaf_F64_cast_max_abs=exact(max_error),
        Pstar_leaf_F64_cast_L1_upper=exact(320*max_error),Pstar_mass_fsum_residual=abs(math.fsum(values)-1),
        Pstar_floating_layout_max_abs=error,Pstar_positive_leaf_float_underflows=underflow)


def qplus_reconstruct(nodes,arm,p_support,ledger):
    values=[];total_q=0;min_alpha=DENOMINATOR;max_error=F(0)
    with ledger.phase("qplus_exact_path_reconstruction"):
        for index,edges in enumerate(paths(nodes,arm)):
            pn=qn=an=1
            for node,slot in edges:pn*=node.weights[slot];qn*=node.counts[slot];an*=node.alpha
            qn*=Q**(4-len(edges));an*=Q**(4-len(edges))
            need((pn>0)==bool(p_support[index])==(qn>0) and 0<=qn<=DENOMINATOR,"same_exact_leaf_support")
            q=F(qn,DENOMINATOR);qf=float(q);error=abs(F.from_float(qf)-q)
            need(math.isfinite(qf) and (qf>0)==(qn>0) and error<=F(1,1<<53),"qplus_recorded_F64_cast_scope")
            values.append(qf);total_q+=qn;max_error=max(max_error,error)
            if pn>0:min_alpha=min(min_alpha,an)
            ledger.count("exact_path_pairs")
        need(len(values)==320 and total_q==DENOMINATOR,"exact_qplus_terminal_total")
        tv_bound=1-F(min_alpha,DENOMINATOR)
        need(F(0)<=tv_bound<=F(25,Q),"finite_tree_domination_bound")
        ledger.count("arm_input_laws")
    with ledger.phase("independent_floating_path_layout_check"):
        error=float(np.abs(np.asarray(values)-layout(nodes,arm,"q_float")).max())
        need(error<=FLOAT_TOLERANCE,"qplus_vector_formula_layout_agreement")
        ledger.count("independent_path_layout_comparisons")
    return np.asarray(values),dict(exact_qplus_total_numerator=str(total_q),
        exact_qplus_total_denominator=str(DENOMINATOR),support_equal=True,
        alpha_min=exact(F(min_alpha,DENOMINATOR)),path_TV_upper=exact(tv_bound),
        path_CE5_absolute_upper=exact(F(728,5)*tv_bound),conservative_path_TV_upper=exact(F(25,Q)),
        ideal_quality_reward_range_upper="6513/6250",qplus_leaf_F64_cast_max_abs=exact(max_error),
        qplus_leaf_F64_cast_L1_upper=exact(320*max_error),qplus_mass_fsum_residual=abs(math.fsum(values)-1),
        qplus_floating_layout_max_abs=error,
        numerical_scope="Exact laws/support/bounds; F64 metrics still include exp/log and quality-rounding error.")
