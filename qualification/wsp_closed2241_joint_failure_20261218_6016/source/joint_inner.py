"""Exact shared-Q inner problem and independent stored-word proof. No import-time work."""
from fractions import Fraction as F
import math
import numpy as np

EDITABLE=(1,2,3)
U32=F(1,2**24);ETA=F(1,2**150);GAMMA=F(100,2**53-100)
TARGET=F(1,2**15);STRICT=F(1,2**40);NUMERICAL=F(1,2**42)
def need(ok,text):
    if not ok:raise ValueError(text)
def fr(x):return F.from_float(float(x))
def dot(a,b):return sum((x*y for x,y in zip(a,b)),F(0))
def sqrt_bounds(v,bits=80):
    need(v>=0,'nonnegative square root')
    k=math.isqrt((v.numerator<<(2*bits))//v.denominator)
    lo=F(k,2**bits);hi=lo if lo*lo==v else lo+F(1,2**bits)
    need(lo*lo<=v<=hi*hi,'outward rational square root')
    return lo,hi
def nearest_f32_exact(x):
    approximate=np.float32(float(x))
    need(np.isfinite(approximate),'finite nearest-even neighborhood')
    candidates=[approximate,np.nextafter(approximate,np.float32(-np.inf),dtype=np.float32),
                np.nextafter(approximate,np.float32(np.inf),dtype=np.float32)]
    candidates=[v for v in candidates if np.isfinite(v)]
    def key(v):
        bits=int(np.asarray(v,np.float32).view(np.uint32))
        return abs(fr(v)-x),bits&1,bits
    return min(candidates,key=key)

class JointInner:
    def __init__(self,data,R_head,preflight):
        H=data['hidden49'];q=data['BP4_q'];B=data['reference_head']
        masks=data['masks'];labels=data['desired_actions']
        need(H.shape==(2241,49) and q.shape==(2241,6) and B.shape==R_head.shape==(4,49),'full dimensions')
        need(H.dtype==q.dtype==B.dtype==R_head.dtype==np.float64,'exact binary64 storage')
        need(masks.shape==(2241,6) and masks.dtype==bool and labels.shape==(2241,) and labels.dtype==np.uint8,'labels')
        need(all(np.isfinite(x).all() for x in (H,q,B,R_head)),'finite inputs')
        need(np.all(np.abs(H)<=1) and np.all(H[:,-1].view(np.uint64)==0x3ff0000000000000),'hidden/bias domain')
        need(np.array_equal(B,B.astype(np.float32).astype(np.float64)) and np.array_equal(R_head,R_head.astype(np.float32).astype(np.float64)),'F32 reference')
        need(np.array_equal(data['domain'],np.r_[np.zeros(1387,np.uint8),np.ones(854,np.uint8)]),'old/new partition')
        self.data=data;self.B=B;self.R=R_head
        self.p=[fr(v) for v in B[:3].ravel()];self.r=[fr(v) for v in R_head[:3].ravel()]
        self.base=B[:3].ravel().copy();self.reference=R_head[:3].ravel().copy()
        self.H=[[fr(v) for v in row] for row in H]
        self.fixed_B_distance2=sum(((fr(v)-fr(u))**2 for v,u in zip(B[3],R_head[3])),F(0))
        self.rho2=F(16)-self.fixed_B_distance2;need(self.rho2>0,'remaining radius')
        self.rho_lo,self.rho_hi=sqrt_bounds(self.rho2)
        self.rnorm_lo,self.rnorm_hi=sqrt_bounds(dot(self.r,self.r));_,sqrt147_hi=sqrt_bounds(F(147))
        self.t=(self.rho_lo-U32*self.rnorm_hi-sqrt147_hi*ETA)/(1+U32);self.t2=self.t*self.t
        need(self.t>0 and ((1+U32)*self.t+U32*self.rnorm_hi+sqrt147_hi*ETA)**2<=self.rho2,'inward stored-radius protection')
        old=np.where(masks,q,-np.inf).argmax(1).astype(np.uint8)
        self.changed=np.flatnonzero(old!=labels).astype(int).tolist()
        need(len(self.changed)==20 and self.changed[0]==703 and sum(i<1387 for i in self.changed)==1,'fixed20 labels')
        need(np.array_equal(np.asarray(self.changed,np.int32),preflight['changed_state_rows']),'preflight changed identity')
        min_power=0
        for word in H.view(np.uint64).reshape(-1).tolist():
            if word&0x7fffffffffffffff:
                e=(word>>52)&2047;min_power=min(min_power,-1074 if e==0 else e-1075)
        need(min_power==-69,'frozen normal grid')
        self.A=np.zeros((5632,147),np.float64);self.meta=[];self.rhs=[];self.fixed=[];identities=[]
        for i,h in enumerate(self.H):
            ah=[abs(v) for v in h];h1=sum(ah,F(0));h2=dot(h,h)
            old_abs={a:dot(ah,[abs(v) for v in self.p[(a-1)*49:a*49]]) for a in EDITABLE}
            ref_abs={a:dot(ah,[abs(v) for v in self.r[(a-1)*49:a*49]]) for a in EDITABLE}
            w=int(labels[i]);legal=np.flatnonzero(masks[i]).astype(int).tolist();need(w in legal,'legal target')
            for u in legal:
                if u==w:continue
                strict=u<w;gap=fr(q[i,w])-fr(q[i,u]);m=int(w in EDITABLE)+int(u in EDITABLE)
                if not m:
                    passed=gap>0 if strict else gap>=0
                    need(passed,'fixed terminal first-argmax')
                    self.fixed.append([i,w,u,int(strict),int(passed)]);continue
                k=len(self.meta);need(k<5632,'bounded comparisons')
                for sign,a in ((1,w),(-1,u)):
                    if a in EDITABLE:self.A[k,(a-1)*49:a*49]=sign*H[i]
                _,support=sqrt_bounds(self.t2*m*h2)
                Sold=old_abs.get(w,F(0))+old_abs.get(u,F(0))
                Sstar=ref_abs.get(w,F(0))+ref_abs.get(u,F(0))+support
                error=GAMMA*Sold+(U32+GAMMA*(1+U32))*Sstar+(1+GAMMA)*ETA*m*h1
                changed=i in self.changed;semantic=TARGET if changed else STRICT if strict else F(0)
                rhs=error+semantic+NUMERICAL-gap
                self.meta.append({'row':k,'position':i,'winner':w,'competitor':u,'strict':strict,'changed':changed,
                    'saved_gap':gap,'semantic_margin':semantic,'numerical_reserve':NUMERICAL,
                    'combined_editable_actions':m,'old_weighted_L1':Sold,'new_ball_weighted_L1_upper':Sstar,
                    'continuous_cast_and_both_dot_error_bound':error,'rhs_for_A_times_Q_minus_BP4':rhs})
                self.rhs.append(rhs);identities.append([i,w,u,int(strict),int(changed)])
        need(len(self.meta)==5632 and len(self.fixed)==1794,'all legal comparisons')
        need(np.array_equal(np.asarray(identities,np.int32),preflight['comparison_rows']) and np.array_equal(np.asarray(self.fixed,np.int32),preflight['fixed_rows']),'exact preflight rows')
        need(sum(x['strict'] for x in self.meta)==2234 and sum(x['changed'] for x in self.meta)==67,'strict/target counts')
        self.rhs_float=np.asarray([float(v) for v in self.rhs],np.float64)
        need(np.isfinite(self.A).all() and np.isfinite(self.rhs_float).all(),'finite solver approximation')

    def linear_change(self,k,delta):
        m=self.meta[k];h=self.H[m['position']];value=F(0)
        for sign,a in ((1,m['winner']),(-1,m['competitor'])):
            if a in EDITABLE:value+=sign*dot(h,delta[(a-1)*49:a*49])
        return value

    def continuous_check(self,q):
        need(len(q)==147,'complete exact Q')
        delta=[x-b for x,b in zip(q,self.p)]
        residuals=[self.linear_change(k,delta)-rhs for k,rhs in enumerate(self.rhs)]
        ball_residual=self.t2-sum(((x-r)**2 for x,r in zip(q,self.r)),F(0))
        return {'all_linear_rows_pass':min(residuals)>=0,'minimum_exact_linear_residual':min(residuals),
            'violated_rows':[i for i,x in enumerate(residuals) if x<0],'inner_ball_pass':ball_residual>=0,
            'inner_ball_exact_residual':ball_residual,'feasible':min(residuals)>=0 and ball_residual>=0,
            'objective_BP4_half_squared_distance':dot(delta,delta)/2}

    def freeze_description(self):
        return {'schema':'hepta.closed2241-joint-Q147-inner.v1','variables':147,'editable_comparisons':5632,
            'fixed_comparisons':1794,'changed_rows':self.changed,'full196_radius_squared':F(16),
            'fixed_B_distance_squared':self.fixed_B_distance2,'remaining_Q_radius_squared':self.rho2,
            'rho_lower':self.rho_lo,'rho_upper':self.rho_hi,'R_Q_norm_upper':self.rnorm_hi,
            'inward_radius':self.t,'inward_radius_squared':self.t2,'minimum_H_raw_dyadic_power':-69,
            'sphere_square_root_outward_grid_power':-80,'target_margin':TARGET,'strict_margin':STRICT,
            'numerical_reserve':NUMERICAL,'gamma100':GAMMA,'U32':U32,'ETA':ETA,
            'rows':self.meta,'fixed_terminal_rows':self.fixed,
            'inner_problem_is_sufficient_not_complete_original_strict_or_F32_domain':True}

    def stored_proof(self,q64):
        q64=np.asarray(q64,np.float64)
        need(q64.shape==(147,) and np.isfinite(q64).all(),'finite sole numerical endpoint')
        continuous=[fr(v) for v in q64]
        # Preserve actual F64 zero signs. Nonzero words use exact nearest-even.
        words=np.asarray([np.float32(v) if float(v)==0 else nearest_f32_exact(fr(v)) for v in q64],np.float32)
        stored=[fr(v) for v in words];delta=[s-b for s,b in zip(stored,self.p)]
        need(all(abs(s-x)<=U32*abs(x)+ETA for s,x in zip(stored,continuous)),'actual exact one-cast error')
        details=[]
        for k,m in enumerate(self.meta):
            h=self.H[m['position']];nominal=m['saved_gap']+self.linear_change(k,delta);error=F(0)
            for a in (m['winner'],m['competitor']):
                if a in EDITABLE:
                    start=(a-1)*49
                    error+=GAMMA*sum((abs(v*b)+abs(v*s) for v,b,s in zip(h,self.p[start:start+49],stored[start:start+49])),F(0))
            lower=nominal-error;wanted=m['semantic_margin']+NUMERICAL
            details.append({'row':k,'position':m['position'],'winner':m['winner'],'competitor':m['competitor'],
                'actual_stored_margin_lower_bound':lower,'required_semantic_plus_numerical':wanted,
                'old_plus_new_dot_error':error,'pass':lower>=wanted})
        distance_R=self.fixed_B_distance2+sum(((s-r)**2 for s,r in zip(stored,self.r)),F(0))
        continuous_report=self.continuous_check(continuous)
        stored_inner=self.continuous_check(stored)
        margins=all(x['pass'] for x in details);radius=distance_R<=16
        return words.astype(np.float64),{'schema':'hepta.closed2241-actual-F32-word-proof.v1',
            'stored_executable_geometry_gate':bool(margins and radius),'all_stored_margin_lower_bounds_pass':margins,
            'failed_margin_rows':[x['row'] for x in details if not x['pass']],
            'stored_full196_squared_distance_to_R':distance_R,'stored_historical_radius_pass':radius,
            'stored_BP4_squared_distance':dot(delta,delta),'stored_objective_BP4_half_squared_distance':dot(delta,delta)/2,
            'stored_changed_F32_words':int(np.sum(words.view(np.uint32)!=np.asarray(self.base,np.float32).view(np.uint32))),
            'actual_cast_bound_pass':True,'maximum_actual_cast_error':max(abs(s-x) for s,x in zip(stored,continuous)),
            'continuous_inner':continuous_report,'stored_point_in_continuous_inner':stored_inner,
            'details':details,'continuous_or_discrete_global_optimality_proved':False,
            'scope':'Requires frozen H, fixed terminal bits, qualified FP64 arithmetic and independent2241 original-Actor audit. Continuous and stored gates are separate by preregistration.'}

    def dual_lower_bound(self,multipliers,continuous_report,stored_report):
        """Any nonnegative multipliers give a bound; no extra solve or point."""
        raw=np.asarray(multipliers,np.float64)
        schema_ok=raw.shape==(5633,)
        nonfinite=int(np.sum(~np.isfinite(raw))) if schema_ok else None
        if schema_ok:
            converted=[fr(v) if np.isfinite(v) and v>0 else F(0) for v in raw]
            lam=converted[:5632];eta=converted[-1]
        else:
            lam=[F(0)]*5632;eta=F(0)
        v=[x+2*eta*r for x,r in zip(self.p,self.r)]
        linear_term=F(0);positive=[]
        for k,value in enumerate(lam):
            if not value:continue
            positive.append(k)
            linear_term+=value*(self.rhs[k]+self.linear_change(k,self.p))
            m=self.meta[k];h=self.H[m['position']]
            for sign,a in ((1,m['winner']),(-1,m['competitor'])):
                if a in EDITABLE:
                    for j,hj in enumerate(h):v[(a-1)*49+j]+=sign*value*hj
        lower=dot(self.p,self.p)/2+linear_term+eta*(dot(self.r,self.r)-self.t2)-dot(v,v)/(2*(1+2*eta))
        uppers={}
        for name,report in (('continuous_endpoint',continuous_report),('stored_endpoint',stored_report)):
            if report['feasible']:
                upper=report['objective_BP4_half_squared_distance']
                need(upper>=lower,'exact weak duality')
                uppers[name]={'upper':upper,'gap':upper-lower}
        # Reuse exactly this same clipped multiplier vector for a fixed
        # weighted-halfspace separation test. No multiplier optimization.
        maximum=max(lam,default=F(0))
        weights=[x/maximum for x in lam] if maximum>0 else lam
        normal=[F(0)]*147;inner_rhs=F(0);outer_rhs=F(0)
        for k,weight in enumerate(weights):
            if not weight:continue
            m=self.meta[k];h=self.H[m['position']];ah=[abs(x) for x in h]
            h2=dot(h,h);count=m['combined_editable_actions']
            _,full_support=sqrt_bounds(self.rho2*count*h2)
            old_L1=F(0);reference_L1=F(0)
            for sign,a in ((1,m['winner']),(-1,m['competitor'])):
                if a in EDITABLE:
                    start=(a-1)*49
                    old_L1+=dot(ah,[abs(x) for x in self.p[start:start+49]])
                    reference_L1+=dot(ah,[abs(x) for x in self.r[start:start+49]])
                    for j,hj in enumerate(h):normal[start+j]+=weight*sign*hj
            # Necessary outer inequality for already-stored F32 words:
            # old_gap + A(q32-p) + old/new arithmetic error >= 0.
            # It relaxes strict tie and has no prescribed margin/cast reserve.
            outer_error=GAMMA*(old_L1+reference_L1+full_support)
            Ap=self.linear_change(k,self.p)
            inner_rhs+=weight*(Ap+self.rhs[k])
            outer_rhs+=weight*(Ap-m['saved_gap']-outer_error)
        norm2=dot(normal,normal);reference_dot=dot(normal,self.r)
        _,inner_support=sqrt_bounds(self.t2*norm2)
        _,outer_support=sqrt_bounds(self.rho2*norm2)
        inner_separation=inner_rhs-reference_dot-inner_support
        outer_separation=outer_rhs-reference_dot-outer_support
        need(not (inner_separation>0 and (continuous_report['feasible'] or stored_report['feasible'])),'no exact inner feasibility/separation contradiction')
        separation={'normalized_by_positive_maximum':maximum,'weights':[weights[k] for k in positive],
            'positive_indices':positive,'summed_normal':normal,'inner_weighted_rhs':inner_rhs,
            'outer_necessary_weighted_rhs':outer_rhs,'reference_dot':reference_dot,
            'inner_ball_support_upper':inner_support,'original_ball_support_upper':outer_support,
            'inner_separation_margin':inner_separation,'outer_necessary_separation_margin':outer_separation,
            'frozen_continuous_inner_infeasible_proved':inner_separation>0,
            'fixed_labels_stored_F32_with_original_R_radius_infeasible_proved':outer_separation>0,
            'scope':'If positive, weighted required score inequalities exceed the support of the entire declared ball. Outer test relaxes strict ties and margins and bounds actual stored-F32 arithmetic. It concerns these fixed labels/H/B/radius, not other safe policies or global root-value impossibility.'}
        return {'schema':'hepta.closed2241-convex-inner-dual-bound.v1','exact_lower_bound':lower,
            'same_inner_feasible_upper_bounds_only':uppers,'multipliers_schema_ok':schema_ok,
            'nonfinite_multiplier_entries_replaced_by_zero':nonfinite,'negative_entries_clipped_to_zero':True,
            'malformed_vector_uses_zero_multiplier_bound':not schema_ok,
            'positive_linear_indices':positive,'positive_linear_multipliers':[lam[k] for k in positive],
            'ball_multiplier':eta,'additional_solvers':0,'additional_candidate_points':0,
            'same_multiplier_ball_separation':separation,
            'bound_scope':'The complete fixed continuous inner problem including its inward ball. No upper from a point outside that same inner domain. No F32 discrete optimum claim.'}
