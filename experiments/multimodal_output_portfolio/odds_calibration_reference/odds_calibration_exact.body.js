"use strict";
// Fixed finite-model reference. No sampling, model, H, file or network calls.
const start=Date.now();
const count={models:0,policies:0,rows:0,ops:0,checks:0,max_bits:0,mixture_rows:0,bellman_cases:0,boundary_rejected:0,odds_narrower:0,signed_narrower:0,intersection_improves_signed:0,separated_positive:0,selected:0};
const caps={models:648,policies:10368,rows:100000,ops:15000000,checks:3000000,bits:4096,mixture_rows:25000,wall_ms:45000};
function ck(ok,why){if(++count.checks>caps.checks)throw Error("check cap");if((count.checks%10000)===0&&Date.now()-start>caps.wall_ms)throw Error("wall cap");if(!ok)throw Error(why);}
function q(n,d=1n){if(++count.ops>caps.ops)throw Error("fraction cap");n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){const z=a%b;a=b;b=z;}n/=a;d/=a;const bits=Math.max((n<0n?-n:n).toString(2).length,d.toString(2).length);count.max_bits=Math.max(count.max_bits,bits);if(bits>caps.bits)throw Error("fraction bit cap");return{n,d};}
const add=(x,y)=>q(x.n*y.d+y.n*x.d,x.d*y.d),neg=x=>q(-x.n,x.d),sub=(x,y)=>add(x,neg(y));
const mul=(x,y)=>q(x.n*y.n,x.d*y.d),div=(x,y)=>q(x.n*y.d,x.d*y.n);
const cmp=(x,y)=>{const z=x.n*y.d-y.n*x.d;return z<0n?-1:z>0n?1:0;};
const le=(x,y)=>cmp(x,y)<=0,eq=(x,y)=>cmp(x,y)===0,min=(x,y)=>le(x,y)?x:y,max=(x,y)=>le(x,y)?y:x;
const lo=xs=>xs.reduce(min),hi=xs=>xs.reduce(max),abs=x=>x.n<0n?neg(x):x,repr=x=>x.n+"/"+x.d;
const Z=q(0),O=q(1),F=q(4),N=q(-4);
function phi(e,m){ck(cmp(e,Z)>0&&le(N,m)&&le(m,Z),"flow domain");const d=add(F,mul(sub(O,e),m));ck(cmp(d,Z)>0,"flow denominator");return div(mul(mul(F,e),m),d);}
function odds(v){ck(cmp(N,v)<0&&cmp(v,Z)<0,"interior odds");return div(neg(v),add(F,v));}
function dist1(f,g){if(eq(f,g))return O;if(eq(f,Z)||eq(f,N)||eq(g,Z)||eq(g,N))return null;const x=odds(f),y=odds(g);return max(div(x,y),div(y,x));}
function dist(f,g){let b=O;for(let s=0;s<f.length;s++){const x=dist1(f[s],g[s]);if(x===null)return null;b=max(b,x);}return b;}
function related(f,g,b){return le(phi(b,g),f)&&le(f,phi(div(O,b),g));}
const mean=(p,x)=>add(mul(p,x[0]),mul(sub(O,p),x[1]));
const Q=(n,d=1)=>q(n,d);
const critics=[
[[Q(-2),Q(-2)],[Q(-2),Q(-2)],[Q(-2),Q(-2)]],
[[Q(-15,4),Q(-1,4)],[Q(-3),Q(-1)],[Q(-15,4),Q(-1,4)]],
[[Q(-1,8),Q(-31,8)],[Q(-1,2),Q(-7,2)],[Q(-1,8),Q(-31,8)]],
[[Q(-3),Q(-2)],[Q(-7,2),Q(-1,2)],[Q(-3),Q(-3)]],
[[Q(-1),Q(-3)],[Q(-2),Q(-1)],[Q(-1),Q(-2)]],
[[Q(-31,8),Q(-1,8)],[Q(-1,8),Q(-31,8)],[Q(-2),Q(-1,8)]]];
const gs=[[Q(-15,4),Q(-1,4)],[Q(-2),Q(-2)],[Q(-1,8),Q(-31,8)]],ps=[Z,Q(1,2),O],rs=[Z,Q(1,16),Q(1,4)];
function prob(k,t,s,a){return k===0?ps[(s+a+t)%3]:k===1?ps[(2*s+a+2*t)%3]:k===2?(a?Z:O):ps[1];}
function clock(k,t,s,a){return k===0?O:Q((k===1?[[2,4],[1,2]]:[[16,1],[16,4]])[t][(s+a)%2]);}
function model(ci,gi,ep,k,ri){const v=critics[ci],g=gs[gi];
const rows=[0,1].map(t=>[0,1].map(s=>[0,1].map(a=>{const p=prob(k,t,s,a),e=clock(ep,t,s,a),m=mean(p,v[t+1]);const l=max(lo(v[t+1]),sub(m,rs[ri])),u=min(hi(v[t+1]),add(m,rs[ri]));ck(le(l,m)&&le(m,u),"oracle-containing interval");return{p,e,l,u,ql:phi(e,l),qu:phi(e,u)};})));
return{v,g,rows,id:[ci,gi,ep,k,ri]};}
function solve(m,policy){
const v=m.v,V=[null,null,m.g],L=[null,null,m.g],U=[null,null,m.g];
const er=m.g.map((x,s)=>sub(x,v[2][s]));
const ell=[null,null,lo(er)],upper=[null,null,hi(er)],b=[null,null,hi(er.map(abs))],B=[null,null,dist(m.g,v[2])];
const OL=[null,null,v[2].map(x=>phi(B[2],x))],OU=[null,null,v[2].map(x=>phi(div(O,B[2]),x))];
for(let t=1;t>=0;t--){
const l=[],u=[],tv=[],dl=[],du=[];
for(let s=0;s<2;s++){const table=[];
for(let a=0;a<2;a++){if(++count.rows>caps.rows)throw Error("row cap");const r=m.rows[t][s][a];
const cl=max(N,add(r.l,ell[t+1])),cu=min(Z,add(r.u,upper[t+1]));ck(le(cl,cu),"signed intersection");
table.push({l:phi(r.e,cl),u:phi(r.e,cu),v:phi(r.e,mean(r.p,V[t+1])),dl:r.ql,du:r.qu});}
const chosen=policy===null?table:[table[(policy>>(2*t+s))&1]];
l.push(hi(chosen.map(x=>x.l)));u.push(hi(chosen.map(x=>x.u)));tv.push(hi(chosen.map(x=>x.v)));
dl.push(hi(chosen.map(x=>x.dl)));du.push(hi(chosen.map(x=>x.du)));}
L[t]=l;U[t]=u;V[t]=tv;
ell[t]=lo(l.map((x,s)=>sub(x,v[t][s])));upper[t]=hi(u.map((x,s)=>sub(x,v[t][s])));
const d=hi(dl.flatMap((x,s)=>[abs(sub(v[t][s],x)),abs(sub(v[t][s],du[s]))]));
b[t]=min(F,add(d,mul(hi(m.rows[t].flatMap(r=>r.map(x=>x.e))),b[t+1])));
const R=hi([O,...dl.flatMap((x,s)=>[div(odds(x),odds(v[t][s])),div(odds(v[t][s]),odds(du[s]))])]);
B[t]=mul(R,B[t+1]);OL[t]=v[t].map(x=>phi(B[t],x));OU[t]=v[t].map(x=>phi(div(O,B[t]),x));}
const IL=[],IU=[];
for(let t=0;t<=2;t++){IL[t]=[];IU[t]=[];
ck(le(dist(V[t],v[t]),B[t]),"multiplicative residual bound");
for(let s=0;s<2;s++){
ck(le(L[t][s],V[t][s])&&le(V[t][s],U[t][s]),"signed value enclosure");
ck(le(OL[t][s],V[t][s])&&le(V[t][s],OU[t][s]),"odds value enclosure");
const low=max(L[t][s],OL[t][s]),high=min(U[t][s],OU[t][s]);
ck(le(low,V[t][s])&&le(V[t][s],high),"same-event intersection");IL[t].push(low);IU[t].push(high);
if(t===0){const sw=sub(U[t][s],L[t][s]),ow=sub(OU[t][s],OL[t][s]);
if(cmp(ow,sw)<0)count.odds_narrower++;if(cmp(sw,ow)<0)count.signed_narrower++;
if(cmp(sub(high,low),sw)<0)count.intersection_improves_signed++;}}}
return{L,U,V,OL,OU,IL,IU,B,b};}
function nonexpansive(){
const xs=[N,Q(-15,4),Q(-2),Q(-1,4),Q(-1,8),Z],probs=[Z,Q(1,4),Q(1,2),Q(3,4),O],es=[O,Q(4),Q(16)];
for(const f0 of xs)for(const f1 of xs)for(const g0 of xs)for(const g1 of xs){
const f=[f0,f1],g=[g0,g1],b=dist(f,g);
if(b===null){count.boundary_rejected++;continue;}
for(const p of probs){
const fm=mean(p,f),gm=mean(p,g);ck(related(fm,gm,b),"mixture nonexpansive");
for(const e of es){if(++count.mixture_rows>caps.mixture_rows)throw Error("mixture cap");
const x=phi(e,fm),y=phi(e,gm);ck(related(x,y,b),"flow nonexpansive");
if(!eq(fm,N)&&!eq(fm,Z))ck(eq(odds(x),mul(e,odds(fm))),"flow conjugacy");}
const hf=max(phi(Q(4),fm),phi(Q(16),mean(sub(O,p),f)));
const hg=max(phi(Q(4),gm),phi(Q(16),mean(sub(O,p),g)));
count.bellman_cases++;ck(related(hf,hg,b),"optimal maximum nonexpansive");
const a=div(neg(f0),F),c=div(neg(f1),F),mu=mean(p,[a,c]);
if(cmp(mu,Z)>0&&cmp(mu,O)<0){const numerator=mean(p,[mul(a,sub(O,a)),mul(c,sub(O,c))]);
const den=mul(mu,sub(O,mu)),variance=sub(mean(p,[mul(a,a),mul(c,c)]),mul(mu,mu));
ck(le(numerator,den)&&eq(numerator,sub(den,variance)),"derivative weights sum");}
}}}
try{
nonexpansive();
for(let ci=0;ci<6;ci++)for(let gi=0;gi<3;gi++)for(let ep=0;ep<3;ep++)for(let law=0;law<4;law++)for(let ri=0;ri<3;ri++){
if(Date.now()-start>caps.wall_ms)throw Error("wall cap");if(++count.models>caps.models)throw Error("model cap");
const m=model(ci,gi,ep,law,ri),opt=solve(m,null),policies=[];
for(let pi=0;pi<16;pi++){if(++count.policies>caps.policies)throw Error("policy cap");const x=solve(m,pi);policies.push(x);
for(let s=0;s<2;s++){const gap=sub(opt.V[0][s],x.V[0][s]),bound=min(F,sub(opt.IU[0][s],x.IL[0][s]));
ck(le(Z,gap)&&le(gap,bound),"intersected policy regret");}}
let selected=0;for(let pi=1;pi<16;pi++)if(cmp(policies[pi].IL[0][0],policies[selected].IL[0][0])>0)selected=pi;
count.selected++;ck(le(policies[selected].IL[0][0],policies[selected].V[0][0]),"selected lower bound");
for(let pi=1;pi<16;pi++)if(cmp(policies[pi].IL[0][0],policies[0].IU[0][0])>0){count.separated_positive++;ck(cmp(policies[pi].V[0][0],policies[0].V[0][0])>0,"separated improvement");}}
ck(count.models===648&&count.policies===10368&&count.selected===648,"complete model grid");
ck(count.boundary_rejected===972&&count.mixture_rows===4860&&count.bellman_cases===1620,"complete mixture grid");
ck(dist1(Z,Q(-1,8))===null&&dist1(N,Q(-31,8))===null,"endpoint mismatch needs fallback");
const values=[N,Q(-15,4),Q(-2),Q(-1,4),Z];
for(const x of values)for(const b of [O,Q(2),Q(3)])for(const c of [O,Q(4)])for(const invb of [false,true])for(const invc of [false,true]){
const g=phi(invc?div(O,c):c,x),f=phi(invb?div(O,b):b,g);ck(related(f,x,mul(b,c)),"closed-range composition");}
let example;
for(let T=0;T<=8;T++){const a=q(4n**BigInt(T)),v=phi(a,Q(-3)),truth=phi(a,Q(-2)),b=dist1(Q(-2),Q(-3));
const l=phi(b,v),u=phi(div(O,b),v),width=sub(u,l);
ck(eq(b,Q(3))&&le(l,truth)&&le(truth,u),"chain bound");
ck(eq(l,div(mul(Q(-36),a),add(O,mul(Q(9),a))))&&eq(u,div(mul(Q(-4),a),add(O,a))),"chain endpoints");
ck(eq(width,div(mul(Q(32),a),mul(add(O,mul(Q(9),a)),add(O,a)))),"chain width");
if(T===2){ck(eq(v,Q(-192,49))&&eq(truth,Q(-64,17))&&eq(l,Q(-576,145))&&eq(width,Q(512,2465)),"displayed example");
example={intervals:T,critic:repr(v),truth:repr(truth),B:repr(b),lower:repr(l),upper:repr(u),width:repr(width)};}}
ck(Date.now()-start<=caps.wall_ms,"final wall cap");
return{schema:"hepta.ndu.odds-envelope.exact-reference.v1",complete:true,counters:count,caps,example,
scope:"Exact finite known-law models and oracle-containing mean intervals; no sampling, neural training, CLIP, H job, physical-clock inference or deployment.",
elapsed_ms:Date.now()-start};
}catch(e){return{schema:"hepta.ndu.odds-envelope.exact-reference.v1",complete:false,first_error:{type:e.name,message:e.message},counters:count,caps,elapsed_ms:Date.now()-start};}
