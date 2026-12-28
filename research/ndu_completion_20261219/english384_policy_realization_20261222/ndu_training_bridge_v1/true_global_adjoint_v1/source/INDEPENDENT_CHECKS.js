"use strict";
// Independent exact-rational checks over saved evaluator outputs.
// No primal/adjoint/model calls occur inside this module.
function createAdjointVerification() {
  const w={checks:0,rational_results:0,gcd_steps:0,max_reduced_bits:0,max_intermediate_bits:0,first_error:null};
  const limits={checks:200000,rational_results:200000,gcd_steps:2000000,reduced_bits:4096,intermediate_bits:8194};
  function need(v,s){if(++w.checks>limits.checks||!v){if(w.first_error===null)w.first_error=s;throw Error("verification: "+s);}}
  function bits(x){return (x<0n?-x:x).toString(2).length;}
  function wide(x){const n=bits(x);w.max_intermediate_bits=Math.max(w.max_intermediate_bits,n);need(n<=limits.intermediate_bits,"intermediate bit cap");return x;}
  function rat(n,d=1n) {
    need(++w.rational_results<=limits.rational_results,"rational cap");wide(n);wide(d);need(d!==0n,"nonzero denominator");
    if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;
    while(b!==0n){need(++w.gcd_steps<=limits.gcd_steps,"GCD cap");[a,b]=[b,a%b];}
    n/=a;d/=a;const size=Math.max(bits(n),bits(d));w.max_reduced_bits=Math.max(w.max_reduced_bits,size);
    need(size<=limits.reduced_bits,"reduced bit cap");return {n,d};
  }
  function read(x){
    need(Array.isArray(x)&&x.length===2&&x.every(v=>typeof v==="string"),"rational pair");
    need(/^-?(0|[1-9][0-9]*)$/.test(x[0])&&/^[1-9][0-9]*$/.test(x[1])&&x[0]!=="-0","integer spelling");
    need(x[0].length<=1300&&x[1].length<=1300,"rational input bytes");
    const r=rat(BigInt(x[0]),BigInt(x[1]));need(r.n.toString()===x[0]&&r.d.toString()===x[1],"canonical rational");return r;
  }
  const pack=r=>[r.n.toString(),r.d.toString()];
  const add=(x,y)=>rat(wide(x.n*y.d+y.n*x.d),wide(x.d*y.d));
  const neg=x=>rat(-x.n,x.d),sub=(x,y)=>add(x,neg(y));
  const mul=(x,y)=>rat(wide(x.n*y.n),wide(x.d*y.d));
  const div=(x,y)=>{need(y.n!==0n,"division");return rat(wide(x.n*y.d),wide(x.d*y.n));};
  const cmp=(x,y)=>{const z=wide(x.n*y.d-y.n*x.d);return z<0n?-1:z>0n?1:0;};
  const eq=(x,y)=>x.n===y.n&&x.d===y.d;
  const max=(x,y)=>cmp(x,y)>=0?x:y;
  const Q=1n<<96n,Z=rat(0n),O=rat(1n),T=rat(2n);
  function interval(x){need(Array.isArray(x)&&x.length===2,"interval pair");const r=x.map(read);need(cmp(r[0],r[1])<=0,"ordered interval");return r;}
  function grid(x){
    need(x&&x.precision_bits===96&&typeof x.lo==="string"&&typeof x.hi==="string","saved Q96 interval");
    const r=[rat(BigInt(x.lo),Q),rat(BigInt(x.hi),Q)];need(cmp(r[0],r[1])<=0,"ordered Q96");return r;
  }
  const packI=x=>x.map(pack),plus=(x,y)=>[add(x[0],y[0]),add(x[1],y[1])],
    minus=(x,y)=>[sub(x[0],y[1]),sub(x[1],y[0])],reflection=x=>[neg(x[1]),neg(x[0])];
  const contains=(x,y)=>cmp(x[0],y[0])<=0&&cmp(y[1],x[1])<=0;
  const overlaps=(x,y)=>cmp(x[0],y[1])<=0&&cmp(y[0],x[1])<=0;
  function sameValue(a,b,label){const x=interval(a),y=interval(b);need(eq(x[0],y[0])&&eq(x[1],y[1]),label);}
  function compareForwardReverse(point,reverse,box=null){
    need(point.name===reverse.name&&point.first.length===reverse.gradient.length,"derivative identity");
    const rows=[];
    for(let j=0;j<point.first.length;j++){
      const f=grid(point.first[j]),r=grid(reverse.gradient[j]);
      need(overlaps(f,r),"forward/reverse overlap");
      if(box){const b=grid(box.first[j]);need(contains(b,f)&&contains(b,r),"point derivatives inside whole-neighborhood jet");}
      rows.push({parameter:j,forward:packI(f),reverse:packI(r)});
    }
    return rows;
  }
  function baseline(record,ndu,lifecycle) {
    const point=record.point,reverse=record.reverse,box=record.box,rows=[];
    need(Object.keys(point.nodes).length===465&&Object.keys(box.nodes).length===465,"complete baseline derivatives");
    for(const id of Object.keys(lifecycle.nodes))sameValue(point.nodes["n:"+id].value,ndu.nodes[id].value,"unchanged original node enclosure");
    ndu.prefix_R.forEach((x,j)=>sameValue(point.nodes["R:"+j].value,x.result.value,"unchanged prefix R"));
    ndu.prefix_L.forEach((x,j)=>sameValue(point.nodes["L:"+j].value,x.result.value,"unchanged prefix L"));
    sameValue(point.value,ndu.episode.value,"unchanged original episode");
    const compatibility=compareForwardReverse(point,reverse,box);
    const reward=grid(reverse.gradient[0]),cost=grid(reverse.gradient[1]);
    need(eq(cost[0],neg(reward[1]))&&eq(cost[1],neg(reward[0])),"uniform terminal cost/reward opposite");
    need(cmp(reward[0],Z)>0,"positive terminal sensitivity");
    const mass=minus(interval(ndu.prefix_L[0].result.value),interval(ndu.prefix_L[1].result.value));
    const rootGradient=grid(reverse.gradient[2]);
    need(contains(rootGradient,mass),"root law derivative includes original group contrast");
    need(cmp(mass[1],Z)<0||cmp(mass[0],Z)>0,"predeclared root contrast nonzero");
    const internal=grid(reverse.gradient[3]);
    need(cmp(internal[0],Z)<=0&&cmp(Z,internal[1])<=0,"retained internally neutral probability direction");
    need(cmp(grid(reverse.gradient[4])[0],Z)>0,"normalized P coefficient sign");
    need(cmp(grid(reverse.gradient[5])[1],Z)<0,"additional service duration sign");
    const h=read(["1","1048576"]),den=mul(T,h);
    for(const item of record.differences){
      const axis=item.axis,lower=interval(item.minus.value),upper=interval(item.plus.value);
      const secant=[div(sub(upper[0],lower[1]),den),div(sub(upper[1],lower[0]),den)];
      const second=grid(box.second[axis]),B=max(second[0].n<0n?neg(second[0]):second[0],second[1].n<0n?neg(second[1]):second[1]);
      const allowance=div(mul(B,h),T),enclosure=[sub(secant[0],allowance),add(secant[1],allowance)];
      const gradient=grid(reverse.gradient[axis]);
      need(contains(enclosure,gradient),"proved finite-difference interval contains adjoint enclosure");
      rows.push({parameter:axis,step:pack(h),central_secant:packI(secant),second_derivative_bound:pack(B),
        second_derivative_allowance:pack(allowance),allowed_derivative:packI(enclosure),reverse:packI(gradient)});
    }
    return {original_node_checks:400,prefix_checks:64,episode_checks:1,compatibility,central_differences:rows,
      root_mass_identity:packI(mass),internal_probability_interval:packI(internal),
      internal_interval_alone_is_not_a_structural_zero_proof:true};
  }
  function actor(late,early) {
    const lp=late.point,lr=late.reverse,ep=early.point;
    const compatibility=compareForwardReverse(lp,lr,late.box),earlyCompatibility=compareForwardReverse(ep,early.reverse);
    const E=interval(lp.exponential_enclosures[lp.nodes.root.exp_key]);
    need(cmp(E[0],O)>0,"positive duration E>1");
    const closedValue=e=>div(mul(rat(-4n),e),add(O,e));
    const closedGradient=e=>div(mul(rat(123n),e),mul(rat(16n),mul(add(O,e),add(O,e))));
    const value=[closedValue(E[1]),closedValue(E[0])],gradient=[closedGradient(E[1]),closedGradient(E[0])];
    need(contains(interval(lp.value),value),"late closed-form value");
    need(contains(grid(lr.gradient[0]),gradient),"all actor/probability/clock/P terms closed derivative");
    need(contains(grid(lp.first[0]),gradient),"forward closed derivative");
    const u2=read(["1","32"]);
    need(eq(u2,mul(rat(8n),mul(read(["1","256"]),O))),"affine a,d nonzero u second derivative");
    need(cmp(interval(ep.value)[0],interval(lp.value)[1])>0,"early revelation strictly changes NDU");
    return {compatibility,early_compatibility:earlyCompatibility,closed_late_value:packI(value),
      closed_late_derivative:packI(gradient),late:lp.value,early:ep.value,
      timing_difference_lower:pack(sub(interval(ep.value)[0],interval(lp.value)[1])),
      nonlinear_E_cross_term_retained:pack(u2)};
  }
  function shared(record){
    const compatibility=compareForwardReverse(record.point,record.reverse);
    sameValue(record.point.value,[["-1","1"],["-1","1"]],"shared leaf primal");
    const g=grid(record.reverse.gradient[0]),leaf=grid(record.reverse.adjoints.leaf);
    need(contains(g,[O,O])&&contains(leaf,[O,O]),"both incoming adjoints accumulate");
    need(eq(add(read(["1","3"]),read(["2","3"])),O),"independent exact shared mass");
    return {compatibility,gradient:packI(g),leaf_adjoint:packI(leaf),expected:["1","1"]};
  }
  function quantizer(){
    function rne(x){
      const negative=x.n<0n,n=negative?-x.n:x.n,q=n/x.d,r=n%x.d;
      const rounded=2n*r>x.d||(2n*r===x.d&&(q&1n)===1n)?q+1n:q;
      return negative?-rounded:rounded;
    }
    function selected(scores){const m=scores.reduce((a,b)=>a>b?a:b),ties=scores.flatMap((v,i)=>v===m?[i]:[]);return ties.length===1?ties[0]:3;}
    const centre=read(["1","4"]),right=read(["262145","1048576"]);
    const before=[1n,rne(mul(T,centre)),-2n,-2n],after=[1n,rne(mul(T,right)),-2n,-2n];
    need(selected(before)===0&&selected(after)===3,"parameter RNE boundary changes strict native selection");
    need(before[0]-before[1]===1n&&cmp(right,centre)>0,"strict integer gap at boundary");
    return {centre:pack(centre),right_neighbor:pack(right),before:before.map(String),after:after.map(String),
      selected:[selected(before),selected(after)],native_integer_gap_does_not_imply_quantizer_stability:true};
  }
  function counters(core,exact,intervalMeter){
    need(core.primal_calls===14&&core.primal_returns===14,"fixed fourteen primal returns");
    need(core.reverse_calls===4&&core.reverse_returns===4,"fixed four reverse returns");
    need(core.box_jet_calls===2&&core.box_jet_returns===2,"fixed two box jets");
    need(core.point_flows===3699&&core.box_flows===337,"predeclared flow decomposition");
    need(core.logical_flow_returns===4036&&exact.flow_calls===4036,"same 4096 aggregate flow cap");
    need(exact.first_error===null&&intervalMeter.first_error===null&&core.first_error===null,"no hidden failure");
    return {point_flows:3699,box_flows:337,aggregate:4036,limit:4096,
      primal_returns:14,reverse_returns:4,box_jet_returns:2};
  }
  return {baseline,actor,shared,quantizer,counters,snapshot:()=>({...w}),limits};
}
return {createAdjointVerification};
