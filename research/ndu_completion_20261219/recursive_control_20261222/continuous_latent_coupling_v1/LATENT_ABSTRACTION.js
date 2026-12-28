"use strict";
// Frozen mathematical fixtures. This module does not call a model or old entry.
function createLatentAbstraction(A) {
  const state = {cases:[],flows:[],pending:null,flow_attempts:0,flow_returns:0,first_error:null};
  const point = x => [x,x];
  const packI = x => x.map(A.pack);
  const read = A.read;
  const r = (n,d=1n) => A.rat(n,d);
  const abs = x => x.n<0n ? A.neg(x) : x;
  function flow(tag,p,d,v) {
    A.need(state.flow_attempts<15,"new fixture flow cap");
    state.flow_attempts++;
    state.pending={tag,p:p.slice(),duration:d,mean:packI(v)};
    const answer=A.flow(p,d,v);
    state.flow_returns++;
    state.flows.push({...state.pending,value:packI(answer)});
    state.pending=null;
    return answer;
  }
  function select(values) {
    A.need(values.length>=1&&values.length<=8,"finite menu");
    let winner=null;
    for(let i=0;i<values.length;i++) {
      if(values.every((other,j)=>i===j||A.cmp(values[i][0],other[1])>0)) {
        A.need(winner===null,"unique strict winner"); winner=i;
      }
    }
    return winner;
  }
  function coupledBackupError(childExpected,L,epsilon,J,beta,kappa,deltaE,preRound,postRound) {
    for(const x of [childExpected,L,epsilon,J,beta,deltaE,preRound,postRound])
      A.need(A.cmp(x,A.zero)>=0,"nonnegative coupling certificate");
    A.need(A.cmp(beta,A.one)<=0&&A.cmp(kappa,A.one)>=0,"probability/operator bound");
    const mean=A.add(A.add(childExpected,A.mul(L,epsilon)),A.add(A.mul(J,beta),preRound));
    return A.add(A.mul(kappa,mean),A.add(deltaE,postRound));
  }
  function boundaryCrossingBound(alpha,epsilon,radius) {
    A.need(A.cmp(alpha,A.zero)>=0&&A.cmp(alpha,A.one)<=0,"boundary strip mass");
    A.need(A.cmp(epsilon,A.zero)>=0&&A.cmp(radius,A.zero)>0,"transport/radius");
    return A.min(A.one,A.add(alpha,A.div(epsilon,radius)));
  }
  function fullKey(s) {
    return JSON.stringify({latent:s.latent,P:s.P,C:s.C,elapsed:s.elapsed,
      remaining:s.remaining,legal:s.legal,pending:s.pending});
  }
  function append(id,data) {state.cases.push({id,...data});}
  function compute(plan) {
    try {
      A.need(plan.schema==="hepta.continuous-latent-riccati-abstraction-plan.v1","plan schema");
      A.need(plan.cases.join("|")==="continuous_reset|first_passage|state_alias|positive_shared_child|boundary_strip","fixed cases");
      const p=plan.inputs.production_profile,eps=read(plan.inputs.epsilon);
      A.need(p.duration===1&&p.Q32==="4294967296","original clock");
      A.need(A.cmp(eps,A.zero)>0&&A.cmp(eps,r(1n,4n))<0,"small positive epsilon");
      const zero=A.zero,bad=r(-4n),safe=read(plan.inputs.continuous_reset.safe);
      const trueReset=flow("reset.true",p.P_zero,1,point(zero));
      const abstractReset=flow("reset.abstract",p.P_zero,1,point(bad));
      const safeValue=flow("reset.safe",p.P_zero,1,point(safe));
      append("continuous_reset",{
        value_action_order:["reset_sensitive_service","safe_service"],
        laws:{true:plan.inputs.continuous_reset.law,abstract:plan.inputs.continuous_reset.abstract_law},
        TV:A.pack(A.one),W1:A.pack(A.div(eps,r(2n))),
        boundary_cross_probability:A.pack(A.one),jump_budget:A.pack(r(4n)),
        values:{true:packI(trueReset),abstract:packI(abstractReset),safe:packI(safeValue)},
        true_selected:select([trueReset,safeValue]),abstract_selected:select([abstractReset,safeValue]),
        utility_gap:A.pack(A.sub(trueReset[0],abstractReset[1])),
        bare_L1_W1_bound:A.pack(A.div(eps,r(2n)))
      });
      const truePath=[eps,A.neg(eps),eps],abstractPath=[eps,eps,eps];
      const trueMinimum=truePath.reduce(A.min),abstractMinimum=abstractPath.reduce(A.min);
      const trueHit=A.cmp(trueMinimum,zero)<=0,abstractHit=A.cmp(abstractMinimum,zero)<=0;
      const endpoint=abs(A.sub(truePath[2],abstractPath[2]));
      const pathDistance=truePath.map((x,i)=>abs(A.sub(x,abstractPath[i]))).reduce(A.max);
      const truePathValue=flow("path.true",p.P_zero,1,point(trueHit?bad:zero));
      const abstractPathValue=flow("path.abstract",p.P_zero,1,point(abstractHit?bad:zero));
      append("first_passage",{
        value_action_order:["reset_sensitive_service","safe_service"],
        times:plan.inputs.first_passage.times,true_path:truePath.map(A.pack),abstract_path:abstractPath.map(A.pack),
        true_minimum:A.pack(trueMinimum),abstract_minimum:A.pack(abstractMinimum),
        true_hit:trueHit,abstract_hit:abstractHit,endpoint_distance:A.pack(endpoint),path_sup_distance:A.pack(pathDistance),
        true_value:packI(truePathValue),abstract_value:packI(abstractPathValue),
        true_selected:select([truePathValue,safeValue]),abstract_selected:select([abstractPathValue,safeValue]),
        filtration:"held P/d known at start; path reset flag revealed only at completion"
      });
      const alias=plan.inputs.state_alias,delay=read(alias.delay_gross);
      const PComparator=point(read(alias.P_comparator));
      const lowValue=flow("state.P_low",p.P_low_a,1,point(delay));
      const highValue=flow("state.P_high",p.P_high_a,1,point(delay));
      const C0=read(alias.accumulated_costs[0]),C1=read(alias.accumulated_costs[1]);
      const costGross=read(alias.cost_comparator_gross);
      const C0Value=flow("state.C0",p.P_zero,1,point(A.sub(delay,C0)));
      const C1Value=flow("state.C1",p.P_zero,1,point(A.sub(delay,C1)));
      const stateBase={latent:["0"],P:p.P_zero,C:A.pack(C0),elapsed:0,remaining:1,legal:["emit","delay"],pending:null};
      const states={
        P_low:{...stateBase,P:p.P_low_a},P_high:{...stateBase,P:p.P_high_a},
        C0:stateBase,C1:{...stateBase,C:A.pack(C1)},
        expired:{...stateBase,elapsed:1,remaining:0,legal:["emit"]}
      };
      const keys=Object.fromEntries(Object.entries(states).map(([name,s])=>[name,fullKey(s)]));
      const sameMenus=JSON.stringify(states.C0.legal)===JSON.stringify(states.expired.legal);
      append("state_alias",{
        value_action_order:["delay","emit"],
        states,full_state_keys:keys,latent_only_key:JSON.stringify(stateBase.latent),latent_distance:A.pack(zero),
        P_values:{low:packI(lowValue),high:packI(highValue),comparator:packI(PComparator)},
        P_low_selected:select([lowValue,PComparator]),P_high_selected:select([highValue,PComparator]),
        C_values:{C0:packI(C0Value),C1:packI(C1Value),
          immediate_C0:packI(point(A.sub(costGross,C0))),immediate_C1:packI(point(A.sub(costGross,C1)))},
        C0_selected:select([C0Value,point(A.sub(costGross,C0))]),
        C1_selected:select([C1Value,point(A.sub(costGross,C1))]),
        clock_comparison_status:sameMenus?"matched":"incompatible_actions"
      });
      const positive=plan.inputs.positive,a=r(1n,4n),b=r(3n,4n);
      const cube=x=>A.mul(A.mul(x,x),x);
      const moment=A.div(A.sub(cube(b),cube(a)),A.mul(r(3n),A.sub(b,a)));
      const centers=positive.centers.map(read);
      const abstractMoment=A.div(centers.map(x=>A.mul(x,x)).reduce(A.add),r(2n));
      const trueMean=A.neg(A.add(A.one,moment)),abstractMean=A.neg(A.add(A.one,abstractMoment));
      const meanError=abs(A.sub(trueMean,abstractMean));
      const cellWidth=A.div(A.sub(b,a),r(2n)),distance=A.div(cellWidth,r(4n));
      const localL=A.mul(r(2n),b);
      const localBound=coupledBackupError(zero,localL,distance,zero,zero,A.one,zero,zero,zero);
      const tLeft=flow("positive.true.left",p.P_low_a,1,point(trueMean));
      const tRight=flow("positive.true.right",p.P_high_a,1,point(trueMean));
      const trueRoot=flow("positive.true.root",p.P_zero,1,A.mean([[1,tLeft],[2,tRight]]));
      const aLeft=flow("positive.abstract.left",p.P_low_a,1,point(abstractMean));
      const aRight=flow("positive.abstract.right",p.P_high_a,1,point(abstractMean));
      const abstractRoot=flow("positive.abstract.root",p.P_zero,1,A.mean([[1,aLeft],[2,aRight]]));
      const e0=A.exponential(r(1n,16n)),eL=A.exponential(r(1n,32n)),eR=A.exponential(r(3n,32n));
      const wLeft=A.div(e0[1],r(3n)),wRight=A.mul(A.div(r(2n),r(3n)),e0[1]);
      const wLeaf=A.add(A.mul(wLeft,eL[1]),A.mul(wRight,eR[1]));
      const lostIncoming=A.mul(wRight,eR[1]);
      const coarseRootBound=A.mul(wLeaf,localBound),exactMeanRootBound=A.mul(wLeaf,meanError);
      const other=positive.other_menu_values.map(x=>point(read(x)));
      const robust=[A.sub(abstractRoot[0],coarseRootBound),A.add(abstractRoot[1],coarseRootBound)];
      append("positive_shared_child",{
        value_action_order:["coupled_composite_service","safe_1","safe_2","safe_3","safe_4"],
        exact_integrals:{second_moment:A.pack(moment),abstract_second_moment:A.pack(abstractMoment),
          mean_true:A.pack(trueMean),mean_abstract:A.pack(abstractMean),mean_error:A.pack(meanError)},
        coupling:{TV:A.pack(A.one),W1:A.pack(distance),L:A.pack(localL),boundary_probability:A.pack(zero),local_bound:A.pack(localBound)},
        graph:{nodes:["root","left","right","shared_terminal"],edges:[["root","left",1,3],["root","right",2,3],["left","shared_terminal",1,1],["right","shared_terminal",1,1]]},
        operator_bounds:{root:e0.map(A.pack),left:eL.map(A.pack),right:eR.map(A.pack)},
        transport:{left:A.pack(wLeft),right:A.pack(wRight),shared_terminal:A.pack(wLeaf),
          wrong_last_incoming_only:A.pack(lostIncoming),coarse_root_bound:A.pack(coarseRootBound),
          exact_mean_root_bound:A.pack(exactMeanRootBound)},
        true_root:packI(trueRoot),abstract_root:packI(abstractRoot),
        root_gap:[A.sub(abstractRoot[0],trueRoot[1]),A.sub(abstractRoot[1],trueRoot[0])].map(A.pack),
        menu_size:1+other.length,true_selected:select([trueRoot,...other]),
        abstract_selected:select([abstractRoot,...other]),robust_selected:select([robust,...other]),
        expanded_abstract_root:packI(robust),other_values:other.map(packI)
      });
      const strip=plan.inputs.strip,N=A.integer(strip.equal_midpoint_cells);
      A.need(strip.equal_midpoint_cells===512,"fixed midpoint grid");
      const width=A.div(r(2n),N),W1=A.div(width,r(4n)),radius=read(strip.radius);
      const alpha=radius,tail=A.div(W1,radius),beta=boundaryCrossingBound(alpha,W1,radius);
      const meanBound=A.add(A.mul(read(strip.local_L),W1),A.mul(read(strip.jump_budget),beta));
      const halfWidth=A.div(width,r(2n));
      const negativeFirst=A.add(r(-1n),halfWidth),negativeLast=A.neg(halfWidth);
      const positiveFirst=halfWidth,positiveLast=A.sub(A.one,halfWidth);
      const negativeAverage=A.div(A.add(negativeFirst,negativeLast),r(2n));
      const positiveAverage=A.div(A.add(positiveFirst,positiveLast),r(2n));
      const gridMean=A.div(A.add(A.add(r(-3n),negativeAverage),A.sub(r(-1n),positiveAverage)),r(2n));
      const trueStripMean=r(-5n,2n);
      append("boundary_strip",{
        finite_cells:strip.equal_midpoint_cells,TV:A.pack(A.one),W1:A.pack(W1),radius:A.pack(radius),
        boundary_mass_upper:A.pack(alpha),markov_tail_upper:A.pack(tail),cross_probability_upper:A.pack(beta),
        jump_augmented_mean_bound:A.pack(meanBound),midpoint_extremes:[negativeFirst,negativeLast,positiveFirst,positiveLast].map(A.pack),
        actual_cross_probability:A.pack(zero),true_mean:A.pack(trueStripMean),grid_mean:A.pack(gridMean),
        actual_mean_error:A.pack(abs(A.sub(trueStripMean,gridMean)))
      });
      A.need(state.flow_attempts===15&&state.flow_returns===15,"fixed flow count");
      A.need(A.snapshot().exp_terms===144,"three original-profile exponentials");
      return {schema:"hepta.continuous-latent-riccati-abstraction-core.v1",complete:true,...state,arithmetic:A.snapshot()};
    } catch(error) {
      state.first_error=String(error&&error.message||error);
      throw error;
    }
  }
  function snapshot(){return {...state,arithmetic:A.snapshot()};}
  return {compute,snapshot,coupledBackupError,boundaryCrossingBound};
}
return {createLatentAbstraction};
