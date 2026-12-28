"use strict";
function createFourOutputChecks() {
  const work={assertions:0,guards:0,rational_results:0,gcd_steps:0,max_reduced_bits:0,max_intermediate_bits:0,first_error:null};
  function guard(v,s){if(++work.guards>500000||!v)throw Error("four-output checker "+s);}
  function check(v,s){work.assertions++;if(!v){work.first_error=s;throw Error("four-output assertion "+s);}}
  function bits(x){return (x<0n?-x:x).toString(2).length;}
  function rat(n,d=1n){
    guard(++work.rational_results<=50000,"rational cap");guard(d!==0n,"denominator");
    const before=Math.max(bits(n),bits(d));work.max_intermediate_bits=Math.max(work.max_intermediate_bits,before);guard(before<=8194,"intermediate bits");
    if(d<0n){n=-n;d=-d;}let x=n<0n?-n:n,y=d;
    while(y!==0n){guard(++work.gcd_steps<=500000,"GCD cap");[x,y]=[y,x%y];}n/=x;d/=x;
    const size=Math.max(bits(n),bits(d));work.max_reduced_bits=Math.max(work.max_reduced_bits,size);guard(size<=4096,"reduced bits");return {n,d};
  }
  function read(x){
    guard(Array.isArray(x)&&x.length===2&&x.every(v=>typeof v==="string"&&v.length<=1250),"fraction pair");
    guard(/^-?(0|[1-9][0-9]*)$/.test(x[0])&&/^[1-9][0-9]*$/.test(x[1]),"fraction syntax");
    const v=rat(BigInt(x[0]),BigInt(x[1]));guard(v.n.toString()===x[0]&&v.d.toString()===x[1],"canonical fraction");return v;
  }
  const pack=x=>[x.n.toString(),x.d.toString()];
  const add=(x,y)=>rat(x.n*y.d+y.n*x.d,x.d*y.d),neg=x=>rat(-x.n,x.d),sub=(x,y)=>add(x,neg(y));
  const mul=(x,y)=>rat(x.n*y.n,x.d*y.d),div=(x,y)=>rat(x.n*y.d,x.d*y.n);
  const cmp=(x,y)=>{const n=x.n*y.d-y.n*x.d;return n<0n?-1:n>0n?1:0;};
  const eq=(x,y)=>x.n===y.n&&x.d===y.d,Z=rat(0n),O=rat(1n),four=rat(4n),rateStar=rat(7n,8n),a=rat(1n,64n);
  const expect=(x,w,s)=>check(eq(read(x),read(w)),s);
  const interval=x=>{guard(Array.isArray(x)&&x.length===2,"interval");const v=x.map(read);guard(cmp(v[0],v[1])<=0,"ordered interval");return v;};
  const contains=(x,y)=>cmp(x[0],y[0])<=0&&cmp(y[1],x[1])<=0;
  function grid(rows) {
    check(rows.length===969&&19*18*17/6===969,"complete simplex size");
    const seen=new Set(),maxima=[],minima=[];let maxRate=null,minRate=null;
    for(const row of rows){
      const n=row.n;check(Array.isArray(n)&&n.length===4&&n.every(x=>Number.isSafeInteger(x)&&x>=0&&x<=16)&&n.reduce((x,y)=>x+y,0)===16,"valid den16 composition");
      const key=n.join(",");check(!seen.has(key),"unique grid point");seen.add(key);
      let square=0,deviation=0;
      for(let j=0;j<4;j++){
        square+=n[j]*n[j];deviation+=(n[j]-4)*(n[j]-4);
        check(eq(read(row.w[j]),rat(BigInt(n[j]),16n)),"exact grid weight");
        check(eq(read(row.progress[j]),rat(BigInt(32*n[j]-n[j]*n[j]),512n)),"exact concave output progress");
      }
      const r=rat(BigInt(512-square),512n),s=rat(BigInt(deviation),256n),D=rat(BigInt(deviation),512n);
      check(eq(read(row.rate),r),"independent integer rate numerator");
      check(eq(read(row.square),s)&&eq(read(row.deficit),D),"independent squared deviation");
      check(eq(add(r,D),rateStar),"rate plus deficit");
      check(cmp(r,rat(1n,2n))>=0&&cmp(r,rateStar)<=0&&cmp(D,Z)>=0,"global grid rate bounds");
      if(maxRate===null||cmp(r,maxRate)>0){maxRate=r;maxima.length=0;maxima.push(n);}
      else if(eq(r,maxRate))maxima.push(n);
      if(minRate===null||cmp(r,minRate)<0){minRate=r;minima.length=0;minima.push(n);}
      else if(eq(r,minRate))minima.push(n);
    }
    check(maxima.length===1&&maxima[0].every(x=>x===4)&&eq(maxRate,rateStar),"unique uniform grid optimum");
    check(minima.length===4&&minima.every(n=>n.filter(x=>x===16).length===1)&&eq(minRate,rat(1n,2n)),"four vertex minima");
    return {count:rows.length,maximum:pack(maxRate),maximizers:maxima,minimum:pack(minRate),minimizers:minima,
      continuum_optimality_uses_the_algebraic_proof_not_grid_extrapolation:true};
  }
  function hjb(rows,plan) {
    check(rows.length===9,"nine exact HJB points");const signs=[];
    rows.forEach((row,index)=>{
      expect(row.E,plan.hjb.E[Math.floor(index/3)],"fixed E");
      expect(row.y,plan.hjb.y[index%3],"fixed y");
      const E=read(row.E),y=read(row.y),D=add(four,mul(sub(O,E),y)),D2=mul(D,D);
      const V=div(mul(mul(four,E),y),D),L=div(mul(rat(16n),E),D2),H=div(mul(mul(four,y),add(four,y)),D2);
      const f=mul(a,mul(V,add(V,four))),time=mul(mul(four,a),mul(E,H)),vt=neg(add(time,mul(rateStar,L)));
      check(eq(read(row.value),V)&&eq(read(row.D),D),"independent Mobius value");
      check(eq(read(row.F_y),L)&&eq(read(row.F_E),H),"independent Mobius derivatives");
      check(eq(read(row.driver),f)&&eq(read(row.flow_time_derivative),time),"Riccati driver fields");
      check(eq(time,f),"4aE F_E equals f(F)");
      check(eq(read(row.V_t),vt)&&cmp(L,Z)>0,"time derivative and positive state derivative");
      check(row.residuals.length===3,"three predeclared controls");
      row.residuals.forEach((x,j)=>{
        const control=plan.hjb.controls[j];check(x.control===control.name,"fixed control identity");
        expect(x.rate,control.rate,"declared control rate");
        const expected=mul(L,sub(read(control.rate),rateStar));
        check(eq(read(x.residual),expected),"exact HJB residual identity");
        check(j===0?eq(expected,Z):cmp(expected,Z)<0,"uniform equality and strict nonuniform residual");
      });
      signs.push({E:row.E,y:row.y,uniform_zero:true,other_controls_strictly_negative:true});
    });
    return {points:9,residuals:27,rows:signs};
  }
  function root(row,plan) {
    const E=interval(row.E),best=interval(row.best.value),vertex=interval(row.vertex.value),gap=interval(row.regret);
    check(cmp(E[0],O)>0&&cmp(E[1],rat(9n,8n))<0,"Taylor E lies in proved monotonicity range");
    row.best.q.forEach((x,j)=>expect(x,plan.root.best_q[j],"uniform four output terminal progress"));
    row.vertex.q.forEach((x,j)=>expect(x,plan.root.vertex_q[j],"vertex output terminal progress"));
    expect(row.best.terminal,plan.root.best_terminal,"uniform gross terminal");
    expect(row.vertex.terminal,plan.root.vertex_terminal,"vertex gross terminal");
    const valueStar=e=>div(mul(rat(-36n),e),add(rat(23n),mul(rat(9n),e)));
    const valueVertex=e=>div(mul(rat(-12n),e),add(rat(5n),mul(rat(3n),e)));
    const closedGap=e=>div(mul(rat(96n),e),mul(add(rat(23n),mul(rat(9n),e)),add(rat(5n),mul(rat(3n),e))));
    const expectedStar=[valueStar(E[1]),valueStar(E[0])],expectedVertex=[valueVertex(E[1]),valueVertex(E[0])];
    check(contains(best,expectedStar)&&contains(vertex,expectedVertex),"original flow enclosures contain independent closed values");
    check(eq(gap[0],sub(best[0],vertex[1]))&&eq(gap[1],sub(best[1],vertex[0])),"saved regret interval arithmetic");
    check(cmp(sub(rat(115n),mul(rat(27n),mul(E[1],E[1]))),Z)>0,"gap is increasing over E enclosure");
    const expectedGap=[closedGap(E[0]),closedGap(E[1])];
    check(contains(gap,expectedGap)&&cmp(gap[0],Z)>0,"strict true NDU vertex regret");
    expect(row.D,plan.root.D,"integrated squared-control deviation");
    const deficit=read(row.D),bounds=interval(row.comparison_bounds);
    check(eq(bounds[0],div(deficit,E[1]))&&eq(bounds[1],mul(deficit,E[1])),"outward exp(-4ah)/exp(4ah) regret bounds");
    check(contains(bounds,gap),"exact observed regret enclosed by theorem bound");
    return {E:row.E,best:row.best.value,vertex:row.vertex.value,regret:row.regret,D:row.D,
      theorem_bounds:row.comparison_bounds,closed_gap:expectedGap.map(pack),
      deterministic_comparator_only_no_random_control_simulation:true};
  }
  function counts(core,exact) {
    check(core.rate_calls===972&&core.rate_returns===972,"969 grid plus 3 profiles");
    check(core.grid_points===969&&core.hjb_points===9&&core.hjb_residuals===27,"fixed exhaustive and HJB counts");
    check(core.interval_service_calls===2&&core.interval_service_returns===2&&exact.flow_calls===2&&exact.flow_returns===2,"two mathematical interval services");
    check(exact.exp_cache_entries===1&&exact.exp_terms===48&&exact.exp_cache_hits===2,"one original Taylor parameter shared exactly");
    check(exact.first_error===null,"no hidden arithmetic failure");
    return {grid:969,hjb:9,residuals:27,rate_calls:972,interval_services:2,Taylor_terms:48};
  }
  return {grid,hjb,root,counts,snapshot:()=>({...work})};
}
return {createFourOutputChecks};
