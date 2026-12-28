"use strict";
// Root implementation of the finite DAG adjoint equations over saved primal bounds.
// No new exponential, primal flow, host, Reader, or parameter candidate is evaluated.
return function reviewSavedGlobalAdjoint(result,originalNdu,originalLifecycle,originalGraph) {
  let checks=0,intervalOps=0,reverseNodes=0,reverseEdges=0,rationalOps=0;
  const cap={checks:250000,interval_ops:100000,rational_ops:50000};
  function need(v,s){if(++checks>cap.checks||!v)throw Error("root adjoint: "+s);}
  const Q=1n<<96n;
  function floor(n,d){need(d!==0n,"division");if(d<0n){n=-n;d=-d;}let q=n/d;if(n<0n&&n%d!==0n)q--;return q;}
  function ceil(n,d){return -floor(-n,d);}
  function pair(lo,hi){need(++intervalOps<=cap.interval_ops&&lo<=hi,"interval cap/order");return [lo,hi];}
  const Z=pair(0n,0n),O=pair(Q,Q),integer=n=>pair(BigInt(n)*Q,BigInt(n)*Q);
  const add=(x,y)=>pair(x[0]+y[0],x[1]+y[1]);
  const neg=x=>pair(-x[1],-x[0]),sub=(x,y)=>add(x,neg(y));
  const min=x=>x.reduce((a,b)=>a<b?a:b),max=x=>x.reduce((a,b)=>a>b?a:b);
  function mul(x,y){const v=[x[0]*y[0],x[0]*y[1],x[1]*y[0],x[1]*y[1]];return pair(floor(min(v),Q),ceil(max(v),Q));}
  function div(x,y){need(y[0]>0n||y[1]<0n,"nonzero interval");
    const v=[[x[0],y[0]],[x[0],y[1]],[x[1],y[0]],[x[1],y[1]]];
    return pair(min(v.map(([a,b])=>floor(a*Q,b))),max(v.map(([a,b])=>ceil(a*Q,b))));}
  function square(x){const a=x[0]*x[0],b=x[1]*x[1];return pair(x[0]<=0n&&x[1]>=0n?0n:floor(a<b?a:b,Q),ceil(a>b?a:b,Q));}
  function grid(p){need(p.precision_bits===96&&typeof p.lo==="string"&&typeof p.hi==="string","saved grid");return pair(BigInt(p.lo),BigInt(p.hi));}
  function from(p){const n=BigInt(p[0]),d=BigInt(p[1]);need(d>0n,"rational denominator");return pair(floor(n*Q,d),ceil(n*Q,d));}
  function bound(p){const a=from(p[0]),b=from(p[1]);return pair(a[0],b[1]);}
  const same=(x,y)=>x[0]===y[0]&&x[1]===y[1];
  const overlaps=(x,y)=>x[0]<=y[1]&&y[0]<=x[1];
  const contains=(x,y)=>x[0]<=y[0]&&y[1]<=x[1];
  const pack=x=>({precision_bits:96,lo:String(x[0]),hi:String(x[1])});
  function rat(n,d=1n){
    need(++rationalOps<=cap.rational_ops&&d!==0n,"rational cap/denominator");if(d<0n){n=-n;d=-d;}
    let a=n<0n?-n:n,b=d;while(b){const r=a%b;a=b;b=r;}return [n/a,d/a];
  }
  const read=p=>rat(BigInt(p[0]),BigInt(p[1]));
  const ra=(x,y)=>rat(x[0]*y[1]+y[0]*x[1],x[1]*y[1]);
  const rn=x=>[-x[0],x[1]],rs=(x,y)=>ra(x,rn(y));
  const rm=(x,y)=>rat(x[0]*y[0],x[1]*y[1]),rd=(x,y)=>rat(x[0]*y[1],x[1]*y[0]);
  const rc=(x,y)=>{const z=x[0]*y[1]-y[0]*x[1];return z<0n?-1:z>0n?1:0;};
  const eqr=(x,y)=>rc(x,y)===0,pr=x=>x.map(String),prb=x=>x.map(pr);
  const rb=x=>x.map(read),rgrid=x=>x.map(y=>rat(y,Q));
  const groups=["terminal_reward","terminal_cost","root_probability","action_probability","transition_probability","driver_coefficient","duration"];
  function verifyModel(key) {
    const raw=result.raw_models[key],saved=result[key],point=saved.point,nodes=raw.nodes,k=raw.dimension;
    const order=[],active=new Set(),done=new Set();
    function visit(id){need(nodes[id]&&!active.has(id),"acyclic existing node");
      if(done.has(id))return;active.add(id);for(const e of nodes[id].edges||[])visit(e.child);
      active.delete(id);done.add(id);order.push(id);}
    visit(raw.root);need(done.size===Object.keys(nodes).length,"whole reachable model");
    const adj=Object.fromEntries(order.map(id=>[id,Z])),g=Object.fromEntries(groups.map(name=>[name,Array.from({length:k},()=>Z)]));
    adj[raw.root]=O;
    const term=(group,j,value)=>{g[group][j]=add(g[group][j],value);};
    for(const id of [...order].reverse()){
      reverseNodes++;const n=nodes[id],p=point.nodes[id],lambda=adj[id];
      need(n.kind===p.kind,"saved node kind");
      if(n.kind==="terminal"){
        const r=read(n.reward.base),c=read(n.cost.base),net=rs(r,c),v=rb(p.value);
        need(eqr(v[0],net)&&eqr(v[1],net),"terminal full payoff");
        for(let j=0;j<k;j++){
          if(n.reward.gradient[j][0]!=="0")term("terminal_reward",j,mul(lambda,from(n.reward.gradient[j])));
          if(n.cost.gradient[j][0]!=="0")term("terminal_cost",j,neg(mul(lambda,from(n.cost.gradient[j]))));
        }
        continue;
      }
      let mass=rat(0n),mean=[rat(0n),rat(0n)];
      for(let e=0;e<n.edges.length;e++){
        const rawP=n.edges[e].p.base,prob=read(rawP),child=rb(point.nodes[n.edges[e].child].value);
        need(JSON.stringify(p.probabilities[e])===JSON.stringify(rawP),"saved base probability");
        mass=ra(mass,prob);mean=mean.map((v,j)=>ra(v,rm(prob,child[j])));
      }
      need(eqr(mass,rat(1n))&&mean.every((v,j)=>eqr(v,read(p.mean[j]))),"same complete conditional mean");
      let L=O,H=null,E=null;
      if(n.kind==="service"){
        need(JSON.stringify(p.a)===JSON.stringify(n.a.base)&&JSON.stringify(p.d)===JSON.stringify(n.d.base),"same held coefficient/clock");
        need(eqr(read(p.u),rm(rat(4n),rm(read(p.a),read(p.d)))),"original exponent argument");
        E=bound(point.exponential_enclosures[p.exp_key]);const m=bound(p.mean);
        const D=add(integer(4),mul(sub(O,E),m)),D2=square(D);
        need(D[0]>0n,"positive Mobius denominator");
        L=div(mul(integer(16),E),D2);H=div(mul(mul(integer(4),m),add(integer(4),m)),D2);
      }
      const factor=n.kind==="service"?mul(lambda,L):lambda;
      const category=n.role==="original_initial_law"?"root_probability":
        ["fresh_action_at_declared_decision_time","earlier_observed_action_randomization"].includes(n.role)?"action_probability":"transition_probability";
      n.edges.forEach((e,index)=>{
        reverseEdges++;adj[e.child]=add(adj[e.child],mul(factor,from(p.probabilities[index])));
        for(let j=0;j<k;j++)if(e.p.gradient[j][0]!=="0")
          term(category,j,mul(mul(factor,from(e.p.gradient[j])),bound(point.nodes[e.child].value)));
      });
      if(n.kind==="service"){
        const coeff=mul(mul(lambda,H),mul(integer(4),E));
        for(let j=0;j<k;j++){
          if(n.a.gradient[j][0]!=="0")term("driver_coefficient",j,mul(coeff,mul(from(p.d),from(n.a.gradient[j]))));
          if(n.d.gradient[j][0]!=="0")term("duration",j,mul(coeff,mul(from(p.a),from(n.d.gradient[j]))));
        }
      }
    }
    for(const id of order)need(same(adj[id],grid(saved.reverse.adjoints[id])),"independently reproduced node adjoint "+key+" "+id);
    for(const name of groups)for(let j=0;j<k;j++)need(same(g[name][j],grid(saved.reverse.groups[name][j])),"independent derivative group");
    const gradient=Array.from({length:k},(_,j)=>groups.reduce((s,name)=>add(s,g[name][j]),Z));
    for(let j=0;j<k;j++){
      need(same(gradient[j],grid(saved.reverse.gradient[j])),"independent full reverse gradient");
      need(overlaps(gradient[j],grid(point.first[j])),"forward-reverse compatibility");
      if(saved.box)need(contains(grid(saved.box.first[j]),gradient[j]),"whole box derivative contains independently reproduced reverse");
    }
    return {nodes:order.length,edges:order.reduce((s,id)=>s+(nodes[id].edges?.length||0),0),gradient:gradient.map(pack)};
  }
  need(result.complete&&result.first_error===null&&result.stage==="completed","actual complete");
  const originals=Object.keys(originalLifecycle.nodes);need(originals.length===400,"original actual 400 nodes");
  for(const id of originals){
    const p=result.baseline.point.nodes["n:"+id],raw=result.raw_models.baseline.nodes["n:"+id];
    need(JSON.stringify(p.value)===JSON.stringify(originalNdu.nodes[id].value),"same original owner value");
    need(originalGraph.nodes[id].kind===originalLifecycle.nodes[id].kind,"original graph node");
    if(raw.kind==="terminal")need(JSON.stringify(raw.cost.base)===JSON.stringify(originalGraph.nodes[id].terminal_cost),"original terminal cost");
    else need(JSON.stringify(raw.edges.map(e=>e.child.slice(2)).sort())===JSON.stringify(Object.keys(originalLifecycle.nodes[id].transitions).sort()),"same actual transition set");
  }
  originalNdu.prefix_L.forEach((n,i)=>need(JSON.stringify(result.baseline.point.nodes["L:"+i].value)===JSON.stringify(n.result.value),"original left prefix"));
  originalNdu.prefix_R.forEach((n,i)=>need(JSON.stringify(result.baseline.point.nodes["R:"+i].value)===JSON.stringify(n.result.value),"original right prefix"));
  need(JSON.stringify(result.baseline.point.value)===JSON.stringify(originalNdu.episode.value),"original episode");
  const reviewed=Object.fromEntries(["baseline","late","early","shared"].map(k=>[k,verifyModel(k)]));
  const gradient=result.baseline.reverse.gradient.map(grid);
  need(same(gradient[1],neg(gradient[0]))&&gradient[0][0]>0n,"exact reward-cost reflection");
  need(gradient[3][0]<=0n&&gradient[3][1]>=0n&&gradient[4][0]>0n&&gradient[5][1]<0n,"predeclared sensitivity signs");
  const differences=[];
  for(const d of result.baseline.differences){
    const plus=rb(d.plus.value),minus=rb(d.minus.value),h=read(["1","1048576"]),twoH=rm(rat(2n),h);
    const secant=[rd(rs(plus[0],minus[1]),twoH),rd(rs(plus[1],minus[0]),twoH)];
    const curvature=rgrid(grid(result.baseline.box.second[d.axis]));
    const abs=x=>x[0]<0n?rn(x):x,aa=abs(curvature[0]),bb=abs(curvature[1]),B=rc(aa,bb)>=0?aa:bb;
    const allowance=rd(rm(B,h),rat(2n)),enclosure=[rs(secant[0],allowance),ra(secant[1],allowance)];
    const g=rgrid(gradient[d.axis]);need(rc(enclosure[0],g[0])<=0&&rc(g[1],enclosure[1])<=0,"full second-order finite difference bound");
    differences.push({axis:d.axis,allowed:prb(enclosure),reverse:prb(g)});
  }
  need(JSON.stringify(differences.map(x=>x.axis))==="[0,2,3,4,5]","fixed five difference axes");
  const late=result.late.point,ee=rb(late.exponential_enclosures[late.nodes.root.exp_key]);
  const closed=e=>rd(rm(rat(123n),e),rm(rat(16n),rm(ra(rat(1n),e),ra(rat(1n),e))));
  const analytic=[closed(ee[1]),closed(ee[0])],actual=rgrid(grid(result.late.reverse.gradient[0]));
  need(rc(actual[0],analytic[0])<=0&&rc(analytic[1],actual[1])<=0,"late actor all-term analytic gradient");
  need(rc(read(result.early.point.value[0]),read(late.value[1]))>0,"strict earlier-reveal difference");
  need(contains(grid(result.shared.reverse.gradient[0]),O)&&contains(grid(result.shared.reverse.adjoints.leaf),O),"shared child both incoming edges");
  const rne=p=>{const negative=p[0]<0n,n=negative?-p[0]:p[0],q=n/p[1],r=n%p[1];
    const v=q+(2n*r>p[1]||(2n*r===p[1]&&(q&1n))?1n:0n);return negative?-v:v;};
  need(rne(rat(1n,2n))===0n&&rne(rat(262145n,524288n))===1n,"ties-even counterexample");
  need(JSON.stringify(result.checks.quantizer.selected)==="[0,3]","original tie-to-abstain rule retained");
  const w=result.work.evaluator;
  need(w.primal_calls===14&&w.primal_returns===14&&w.reverse_calls===4&&w.reverse_returns===4&&w.box_jet_calls===2&&w.box_jet_returns===2&&w.point_flows===3699&&w.box_flows===337&&w.logical_flow_returns===4036,"fixed actual work");
  for(const meter of Object.values(result.work))need(meter.first_error===null,"no hidden arithmetic failure");
  return {schema:"hepta.root.true-global-adjoint-review.v1",accepted:true,checks,interval_operations:intervalOps,rational_operations:rationalOps,
    independent_reverse_nodes:reverseNodes,independent_reverse_edges:reverseEdges,models:reviewed,
    same_original_nodes:400,same_prefix_nodes:64,same_episode:true,central_differences:differences,
    actual_first_entry_count:1,actual_primal_calls:14,actual_reverse_calls:4,actual_box_jet_calls:2,actual_logical_flows:4036,
    root_new_exponential_calls:0,root_new_primal_flows:0,root_H_calls:0,root_Reader_calls:0,root_new_parameter_candidates:0,
    original_probability_neutral_direction_retained:true,scope:"unrounded fixed finite objective and declared mathematical directions; no trained model Jacobian or NDU improvement claim"};
};
