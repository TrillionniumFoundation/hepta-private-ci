"use strict";
// Exact finite encoder-transfer reference; no samples, models, H, I/O or network.
const start=Date.now(),count={models:0,policies:0,rows:0,checks:0,ops:0,max_bits:0,greedy_verified:0,row_cases:0,interval_cases:0,interval_unavailable:0};
const caps={models:432,policies:6912,rows:200000,checks:2500000,ops:15000000,bits:4096,wall_ms:45000};
function ck(ok,why){if(++count.checks>caps.checks)throw Error("check cap");if(count.checks%10000===0&&Date.now()-start>caps.wall_ms)throw Error("wall cap");if(!ok)throw Error(why);}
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
const half=Q(1,2),dot=(p,v)=>p.map((x,i)=>mul(x,v[i])).reduce(add,Z);
function rowR(p,q0){if(eq(p,Z)!==eq(q0,Z)||eq(p,O)!==eq(q0,O))return null;if(eq(p,q0)&&(eq(p,Z)||eq(p,O)))return O;const rho=[div(p,q0),div(sub(O,p),sub(O,q0))];return div(hi(rho),lo(rho));}
function intervalR(l,u,q0){if(cmp(l,Z)<=0||cmp(u,O)>=0||cmp(q0,Z)<=0||cmp(q0,O)>=0||cmp(l,u)>0)return null;const upper=max(div(u,q0),div(sub(O,l),sub(O,q0))),lower=min(div(l,q0),div(sub(O,u),sub(O,q0)));return div(upper,lower);}
const probabilities=[Q(1,4),half,Q(3,4)];
function probability(k,t,s,a){return k===0?half:k===1?probabilities[(s+a+t)%3]:k===2?probabilities[(2*s+a+t)%3]:probabilities[(s+2*a+2*t)%3];}
function clock(k,t,s,a){return k===0?O:Q((k===1?[[2,4],[1,2]]:[[4,1],[16,2]])[t][(s+Math.floor(s/2)+a)%2]);}
const terminals=[
{g:[N,Z,N,Z],h:[N,Z]},
{g:[Q(-2),Q(-1),Q(-3),Q(-1,2)],h:[Q(-1),Q(-2)]},
{g:[Q(-15,4),Q(-1,4),Q(-7,2),Q(-1,2)],h:[Q(-3),Q(-1)]}];
function model(pk,qk,ek,hk,gi){
const actual=[0,1].map(t=>[0,1,2,3].map(s=>[0,1].map(a=>{const p=probability(pk,t,s,a),weights=[mul(p,half),mul(sub(O,p),half),mul(p,half),mul(sub(O,p),half)];
ck(eq(add(weights[0],weights[2]),p)&&eq(weights.reduce(add,Z),O),"true encoded pushforward");return{p,weights,e:clock(ek,t,s,a)};})));
const surrogate=[0,1].map(t=>[0,1].map(s=>[0,1].map(a=>{const p=probability(qk,t,s,a);return{p,weights:[p,sub(O,p)],e:clock(hk,t,s,a)};})));
const terminal=terminals[gi],terminalErrors=terminal.g.map((g,s)=>dist1(g,terminal.h[s%2]));
ck(terminalErrors.every(x=>x!==null),"terminal finite relation");
const B=[null,null,hi(terminalErrors)],K=[];
for(let t=1;t>=0;t--){K[t]=hi(actual[t].flatMap((state,s)=>state.map((r,a)=>{const h=surrogate[t][s%2][a],R=rowR(r.p,h.p),C=max(div(r.e,h.e),div(h.e,r.e));ck(R!==null,"same positive support");return mul(R,C);})));B[t]=mul(K[t],B[t+1]);}
return{actual,surrogate,g:terminal.g,h:terminal.h,B,K,id:[pk,qk,ek,hk,gi]};}
function solve(rows,terminal,policy){
const n=terminal.length,V=[null,null,terminal];let greedy=0;
for(let t=1;t>=0;t--){V[t]=[];
for(let s=0;s<n;s++){const values=[];
for(let a=0;a<2;a++){if(++count.rows>caps.rows)throw Error("row cap");const r=rows[t][s][a];values.push(phi(r.e,dot(r.weights,V[t+1])));}
const winner=cmp(values[1],values[0])>0?1:0;
if(policy===null){V[t][s]=values[winner];greedy|=winner<<(n*t+s);}else V[t][s]=values[(policy>>(2*t+(s%2)))&1];
}}
return{V,greedy};}
function verifyTransfer(actual,surrogate,B){
for(let t=0;t<=2;t++)for(let s=0;s<4;s++)ck(related(actual.V[t][s],surrogate.V[t][s%2],B[t]),"encoder transfer enclosure");
}
count.support_unavailable=0;
function smallRows(){
const probs=[Z,Q(1,4),half,Q(3,4),O],values=[N,Q(-15,4),Q(-2),Q(-1,4),Z],clocks=[O,Q(4),Q(16)];
for(const p of probs)for(const q0 of probs){const R=rowR(p,q0);if(R===null){count.support_unavailable++;continue;}
for(const x of values)for(const y of values){const a=mean(p,[x,y]),b=mean(q0,[x,y]);ck(related(a,b,R),"change-of-row lemma");
for(const e of clocks)for(const eh of clocks){const C=max(div(e,eh),div(eh,e));count.row_cases++;ck(related(phi(e,a),phi(eh,b),mul(R,C)),"row and clock transfer");}}}
const interior=[Q(1,8),Q(1,4),half,Q(3,4),Q(7,8)];
for(const p of interior)for(const q0 of interior)for(const radius of [Z,Q(1,16),Q(1,4)]){
const l=max(Z,sub(p,radius)),u=min(O,add(p,radius)),bound=intervalR(l,u,q0);
if(bound===null){count.interval_unavailable++;continue;}count.interval_cases++;ck(le(rowR(p,q0),bound),"simultaneous relative-row enclosure");}
ck(count.row_cases===2475&&count.support_unavailable===14&&count.interval_cases===55&&count.interval_unavailable===20,"small-grid coverage");
}
try{
smallRows();
for(let pk=0;pk<4;pk++)for(let qk=0;qk<4;qk++)for(let ek=0;ek<3;ek++)for(let hk=0;hk<3;hk++)for(let gi=0;gi<3;gi++){
if(++count.models>caps.models)throw Error("model cap");if(Date.now()-start>caps.wall_ms)throw Error("wall cap");
const m=model(pk,qk,ek,hk,gi),actualOpt=solve(m.actual,m.g,null),surrogateOpt=solve(m.surrogate,m.h,null);
verifyTransfer(actualOpt,surrogateOpt,m.B);
for(let pi=0;pi<16;pi++){
if(++count.policies>caps.policies)throw Error("policy cap");
const a=solve(m.actual,m.g,pi),b=solve(m.surrogate,m.h,pi);verifyTransfer(a,b,m.B);
for(let s=0;s<4;s++){const x=s%2,gap=sub(actualOpt.V[0][s],a.V[0][s]),direct=min(F,sub(phi(div(O,m.B[0]),surrogateOpt.V[0][x]),phi(m.B[0],b.V[0][x])));
const A=dist1(surrogateOpt.V[0][x],b.V[0][x]);ck(A!==null,"finite surrogate gap");
ck(le(Z,gap)&&le(gap,direct),"direct deployment regret");
ck(related(actualOpt.V[0][s],a.V[0][s],mul(mul(m.B[0],m.B[0]),A)),"B squared A regret");}
if(pi===surrogateOpt.greedy){count.greedy_verified++;for(let t=0;t<=2;t++)for(let s=0;s<2;s++)ck(eq(b.V[t][s],surrogateOpt.V[t][s]),"surrogate greedy optimum");}
}}
ck(count.models===432&&count.policies===6912&&count.greedy_verified===432&&count.rows===176256,"complete transfer grid");
const p=Q(3,4),q0=Q(1,4),v=[N,Z],R=rowR(p,q0),a=mean(p,v),b=mean(q0,v),actual=phi(Q(4),a),surrogate=phi(O,b);
ck(eq(R,Q(9))&&eq(dist1(a,b),Q(9))&&eq(dist1(actual,surrogate),Q(36)),"sharp row and clock example");
const sharp={P:"3/4,1/4",Q:"1/4,3/4",row_factor:repr(R),mean_P:repr(a),mean_Q:repr(b),clock_factor:"4/1",actual_value:repr(actual),surrogate_value:repr(surrogate),exact_odds_factor:repr(dist1(actual,surrogate))};
const tv=[];
for(let k=1;k<=8;k++){const epsilon=q(1n,10n**BigInt(k)),pp=mul(epsilon,epsilon),qq=add(Q(1,100),pp),vv=[add(N,epsilon),neg(epsilon)];
const mp=mean(pp,vv),mq=mean(qq,vv),ratio=div(odds(mq),odds(mp));
ck(eq(abs(sub(pp,qq)),Q(1,100))&&cmp(ratio,O)>0,"fixed TV example");
tv.push({epsilon:repr(epsilon),TV:"1/100",mean_P:repr(mp),mean_Q:repr(mq),odds_ratio:repr(ratio)});
if(k===8)ck(cmp(ratio,Q(1000000))>0,"large odds error at small fixed TV");}
ck(Date.now()-start<=caps.wall_ms,"final wall cap");
return{schema:"hepta.ndu.relative-encoder-transfer.exact-reference.v1",complete:true,counters:count,caps,sharp,tv_examples:tv,
scope:"Finite known-law four-public-state to two-encoded-state comparisons; all16 lifted deterministic policies and full-state optimal controls. No sampling, neural training, physical-clock inference, H or deployment.",
elapsed_ms:Date.now()-start};
}catch(e){return{schema:"hepta.ndu.relative-encoder-transfer.exact-reference.v1",complete:false,first_error:{type:e.name,message:e.message},counters:count,caps,elapsed_ms:Date.now()-start};}
