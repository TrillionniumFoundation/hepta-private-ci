"use strict";
// Deterministic finite-model reference; no samples, model, H, files or network.
const start=Date.now(),count={models:0,policies:0,rows:0,ops:0,checks:0,tighter:0,positive:0,selected:0};
const caps={models:648,policies:10368,rows:100000,ops:10000000,checks:2000000,wall_ms:45000};
function ck(x,s){if(++count.checks>caps.checks)throw Error("check cap");if(!x)throw Error(s);}
function q(n,d=1n){if(++count.ops>caps.ops)throw Error("fraction cap");n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}let a=n<0n?-n:n,b=d;while(b){const z=a%b;a=b;b=z;}return{n:n/a,d:d/a};}
const add=(x,y)=>q(x.n*y.d+y.n*x.d,x.d*y.d),neg=x=>q(-x.n,x.d),sub=(x,y)=>add(x,neg(y));
const mul=(x,y)=>q(x.n*y.n,x.d*y.d),div=(x,y)=>q(x.n*y.d,x.d*y.n);
const cmp=(x,y)=>{const z=x.n*y.d-y.n*x.d;return z<0n?-1:z>0n?1:0;};
const le=(x,y)=>cmp(x,y)<=0,min=(x,y)=>le(x,y)?x:y,max=(x,y)=>le(x,y)?y:x;
const lo=xs=>xs.reduce(min),hi=xs=>xs.reduce(max),abs=x=>x.n<0n?neg(x):x;
const repr=x=>x.n+"/"+x.d,eq=(x,y)=>cmp(x,y)===0;
const Z=q(0),O=q(1),F=q(4),N=q(-4);
function phi(e,m){ck(le(O,e)&&le(N,m)&&le(m,Z),"domain");const d=add(F,mul(sub(O,e),m));ck(le(F,d),"denominator");return div(mul(mul(F,e),m),d);}
const mean=(p,x)=>add(mul(p,x[0]),mul(sub(O,p),x[1]));
const critics=[
[[-2,-2],[-2,-2],[-2,-2]],[[-4,-1],[-3,0],[-4,-1]],
[[0,-4],[-1,-3],[0,-4]],[[-3,-2],[-4,-2],[-3,-3]],
[[-1,-3],[-2,-1],[-1,-2]],[[-4,0],[0,-4],[-2,0]]];
const gs=[[-4,0],[-2,-2],[0,-4]],ps=[Z,q(1,2),O],rs=[Z,q(1,4),O];
function prob(k,t,s,a){return k===0?ps[(s+a+t)%3]:k===1?ps[(2*s+a+2*t)%3]:k===2?(a?Z:O):ps[1];}
function clock(k,t,s,a){return k===0?O:q((k===1?[[2,4],[1,2]]:[[4,1],[4,2]])[t][(s+a)%2]);}
function model(ci,gi,ep,k,ri){
const v=critics[ci].map(x=>x.map(y=>q(y))),g=gs[gi].map(x=>q(x));
const rows=[0,1].map(t=>[0,1].map(s=>[0,1].map(a=>{
const p=prob(k,t,s,a),e=clock(ep,t,s,a),m=mean(p,v[t+1]);
const l=max(N,sub(m,rs[ri])),u=min(Z,add(m,rs[ri]));
return{p,e,l,u,ql:phi(e,l),qu:phi(e,u)};})));
return{v,g,rows,id:[ci,gi,ep,k,ri]};}
function solve(m,policy){
const v=m.v,V=[null,null,m.g],L=[null,null,m.g],U=[null,null,m.g];
const er=m.g.map((x,s)=>sub(x,v[2][s]));
const ell=[null,null,lo(er)],upper=[null,null,hi(er)],b=[null,null,hi(er.map(abs))];
for(let t=1;t>=0;t--){
const l=[],u=[],tv=[],dl=[],du=[];
for(let s=0;s<2;s++){
const table=[];
for(let a=0;a<2;a++){
if(++count.rows>caps.rows)throw Error("row cap");
const r=m.rows[t][s][a],cl=max(N,add(r.l,ell[t+1])),cu=min(Z,add(r.u,upper[t+1]));
ck(le(cl,cu),"empty intersection");
table.push({l:phi(r.e,cl),u:phi(r.e,cu),v:phi(r.e,mean(r.p,V[t+1])),dl:r.ql,du:r.qu});}
const chosen=policy===null?table:[table[(policy>>(2*t+s))&1]];
l.push(hi(chosen.map(x=>x.l)));u.push(hi(chosen.map(x=>x.u)));tv.push(hi(chosen.map(x=>x.v)));
dl.push(hi(chosen.map(x=>x.dl)));du.push(hi(chosen.map(x=>x.du)));}
L[t]=l;U[t]=u;V[t]=tv;
ell[t]=lo(l.map((x,s)=>sub(x,v[t][s])));upper[t]=hi(u.map((x,s)=>sub(x,v[t][s])));
const d=hi(dl.flatMap((x,s)=>[abs(sub(v[t][s],x)),abs(sub(v[t][s],du[s]))]));
b[t]=min(F,add(d,mul(hi(m.rows[t].flatMap(r=>r.map(x=>x.e))),b[t+1])));}
for(let t=0;t<=2;t++)for(let s=0;s<2;s++){
const e=sub(V[t][s],v[t][s]),ol=max(N,sub(v[t][s],b[t])),ou=min(Z,add(v[t][s],b[t]));
ck(le(L[t][s],V[t][s])&&le(V[t][s],U[t][s]),"value enclosure");
ck(le(ell[t],e)&&le(e,upper[t]),"signed enclosure");
ck(le(neg(b[t]),ell[t])&&le(upper[t],b[t]),"radius dominance");
ck(le(ol,L[t][s])&&le(U[t][s],ou),"state dominance");
if(t===0&&cmp(sub(U[t][s],L[t][s]),sub(ou,ol))<0)count.tighter++;}
return{L,U,V,ell,upper,b};}
try{
for(let ci=0;ci<6;ci++)for(let gi=0;gi<3;gi++)for(let ep=0;ep<3;ep++)
for(let law=0;law<4;law++)for(let ri=0;ri<3;ri++){
if(Date.now()-start>caps.wall_ms)throw Error("wall cap");
if(++count.models>caps.models)throw Error("model cap");
const m=model(ci,gi,ep,law,ri),opt=solve(m,null),policies=[];
for(let pi=0;pi<16;pi++){
if(++count.policies>caps.policies)throw Error("policy cap");
const x=solve(m,pi);policies.push(x);
for(let s=0;s<2;s++){
const gap=sub(opt.V[0][s],x.V[0][s]),bound=min(F,sub(opt.U[0][s],x.L[0][s]));
ck(le(Z,gap)&&le(gap,bound),"policy regret");
ck(le(bound,min(F,add(opt.b[0],x.b[0]))),"regret dominance");}}
let chosen=0;
for(let pi=1;pi<16;pi++)if(cmp(policies[pi].L[0][0],policies[chosen].L[0][0])>0)chosen=pi;
count.selected++;
ck(le(policies[chosen].L[0][0],policies[chosen].V[0][0]),"selected policy bound");
for(let pi=1;pi<16;pi++)if(cmp(policies[pi].L[0][0],policies[0].U[0][0])>0){
count.positive++;ck(cmp(policies[pi].V[0][0],policies[0].V[0][0])>0,"positive comparison");}}
ck(count.models===648&&count.policies===10368&&count.selected===648,"complete grid");
const v0=phi(q(4),q(-3)),l=phi(q(4),q(-9,4)),u=phi(q(4),q(-7,4)),truth=phi(q(4),q(-2));
const d=max(abs(sub(v0,phi(q(4),q(-13,4)))),abs(sub(v0,phi(q(4),q(-11,4)))));
const example={v0:repr(v0),L:repr(l),U:repr(u),truth:repr(truth),
signed_lower:repr(sub(l,v0)),signed_upper:repr(sub(u,v0)),residual:repr(d),
symmetric_radius:repr(min(F,add(d,q(4))))};
ck(eq(v0,q(-48,13))&&eq(l,q(-144,43))&&eq(u,q(-112,37))&&eq(truth,q(-16,5)),"example values");
ck(eq(d,q(64,637))&&eq(sub(l,v0),q(192,559))&&eq(sub(u,v0),q(320,481)),"example errors");
return{schema:"hepta.ndu.signed-envelope.exact-reference.v1",complete:true,counters:count,caps,
example,scope:"Exact finite models with oracle-containing mean intervals; no statistical sampling, CLIP, head, training or deployment.",elapsed_ms:Date.now()-start};
}catch(e){return{schema:"hepta.ndu.signed-envelope.exact-reference.v1",complete:false,
first_error:{type:e.name,message:e.message},counters:count,caps,elapsed_ms:Date.now()-start};}
