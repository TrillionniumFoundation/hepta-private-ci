function recursiveGradientReference() {
  const started = Date.now(), checks = [], configurations = [], graphs = [];
  let operations = 0, gcdSteps = 0, leaves = 0;
  const need = (b, n) => { if (!b) throw Error(n); };
  function rawBound(n) { need(typeof n === "bigint" && n.toString(2).length <= 8192, "rational raw bound"); }
  function R(n, d = 1n) {
    n = BigInt(n); d = BigInt(d); rawBound(n); rawBound(d);
    need(d !== 0n && ++operations <= 2000000, "rational work/domain bound");
    if (d < 0n) { n = -n; d = -d; }
    let a = n < 0n ? -n : n, b = d;
    while (b) { need(++gcdSteps <= 5000000, "gcd work bound"); const t = a % b; a = b; b = t; }
    n /= a; d /= a; need(n.toString(2).length <= 4096 && d.toString(2).length <= 4096, "reduced bit bound");
    return { n, d };
  }
  const add = (a,b) => R(a.n*b.d+b.n*a.d,a.d*b.d);
  const neg = a => R(-a.n,a.d), sub = (a,b) => add(a,neg(b));
  const mul = (a,b) => R(a.n*b.n,a.d*b.d);
  const div = (a,b) => R(a.n*b.d,a.d*b.n);
  const pow = (a,n) => { need(Number.isInteger(n)&&n>=0&&n<=64,"power bound"); return R(a.n**BigInt(n),a.d**BigInt(n)); };
  const eq = (a,b) => a.n===b.n && a.d===b.d, le = (a,b) => a.n*b.d<=b.n*a.d;
  const str = a => a.n.toString()+"/"+a.d.toString();
  const Z=R(0), O=R(1), TWO=R(2), FOUR=R(4), SIXTEEN=R(16);
  const square = a => mul(a,a), sum = a => a.reduce(add,Z);
  function check(name,actual,expected) {
    const passed = typeof actual==="boolean" ? actual===expected : eq(actual,expected);
    checks.push({name,passed,actual:typeof actual==="boolean"?actual:str(actual),expected:typeof expected==="boolean"?expected:str(expected)});
    need(passed,name);
  }
  const D=(v,g=Z)=>({v,g});
  const da=(a,b)=>D(add(a.v,b.v),add(a.g,b.g));
  const dn=a=>D(neg(a.v),neg(a.g)), ds=(a,b)=>da(a,dn(b));
  const dm=(a,b)=>D(mul(a.v,b.v),add(mul(a.g,b.v),mul(a.v,b.g)));
  const dd=(a,b)=>D(div(a.v,b.v),div(sub(mul(a.g,b.v),mul(a.v,b.g)),square(b.v)));
  const flowDual=(E,m)=>dd(dm(dm(D(FOUR),E),m),ds(D(FOUR),dm(ds(E,D(O)),m)));
  function kernel(E,mu,s2) {
    const p=div(O,E), r=sub(O,p), a=sub(O,mul(r,mu)), b=sub(O,mul(r,s2));
    const T=x=>div(square(p),square(sub(O,mul(r,x))));
    const L=mul(E,T(mu)), H=neg(mul(FOUR,mul(mul(mu,sub(O,mu)),T(mu))));
    const L2=div(O,square(b)), H2=mul(SIXTEEN,mul(mul(s2,add(sub(O,mul(TWO,mu)),s2)),T(s2)));
    const LH=neg(mul(FOUR,mul(E,mul(mul(mu,sub(O,mu)),T(s2)))));
    return {p,r,T,L,H,L2,H2,LH};
  }
  function conditional(E,mu,s2,n,b1,b2,ep) {
    const L=mul(E,pow(mu,n)), H=neg(mul(FOUR,mul(pow(mu,n+1),sub(O,mu))));
    const L2=mul(square(E),pow(s2,n));
    const H2=mul(SIXTEEN,mul(pow(s2,n+1),add(sub(O,mul(TWO,mu)),s2)));
    const LH=neg(mul(FOUR,mul(E,mul(pow(s2,n),mul(mu,sub(O,mu))))));
    const G=add(mul(L,b1),mul(H,ep));
    const G2=sum([mul(L2,b2),mul(TWO,mul(LH,mul(b1,ep))),mul(H2,square(ep))]);
    return {L,H,L2,H2,LH,G,G2};
  }


  function oneNode(theta) {
    const probabilities=[theta,sub(O,theta)], pd=[O,neg(O)];
    const ys=[neg(add(O,theta)),add(R(-3),theta)], yg=[neg(O),O];
    const E=add(R(11,8),div(theta,FOUR)), ep=R(1,4);
    const us=ys.map(y=>div(add(y,FOUR),FOUR));
    const mu=sum(us.map((u,i)=>mul(probabilities[i],u)));
    const s2=sum(us.map((u,i)=>mul(probabilities[i],square(u))));
    const bs=ys.map((y,i)=>add(yg[i],mul(y,div(pd[i],probabilities[i]))));
    const b1=sum(bs.map((b,i)=>mul(probabilities[i],b)));
    const b2=sum(bs.map((b,i)=>mul(probabilities[i],square(b))));
    const m=sum(ys.map((y,i)=>mul(probabilities[i],y)));
    const mg=sum(ys.map((y,i)=>add(mul(pd[i],y),mul(probabilities[i],yg[i]))));
    const direct=flowDual(D(E,ep),D(m,mg)), k=kernel(E,mu,s2), tag="theta="+str(theta);
    check(tag+" full score mean",b1,mg);
    check(tag+" randomized gradient expectation",add(mul(k.L,b1),mul(k.H,ep)),direct.g);
    const babs=bs.map(b=>b.n<0n?neg(b):b).reduce((a,b)=>le(a,b)?b:a,Z);
    const bound=add(mul(E,babs),mul(FOUR,ep));
    for(let n=0;n<=4;n++) {
      let products=[{w:O,x:O}];
      for(let j=0;j<n;j++) products=products.flatMap(v=>us.map((u,i)=>({w:mul(v.w,probabilities[i]),x:mul(v.x,u)})));
      const observed={mass:Z,L:Z,H:Z,L2:Z,H2:Z,LH:Z,G:Z,G2:Z}; let bounded=true, count=0;
      for(const product of products)for(let i=0;i<2;i++)for(let j=0;j<2;j++)for(let b=0;b<2;b++){
        const w=mul(product.w,mul(probabilities[i],mul(probabilities[j],probabilities[b])));
        const L=mul(E,product.x), H=neg(mul(FOUR,mul(product.x,mul(us[i],sub(O,us[j])))));
        const G=add(mul(L,bs[b]),mul(H,ep));
        const row={mass:O,L,H,L2:square(L),H2:square(H),LH:mul(L,H),G,G2:square(G)};
        for(const key of Object.keys(observed))observed[key]=add(observed[key],mul(w,row[key]));
        bounded=bounded&&le(Z,L)&&le(L,E)&&le(neg(FOUR),H)&&le(H,Z)&&le(neg(bound),G)&&le(G,bound);
        count++;leaves++;need(leaves<=10000,"enumeration leaf bound");
      }
      const expected=conditional(E,mu,s2,n,b1,b2,ep);
      check(tag+" n="+n+" enumerated probability",observed.mass,O);
      for(const key of Object.keys(expected))check(tag+" n="+n+" joint "+key,observed[key],expected[key]);
      check(tag+" n="+n+" all signed sample bounds ("+count+" leaves)",bounded,true);
    }
    const full={L:k.L,H:k.H,L2:k.L2,H2:k.H2,LH:k.LH};
    full.G=add(mul(k.L,b1),mul(k.H,ep));
    full.G2=sum([mul(k.L2,b2),mul(TWO,mul(k.LH,mul(b1,ep))),mul(k.H2,square(ep))]);
    const partial=Object.fromEntries(Object.keys(full).map(key=>[key,Z]));
    function tail(x,c) {
      const z=mul(k.r,x), top=mul(square(k.p),mul(pow(z,c),sub(R(c+1),mul(R(c),z))));
      return div(top,square(sub(O,z)));
    }
    for(let c=0;c<=24;c++){
      const tm=tail(mu,c),ts=tail(s2,c);
      const rest={L:mul(E,tm),H:neg(mul(FOUR,mul(mul(mu,sub(O,mu)),tm))),
        L2:mul(square(E),ts),H2:mul(SIXTEEN,mul(mul(s2,add(sub(O,mul(TWO,mu)),s2)),ts)),
        LH:neg(mul(FOUR,mul(E,mul(mul(mu,sub(O,mu)),ts))))};
      rest.G=add(mul(rest.L,b1),mul(rest.H,ep));
      rest.G2=sum([mul(rest.L2,b2),mul(TWO,mul(rest.LH,mul(b1,ep))),mul(rest.H2,square(ep))]);
      for(const key of Object.keys(full))check(tag+" NB-prefix "+c+" exact tail "+key,add(partial[key],rest[key]),full[key]);
      const w=mul(R(c+1),mul(square(k.p),pow(k.r,c))),cond=conditional(E,mu,s2,c,b1,b2,ep);
      for(const key of Object.keys(full))partial[key]=add(partial[key],mul(w,cond[key]));
    }
    check(tag+" variance nonnegative",le(square(full.G),full.G2),true);
    check(tag+" second moment within sample bound",le(full.G2,square(bound)),true);
    const naive=add(mul(k.L,sum(yg.map((g,i)=>mul(probabilities[i],g)))),mul(k.H,ep));
    if(eq(theta,R(1,2))){check("half complete direction",full.G,R(4,5));check("half omitted-law direction",naive,R(-4,25));check("half B second moment",b2,R(26));}
    configurations.push({theta:str(theta),E:str(E),mean:str(m),gradient:str(full.G),omitted_law_gradient:str(naive),
      gradient_second_moment:str(full.G2),variance:str(sub(full.G2,square(full.G))),sample_bound:str(bound)});
  }


  function terminal(v,g) {
    return {v,g,v2:square(v),g2:square(g),dual:D(v,g),wv:O,wg:O};
  }
  function combine(tag,ps,pds,children,E,ep) {
    check(tag+" law sums to one",sum(ps),O);
    check(tag+" law derivative sums to zero",sum(pds),Z);
    const m=sum(children.map((c,i)=>mul(ps[i],c.v)));
    const mu=div(add(m,FOUR),FOUR);
    const s2=sum(children.map((c,i)=>mul(ps[i],div(add(add(c.v2,mul(R(8),c.v)),SIXTEEN),SIXTEEN))));
    const b1=sum(children.map((c,i)=>add(mul(ps[i],c.g),mul(pds[i],c.v))));
    const b2=sum(children.map((c,i)=>{
      const score=div(pds[i],ps[i]);
      return mul(ps[i],sum([c.g2,mul(TWO,mul(c.g,mul(c.v,score))),mul(c.v2,square(score))]));
    }));
    const k=kernel(E,mu,s2), g=add(mul(k.L,b1),mul(k.H,ep));
    const g2=sum([mul(k.L2,b2),mul(TWO,mul(k.LH,mul(b1,ep))),mul(k.H2,square(ep))]);
    const normalMean=div(mul(k.p,mu),sub(O,mul(k.r,mu)));
    const normalSecond=div(mul(k.p,s2),sub(O,mul(k.r,s2)));
    const v=add(R(-4),mul(FOUR,normalMean));
    const v2=mul(SIXTEEN,add(sub(O,mul(TWO,normalMean)),normalSecond));
    const mdual=children.reduce((r,c,i)=>da(r,dm(D(ps[i],pds[i]),c.dual)),D(Z));
    const dual=flowDual(D(E,ep),mdual);
    const wv=add(O,mul(E,sum(children.map((c,i)=>mul(ps[i],c.wv)))));
    const wg=sum([O,sum(children.map((c,i)=>mul(ps[i],c.wg))),
      mul(add(mul(TWO,E),O),sum(children.map((c,i)=>mul(ps[i],c.wv))))]);
    check(tag+" mean via independent dual expression",v,dual.v);
    check(tag+" complete recursive derivative",g,dual.g);
    check(tag+" normalized second moment domain",le(square(mu),s2)&&le(s2,mu),true);
    check(tag+" nonnegative gradient variance",le(square(g),g2),true);
    check(tag+" nonnegative value variance",le(square(v),v2),true);
    return {v,g,v2,g2,dual,wv,wg};
  }
  function graph(theta) {
    const tag="two-level theta="+str(theta), ps=[theta,sub(O,theta)], pds=[O,neg(O)];
    const ca=[terminal(neg(add(O,theta)),neg(O)),terminal(add(R(-3),theta),O)];
    const cb=[terminal(neg(add(O,div(theta,TWO))),R(-1,2)),terminal(add(R(-7,2),div(theta,TWO)),R(1,2))];
    const A=combine(tag+" A",ps,pds,ca,add(O,div(theta,TWO)),R(1,2));
    const B=combine(tag+" B",[R(1,3),R(2,3)],[Z,Z],cb,sub(R(3,2),div(theta,FOUR)),R(-1,4));
    const root=combine(tag+" root",ps,pds,[A,B],add(O,theta),O);
    check(tag+" bounded expected value-node count",le(root.wv,R(9)),true);
    check(tag+" bounded expected gradient-node count",le(root.wg,R(30)),true);
    check(tag+" deterministic gradient bound in second moment",le(root.g2,R(121*121)),true);
    graphs.push({theta:str(theta),value:str(root.v),gradient:str(root.g),gradient_second_moment:str(root.g2),
      expected_value_node_calls:str(root.wv),expected_gradient_node_calls:str(root.wg),
      calculation:"exact moment induction on independent conditional subtree copies; no sampled target graph"});
  }


  try {
    for(const theta of [R(1,4),R(1,3),R(1,2),R(2,3),R(3,4)])oneNode(theta);
    for(const theta of [R(1,4),R(1,2),R(3,4)])graph(theta);
    const edge=kernel(O,R(1,2),R(1,4));
    check("E=1 exact L",edge.L,O);check("E=1 H generally nonzero",edge.H,R(-1));
    function lowerExp(x) {let t=O,s=O;for(let n=1;n<=4;n++){t=div(mul(t,x),R(n));s=add(s,t);}return s;}
    check("root E profile via rational Taylor lower bound",le(R(7,4),lowerExp(R(9,16))),true);
    check("child E profile via rational Taylor lower bound",le(R(23,16),lowerExp(R(15,32))),true);
    check("single-node E profile via rational Taylor lower bound",le(R(25,16),lowerExp(R(15,32))),true);
    return {schema:"hepta.ndu.recursive-gradient.exact-reference.v1",complete:true,checks,passed:checks.length,failed:0,
      configurations,graphs,finite_joint_leaves:leaves,rational_operations:operations,gcd_steps:gcdSteps,raw_elapsed_ms:Date.now()-started,
      target_calls:0,H_calls:0,RNG_calls:0,model_calls:0,physical_training_speedup_measured:false,
      scope:"Finite exact rational enumeration plus analytic NB tails and recursive moments; no infinite random-tree execution."};
  } catch(error) {
    return {schema:"hepta.ndu.recursive-gradient.exact-reference.v1",complete:false,first_error:String(error),
      checks,configurations,graphs,finite_joint_leaves:leaves,rational_operations:operations,gcd_steps:gcdSteps,raw_elapsed_ms:Date.now()-started};
  }
}
