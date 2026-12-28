function runGeometricRiccatiReferenceV1() {
  "use strict";
  const LIMITS={bits:512,rational_operations:65536,gcd_steps:1000000,guards:2000000,assertions:4096};
  const work={rational_operations:0,gcd_steps:0,guards:0,assertions:0,enumerated_product_leaves:0};
  const checks=[],rows=[],laws=[];
  const result={schema:"hepta.ndu.geometric-product.exact-reference.v1",complete:false,passed:false,
    source_scope:"fixed rational mathematical cases; no random draws, model, HIA or target calls",
    limits:LIMITS,work,checks,rows,first_error:null,
    actual:{random_draws:0,model_calls:0,host_processes:0,native_calls:0,exponential_calls:0}};
  function guard(ok,why) {
    if(++work.guards>LIMITS.guards)throw Error("guard cap");
    if(!ok)throw Error(why);
  }
  function bounded(n) {
    guard(typeof n==="bigint","exact integer");
    const a=n<0n?-n:n;
    guard(a.toString(2).length<=LIMITS.bits,"integer bit cap");
    return n;
  }
  function gcd(a,b) {
    a=a<0n?-a:a;b=b<0n?-b:b;
    while(b!==0n) {
      guard(++work.gcd_steps<=LIMITS.gcd_steps,"gcd cap");
      const r=a%b;a=b;b=r;
    }
    return a;
  }
  class F {
    constructor(n,d=1n) {
      guard(++work.rational_operations<=LIMITS.rational_operations,"rational operation cap");
      bounded(n);bounded(d);guard(d!==0n,"nonzero denominator");
      if(d<0n){n=-n;d=-d;}
      const g=gcd(n,d);this.n=n/g;this.d=d/g;
    }
    add(b){return new F(bounded(bounded(this.n*b.d)+bounded(b.n*this.d)),bounded(this.d*b.d));}
    sub(b){return new F(bounded(bounded(this.n*b.d)-bounded(b.n*this.d)),bounded(this.d*b.d));}
    mul(b){return new F(bounded(this.n*b.n),bounded(this.d*b.d));}
    div(b){guard(b.n!==0n,"nonzero divisor");return new F(bounded(this.n*b.d),bounded(this.d*b.n));}
    neg(){return new F(-this.n,this.d);}
    pow(k){guard(Number.isSafeInteger(k)&&k>=0&&k<=32,"fixed power cap");let v=ONE;for(let i=0;i<k;i++)v=v.mul(this);return v;}
    cmp(b){const d=bounded(bounded(this.n*b.d)-bounded(b.n*this.d));return d<0n?-1:d>0n?1:0;}
    json(){return {numerator:String(this.n),denominator:String(this.d)};}
  }
  let ZERO,ONE,TWO,FOUR,SIXTEEN;
  function check(name,ok) {
    guard(++work.assertions<=LIMITS.assertions,"assertion cap");
    checks.push({name,passed:ok===true});guard(ok===true,"assertion: "+name);
  }
  const eq=(a,b)=>a.cmp(b)===0,le=(a,b)=>a.cmp(b)<=0;
  function flow(e,m){return FOUR.mul(e).mul(m).div(FOUR.sub(e.sub(ONE).mul(m)));}
  function transform(e,u){const p=ONE.div(e),r=ONE.sub(p);return p.mul(u).div(ONE.sub(r.mul(u)));}
  function enumeration(law,k) {
    let mean=ZERO,second=ZERO;
    function visit(depth,probability,product) {
      if(depth===k) {
        work.enumerated_product_leaves++;
        mean=mean.add(probability.mul(product));
        second=second.add(probability.mul(product.mul(product)));return;
      }
      for(const a of law.atoms)visit(depth+1,probability.mul(a.probability),product.mul(a.value));
    }
    visit(0,ONE,ONE);return {mean,second};
  }
  try {
    ZERO=new F(0n);ONE=new F(1n);TWO=new F(2n);FOUR=new F(4n);SIXTEEN=new F(16n);
    const lawSpecs=[
      ["zero",[[0,1,1]]],["one",[[1,1,1]]],["constant_half",[[1,2,1]]],
      ["endpoint_bernoulli",[[0,1,1],[1,1,1]]],
      ["interior_pair",[[1,4,1],[3,4,1]]],
      ["three_atoms",[[0,1,1],[1,2,2],[1,1,1]]],
      ["unequal_counts",[[0,1,1],[1,4,1],[1,1,2]]]
    ];
    for(const [name,specs] of lawSpecs) {
      const mass=specs.reduce((a,v)=>a+v[2],0);
      const atoms=specs.map(([n,d,count])=>({value:new F(BigInt(n),BigInt(d)),probability:new F(BigInt(count),BigInt(mass)),count}));
      let mu=ZERO,s2=ZERO,prob=ZERO;
      for(const a of atoms){prob=prob.add(a.probability);mu=mu.add(a.probability.mul(a.value));s2=s2.add(a.probability.mul(a.value.pow(2)));}
      check(name+": normalized original integer counts",eq(prob,ONE)&&atoms.every(a=>a.count>0&&le(ZERO,a.value)&&le(a.value,ONE)));
      const law={name,atoms,mu,s2,mass};laws.push(law);
      for(let k=0;k<=4;k++) {
        const enumerated=enumeration(law,k);
        check(name+": independent product mean k="+k,eq(enumerated.mean,mu.pow(k)));
        check(name+": independent product second moment k="+k,eq(enumerated.second,s2.pow(k)));
      }
      let independent=ZERO,reused=ZERO;
      for(const a of atoms) {
        reused=reused.add(a.probability.mul(a.value).mul(ONE.sub(a.value)));
        for(const b of atoms)independent=independent.add(a.probability.mul(b.probability).mul(a.value).mul(ONE.sub(b.value)));
      }
      check(name+": independent complement product",eq(independent,mu.mul(ONE.sub(mu))));
      check(name+": reuse bias equals variance",eq(independent.sub(reused),s2.sub(mu.pow(2))));
    }
    const eSpecs=[[1,1],[5,4],[3,2],[2,1],[9,4]],terms=24;
    for(const [en,ed] of eSpecs)for(const law of laws) {
      const e=new F(BigInt(en),BigInt(ed)),p=ONE.div(e),r=ONE.sub(p),mu=law.mu,s2=law.s2;
      const m=FOUR.mul(mu.sub(ONE)),den=FOUR.sub(e.sub(ONE).mul(m));
      const exact=flow(e,m),normalized=transform(e,mu),x=r.mul(mu);
      const L=SIXTEEN.mul(e).div(den.pow(2));
      const H=FOUR.mul(m).mul(m.add(FOUR)).div(den.pow(2));
      const name="E="+en+"/"+ed+":"+law.name;
      check(name+": independent direct-flow identity",eq(exact,FOUR.mul(normalized.sub(ONE))));
      const variance=SIXTEEN.mul(transform(e,s2).sub(normalized.pow(2)));
      check(name+": bounded exact variance",le(ZERO,variance)&&le(variance,FOUR));
      if(law.name==="constant_half")check(name+": geometric variance of known constant",en===ed?eq(variance,ZERO):variance.cmp(ZERO)>0);
      let geom=ZERO,geomSecond=ZERO,geomMass=ZERO,nb=ZERO,nbMass=ZERO;
      const partial=[ZERO],costPartial=[ZERO];
      let cost=ZERO,rPrevious=ONE,muPrevious=ONE,s2Previous=ONE;
      const pSquared=p.pow(2);
      for(let k=1;k<=terms;k++) {
        const muCurrent=muPrevious.mul(mu),s2Current=s2Previous.mul(s2);
        const coefficient=p.mul(rPrevious);
        geom=geom.add(coefficient.mul(muCurrent));
        geomSecond=geomSecond.add(coefficient.mul(s2Current));
        geomMass=geomMass.add(coefficient);
        const nbCoefficient=new F(BigInt(k)).mul(pSquared).mul(rPrevious);
        nb=nb.add(nbCoefficient.mul(muPrevious));nbMass=nbMass.add(nbCoefficient);
        cost=cost.add(rPrevious);partial.push(geom);costPartial.push(cost);
        rPrevious=rPrevious.mul(r);muPrevious=muCurrent;s2Previous=s2Current;
      }
      check(name+": full finite geometric probability",eq(geomMass,ONE.sub(r.pow(terms))));
      check(name+": value partial sum and exact analytic tail",eq(geom,normalized.mul(ONE.sub(x.pow(terms)))));
      check(name+": second-moment partial sum and tail",eq(geomSecond,transform(e,s2).mul(ONE.sub(r.mul(s2).pow(terms)))));
      const nbTail=r.pow(terms).mul(ONE.add(new F(BigInt(terms)).mul(p)));
      check(name+": NB probability tail",eq(nbMass.add(nbTail),ONE));
      const lPartial=e.mul(nb),hPartial=FOUR.neg().mul(mu).mul(ONE.sub(mu)).mul(nb);
      check(name+": complete partial derivative identities",
        eq(L,p.div(ONE.sub(x).pow(2)))&&eq(H,FOUR.neg().mul(p.pow(2)).mul(mu).mul(ONE.sub(mu)).div(ONE.sub(x).pow(2))));
      check(name+": derivative L finite-sum tail enclosure",le(lPartial,L)&&le(L,lPartial.add(e.mul(nbTail))));
      check(name+": derivative H finite-sum tail enclosure",le(hPartial.sub(FOUR.mul(nbTail)),H)&&le(H,hPartial));
      const censored=[];
      for(const k of [0,1,2,4,8,24]) {
        const lo=partial[k],width=x.pow(k),hi=lo.add(width);
        check(name+": censored value contains target k="+k,le(lo,normalized)&&le(normalized,hi));
        check(name+": censored width and tail k="+k,eq(hi.sub(lo),width)&&le(width,r.pow(k)));
        check(name+": paid truncated-copy expectation k="+k,eq(costPartial[k],e.mul(ONE.sub(r.pow(k)))));
        censored.push({cap:k,expected_lower:FOUR.mul(lo.sub(ONE)).json(),expected_upper:FOUR.mul(hi.sub(ONE)).json(),expected_calls:costPartial[k].json()});
      }
      rows.push({name,e:e.json(),original_counts:law.atoms.map(a=>a.count),mu:mu.json(),second_moment:s2.json(),
        exact_value:exact.json(),variance:variance.json(),derivative_m:L.json(),derivative_E:H.json(),
        finite_geometric_terms:terms,geometric_partial:geom.json(),nb_partial:nb.json(),nb_tail:nbTail.json(),censored});
    }
    const a=new F(5n,4n),b=new F(3n,2n),ab=a.mul(b),middle=new F(-2n);
    check("deterministic two-stage flow semigroup",eq(flow(a,flow(b,middle)),flow(ab,middle)));
    const childSecond=TWO.mul(b.pow(2)).sub(b);
    const treeSecond=a.mul(childSecond).add(TWO.mul(a).mul(a.sub(ONE)).mul(b.pow(2)));
    check("two-stage leaf second moment",eq(treeSecond,TWO.mul(ab.pow(2)).sub(ab)));
    const endpointRow=rows.find(x=>x.name==="E=1/1:endpoint_bernoulli");
    guard(!!endpointRow,"retained endpoint boundary case");
    const boundaryH=new F(BigInt(endpointRow.derivative_E.numerator),BigInt(endpointRow.derivative_E.denominator));
    check("E=1 nonzero coefficient derivative",eq(new F(-1n),boundaryH));
    const limitNumerator=bounded(512n**16n),limitDenominator=bounded(479n**16n);
    check("current-clock rational exponential upper bound below three",limitNumerator<bounded(3n*limitDenominator));
    check("fixed full case count",rows.length===35&&laws.length===7);
    result.complete=true;result.passed=true;result.mathematical_scope="Exact finite sums/enumerations and proven infinite-tail formulas, not stochastic sampling or native qualification.";
  } catch(error) {
    result.first_error={name:error.name,message:error.message};
  }
  return result;
}

