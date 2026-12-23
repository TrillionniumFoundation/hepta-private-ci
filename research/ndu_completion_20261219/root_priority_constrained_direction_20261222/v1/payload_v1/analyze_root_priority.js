function runRootPriorityAnalysis(proposals, plan, amendment, onProgress = () => {}) {
  const started = Date.now(), work = {fraction_operations:0,gcd_iterations:0,coefficient_sign_evaluations:0,constructed_vertices:0,primal_recoveries:0};
  if(plan.seeds.length>3||plan.fixtures.length>5)throw Error("declared_input_caps");
  const cap = 110000, abs = x => x < 0n ? -x : x;
  function watch(){if(Date.now()-started>cap)throw Error("declared_wall_watchdog");}
  function gcd(a,b){a=abs(a);b=abs(b);while(b){[a,b]=[b,a%b];work.gcd_iterations++;}return a;}
  class F {
    constructor(n,d=1n){n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero_denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);this.n=n/g;this.d=d/g;work.fraction_operations++;}
    add(v){return new F(this.n*v.d+v.n*this.d,this.d*v.d);}
    sub(v){return new F(this.n*v.d-v.n*this.d,this.d*v.d);}
    mul(v){return new F(this.n*v.n,this.d*v.d);}
    div(v){return new F(this.n*v.d,this.d*v.n);}
    neg(){return new F(-this.n,this.d);}
    cmp(v){const k=this.n*v.d-v.n*this.d;return k<0n?-1:k>0n?1:0;}
    eq(v){return this.n===v.n&&this.d===v.d;}
    rec(){return {numerator_hex:(this.n<0n?"-0x":"0x")+abs(this.n).toString(16),denominator_hex:"0x"+this.d.toString(16)};}
    num(){return Number(this.n)/Number(this.d);}
  }
  const Z=new F(0n),O=new F(1n),NEG=new F(-1n),HALF=new F(1n,2n);
  const hf=s=>s.startsWith("-")?-BigInt(s.slice(1)):BigInt(s);
  const read=v=>typeof v==="object"&&v!==null?new F(hf(v.numerator_hex),BigInt(v.denominator_hex)):typeof v==="string"&&v.includes("/")?new F(...v.split("/")):new F(v);
  const sum=xs=>xs.reduce((a,b)=>a.add(b),Z);
  const dot=(a,b)=>sum(a.map((v,j)=>v.mul(b[j])));
  const maximum=xs=>xs.reduce((a,b)=>a.cmp(b)>=0?a:b);
  const af=x=>x.n<0n?x.neg():x;
  const vector=xs=>xs.map(v=>v.rec());
  function need(c,n){if(!c)throw Error(n);}
  function lcm(a,b){return a/gcd(a,b)*b;}
  function scaling(g){const L=g.flat().reduce((a,b)=>lcm(a,b.d),1n);need(L.toString(2).length<=8192,"integer_bit_cap");return {L,A:g.map(row=>row.map(v=>v.n*(L/v.d)))};}
  function feasible(A,M){
    const ts=new Map([["0",Z],["1",O]]);
    for(let j=0;j<A[1].length;j++){const den=A[1][j]-A[2][j];if(den){const t=new F(-A[2][j],den);if(t.cmp(Z)>=0&&t.cmp(O)<=0)ts.set(t.n+"/"+t.d,t);}}
    const records=[...ts.values()].sort((a,b)=>a.cmp(b)).map(t=>{
      let norm=0n;for(let j=0;j<A[1].length;j++)norm+=abs(t.n*A[1][j]+(t.d-t.n)*A[2][j]);
      const f=new F(norm,t.d).sub(t.mul(M[0])).sub(O.sub(t).mul(M[1]));
      return {t,slack:f};
    });
    const minimum=records.reduce((a,b)=>a.slack.cmp(b.slack)<=0?a:b);
    return {ok:minimum.slack.cmp(Z)>=0,records:records.map(v=>({lambda1:v.t.rec(),lambda2:O.sub(v.t).rec(),feasibility_slack:v.slack.rec()})),
      separator:minimum.slack.cmp(Z)<0?{lambda1:minimum.t.rec(),lambda2:O.sub(minimum.t).rec(),strict_negative_slack:minimum.slack.rec()}:null};
  }
  function enumerate(A){
    const n=A[0].length, vertices=[],keys=new Map(),attempts=[];
    function add(kind,indices,x,y,d){
      const index=attempts.length;
      if(d===0n){attempts.push({index,kind,indices,status:"no_unique_intersection"});return;}
      if(d<0n){x=-x;y=-y;d=-d;}const c=gcd(gcd(x,y),d);x/=c;y/=c;d/=c;
      if(x<0n||y<0n){attempts.push({index,kind,indices,status:"outside_nonnegative_quadrant",lambda_numerators:[x.toString(),y.toString()],denominator:d.toString()});return;}
      const key=x+","+y+","+d;
      if(keys.has(key)){attempts.push({index,kind,indices,status:"duplicate",canonical_attempt:keys.get(key)});return;}
      keys.set(key,index);const C=A[0].map((a,j)=>a*d+A[1][j]*x+A[2][j]*y);
      work.coefficient_sign_evaluations+=n;work.constructed_vertices++;
      const norm=C.reduce((a,b)=>a+abs(b),0n);
      vertices.push({index,x,y,d,C,norm});attempts.push({index,kind,indices,status:"unique_admissible_vertex"});
    }
    add("origin",[],0n,0n,1n);
    for(let j=0;j<n;j++){add("lambda2_zero",[j],-A[0][j],0n,A[1][j]);add("lambda1_zero",[j],0n,-A[0][j],A[2][j]);}
    for(let j=0;j<n;j++)for(let k=j+1;k<n;k++){watch();add("pair",[j,k],A[2][j]*A[0][k]-A[0][j]*A[2][k],A[0][j]*A[1][k]-A[1][j]*A[0][k],A[1][j]*A[2][k]-A[1][k]*A[2][j]);}
    need(attempts.length===1+2*n+n*(n-1)/2,"complete_vertex_attempts");
    return {vertices,attempts};
  }
  function clean(poly){
    const q=[];for(const v of poly)if(!q.length||!v.p[0].eq(q[q.length-1].p[0])||!v.p[1].eq(q[q.length-1].p[1]))q.push(v);
    if(q.length>1&&q[0].p[0].eq(q[q.length-1].p[0])&&q[0].p[1].eq(q[q.length-1].p[1]))q.pop();
    return q;
  }
  function zonotope(A,free){
    const k=free.length, z=Array.from({length:k},()=>Z), gens=[];
    for(let i=0;i<k;i++){const j=free[i],x=A[1][j],y=A[2][j];if(!x&&!y)continue;const s=y>0n||(y===0n&&x>0n)?1n:-1n;gens.push({i,x:s*x,y:s*y,s});z[i]=new F(-s);}
    gens.sort((a,b)=>{const c=a.x*b.y-a.y*b.x;return c>0n?-1:c<0n?1:a.i-b.i;});
    function point(){return {p:[sum(free.map((j,i)=>new F(A[1][j]).mul(z[i]))),sum(free.map((j,i)=>new F(A[2][j]).mul(z[i])))],z:[...z]};}
    const poly=[point()];for(const g of gens){z[g.i]=new F(g.s);poly.push(point());}for(const g of gens){z[g.i]=new F(-g.s);poly.push(point());}
    return clean(poly);
  }
  function clip(poly,axis,bound,sense){
    if(!poly.length)return [];
    const inside=v=>sense*v.p[axis].cmp(bound)>=0;
    const result=[];let previous=poly[poly.length-1],was=inside(previous);
    for(const current of poly){
      const now=inside(current);
      if(now!==was){const t=bound.sub(previous.p[axis]).div(current.p[axis].sub(previous.p[axis]));
        need(t.cmp(Z)>=0&&t.cmp(O)<=0,"intersection_is_convex");
        result.push({p:previous.p.map((v,j)=>v.add(t.mul(current.p[j].sub(v)))),z:previous.z.map((v,j)=>v.add(t.mul(current.z[j].sub(v))))});
      }
      if(now)result.push(current);previous=current;was=now;
    }
    return clean(result);
  }
  function recover(A,M,v){
    work.primal_recoveries++;const n=A[0].length,free=[],z=Array.from({length:n},()=>Z);
    for(let j=0;j<n;j++){if(v.C[j]>0n)z[j]=O;else if(v.C[j]<0n)z[j]=NEG;else free.push(j);}
    const fixed=[sum(A[1].map((a,j)=>new F(a).mul(z[j]))),sum(A[2].map((a,j)=>new F(a).mul(z[j])))];
    const target=M.map((m,i)=>m.sub(fixed[i]));
    let poly=zonotope(A,free);const counts=[poly.length];
    for(let i=0;i<2;i++){poly=clip(poly,i,target[i],1);counts.push(poly.length);if((i===0?v.x:v.y)>0n){poly=clip(poly,i,target[i],-1);counts.push(poly.length);}}
    need(poly.length>0,"dual_optimum_primal_recovery_empty");
    for(let i=0;i<free.length;i++)z[free[i]]=poly[0].z[i];
    const rows=A.map(a=>sum(a.map((v,j)=>new F(v).mul(z[j]))));
    need(z.every(v=>v.cmp(NEG)>=0&&v.cmp(O)<=0),"primal_box");
    need(rows[1].cmp(M[0])>=0&&rows[2].cmp(M[1])>=0,"primal_constraints");
    need(v.x===0n||rows[1].eq(M[0]),"first_complementarity");
    need(v.y===0n||rows[2].eq(M[1]),"second_complementarity");
    need(sum(v.C.map((a,j)=>new F(a).mul(z[j]))).eq(new F(v.norm)),"box_complementarity");
    return {z,rows,free,polygon_counts:counts};
  }
  function exactFloat(v){
    if(!v.n)return {value:0,bits:0n};
    const sign=v.n<0n?1n:0n,n=abs(v.n),d=v.d,bl=x=>x.toString(2).length;
    let e=bl(n)-bl(d);if(e>=0?n<(d<<BigInt(e)):(n<<BigInt(-e))<d)e--;
    function rounded(shift){let a=n,b=d;if(shift>=0)a<<=BigInt(shift);else b<<=BigInt(-shift);let q=a/b;const rem=a%b;if(2n*rem>b||(2n*rem===b&&(q&1n)))q++;return q;}
    let bits;if(e< -1022){bits=rounded(1074);}else{let q=rounded(52-e);if(q===(1n<<53n)){q>>=1n;e++;}need(e<=1023,"finite_stored_bias");bits=(BigInt(e+1023)<<52n)|(q-(1n<<52n));}
    bits|=sign<<63n;const dv=new DataView(new ArrayBuffer(8));dv.setBigUint64(0,bits,false);return {value:dv.getFloat64(0,false),bits};
  }
  function fromBits(bits){
    const neg=bits>>63n,exp=Number((bits>>52n)&2047n),frac=bits&((1n<<52n)-1n);
    need(exp!==2047,"finite_float_word");let n=exp?frac+(1n<<52n):frac,e=exp?exp-1023-52:-1074;
    if(neg)n=-n;return e>=0?new F(n<<BigInt(e)):new F(n,1n<<BigInt(-e));
  }
  function fromHex(s){
    const m=/^(-?)0x([0-9a-f]+)\.([0-9a-f]+)p([+-]?\d+)$/i.exec(s);need(m!==null,"binary64_hex");
    let n=BigInt("0x"+m[2]+m[3]);if(m[1])n=-n;const e=Number(m[4])-4*m[3].length;
    return e>=0?new F(n<<BigInt(e)):new F(n,1n<<BigInt(-e));
  }
  function hexBits(bits){
    const neg=bits>>63n?"-":"",e=Number((bits>>52n)&2047n),m=bits&((1n<<52n)-1n);
    if(!e&&!m)return neg+"0x0.0p+0";const p=e?e-1023:-1022;
    return neg+"0x"+(e?"1.":"0.")+m.toString(16).padStart(13,"0")+"p"+(p>=0?"+":"")+p;
  }
  function stored(q,d,g,r,margins=null){
    if(!q)return null;let nextafter=0;const steps=[],words=[];
    for(let j=0;j<d.length;j++){
      const old=fromHex(q.original_bias_hex[j]);let {bits}=exactFloat(old.add(d[j]));let value=fromBits(bits),s=value.sub(old);
      if(af(s).cmp(r)>0){const down=value.cmp(old)>0,negative=(bits>>63n)!==0n;bits+=down?(negative?1n:-1n):(negative?-1n:1n);nextafter++;value=fromBits(bits);s=value.sub(old);}
      need(af(s).cmp(r)<=0,"stored_radius");words.push(hexBits(bits));steps.push(s);
    }
    const products=g.map(row=>dot(row,steps));
    return {bias_hex:words,actual_steps:vector(steps),actual_directional_products:vector(products),actual_directional_products_approx:products.map(v=>v.num()),
      declared_margins:margins?vector(margins):null,stored_declared_margin_feasible:margins?products[1].cmp(margins[0])>=0&&products[2].cmp(margins[1])>=0:null,
      all_strictly_positive:products.every(v=>v.cmp(Z)>0),quality_nondecrease:products[1].cmp(Z)>=0,pixel_error_nonincrease:products[2].cmp(Z)>=0,
      nextafter_calls:nextafter,changed_coordinates:steps.filter(v=>v.n!==0n).length,
      max_stored_step:maximum(steps.map(af)).rec(),max_rounding_error:maximum(steps.map((v,j)=>af(v.sub(d[j])))).rec(),
      scope:"Algebraic F64 words only; not installed or evaluated."};
  }
  function solve(g,profiles,label,q=null){
    watch();need(g.length===3&&g[0].length<=64&&g.every(row=>row.length===g[0].length),"declared_gradient_shape");const {L,A}=scaling(g),enumeration=enumerate(A),results=[],scans=[];
    onProgress({label,stage:"enumerated",attempts:enumeration.attempts,unique_vertices:enumeration.vertices.length});
    for(const profile of profiles){
      const r=profile.r,M=profile.m.map(v=>v.mul(new F(L)).div(r)),feas=feasible(A,M);
      if(!feas.ok){results.push({name:profile.name,feasible:false,feasibility:feas});continue;}
      let best=null;
      for(const v of enumeration.vertices){
        watch();const objective=new F(v.norm,v.d).sub(new F(v.x,v.d).mul(M[0])).sub(new F(v.y,v.d).mul(M[1]));
        scans.push({profile:profile.name,attempt:v.index,scaled_dual_objective:objective.rec()});
        const item={v,objective};
        if(!best||objective.cmp(best.objective)<0||(objective.eq(best.objective)&&(new F(v.x,v.d).cmp(new F(best.v.x,best.v.d))<0||
          (new F(v.x,v.d).eq(new F(best.v.x,best.v.d))&&new F(v.y,v.d).cmp(new F(best.v.y,best.v.d))<0))))best=item;
      }
      const primal=recover(A,M,best.v),d=primal.z.map(z=>r.mul(z)),products=g.map(row=>dot(row,d)),dual=best.objective.mul(r).div(new F(L));
      need(products[0].eq(dual),"exact_primal_dual_equality");
      const margins=profile.m;
      need(products[1].cmp(margins[0])>=0&&products[2].cmp(margins[1])>=0,"unscaled_constraints");
      results.push({name:profile.name,feasible:true,radius:r.rec(),margins:vector(margins),feasibility:feas,optimal_attempt:best.v.index,
        dual_lambda:[new F(best.v.x,best.v.d).rec(),new F(best.v.y,best.v.d).rec()],primal_direction:vector(d),unit_box_direction:vector(primal.z),
        linear_products:vector(products),linear_products_approx:products.map(v=>v.num()),dual_objective:dual.rec(),primal_dual_equal:true,
        free_coordinates:primal.free,polygon_vertex_counts:primal.polygon_counts,stored:stored(q,d,g,r,margins)});
      onProgress({label,stage:"profile_verified",result:results[results.length-1],attempts:enumeration.attempts,scans:[...scans]});
    }
    return {label,dimension:g[0].length,gradient_common_denominator:"0x"+L.toString(16),integer_gradients:A.map(row=>row.map(v=>v.toString())),
      attempts:enumeration.attempts,unique_admissible_vertices:enumeration.vertices.length,scans,results};
  }
  const output={schema:"hepta.root-priority-direction.exact-algebra.v1",plan_schema:plan.schema,execution_amendment:amendment,seeds:[],fixtures:[],nonclaims:["No model/USPS/NPZ reads or endpoint evaluations.","All optima are for the stated saved-gradient LP only."]};
  const order=plan.gradient_order,r=read(plan.radius);
  for(const seed of plan.seeds){
    const q=proposals[String(seed)];need(q.seed===seed&&q.rows===512,"proposal_identity");const g=order.map(n=>q.gradients[n].map(read));
    const weights=q.geometry.weights.map(read),h=Array.from({length:64},(_,j)=>sum(g.map((v,i)=>weights[i].mul(v[j]))));
    need(dot(h,h).eq(read(q.geometry.squared_norm)),"original_h_norm");
    const gamma=maximum(h.map(af)),norms=g.map(v=>dot(v,v)),pairs=[];
    for(let i=0;i<3;i++)for(let j=i+1;j<3;j++){
      const product=dot(g[i],g[j]),cos=norms[i].n&&norms[j].n?product.num()/Math.sqrt(norms[i].num()*norms[j].num()):null;
      pairs.push({indices:[i,j],exact_dot:product.rec(),cosine_approx:cos,angle_degrees_approx:cos===null?null:Math.acos(Math.max(-1,Math.min(1,cos)))*180/Math.PI});
    }
    const profiles=[{name:"weak_constraints",r,m:[Z,Z]}];let reference=null;
    if(gamma.n){const d=h.map(v=>r.mul(v).div(gamma)),products=g.map(row=>dot(row,d));reference={direction:vector(d),products:vector(products),products_approx:products.map(v=>v.num()),stored:stored(q,d,g,r)};
      if(products.every(v=>v.cmp(Z)>0))profiles.push({name:"half_reference_guard",r,m:[products[1].mul(HALF),products[2].mul(HALF)]});}
    const solved=solve(g,profiles,"seed_"+seed,q);
    output.seeds.push({seed,diagnostics:{norm_squared:vector(norms),norm_approx:norms.map(v=>Math.sqrt(v.num())),pairwise:pairs,h_norm_2_approx:Math.sqrt(dot(h,h).num()),
      h_over_smallest_gradient_norm_approx:Math.sqrt(dot(h,h).num()/Math.min(...norms.filter(v=>v.n).map(v=>v.num()))),reference},
      guard_defined:profiles.length===2,...solved});
  }
  for(const fixture of plan.fixtures){
    const solved=solve(fixture.g.map(row=>row.map(read)),[{name:"fixture",r:read(fixture.radius),m:fixture.m.map(read)}],fixture.name);
    const result=solved.results[0],passed=fixture.expected==="infeasible"?!result.feasible:result.feasible&&read(result.dual_objective).eq(read(fixture.expected_value));
    output.fixtures.push({name:fixture.name,expected:fixture.expected,passed,...solved});
  }
  output.all_fixture_checks_passed=output.fixtures.every(f=>f.passed);
  output.work={...work,wall_date_ms:Date.now()-started,process_cpu_time:null,peak_rss:null,new_model_forward_calls:0,new_reverse_calls:0,endpoint_evaluations:0,external_writes:0};
  output.all_profiles_verified=output.seeds.every(s=>s.results.every(r=>!r.feasible||r.primal_dual_equal));
  need(JSON.stringify(output).length<=33554432,"declared_output_cap");
  return output;
}