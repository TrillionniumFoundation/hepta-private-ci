function prepareHiaMmGate(rawActual) {
  const actual=JSON.parse(rawActual), mm=actual.saved_evaluation;
  function must(v,m){if(!v)throw Error(m);}
  function abs(x){return x<0n?-x:x;}
  function gcd(a,b){a=abs(a);b=abs(b);while(b){const t=a%b;a=b;b=t;}return a;}
  function F(n,d=1n){must(d>0n,"positive denominator");const g=gcd(n,d);return{n:n/g,d:d/g};}
  function hx(s){must(typeof s==="string"&&/^-?0x[0-9a-f]+$/.test(s),"exact hex integer");return s[0]==="-"?-BigInt(s.slice(1)):BigInt(s);}
  function read(x){return F(hx(x.numerator_hex),hx(x.denominator_hex));}
  function add(a,b){return F(a.n*b.d+b.n*a.d,a.d*b.d);}
  function neg(a){return F(-a.n,a.d);}
  function sub(a,b){return add(a,neg(b));}
  function mul(a,b){return F(a.n*b.n,a.d*b.d);}
  function cmp(a,b){const d=a.n*b.d-b.n*a.d;return d<0n?-1:d>0n?1:0;}
  function eq(a,b){return cmp(a,b)===0;}
  function floor(a){must(a.n>=0n,"nonnegative floor");return a.n/a.d;}
  function ceil(a){must(a.n>=0n,"nonnegative ceiling");return(a.n+a.d-1n)/a.d;}
  function out(a){return{numerator:a.n.toString(),denominator:a.d.toString()};}
  const z=F(0n),one=F(1n),quarter=F(1n,4n),eighth=F(1n,8n),S=1n<<40n;
  must(actual.status==="PASS"&&mm.status==="COMPLETE","completed original MM actual");
  must(mm.new_model_calls===0&&mm.actual_fee_admission===false,"saved quality-only scope");
  const checks=[];
  function check(name,v){must(v,name);checks.push({name,passed:true});}
  const law={};
  for(const name of ["copy","delivered"]){
    const src=mm.moments[name],ys=src.payoffs.map(read);
    check(name+":34_payoffs",ys.length===34);
    check(name+":support",ys.every(y=>cmp(y,F(-5n,4n))>=0&&cmp(y,F(-1n,4n))<=0));
    const mu=mul(ys.reduce(add,z),F(1n,34n));
    const q=mul(ys.reduce((s,y)=>add(s,mul(y,y)),z),F(1n,34n));
    const v=sub(q,mul(mu,mu));
    check(name+":mean",eq(mu,read(src.mean)));
    check(name+":second",eq(q,read(src.second)));
    check(name+":variance",eq(v,read(src.variance)));
    law[name]={M:neg(mu),Q:q,V:v};
  }
  const roots=mm.cases[0].inputs.baseline_root.map(read);
  check("root_order",cmp(roots[0],one)>=0&&cmp(roots[1],roots[0])>=0);
  const target=add(one,law.copy.V);
  check("root_squared_lower",cmp(mul(roots[0],roots[0]),target)<=0);
  check("root_squared_upper",cmp(mul(roots[1],roots[1]),target)>=0);
  const meanGap=sub(law.copy.M,quarter), rootGap=sub(roots[1],one);
  const anchor=mul(eighth,add(mul(meanGap,meanGap),mul(rootGap,rootGap)));
  const dg=add(mul(F(15n,16n),sub(law.copy.M,law.delivered.M)),
               mul(eighth,sub(law.copy.Q,law.delivered.Q)));
  const gap=sub(dg,anchor),scale=F(S);
  const args=[floor(mul(scale,law.copy.M)),floor(mul(scale,law.copy.Q)),
              ceil(mul(scale,law.delivered.M)),ceil(mul(scale,law.delivered.Q)),
              ceil(mul(F(16n*S),anchor))];
  const surplus=15n*args[0]+2n*args[1]-15n*args[2]-2n*args[3]-args[4];
  const lower=F(surplus,16n*S),loss=sub(gap,lower);
  check("quantized_lower",cmp(loss,z)>=0);
  check("rounding_loss_below_bound",cmp(loss,F(35n,16n*S))<0);
  check("fixed_video_strict_gain",surplus>0n);
  const U=(1n<<64n)-1n;
  function expected(a){
    must(a.length===5&&a.every(v=>v>=0n&&v<=U),"five u64 arguments");
    const left=15n*a[0]+2n*a[1],right=15n*a[2]+2n*a[3]+a[4];
    return left>U||right>U?{status:"trapped"}:{status:"returned",values:[left>right]};
  }
  const labels=[],cases=[];
  function push(name,a){labels.push(name);cases.push({function:"ndu_mm_accept",arguments:a,expected:expected(a)});}
  push("fixed_video_quality_law",args);
  push("fixed_video_plus_hypothetical_deduction",args.slice(0,4).concat([ceil(mul(F(16n*S),add(anchor,F(1n,1024n))))]));
  push("equal_score_strict_boundary",[1n,0n,0n,0n,15n]);
  push("one_integer_unit_above_boundary",[1n,0n,0n,0n,14n]);
  push("one_integer_unit_below_boundary",[1n,0n,0n,0n,16n]);
  push("second_moment_coefficient",[0n,1n,0n,0n,1n]);
  push("identical_scaled_moments",[1n,1n,1n,1n,0n]);
  push("zero_score",[0n,0n,0n,0n,0n]);
  push("overflow_old_mean",[U,0n,0n,0n,0n]);
  push("overflow_old_second",[0n,1n<<63n,0n,0n,0n]);
  push("overflow_new_mean",[0n,0n,U,0n,0n]);
  push("overflow_new_deduction",[0n,0n,1n,0n,U]);
  const params=["old_m_lower","old_q_lower","new_m_upper","new_q_upper","deduction_upper"].map(name=>({name,type:"u64"}));
  const ops=[];
  function sum(name,a,b){ops.push({op:"int.add.checked",args:[a,b],out:[{name,type:"u64"}],attrs:{}});return name;}
  function times15(x,p){
    const x2=sum(p+"2",x,x),x4=sum(p+"4",x2,x2),x8=sum(p+"8",x4,x4);
    const x12=sum(p+"12",x8,x4),x14=sum(p+"14",x12,x2);
    return sum(p+"15",x14,x);
  }
  const old15=times15(params[0].name,"old_m"),old2=sum("old_q2",params[1].name,params[1].name);
  const left=sum("old_total",old15,old2);
  const new15=times15(params[2].name,"new_m"),new2=sum("new_q2",params[3].name,params[3].name);
  const right0=sum("new_total",new15,new2),right=sum("new_with_deduction",right0,params[4].name);
  ops.push({op:"compare.gt",args:[left,right],out:[{name:"accepted",type:"bool"}],attrs:{}});
  must(ops.length===18,"fixed 18-op Core");
  const core={schema:"hepta.hia.program.v8",module:"ndu_fixed_mm_gate",
    functions:[{name:"ndu_mm_accept",params,returns:["bool"],effects:["trap"],entry:"entry",
      blocks:[{id:"entry",params,ops,term:{op:"ret",values:["accepted"]}}]}]};
  const workload={schema:"hepta.hia.agent.workload.v1",cases,warmup_iterations:0,repetitions:1};
  function jsonBig(value){
    if(typeof value==="bigint")return value.toString();
    if(value===null||typeof value!=="object")return JSON.stringify(value);
    if(Array.isArray(value))return "["+value.map(jsonBig).join(",")+"]";
    return "{"+Object.entries(value).map(([k,v])=>JSON.stringify(k)+":"+jsonBig(v)).join(",")+"}";
  }
  const objective={schema:"hepta.hia.agent.objective.v1",metric:"artifact_bytes",allow_unchanged:true,
    required_claims:["core_admission","encoding_check","lowering_refinement"],min_improvement_ratio:0,require_net_benefit:false};
  const cost={schema:"hepta.hia.agent.cost-policy.v1",expected_invocations:"0",
    external_costs:{model_tokens:null,model_wall_ns:null,discovery_wall_ns:null},external_costs_complete:false};
  return{core:JSON.stringify(core)+"\n",workload:jsonBig(workload)+"\n",
    objective:JSON.stringify(objective)+"\n",cost:JSON.stringify(cost)+"\n",
    binding:{schema:"hepta.ndu.hia-mm-fixed-binder.v1",checks,case_names:labels,core_ops:18,
      profile:{b:"1/4",delta:"1",eta:"-1/4",lambda:"1",scale:S.toString()},
      source_actual:{bytes:162967,sha256:"746d212a0dc747b5017009f56ff41312f57b83ec7899575c36c4c7f4f4efc4ff"},
      source_read:"Only exact hexadecimal rational fields; no JSON integer-to-float mathematics.",
      objective_family:"global_terminal_empirical_quality",cost_admitted:false,population_claim:false,policy_activation:false,
      cases_are_frozen_before_native_execution:true,new_model_calls:0,new_square_roots:0,
      fixed_video:{arguments:args.map(String),delta_G:out(dg),anchor_upper:out(anchor),
        prequantization_gain_lower:out(gap),integer_surplus:surplus.toString(),
        quantized_gain_lower:out(lower),rounding_loss:out(loss),rounding_loss_bound:out(F(35n,16n*S))}}};
}
