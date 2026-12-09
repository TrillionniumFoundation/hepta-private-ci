// Exact rational reference. Standalone modern JavaScript: console.log(actorFiniteReference()).
function actorFiniteReference(){
const gcd=(a,b)=>b===0n?(a<0n?-a:a):gcd(b,a%b);
class F {constructor(n,d=1n){n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d}const g=gcd(n,d);this.n=n/g;this.d=d/g}
 add(b){return f(this.n*b.d+b.n*this.d,this.d*b.d)} neg(){return f(-this.n,this.d)} sub(b){return this.add(b.neg())}
 mul(b){return f(this.n*b.n,this.d*b.d)} div(b){return f(this.n*b.d,this.d*b.n)} cmp(b){return this.n*b.d-b.n*this.d}
 str(){return this.n+"/"+this.d} approx(){return Number(this.n)/Number(this.d)} }
const f=(n,d=1)=>new F(n,d),zero=f(0),one=f(1),sum=xs=>xs.reduce((a,b)=>a.add(b),zero),
 assert=(b,msg)=>{if(!b)throw Error(msg)},idx=[0,1],vec=fn=>idx.map(fn),mat=fn=>idx.map(i=>idx.map(j=>fn(i,j))),
 quad=(m,u)=>sum(idx.flatMap(i=>idx.map(j=>f(u[i]).mul(m[i][j]).mul(f(u[j]))))),
 bern=(p,z)=>z?p:one.sub(p), publicP=[f(1,3),f(2,3)], targetP=[f(4,5),f(1,4)], actorP=[f(3,7),f(2,5)], worlds=[];
for(const x of idx) for(const t of idx) for(const y1 of idx) for(const y2 of idx){
 const Q=actorP[x], mass=publicP[x].mul(bern(targetP[x],t)).mul(bern(Q,y1)).mul(bern(Q,y2)),
 a1=f(+(y1===t)),a2=f(+(y2===t)),b=f(+(y1===y2)),X=f(5).sub(a1).sub(a2).add(b).div(f(6)),
 s1=vec(i=>i===x?f(y1).sub(Q):zero),s2=vec(i=>i===x?f(y2).sub(Q):zero),
 S=vec(i=>s1[i].add(s2[i])),D=vec(i=>b.sub(a1).mul(s1[i]).add(b.sub(a2).mul(s2[i])).div(f(6)));
 worlds.push({mass,X,S,D,s1,s2}); }
const E=fn=>sum(worlds.map(w=>w.mass.mul(fn(w)))),q=E(w=>w.X),r=one.sub(q),d=vec(i=>E(w=>w.D[i])),
 a=vec(i=>E(w=>one.sub(w.X).mul(w.D[i]))),V=mat((i,j)=>E(w=>w.D[i].mul(w.D[j]))),
 U=mat((i,j)=>E(w=>w.X.mul(w.S[i]).mul(w.S[j]))), zvec=()=>vec(()=>zero), zmat=()=>mat(()=>zero);
assert(E(()=>one).cmp(one)===0n&&q.cmp(f(2,3))>=0n,"population/q");
for(const i of idx){const Q=actorP[i];const analytic=publicP[i].mul(f(-2,3)).mul(targetP[i].sub(Q)).mul(Q).mul(one.sub(Q));
 assert(d[i].cmp(analytic)===0n&&E(w=>w.X.mul(w.S[i])).cmp(analytic)===0n,"two gradient identities");}
const sm=vec(i=>d[i].neg().div(q)),infS=U.map(row=>row.map(v=>v.div(q))),
 infD=mat((i,j)=>V[i][j].sub(a[i].mul(sm[j])).sub(sm[i].mul(a[j])).div(q));
function verify(tag,m1,m2,u,v){
 for(const i of idx)assert(m1[i].cmp(m2[i])===0n,"equal mean");
 const C=f(5,18), gap=mat((i,j)=>C.mul(u[i][j]).sub(v[i][j])),
 det=gap[0][0].mul(gap[1][1]).sub(gap[0][1].mul(gap[1][0]));
 assert(gap[0][0].n>0n&&gap[1][1].n>0n&&det.n>0n,"PSD second-moment inequality");
 const out={tag,mean:m1.map(t=>t.str()),raw_success:u.map(row=>row.map(t=>t.str())),raw_own:v.map(row=>row.map(t=>t.str())),
    gap_minors_positive:true, variance_ratio:{}};
 for(const h of [[1,0],[0,1],[1,1],[1,-2]]){const m=sum(h.map((k,i)=>f(k).mul(m1[i]))),
  su=quad(u,h).sub(m.mul(m)),ow=quad(v,h).sub(m.mul(m));assert(su.n>0n&&ow.n>0n&&ow.cmp(C.mul(su))<0n,"variance bound");
  out.variance_ratio[h.join(",")]=ow.div(su).approx();}
 return out;}
let ns=zvec(),nd=zvec(),vs=zmat(),vd=zmat(),finite;
for(let n=1;n<=8;n++){const prev=nd;
 const nextS=mat((i,j)=>E(w=>w.X.mul(w.S[i]).mul(w.S[j]).add(one.sub(w.X).mul(vs[i][j])))),
 nextD=mat((i,j)=>E(w=>w.D[i].mul(w.D[j]).add(one.sub(w.X).mul(vd[i][j].sub(w.D[i].mul(prev[j])).sub(prev[i].mul(w.D[j]))))));
 ns=vec(i=>E(w=>w.X.mul(w.S[i].neg()).add(one.sub(w.X).mul(ns[i]))));
 nd=vec(i=>E(w=>w.D[i].neg().add(one.sub(w.X).mul(prev[i]))));vs=nextS;vd=nextD;
 finite=verify(n,ns,nd,vs,vd);}
return {scope:"ideal independent complete roots, finite exact moments, no simulation",worlds:worlds.length,
 public_mass:publicP.map(t=>t.str()),target_bernoulli:targetP.map(t=>t.str()),actor_bernoulli:actorP.map(t=>t.str()),
 q:q.str(),grad_q:d.map(t=>t.str()),finite8:finite,infinite:verify("infinite",sm,sm,infS,infD),
 all_finite_prefixes_1_through_8_verified:true};
}