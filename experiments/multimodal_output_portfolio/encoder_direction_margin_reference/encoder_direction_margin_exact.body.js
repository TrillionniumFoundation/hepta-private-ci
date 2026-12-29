"use strict";
// Fixed exact small-dimensional checks of interval-seed and JVP margins.
const start=Date.now(),count={models:0,projections:0,directions:0,enclosures:0,steps:0,zero_projection:0,positive_projection:0,zero_payload:0,positive_step:0,nonpositive_step:0,checks:0,ops:0,max_bits:0};
const caps={models:2916,projections:2916,directions:20412,enclosures:40824,steps:14580,checks:2000000,ops:15000000,bits:4096,wall_ms:45000};
function ck(ok,why){if(++count.checks>caps.checks)throw Error("check cap");if(count.checks%5000===0&&Date.now()-start>caps.wall_ms)throw Error("wall cap");if(!ok)throw Error(why);}
function q(n,d=1n){if(++count.ops>caps.ops)throw Error("fraction cap");n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){const z=a%b;a=b;b=z;}n/=a;d/=a;const bits=Math.max((n<0n?-n:n).toString(2).length,d.toString(2).length);count.max_bits=Math.max(count.max_bits,bits);if(bits>caps.bits)throw Error("fraction bit cap");return{n,d};}
const add=(x,y)=>q(x.n*y.d+y.n*x.d,x.d*y.d),neg=x=>q(-x.n,x.d),sub=(x,y)=>add(x,neg(y));
const mul=(x,y)=>q(x.n*y.n,x.d*y.d),div=(x,y)=>q(x.n*y.d,x.d*y.n);
const cmp=(x,y)=>{const z=x.n*y.d-y.n*x.d;return z<0n?-1:z>0n?1:0;};
const le=(x,y)=>cmp(x,y)<=0,eq=(x,y)=>cmp(x,y)===0,min=(x,y)=>le(x,y)?x:y,max=(x,y)=>le(x,y)?y:x,repr=x=>x.n+"/"+x.d;
const Z=q(0),O=q(1),H=q(1,2),Q=(n,d=1)=>q(n,d);
const dot=(x,y)=>add(mul(x[0],y[0]),mul(x[1],y[1])),norm2=x=>dot(x,x),vsub=(x,y)=>[sub(x[0],y[0]),sub(x[1],y[1])],vadd=(x,y)=>[add(x[0],y[0]),add(x[1],y[1])],scale=(a,x)=>[mul(a,x[0]),mul(a,x[1])],vzero=()=>[Z,Z];
const mv=(j,d)=>[dot(j[0],d),dot(j[1],d)],tmv=(j,g)=>[add(mul(j[0][0],g[0]),mul(j[1][0],g[1])),add(mul(j[0][1],g[0]),mul(j[1][1],g[1]))];
function vertices(box){return[[box[0][0],box[1][0]],[box[0][0],box[1][1]],[box[0][1],box[1][0]],[box[0][1],box[1][1]]];}
function support(box,z){return add(mul(cmp(z[0],Z)>=0?box[0][0]:box[0][1],z[0]),mul(cmp(z[1],Z)>=0?box[1][0]:box[1][1],z[1]));}
function rectangle(box,zbox){const terms=[];for(let i=0;i<2;i++){terms.push([mul(box[i][0],zbox[i][0]),mul(box[i][0],zbox[i][1]),mul(box[i][1],zbox[i][0]),mul(box[i][1],zbox[i][1])].reduce(min));}return add(terms[0],terms[1]);}
function closest(j,box,vs){
 if(++count.projections>caps.projections)throw Error("projection cap");
 const det=sub(mul(j[0][0],j[1][1]),mul(j[0][1],j[1][0]));
 if(cmp(det,Z)!==0&&box.every(b=>le(b[0],Z)&&le(Z,b[1])))return vzero();
 let best=vs[0],best2=norm2(best);
 for(let i=0;i<4;i++)for(let k=i+1;k<4;k++){
  const e=vsub(vs[k],vs[i]),den=norm2(e);
  const t=eq(den,Z)?Z:max(Z,min(O,div(neg(dot(vs[i],e)),den)));
  const candidate=vadd(vs[i],scale(t,e)),n=norm2(candidate);
  if(cmp(n,best2)<0){best=candidate;best2=n;}
 }
 return best;
}
function round16(x){const y=mul(x,Q(16)),sign=y.n<0n?-1n:1n,n=y.n<0n?-y.n:y.n;let whole=n/y.d;const rest=n%y.d;if(2n*rest>y.d||(2n*rest===y.d&&whole%2n===1n))whole++;return q(sign*whole,16n);}
const coeffs=[Q(-2),Z,Q(2)],boxes=[[Q(-2),Q(-1)],[Q(-1),Z],[Z,Z],[Z,O],[O,Q(2)],[Q(-1),O]];
const directions=[[Z,Z],[O,Z],[Q(-1),Z],[Z,O],[Z,Q(-1)],[Q(3,5),Q(4,5)],[Q(-3,5),Q(4,5)]],radii=[Z,Q(1,16)],steps=[Z,Q(1,16),Q(1,4),O,Q(4)];
try{
for(const a of coeffs)for(const b of coeffs)for(const c of coeffs)for(const d of coeffs)for(const b0 of boxes)for(const b1 of boxes){
 if(++count.models>caps.models)throw Error("model cap");if(Date.now()-start>caps.wall_ms)throw Error("wall cap");
 const j=[[a,b],[c,d]],box=[b0,b1],gs=vertices(box),qs=gs.map(g=>tmv(j,g)),star=closest(j,box,qs),n=norm2(star),margin=support(box,mv(j,star));
 ck(qs.every(x=>le(n,dot(x,star))),"minimum-norm variational inequality");
 ck(eq(margin,n),"projection margin equals squared norm");
 if(eq(n,Z))count.zero_projection++;else count.positive_projection++;
 for(const direction of directions){
  if(++count.directions>caps.directions)throw Error("direction cap");
  const z=mv(j,direction),m=support(box,z),vertexMin=gs.map(g=>dot(g,z)).reduce(min);
  ck(eq(m,vertexMin)&&eq(m,qs.map(v=>dot(v,direction)).reduce(min)),"chain rule support in both spaces");
  ck(le(norm2(direction),O),"unit-ball proposal");
  if(cmp(m,Z)>0)ck(le(mul(m,m),n),"unit-ball optimum upper bound");
  for(const radius of radii){
   if(++count.enclosures>caps.enclosures)throw Error("enclosure cap");
   const zb=z.map(x=>[sub(x,radius),add(x,radius)]),lower=rectangle(box,zb),zv=vertices(zb);
   const exhaustive=gs.flatMap(g=>zv.map(zz=>dot(g,zz))).reduce(min);
   ck(eq(lower,exhaustive)&&le(lower,m),"outward JVP rectangle support");
  }
 }
 for(const eta of steps){
  if(++count.steps>caps.steps)throw Error("step cap");
  const delta=scale(eta,star).map(round16),m=support(box,mv(j,delta)),penalty=mul(H,norm2(delta)),lower=sub(m,penalty);
  const allGains=qs.map(q0=>sub(dot(q0,delta),penalty));
  ck(eq(lower,allGains.reduce(min)),"actual quantized displacement smooth bound");
  if(delta.every(x=>eq(x,Z))){count.zero_payload++;ck(eq(lower,Z),"zero payload no strict gain");}
  if(cmp(lower,Z)>0){count.positive_step++;ck(allGains.every(x=>cmp(x,Z)>0),"positive bound positive every allowed objective");}else count.nonpositive_step++;
 }
}
ck(count.models===2916&&count.projections===2916&&count.directions===20412&&count.enclosures===40824&&count.steps===14580,"complete grid");
const j=[[Q(3),Z],[Q(-2),Z]],box=[[O,Q(2)],[O,Q(2)]],nearest=[O,O],midpoint=[Q(3,2),Q(3,2)],actual=[O,Q(2)];
const d0=tmv(j,nearest),dm=tmv(j,midpoint),actualq=tmv(j,actual);
ck(eq(d0[0],O)&&eq(dm[0],Q(3,2))&&eq(dot(actualq,d0),Q(-1))&&eq(dot(actualq,dm),Q(-3,2)),"embedding-seed descent counterexample");
ck(eq(support(box,mv(j,d0)),Q(-1)),"robust rejection of naive proposal");
const positiveBox=[[O,Q(2)],[Z,O]];
ck(eq(support(positiveBox,mv(j,[O,Z])),O),"strict positive scalar example");
const counterexample={jacobian:["3/1","-2/1"],box:[["1/1","2/1"],["1/1","2/1"]],nearest_seed:["1/1","1/1"],naive_parameter_direction:"1/1",actual_cotangent:["1/1","2/1"],actual_derivative:"-1/1",midpoint_parameter_direction:"3/2",midpoint_actual_derivative:"-3/2",parameter_gradient_range:["-1/1","4/1"],best_robust_margin:"0/1"};
for(const [x,expected] of [[Q(1,32),Z],[Q(3,32),Q(1,8)],[Q(-1,32),Z],[Q(-3,32),Q(-1,8)]])ck(eq(round16(x),expected),"ties-to-even displacement");
ck(Date.now()-start<=caps.wall_ms,"final wall cap");
return{schema:"hepta.ndu.encoder-direction-margin.exact-reference.v1",complete:true,counters:count,caps,counterexample,
scope:"Exact known two-dimensional Jacobians and cotangent boxes, convex projection and quadratic real objectives. No body tape, autodiff execution, H, native training or population guarantee.",
elapsed_ms:Date.now()-start};
}catch(e){return{schema:"hepta.ndu.encoder-direction-margin.exact-reference.v1",complete:false,first_error:{type:e.name,message:e.message},counters:count,caps,elapsed_ms:Date.now()-start};}
