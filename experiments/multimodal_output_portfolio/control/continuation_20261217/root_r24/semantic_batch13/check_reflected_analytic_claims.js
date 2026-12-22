function exactReflectedFields() {
"use strict";
const checks=[], rows=[], S=10n**80n;
function ok(n,c){if(!c)throw Error(n);checks.push(n);}
function fd(n,d){if(d<0n)return fd(-n,-d);if(!d)throw Error("zero");let q=n/d;if(n<0n&&n%d)q--;return q;}
const cd=(n,d)=>-fd(-n,d);
const q=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);return[fd(n*S,d),cd(n*S,d)];};
const add=(a,b)=>[a[0]+b[0],a[1]+b[1]],neg=a=>[-a[1],-a[0]],sub=(a,b)=>add(a,neg(b));
const min=a=>a.reduce((x,y)=>x<y?x:y),max=a=>a.reduce((x,y)=>x>y?x:y);
const mul=(a,b)=>{const v=[a[0]*b[0],a[0]*b[1],a[1]*b[0],a[1]*b[1]];return[fd(min(v),S),cd(max(v),S)];};
const div=(a,b)=>{if(b[0]<=0n&&b[1]>=0n)throw Error("interval denominator");const lo=[],hi=[];for(const x of a)for(const y of b){lo.push(fd(x*S,y));hi.push(cd(x*S,y));}return[min(lo),max(hi)];};
const scale=(a,n,d=1n)=>mul(a,q(n,d)),absUpper=a=>max(a.map(x=>x<0n?-x:x));
const fact=n=>{let v=1n;for(let j=2n;j<=BigInt(n);j++)v*=j;return v;};
function isqrt(n){if(n<0n)throw Error("sqrt domain");if(n<2n)return n;let x=1n<<BigInt((n.toString(2).length+1)>>1);for(;;){const y=(x+n/x)>>1n;if(y>=x)return x;x=y;}}
const sq=isqrt(5n*S*S),sqrt5=[sq,sq+1n];
ok("sqrt5 exact integer enclosure",sq*sq<=5n*S*S&&(sq+1n)*(sq+1n)>5n*S*S);
function expPositive(a){
 if(a[0]<0n||a[1]>40n*S)throw Error("exp domain");
 let term=q(1),sum=q(1);
 for(let n=1;n<=256;n++){term=div(mul(term,a),q(n));sum=add(sum,term);}
 // First omitted term / (1-x/258) bounds the positive tail after n=256.
 const rem=div(div(mul(term,a),q(257)),sub(q(1),div(a,q(258))));
 return[sum[0],sum[1]+rem[1]];
}
function exp(a){if(a[0]>=0n)return expPositive(a);if(a[1]<=0n)return div(q(1),expPositive(neg(a)));return[div(q(1),expPositive([-a[0],-a[0]]))[0],expPositive([a[1],a[1]])[1]];}
function row(n,a){rows.push({name:n,lower_numerator:String(a[0]),upper_numerator:String(a[1]),denominator:String(S)});return a;}
function less(n,a,p,d=1n){ok(n,a[1]*BigInt(d)<BigInt(p)*S);}
function more(n,a,p,d=1n){ok(n,a[0]*BigInt(d)>BigInt(p)*S);}
function contains(n,a,b){ok(n,a[0]<=b[0]&&a[1]>=b[1]);}
const kp=row("k_plus",add(q(8),scale(sqrt5,4))),km=row("k_minus",sub(q(8),scale(sqrt5,4))),k=neg(km),L=q(2);
const delta=exp(q(-1,20)),z=row("exp(-kappa*gmax)",exp(scale(k,-13,20)));
const epL=exp(mul(kp,L)),emL=exp(mul(km,L));
const ca=div(sub(q(1),emL),sub(epL,emL)),cb=sub(q(1),ca);
const rho=exp(mul(sub(km,kp),L)),hden=sub(kp,mul(km,rho));
const ha=div(neg(mul(km,rho)),hden),hb=div(kp,hden);
for(const[n,a]of[["Call A",ca],["Call B",cb],["hit A",ha],["hit B",hb]])more(n+" positive",a,0);
ok("Call and hit coefficient enclosures disjoint",ca[0]>ha[1]);
contains("Call weights sum1",add(ca,cb),q(1));contains("hit weights sum1",add(ha,hb),q(1));
contains("Call homogeneous mix equals1 at L",add(mul(ca,epL),mul(cb,emL)),q(1));
contains("hit Neumann derivative at L",add(mul(mul(ha,kp),epL),mul(mul(hb,km),emL)),q(0));
function call(y){const p=mul(kp,y),m=mul(km,y);return scale(add(div(mul(ca,sub(sub(exp(p),q(1)),p)),kp),div(mul(cb,sub(sub(exp(m),q(1)),m)),km)),-2);}
function cp(y){return scale(sub(q(1),add(mul(ca,exp(mul(kp,y))),mul(cb,exp(mul(km,y))))),2);}
function hit(y){return add(mul(ha,exp(mul(kp,y))),mul(hb,exp(mul(km,y))));}
const SC=row("C(L)",call(L)),C2=row("C_second(0)",scale(add(mul(ca,kp),mul(cb,km)),-2));
const hmin=hit(q(1,4)),psimin=mul(hmin,sub(q(2),hmin));
const Dmin=row("D_min",sub(q(1),mul(delta,psimin))),Amax=row("A_max",div(sub(q(1),delta),Dmin));
const P=row("P_psi",scale(mul(mul(k,z),sub(q(1),z)),2));
const BC=row("B_Call",div(scale(sub(q(1),mul(delta,z)),2),SC)),BR=row("B_Risk",div(mul(Amax,P),Dmin));
more("C(L)>2.102",SC,2102,1000);
more("Dmin>.09082893660339",Dmin,9082893660339n,10n**14n);less("Dmin<.09082893660341",Dmin,9082893660341n,10n**14n);
more("Amax>.53694975767733",Amax,53694975767733n,10n**14n);less("Amax<.53694975767736",Amax,53694975767736n,10n**14n);
more("Ppsi>.46891427230204",P,46891427230204n,10n**14n);less("Ppsi<.46891427230207",P,46891427230207n,10n**14n);
more("z>1/2",z,1,2);less("B_Call<.461507",BC,461507,10n**6n);less("B_Risk<2.772062",BR,2772062,10n**6n);
for(const[label,b]of[["low",q(-9,20)],["high",q(-1,20)]]){
 const I=row("I "+label,add(scale(b,2),scale(C2,1,16))),gap=sub(q(1,5),b),V=row("Vreset "+label,add(I,call(gap)));
 row("K "+label,sub(mul(delta,V),I));
 ok("|I|<.782 "+label,absUpper(I)*1000n<782n*S);ok("|Vreset|<.454 "+label,absUpper(V)*1000n<454n*S);
 more("fixed-L Vreset_b positive "+label,sub(q(2),cp(gap)),0);
}

function decimal(t){const sign=t.startsWith("-")?-1n:1n,u=t.replace(/^-/,"").split(".");return q(sign*BigInt(u.join("")),10n**BigInt((u[1]??"").length));}
function closeDecimal(name,a,t){const d=sub(a,decimal(t));ok(name,absUpper(d)*10n**15n<5n*S);}
row("Call positive exponential coefficient A",ca);
closeDecimal("reported C_second(0) within5e-15",C2,"1.888543819998259");
closeDecimal("reported C(L) within5e-15",SC,"2.102231122425237");
closeDecimal("reported h(L) within5e-15",hit(L),"0.159723168618599");
const printed=[
["-0.45","-0.781966011250109","0.350580991389663","1.299999999947984","0.714285714312253"],
["-0.25","-0.381966011250109","0.177274888731366","0.899999999997881","1.000000000002119"],
["-0.05","0.018033988749891","0.051090524996936","0.499999999999915","1.666666666666902"]];
for(const[btext,itext,ktext,mtext,jtext]of printed){
 const b=decimal(btext),g=sub(q(1,5),b),I=add(scale(b,2),scale(C2,1,16)),V=add(I,call(g)),K=sub(mul(delta,V),I);
 const m=add(scale(g,2),scale(sub(exp(q(-32)),exp(scale(sub(L,g),-16))),1,8)),j=div(q(1),add(q(1,10),m));
 row("MFPT at b="+btext,m);row("stationary event rate at b="+btext,j);
 closeDecimal("printed I "+btext,I,itext);closeDecimal("printed K "+btext,K,ktext);closeDecimal("printed m "+btext,m,mtext);closeDecimal("printed rate "+btext,j,jtext);
 more("compatible K positive "+btext,K,0);more("MFPT positive "+btext,m,0);more("event rate positive "+btext,j,0);
 less("fixed-L K derivative negative "+btext,sub(mul(delta,sub(q(2),cp(g))),q(2)),0);
}
less("age Call absolute coefficient<.589",div(q(1236,1000),SC),589,1000);
less("positive-root exp at L<6e14",epL,600000000000000n);less("exp(1/2)<2",exp(q(1,2)),2);
const bstar=row("negative-root Taylor switch b",sub(q(-1,20),scale(sqrt5,1,8)));
more("Taylor switch above low",bstar,-9,20);less("Taylor switch below high",bstar,-1,20);
contains("switch km*(R-b)=-1/2",mul(km,sub(q(1,5),bstar)),q(-1,2));
more("positive root reset always outside Taylor",scale(kp,1,4),1,2);more("km*L magnitude outside Taylor",scale(k,2),1,2);
const eps=[0,1,2].map(j=>row("Taylor epsilon"+j,q(2n,2n**BigInt(25-j)*fact(25-j))));
less("epsilon0<3.842682e-33",eps[0],3842682n,10n**39n);less("epsilon1<1.921341e-31",eps[1],1921341n,10n**37n);less("epsilon2<9.222437e-30",eps[2],9222437n,10n**36n);
const ec=row("Call observation Taylor-only error",div(scale(mul(add(div(ca,kp),div(cb,k)),eps[0]),2),SC));
const eb=row("Call b partial Taylor-only error",div(scale(mul(cb,eps[1]),2),SC)),ebb=row("Call bb partial Taylor-only error",div(scale(mul(mul(cb,k),eps[2]),2),SC));
less("Call value error<3.88e-33",ec,388n,10n**35n);less("Call b error<1.83e-31",eb,183n,10n**33n);less("Call bb error<8.30e-30",ebb,830n,10n**32n);
// At -1/2, alternating tail terms paired as (-odd+even) are all
// negative. Its first pair bounds the absolute nonzero real branch jump.
const lower=row("lower bound |E(-1/2)-P24(-1/2)|",sub(q(1n,2n**25n*fact(25)),q(1n,2n**26n*fact(26))));
more("real Taylor branch mismatch strictly nonzero",lower,0);
return{passed:true,checks:checks.length,check_names:checks,interval_scale:String(S),exp_terms:256,interval_rows:rows,
scope:"Exact nominal real fields only; all interval arithmetic outward-rounded BigInt, no IEEE/libm/full-network error bridge."};
}

function exactReflectedStencil(){
"use strict";
const checks=[];function ok(n,c){if(!c)throw Error(n);checks.push(n);}
const gcd=(a,b)=>{a=a<0n?-a:a;b=b<0n?-b:b;while(b){const z=a%b;a=b;b=z;}return a;};
const F=(n,d=1n)=>{n=BigInt(n);d=BigInt(d);if(!d)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return[n/g,d/g];};
const A=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]),N=a=>[-a[0],a[1]],B=(a,b)=>A(a,N(b)),M=(a,b)=>F(a[0]*b[0],a[1]*b[1]),V=(a,b)=>F(a[0]*b[1],a[1]*b[0]),E=(a,b)=>a[0]===b[0]&&a[1]===b[1];
const poly=c=>c.map(x=>Array.isArray(x)?F(...x):F(x));
const pa=(a,b)=>Array.from({length:Math.max(a.length,b.length)},(_,i)=>A(a[i]??F(0),b[i]??F(0)));
const pm=(a,b)=>{const r=Array.from({length:a.length+b.length-1},()=>F(0));for(let i=0;i<a.length;i++)for(let j=0;j<b.length;j++)r[i+j]=A(r[i+j],M(a[i],b[j]));return r;};
const ps=(a,c)=>a.map(x=>M(x,c)),pd=a=>a.slice(1).map((x,i)=>M(x,F(i+1)));
const pe=(a,t)=>a.reduceRight((z,x)=>A(M(z,t),x),F(0));
const eq=(a,b)=>Array.from({length:Math.max(a.length,b.length)},(_,i)=>E(a[i]??F(0),b[i]??F(0))).every(Boolean);
const W=[poly([[1,6],[-1,2],[1,2],[-1,6]]),poly([[2,3],0,-1,[1,2]]),poly([[1,6],[1,2],[1,2],[-1,2]]),poly([0,0,0,[1,6]])],Wd=W.map(pd),Wdd=Wd.map(pd);
ok("B3 partition sum1",eq(W.reduce(pa,[]),poly([1])));ok("B3 derivative sum0",eq(Wd.reduce(pa,[]),poly([0])));ok("B3 second derivative sum0",eq(Wdd.reduce(pa,[]),poly([0])));
for(const[o,p]of[W,Wd,Wdd].entries()){ok("B3 exiting derivative order"+o,E(pe(p[0],F(1)),F(0)));ok("B3 entering derivative order"+o,E(pe(p[3],F(0)),F(0)));for(let j=1;j<4;j++)ok("B3 knot match order"+o+" index"+j,E(pe(p[j],F(1)),pe(p[j-1],F(0))));}
ok("B3 derivative0 nonpositive square",eq(Wd[0],ps(pm(poly([1,-1]),poly([1,-1])),F(-1,2))));
ok("B3 derivative1 nonpositive factor",eq(Wd[1],pm(poly([0,1]),poly([-2,[3,2]]))));
ok("B3 derivative2 nonnegative factor",eq(Wd[2],pm(poly([1,-1]),poly([[1,2],[3,2]]))));
ok("B3 derivative3 nonnegative square",eq(Wd[3],poly([0,0,[1,2]])));
const norm=Wd.map((p,j)=>ps(p,F(j<2?-1:1))).reduce(pa,[]);
ok("B3 derivative l1=1+2t-2t²",eq(norm,poly([1,2,-2])));
ok("B3 sharp norm<=3/2 square",eq(pa(norm,ps(pm(poly([[-1,2],1]),poly([[-1,2],1])),F(2))),poly([[3,2]])));
const dx=F(1,20),dt=F(1,80),diff=F(1,32),mu=F(-1,2),span=F(2,5),relax=F(3,2),kill=V(M(F(2),diff),M(dx,dx)),base=V(diff,M(dx,dx));
const rp=v=>A(base,V(B(mu,v),M(F(2),dx))),rm=v=>B(base,V(B(mu,v),M(F(2),dx)));
ok("rho dt=3/160",E(M(relax,dt),F(3,160)));ok("velocity max3/5",E(M(relax,span),F(3,5)));ok("dt/dx=1/4",E(V(dt,dx),F(1,4)));ok("kill25",E(kill,F(25)));
ok("right rates[1.5,13.5]",E(rp(F(3,5)),F(3,2))&&E(rp(F(-3,5)),F(27,2)));
ok("left rates[11.5,23.5]",E(rm(F(-3,5)),F(23,2))&&E(rm(F(3,5)),F(47,2)));
ok("outgoing maxima bottom77/2 interior25 top47/2",E(A(kill,rp(F(-3,5))),F(77,2))&&E(A(rp(F(0)),rm(F(0))),F(25))&&E(rm(F(3,5)),F(47,2)));
ok("reflected min-stay83/160",E(B(F(1),M(dt,F(77,2))),F(83,160)));
ok("old wrapper max97/2 min-stay63/160",E(A(kill,rm(F(3,5))),F(97,2))&&E(B(F(1),M(dt,F(97,2))),F(63,160)));
ok("B3 b-slope30",E(V(F(3,2),dx),F(30)));ok("initial b slope1/10",E(V(span,F(4)),F(1,10)));ok("initial mass bound3",E(M(F(30),V(span,F(4))),F(3)));
ok("controller factor3/1600",E(V(M(M(relax,dt),span),F(4)),F(3,1600)));ok("readout boundary factor5",E(V(F(2),span),F(5)));

// Sparse commutative rational polynomials. Differentiating the reflected
// primal symbolically is independent of writing the absorbing+return VJP.
// w_j and d_j are abstract reset weights and their boundary derivatives.
const clean=p=>new Map([...p].filter(([,v])=>v[0]!==0n));
const C=(n,d=1)=>new Map([["",F(n,d)]]);
const X=n=>new Map([[n,F(1)]]);
const plus=(p,q)=>{const r=new Map(p);for(const[k,v]of q)r.set(k,A(r.get(k)??F(0),v));return clean(r);};
const times=(p,q)=>{const r=new Map();for(const[k,a]of p)for(const[l,b]of q){const key=[...k.split(" ").filter(Boolean),...l.split(" ").filter(Boolean)].sort().join(" ");r.set(key,A(r.get(key)??F(0),M(a,b)));}return clean(r);};
const minus=(p,q)=>plus(p,times(C(-1),q));
const deriv=(p,n)=>{const r=new Map();for(const[k,a]of p){const vars=k.split(" ").filter(Boolean),count=vars.filter(v=>v===n).length;if(count){vars.splice(vars.indexOf(n),1);const key=vars.join(" ");r.set(key,A(r.get(key)??F(0),M(a,F(count))));}}return clean(r);};
const equal=(p,q)=>{const z=minus(p,q);return z.size===0;};
const psum=a=>a.reduce(plus,C(0));
const b=X("b"),v=X("v"),p=Array.from({length:40},(_,j)=>X("p"+j)),a=Array.from({length:8},(_,j)=>X("a"+j));
const w=Array.from({length:40},(_,j)=>X("w"+j)),dw=Array.from({length:40},(_,j)=>X("d"+j));
const bnew=plus(b,times(C(1,80),v));
const right=plus(C(25,2),times(C(10),minus(C(-1,2),v))),left=minus(C(25,2),times(C(10),minus(C(-1,2),v)));
const y=Array.from({length:49},()=>C(0));y[0]=bnew;
for(let j=0;j<40;j++){
 const outgoing=plus(j<39?right:C(0),j>0?left:C(25));
 y[1+j]=plus(y[1+j],times(p[j],minus(C(1),times(C(1,80),outgoing))));
 if(j<39)y[2+j]=plus(y[2+j],times(C(1,80),times(right,p[j])));
 if(j>0)y[j]=plus(y[j],times(C(1,80),times(left,p[j])));else y[48]=plus(y[48],times(C(5,16),p[j]));
}
for(let j=0;j<40;j++)y[1+j]=plus(y[1+j],times(a[0],w[j]));
for(let j=0;j<7;j++)y[41+j]=plus(y[41+j],a[j+1]);
const bars=Array.from({length:49},(_,j)=>X("Y"+j));
const scalar=psum(y.map((z,j)=>times(z,bars[j]))),keys=["b",...Array.from({length:40},(_,j)=>"p"+j),...Array.from({length:8},(_,j)=>"a"+j),"v"];
const expected=keys.map(key=>deriv(scalar,key));
const release=psum(w.map((_,j)=>times(deriv(scalar,"w"+j),dw[j])));
expected[0]=plus(expected[0],release);expected[49]=plus(expected[49],times(C(1,80),release));
// Independent source-shaped transpose: old absorbing top stay plus returned
// top loss, and reset derivative routed to both old b and independent v.
const back=Array.from({length:50},()=>C(0));
let bb=bars[0];
for(let j=0;j<40;j++){back[41]=plus(back[41],times(bars[1+j],w[j]));bb=plus(bb,times(a[0],times(bars[1+j],dw[j])));}
for(let j=0;j<7;j++)back[42+j]=plus(back[42+j],bars[41+j]);
back[0]=bb;back[49]=times(C(1,80),bb);
for(let j=0;j<40;j++){
 const bar=bars[1+j],outgoing=plus(j<39?right:C(25),j>0?left:C(25));
 back[1+j]=plus(back[1+j],times(bar,minus(C(1),times(C(1,80),outgoing))));
 if(j<39){back[1+j]=plus(back[1+j],times(C(1,80),times(right,bars[2+j])));back[49]=minus(back[49],times(C(1,8),times(p[j],minus(bars[2+j],bar))));}
 else back[1+j]=plus(back[1+j],times(C(5,16),bar));
 if(j>0){back[1+j]=plus(back[1+j],times(C(1,80),times(left,bars[j])));back[49]=plus(back[49],times(C(1,8),times(p[j],minus(bars[j],bar))));}
 else back[1+j]=plus(back[1+j],times(C(5,16),bars[48]));
}
for(let j=0;j<50;j++)ok("formal real stencil transpose input "+keys[j],equal(expected[j],back[j]));
ok("negative control missing returned top cotangent rejected",!equal(expected[40],minus(back[40],times(C(5,16),bars[40]))));
ok("negative control missing reset-to-v derivative rejected",!equal(expected[49],minus(back[49],times(C(1,80),release))));
// Exact column-stochastic and derivative-zero identities after substituting
// only sum(w)=1, sum(d)=0. Other weights remain symbolic.
const mass=psum(y.slice(1)),oldMass=plus(psum(p),psum(a));
const massResidual=minus(mass,oldMass);
const weightSum=psum(w);
ok("mass residual is a0*(sum(w)-1)",equal(massResidual,times(a[0],minus(weightSum,C(1)))));
const symbolicCounts={primal_scalar_monomials:scalar.size,adjoint_component_monomials:expected.reduce((n,x)=>n+x.size,0),inputs:50,outputs:49};
return{passed:true,checks:checks.length,check_names:checks,symbolic_counts:symbolicCounts,scope:"Exact nominal single-cell real stencil/B3 algebra, all symbolic state/velocity/cotangent variables. No Rust execution or full network empirical test."};
}

function checkReflectedResearchClaims(blobs,integrity){
"use strict";
const pins=[["tools/hcsn/reflected_network_20261221/TRAINABILITY.md","5414e00438a017265521c91519219961ea984f1c"],["tools/hcsn/reflected_network_20261221/STATIONARY_VERIFICATION.md","de40037a9ebff0cc26dc003469ae026d3343b4fb"],["tools/hcsn/reflected_network_20261221/GLOBAL_COST_RANGE.md","cb01a8a591574db271d406fad520669621b5665a"],["tools/hcsn/reflected_network_20261221/BOUNDARY_COST_SENSITIVITY.md","15a785f7595bbdec9f1f53f546cba6f55cc60986"],["tools/hcsn/reflected_network_20261221/COMPARISON_SCOPE.md","066d4d0c8275b563cdad54d35f8e4259c560bb8a"],["research/hcsn_audit_20261221/REFLECTING_UPPER_PROFILE.md","485f2a89d3cc0f73ace9505c73a3f10566bc35bb"],["codex-rs/hepta-neuron/src/hcsn_qvi.rs","2494aed61430e9b3b712dd669d8b1e8de253cc67"],["tools/hcsn/reflected_network_20261221/network.rs","87842c632d39636dae586b65e5390762f425f607"],["tools/hcsn/reflected_network_20261221/reverse.rs","0f21c4e3bef923ff8e7d4cd9d19b1d5c25625dec"],["tools/hcsn/reflected_network_20261221/reverse_law.rs","8a52571f27127d6399dc73ac3e2bc630b666da12"],["tools/hcsn/reflected_network_20261221/reverse_phase.rs","0270f15988b93179bb38e8828689dd0c61c9c24f"],["tools/hcsn/reflected_boundary_20261221/reflected_ops.rs","98e537bd1702fb16e005ab447e2636bba790432f"],["tools/hcsn/reflected_network_20261221/pilot.rs","587b258d85d56c9c1b4d694ecf89fb3b22f9c109"],["tools/hcsn/reflected_network_20261221/PILOT_SUMMARY.tsv","94c50561da5264783367f9412d99b86f0e8b5ea8"],["tools/hcsn/reflected_network_20261221/QUALIFICATION_SUMMARY.tsv","209083f149e5afa46c1d79c84ee440ae7b6f3ff1"],["tools/hcsn/reflected_network_20261221/data.rs","62d2d1cead87d4ac74412d9096ba42755c2daf64"]];
const checks=[],inputPins=[];
function ok(n,c){if(!c)throw Error(n);checks.push(n);}
const raw=i=>blobs[pins[i][1]];
for(const[path,sha]of pins){ok("exact input "+path,typeof blobs[sha]==="string"&&integrity.pinText(blobs[sha]).git_blob===sha);inputPins.push({path,...integrity.pinText(blobs[sha])});}
const groups=[
[6,["pub const ACTIVE: usize = 40;","pub const AGE: usize = 8;","pub const CELLS: usize = 8;","pub const PARAMETERS: usize = 166;"]],
[6,["pub const MU: f64 = -0.5;","pub const SIGMA: f64 = 0.25;","pub const R: f64 = 0.5;","pub const Q: f64 = 1.0;"]],
[6,["pub const RESET: f64 = 0.2;","pub const TAU: f64 = 0.1;","pub const LOW: f64 = -0.45;","pub const HIGH: f64 = -0.05;","pub const SPAN: f64 = HIGH - LOW;"]],
[6,["pub const RELAXATION: f64 = 1.5;","pub const LENGTH: f64 = 2.0;","pub const SPACING: f64 = 0.05;","pub const DT: f64 = TAU / AGE as f64;"]],
[6,["let coordinate = gap / SPACING - 0.5;","let weights = deposit(b_new)?;","next.active[cell][j] += state.age[cell][0] * weight"]],
[11,["if z.abs() > 0.5 {","for n in 3..=24 {","let k_minus = -R / (DIFFUSION * k_plus);","b_weight: 1.0 - a,","hit_plus_weight: -k_minus * rho / hit_denominator,"]],
[8,["network: &'a Network,","inputs: &'a [[f64; 5]],","primal: network.forward(inputs, TraceMode::Retain)?,","boundary_bar += cotangent.active[cell][j] * value;","previous.boundary[lower] += drive_bar * values[parameter] * 2.0 / SPAN;"]],
[9,["previous.active[cell][j] += DT * kill * bar;","velocity_bar[cell] = DT * boundary_bar;"]],
[10,["let reset_value_db = intercept_db - reset.call_dy;","let amplitude_db = phase.amplitude * delta * reset_shape_db / denominator;"]],
[12,["let sample = (37 * (32 * update + j) + 17) % 1000;","let next = std::array::from_fn(|i| parameters[i] - 0.01 * mean_gradient[i]);"]],
[15,["let input: Vec<[f64; 5]> = (0..80)","(index * 8 + time / 10) * 5 + feature","(maximum + sum.ln() - logits[label], probability)"]]
];
for(const[j,[i,parts]]of groups.entries())ok("actual source equation group "+j,parts.every(s=>raw(i).includes(s)));
function tsv(s){const r={};for(const l of s.trimEnd().split("\n")){const j=l.indexOf("\t");if(j<0||Object.hasOwn(r,l.slice(0,j)))throw Error("TSV");r[l.slice(0,j)]=l.slice(j+1);}return r;}
const saved=tsv(raw(13)),qualified=tsv(raw(14)),idx=Array.from({length:768},(_,j)=>(37*j+17)%1000);
ok("768 distinct fit indices",new Set(idx).size===768&&idx.every(x=>x>=0&&x<1000));
ok("256 eval fit rows are training prefix",Array.from({length:256},(_,j)=>(37*j+17)%1000).every((x,j)=>x===idx[j]));
ok("24*32=768 actual saved retained forwards",saved.retained_training_forwards===String(24*32)&&saved.vjp_calls==="768");
ok("80 steps gives61440 actual saved reverse steps",saved.reverse_steps===String(24*32*80));
ok("2*(256+1495)=3502 saved eval forwards",saved.omitted_evaluation_forwards===String(2*(256+1495))&&saved.development_evaluations==="2");
ok("fixed all166 endpoint and body76/head90",saved.status==="completed_fixed_endpoint"&&saved.optimized_parameters==="166"&&saved.body_parameters_changed==="76"&&saved.head_parameters_changed==="90"&&saved.updates==="24"&&saved.batch_size==="32");
ok("fixed final selection not dev argmin",saved.selection==="none; final fixed24-update checkpoint retained regardless of development");
ok("qualification750/0failed/0training",qualified.comparisons==="750"&&qualified.failed==="0"&&qualified.training_updates==="0");
const metric={initial_fit_ce:"0.8309671709835369",final_fit_ce:"0.8280917655270145",initial_fit_correct:"195",final_fit_correct:"194",initial_development_ce:"0.8831609065662771",final_development_ce:"0.8798503950820749",initial_development_correct:"1135",final_development_correct:"1138"};
for(const[k,v]of Object.entries(metric))ok("saved metric "+k,saved[k]===v);
const fields=exactReflectedFields(),stencil=exactReflectedStencil();
return{schema:"hepta.reflected-research-claims-and-source-audit.v1",snapshot:"22e9f7df460818ba9aaeadd0e08961ca1e81abda",passed:true,total_checks:checks.length+fields.checks+stencil.checks,binding_and_saved_summary_checks:checks.length,check_names:checks,input_pins:inputPins,fields,stencil,
saved_pilot:{...metric,unique_fit_train_indices:768,eval_fit_subset:256,reverse_steps:61440,eval_forwards:3502,quality_gain_development_correct:3,quality_loss_fit_correct:1},
scope:{no_new_native_or_model_execution:true,no_original_csv_gradient_checkpoint_replay:true,no_literal_float_program_C2:true,no_IEEE_or_libm_uniform_error_bridge:true,no_dynamic_NDU_optimality_claim:true,stationary_fixed_H_inversion_not_insertable_into_fixed_L_reverse_without_other_derivatives:true}};
}
