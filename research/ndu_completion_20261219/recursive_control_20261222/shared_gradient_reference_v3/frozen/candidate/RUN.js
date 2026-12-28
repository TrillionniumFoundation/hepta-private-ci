"use strict";
let nduSharedReferenceEntered = false;
let nduSharedReferenceRetained = null;
function readNduSharedGradientReferencePrefix() {
  return nduSharedReferenceRetained === null ? null :
    JSON.parse(JSON.stringify(nduSharedReferenceRetained));
}
function runNduSharedGradientReference() {
  if (nduSharedReferenceEntered) throw Error("single entry already consumed");
  nduSharedReferenceEntered = true;
  const cap = Object.freeze({rational:1200000, integer:12000000, gcd:4000000,
    max_bits:2048, models:27, max_nodes:12, max_paths:42, wall_ms:60000});
  const started = Date.now(), meter = {rational:0,integer:0,gcd:0,max_bits:0,models:0,
    nodes:0,paths:0,assertions:0};
  const allResults=[],negativeResults=[];
  nduSharedReferenceRetained={status:"running",caps:cap,metrics:meter,
    models:allResults,negative_controls:negativeResults,first_failure:null};
  try {
  const bump = (kind, n=1) => {
    meter[kind] += n;
    if (meter[kind] > cap[kind]) throw Error("bounded work exceeded: "+kind);
    if (Date.now()-started > cap.wall_ms) throw Error("reference wall bound exceeded");
  };
  const checked = v => {
    const a=v<0n?-v:v;
    const bits=a===0n?0:a.toString(2).length;
    meter.max_bits=Math.max(meter.max_bits,bits);
    if(bits>cap.max_bits)throw Error("integer bit bound");
    return v;
  };
  const iz=(op,a,b) => {bump("integer");return checked(op==="+"?a+b:op==="-"?a-b:
    op==="*"?a*b:op==="/"?a/b:a%b);};
  const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b!==0n){bump("gcd");const r=iz("%",a,b);a=b;b=r;}return a;};
  const R=(n,d=1n)=>{
    bump("rational");n=checked(BigInt(n));d=checked(BigInt(d));
    if(d===0n)throw Error("zero rational denominator");
    if(d<0n){n=-n;d=-d;}
    const g=gcd(n,d);
    return Object.freeze({n:iz("/",n,g),d:iz("/",d,g)});
  };
  // Private constructor: its two callers prove the rational is already reduced.
  const fromReduced=(n,d)=>{
    bump("rational");
    if(typeof n!=="bigint"||typeof d!=="bigint"||d<=0n)
      throw Error("invalid reduced rational");
    return Object.freeze({n:checked(n),d:checked(d)});
  };
  const add=(a,b)=>{
    const g=gcd(a.d,b.d),ad=iz("/",a.d,g),bd=iz("/",b.d,g);
    const n=iz("+",iz("*",a.n,bd),iz("*",b.n,ad)),cancel=gcd(n,g);
    return fromReduced(iz("/",n,cancel),iz("*",ad,iz("/",b.d,cancel)));
  };
  const neg=a=>R(-a.n,a.d),sub=(a,b)=>add(a,neg(b));
  const mul=(a,b)=>{const g=gcd(a.n,b.d),j=gcd(b.n,a.d);
    return fromReduced(iz("*",iz("/",a.n,g),iz("/",b.n,j)),
      iz("*",iz("/",a.d,j),iz("/",b.d,g)));};
  const div=(a,b)=>{if(b.n===0n)throw Error("zero rational divisor");return mul(a,R(b.d,b.n));};
  const same=(a,b)=>a.n===b.n&&a.d===b.d;
  const compare=(a,b)=>{const d=iz("-",iz("*",a.n,b.d),iz("*",b.n,a.d));return d<0n?-1:d>0n?1:0;};
  const zero=R(0),one=R(1),four=R(4);
  const sum=xs=>xs.reduce(add,zero),scale=(a,n,d=1)=>mul(a,R(n,d));
  const vector=()=>[zero,zero],vadd=(a,b)=>a.map((x,i)=>add(x,b[i]));
  const vscale=(a,s)=>a.map(x=>mul(x,s)),vsame=(a,b)=>a.every((x,i)=>same(x,b[i]));
  const assert=(v,label)=>{meter.assertions++;if(v!==true)throw Error("assert: "+label);};
  const show=q=>q.n.toString()+"/"+q.d.toString(),showv=v=>v.map(show);
  const affine=(base,coeff,theta)=>{
    const g=coeff.map(c=>R(c[0],c[1]));
    return {v:add(R(base[0],base[1]),sum(theta.map((t,i)=>mul(t,g[i])))),g};
  };
  const dual=(v,g=vector())=>({v,g});
  const dc=n=>dual(R(n)),da=(a,b)=>dual(add(a.v,b.v),vadd(a.g,b.g));
  const dn=a=>dual(neg(a.v),a.g.map(neg)),ds=(a,b)=>da(a,dn(b));
  const dm=(a,b)=>dual(mul(a.v,b.v),vadd(vscale(a.g,b.v),vscale(b.g,a.v)));
  const dd=(a,b)=>dual(div(a.v,b.v),vscale(vadd(vscale(a.g,b.v),
    vscale(b.g,neg(a.v))),div(one,mul(b.v,b.v))));
  // Generic dual arithmetic is independent of the closed-form Phi derivatives below.
  const dualPhi=(E,m)=>dd(dm(dm(dc(4),E),m),da(dc(4),dm(ds(dc(1),E),m)));
  const phi=(E,m)=>div(mul(mul(four,E),m),add(four,mul(sub(one,E),m)));
  const partials=(E,m)=>{
    const d=add(four,mul(sub(one,E),m)),d2=mul(d,d);
    return {m:div(scale(E,16),d2),E:div(mul(scale(m,4),add(four,m)),d2)};
  };
  // Fixed model; theta only changes declared probabilities, time and real stop cost.
  // s(x) is public context, and z=theta[0]+s(x)*theta[1] is a shared linear encoder.
  const model=(k,x,y,theta)=>{
    const s=x===1?1:-1,t=k%2===0?1:-1;
    const stop=affine([1,4],[[1,16],[s,16]],theta);
    const text=affine([3,8],[[-1,32],[t-s,32]],theta);
    const image={v:sub(sub(one,stop.v),text.v),g:vscale(vadd(stop.g,text.g),R(-1))};
    // Fixed task reward minus a positive, once-paid stopping cost.
    const reward=R(-40+8*y+2*s-k,16);
    const g=affine([-40+8*y+2*s-k,16],[[1,64],[-s,128]],theta);
    const cost=affine([1,16],[[-1,64],[s,128]],theta);
    const fixedReward=add(reward,R(1,16));
    assert(same(g.v,sub(fixedReward,cost.v)),"stop cost charged once");
    assert(compare(cost.v,zero)>0&&compare(g.v,R(-4))>=0&&compare(g.v,zero)<=0,"cost and utility range");
    const actions=[{id:"stop",pi:stop}];
    for(const a of [1,2]){
      const p=affine([a===1?16+2*(2*y-1)+s:12+2*(2*y-1)+s,32],
        [[a===1?3:1,64],[4*s+k,128]],theta);
      const E=affine([32+(a===2?8:0)+2*k+y,16],[[1,32],[2*s+1,64]],theta);
      assert(compare(p.v,zero)>0&&compare(p.v,one)<0,"fixed positive transition support");
      assert(compare(E.v,one)>=0&&compare(E.v,R(3))<0,"known nonnegative clock lambda");
      const p0={v:sub(one,p.v),g:p.g.map(neg)};
      actions.push({id:a===1?"text":"image",pi:a===1?text:image,P:[p0,p],E});
    }
    for(const a of actions)assert(compare(a.pi.v,zero)>0,"positive policy support");
    assert(same(sum(actions.map(a=>a.pi.v)),one),"policy normalization");
    assert(vsame(actions.reduce((v,a)=>vadd(v,a.pi.g),vector()),vector()),"policy derivative normalization");
    return {g,actions};
  };

  const key=(k,x,y)=>k+":"+x+":"+y;
  const fixture = (N,theta) => {
    bump("models");
    const nodes=new Map();
    for(let k=N;k>=0;k--)for(const x of [0,1])for(const y of [0,1]){
      meter.nodes++;
      const src=model(k,x,y,theta),terms={policy:vector(),stop:vector(),
        transition:vector(),clock:vector()},branches=[];
      let J=zero,ad=dual(zero),D=vector();
      if(k===N){
        J=src.g.v;ad=src.g;D=src.g.g;
      }else{
        for(const a of src.actions){
          let Q,adQ,m=null,pd=null;
          if(a.id==="stop"){
            Q=src.g.v;adQ=src.g;
            terms.stop=vscale(src.g.g,a.pi.v);
          }else{
            const next=[0,1].map(yy=>nodes.get(key(k+1,x,yy)));
            m=sum(a.P.map((p,i)=>mul(p.v,next[i].J)));
            const adM=a.P.map((p,i)=>dm(p,next[i].ad)).reduce(da,dual(zero));
            Q=phi(a.E.v,m);adQ=dualPhi(a.E,adM);pd=partials(a.E.v,m);
            terms.clock=vadd(terms.clock,vscale(a.E.g,mul(a.pi.v,pd.E)));
            const lawDerivative=a.P.reduce((v,p,i)=>vadd(v,vscale(p.g,next[i].J)),vector());
            terms.transition=vadd(terms.transition,vscale(lawDerivative,mul(a.pi.v,pd.m)));
            for(let yy=0;yy<2;yy++)branches.push({next:key(k+1,x,yy),
              weight:mul(mul(a.pi.v,pd.m),a.P[yy].v)});
          }
          terms.policy=vadd(terms.policy,vscale(a.pi.g,Q));
          J=add(J,mul(a.pi.v,Q));ad=da(ad,dm(a.pi,adQ));
          a.Q=Q;a.m=m;a.pd=pd;
        }
        D=Object.values(terms).reduce(vadd,vector());
        for(const b of branches)D=vadd(D,vscale(nodes.get(b.next).D,b.weight));
      }
      assert(same(J,ad.v),"value equals generic rational dual evaluation");
      assert(vsame(D,ad.g),"closed-form adjoint equals generic rational dual evaluation");
      assert(compare(J,R(-4))>=0&&compare(J,zero)<=0,"all conditional values remain in range");
      nodes.set(key(k,x,y),{k,x,y,J,D,ad,src,terms,
        B:Object.values(terms).reduce(vadd,vector()),branches});
    }
    assert(nodes.size<=cap.max_nodes,"per-model node cap");
    const starts=[0,1].map(x=>nodes.get(key(0,x,0)));
    const value=scale(sum(starts.map(r=>r.J)),1,2);
    const derivative=vscale(starts.reduce((v,r)=>vadd(v,r.D),vector()),R(1,2));
    let mu=new Map(starts.map(r=>[key(0,r.x,0),R(1,2)])),forward=vector();
    for(let k=0;k<N;k++){
      const next=new Map();
      for(const [id,w] of mu){
        const r=nodes.get(id);forward=vadd(forward,vscale(r.B,w));
        for(const b of r.branches)next.set(b.next,add(next.get(b.next)||zero,mul(w,b.weight)));
      }
      mu=next;
    }
    for(const [id,w] of mu)forward=vadd(forward,vscale(nodes.get(id).src.g.g,w));
    assert(vsame(forward,derivative),"unnormalized forward occupation identity");
    let pathGradient=vector(),baselineGradient=vector(),mass=zero,pathCount=0;
    const end=(prob,acc,accBase)=>{
      pathCount++;meter.paths++;mass=add(mass,prob);
      pathGradient=vadd(pathGradient,vscale(acc,prob));
      baselineGradient=vadd(baselineGradient,vscale(accBase,prob));
    };
    const visit=(k,x,y,prob,W,acc,accBase)=>{
      const r=nodes.get(key(k,x,y));
      if(k===N){const terminal=vscale(r.src.g.g,W);
        end(prob,vadd(acc,terminal),vadd(accBase,terminal));return;}
      const baselinePolicy=scale(r.src.g.v,1,2);
      for(const a of r.src.actions){
        const policyScore=vscale(a.pi.g,div(one,a.pi.v));
        const ps=vscale(policyScore,a.Q),pbs=vscale(policyScore,sub(a.Q,baselinePolicy));
        if(a.id==="stop"){
          end(mul(prob,a.pi.v),vadd(acc,vscale(vadd(ps,r.src.g.g),W)),
            vadd(accBase,vscale(vadd(pbs,r.src.g.g),W)));
        }else{
          const clock=vscale(a.E.g,a.pd.E),baselineTransition=scale(a.m,1,2);
          for(const yy of [0,1]){
            const nr=nodes.get(key(k+1,x,yy)),p=a.P[yy];
            const score=vscale(p.g,div(one,p.v));
            const law=vscale(score,mul(a.pd.m,nr.J));
            const lawBase=vscale(score,mul(a.pd.m,sub(nr.J,baselineTransition)));
            visit(k+1,x,yy,mul(mul(prob,a.pi.v),p.v),mul(W,a.pd.m),
              vadd(acc,vscale(vadd(vadd(ps,clock),law),W)),
              vadd(accBase,vscale(vadd(vadd(pbs,clock),lawBase),W)));
          }
        }
      }
    };
    for(const x of [0,1])visit(0,x,0,R(1,2),one,vector(),vector());
    assert(pathCount<=cap.max_paths,"complete history path cap");
    assert(same(mass,one),"complete path probability mass");
    assert(vsame(pathGradient,derivative),"full exact score expectation");
    assert(vsame(baselineGradient,derivative),"parameter-dependent predictable baseline with stop-gradient");
    return {N,theta,nodes,value,derivative,pathCount};
  };

  // Closed-form hand truth, not obtained from any fixture evaluation.
  assert(same(R(-6,-8),R(3,4)),"rational canonical signs");
  assert(same(phi(R(2),R(-2)),R(-8,3)),"Phi(2,-2) hand value");
  const hand=partials(R(2),R(-2));
  assert(same(hand.m,R(8,9))&&same(hand.E,R(-4,9)),"Phi hand partials");
  const adHand=dualPhi(dual(R(2),[one,zero]),dual(R(-2),[zero,one]));
  assert(vsame(adHand.g,[R(-4,9),R(8,9)]),"independent dual hand partials");
  const missing=(r,mode)=>{
    const values=new Map();
    for(let k=r.N;k>=0;k--)for(const x of [0,1])for(const y of [0,1]){
      const node=r.nodes.get(key(k,x,y));
      let d;
      if(k===r.N)d=mode==="stop"?vector():node.src.g.g;
      else{
        d=Object.entries(node.terms).filter(([name])=>name!==mode)
          .reduce((v,[,term])=>vadd(v,term),vector());
        if(mode!=="local_only"){
          const mass=sum(node.branches.map(b=>b.weight));
          for(const b of node.branches){
            const weight=mode==="normalize_transport"?div(b.weight,mass):b.weight;
            d=vadd(d,vscale(values.get(b.next),weight));
          }
        }
      }
      values.set(key(k,x,y),d);
    }
    return vscale(vadd(values.get(key(0,0,0)),values.get(key(0,1,0))),R(1,2));
  };
  const grid=[-1,0,1];
  for(const N of [0,1,2])for(const a of grid)for(const b of grid){
    const r=fixture(N,[R(a,8),R(b,8)]);
    if(N===0){
      assert(same(r.value,add(R(-5,2),scale(r.theta[0],1,64))),"N0 population hand value");
      assert(vsame(r.derivative,[R(1,64),zero]),"N0 population hand gradient");
    }
    allResults.push({N,theta:showv(r.theta),value:show(r.value),
      gradient:showv(r.derivative),nodes:r.nodes.size,paths:r.pathCount});
    if(N===2&&a===1&&b===-1){
      for(const mode of ["policy","transition","clock","stop","normalize_transport","local_only"]){
        const wrong=missing(r,mode),difference=vadd(wrong,r.derivative.map(neg));
        // This fixed counterexample must actually distinguish each omitted path.
        assert(!vsame(wrong,r.derivative),"negative control is detected: "+mode);
        negativeResults.push({mode,wrong:showv(wrong),actual:showv(r.derivative),
          difference:showv(difference)});
      }
    }
  }
  assert(meter.models===27,"complete fixed 27-model enumeration");
  assert(meter.nodes===216,"all declared public states visited");
  assert(meter.paths===486,"all declared raw history paths enumerated");
  assert(negativeResults.length===6,"all six fixed negative controls");
  const result={schema:"hepta.ndu.shared-parameter-gradient-reference.v1",passed:true,
    source_status:"single bounded exact rational reference execution",
    target:"declared finite NDU policy value with shared two-parameter context encoder",
    caps:cap,metrics:meter,elapsed_ms:Date.now()-started,models:allResults,
    negative_controls:negativeResults,
    equalities:["generic dual arithmetic versus analytic reverse adjoint at all 216 nodes",
      "unnormalized forward occupation versus root gradient",
      "full path score expectation versus root gradient",
      "predictable parameter-dependent stop-gradient baseline versus root gradient"],
    scope:{new_model_training:0,gradient_update_steps:0,real_modality_generations:0,
      finite_difference_claims:0,gradient_superiority_claims:0,
      learned_encoder_sufficiency_claims:0,production_episode_account_changed:false,
      reference_work_counters:"bounded mathematical reference, not production Episode usage"},
    assumptions:{theta_box:"[-1/4,1/4]^2 within an open differentiability neighborhood",
      enumerated_theta:"{-1/8,0,1/8}^2",horizons:[0,1,2],initial_context:"uniform x=0,1 and y=0",
      actions:"stop plus two symbolic generation actions named text and image",
      public_context_encoder:"z=theta0+(2x-1)*theta1",
      support:"fixed strictly positive action and two-point joint outcome laws",
      time:"E=exp(lambda) is an explicit positive affine function, lambda>=0; derivative uses Phi_E*dE",
      stop_cost:"fixed positive endogenous cost mapping, debited once at stop; fixed task reward",
      all_parameters_shared_across_nodes:true}};
  nduSharedReferenceRetained={status:"passed",result};
  return result;
  } catch (error) {
    nduSharedReferenceRetained.status="failed";
    nduSharedReferenceRetained.elapsed_ms=Date.now()-started;
    nduSharedReferenceRetained.first_failure={name:error.name,message:error.message,
      code:error.code||null,stack:error.stack||null};
    throw error;
  }
}
