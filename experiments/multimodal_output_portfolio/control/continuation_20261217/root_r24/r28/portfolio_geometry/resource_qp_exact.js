function createExactResourceHamiltonianReference(){
"use strict";
function gcd(a,b){if(a<0n)a=-a;if(b<0n)b=-b;while(b!==0n){const r=a%b;a=b;b=r;}return a;}
function Q(n,d=1n){if(typeof n!=="bigint"||typeof d!=="bigint")throw Error("BigInt rational only");if(d===0n)throw Error("zero denominator");if(d<0n){n=-n;d=-d;}const g=gcd(n,d);return{n:n/g,d:d/g};}
const Z=Q(0n),O=Q(1n),T=Q(2n);
const add=(a,b)=>Q(a.n*b.d+b.n*a.d,a.d*b.d),neg=a=>Q(-a.n,a.d),sub=(a,b)=>add(a,neg(b)),mul=(a,b)=>Q(a.n*b.n,a.d*b.d),div=(a,b)=>Q(a.n*b.d,a.d*b.n);
const cmp=(a,b)=>{const v=a.n*b.d-b.n*a.d;return v<0n?-1:v>0n?1:0;},eq=(a,b)=>cmp(a,b)===0;
function parse(p){if(!Array.isArray(p)||p.length!==2||p.some(s=>typeof s!=="string"||!/^[-+]?\d+$/.test(s)))throw Error("rational pair of integer strings required");return Q(BigInt(p[0]),BigInt(p[1]));}
const show=a=>[a.n.toString(),a.d.toString()],sum=a=>a.reduce(add,Z),dot=(a,b)=>{if(a.length!==b.length)throw Error("dot shape");return sum(a.map((x,i)=>mul(x,b[i])));};
function zeros(n,m=n){return Array.from({length:n},()=>Array.from({length:m},()=>Z));}
function validQ(x){return x&&typeof x.n==="bigint"&&typeof x.d==="bigint"&&x.d>0n&&gcd(x.n,x.d)===1n;}
function validateMatrix(A){const n=A.length;if(n===0||A.some(r=>!Array.isArray(r)||r.length!==n||r.some(x=>!validQ(x))))throw Error("normalized rational square matrix");}
function determinant(A){if(A.length===0)return O;validateMatrix(A);if(A.length===1)return A[0][0];let s=Z;for(let j=0;j<A.length;j++){const minor=A.slice(1).map(r=>r.filter((_,k)=>k!==j));let term=mul(A[0][j],determinant(minor));if(j%2)term=neg(term);s=add(s,term);}return s;}
function subset(mask,n){const S=[];for(let i=0;i<n;i++)if(mask&(1<<i))S.push(i);return S;}
function psdPrincipalMinors(K){validateMatrix(K);const n=K.length;if(n>4)throw Error("reference supports at most four resources");for(let i=0;i<n;i++)for(let j=0;j<n;j++)if(!eq(K[i][j],K[j][i]))throw Error("K must be exactly symmetric");const rows=[];for(let mask=1;mask<(1<<n);mask++){const S=subset(mask,n),d=determinant(S.map(i=>S.map(j=>K[i][j])));rows.push({mask,support:S,determinant:d,nonnegative:cmp(d,Z)>=0});}return{is_psd:rows.every(r=>r.nonnegative),principal_minors:rows};}
function solveLinear(A,b){validateMatrix(A);const n=A.length;if(b.length!==n||b.some(x=>!validQ(x)))throw Error("linear RHS shape");const R=A.map((row,i)=>[...row,b[i]]);let rank=0;const pivots=[];for(let c=0;c<n;c++){let pivot=rank;while(pivot<n&&eq(R[pivot][c],Z))pivot++;if(pivot===n)continue;[R[rank],R[pivot]]=[R[pivot],R[rank]];const v=R[rank][c];for(let j=c;j<=n;j++)R[rank][j]=div(R[rank][j],v);for(let i=0;i<n;i++){if(i===rank)continue;const f=R[i][c];if(eq(f,Z))continue;for(let j=c;j<=n;j++)R[i][j]=sub(R[i][j],mul(f,R[rank][j]));}pivots.push(c);rank++;}const inconsistent=R.some(row=>row.slice(0,n).every(x=>eq(x,Z))&&!eq(row[n],Z));if(rank<n)return{unique:false,consistent:!inconsistent,rank,solution:null};const solution=Array.from({length:n},()=>Z);for(let i=0;i<n;i++)solution[pivots[i]]=R[i][n];return{unique:true,consistent:true,rank,solution};}
const matvec=(A,x)=>A.map(r=>dot(r,x)),quadratic=(K,x)=>dot(x,matvec(K,x)),objective=(K,ell,w)=>sub(dot(ell,w),quadratic(K,w));
function solveConcaveQuadratic(K,ell,a=null,b=O){
 validateMatrix(K);const n=K.length;if(n>4||ell.length!==n||ell.some(x=>!validQ(x)))throw Error("one to four exact resources");
 a=a===null?Array.from({length:n},()=>O):a.slice();
 if(a.length!==n||a.some(x=>!validQ(x)||cmp(x,Z)<=0)||!validQ(b)||cmp(b,Z)<=0)throw Error("strictly positive sole-equality coefficients and RHS required");
 const psd=psdPrincipalMinors(K);
 if(!psd.is_psd)return{status:"NON_PSD_REJECTED",n,psd,equality:{a,b},support_rows:[],candidate:null};
 const rows=[],accepted=[];
 for(let mask=1;mask<(1<<n);mask++){
  const S=subset(mask,n),m=S.length,B=zeros(m+1),rhs=S.map(i=>ell[i]).concat([b]);
  for(let i=0;i<m;i++){for(let j=0;j<m;j++)B[i][j]=mul(T,K[S[i]][S[j]]);B[i][m]=a[S[i]];B[m][i]=a[S[i]];}
  const det=determinant(B),linear=solveLinear(B,rhs),row={mask,support:S,bordered_determinant:det,linear_rank:linear.rank};
  if(!linear.unique){if(!eq(det,Z))throw Error("singular solver disagrees with Laplace determinant");row.status=linear.consistent?"SINGULAR_NONUNIQUE":"SINGULAR_INCONSISTENT";rows.push(row);continue;}
  if(eq(det,Z))throw Error("unique solver has zero determinant");
  const w=Array.from({length:n},()=>Z);for(let j=0;j<m;j++)w[S[j]]=linear.solution[j];const nu=linear.solution[m],Kw=matvec(K,w),gradient=ell.map((x,i)=>sub(x,mul(T,Kw[i]))),eta=gradient.map((x,i)=>sub(mul(nu,a[i]),x));
  const equality_residual=sub(dot(a,w),b),active_residuals=S.map(i=>eta[i]),active_positive=S.every(i=>cmp(w[i],Z)>0),inactive_nonnegative=eta.every((x,i)=>S.includes(i)||cmp(x,Z)>=0),active_exact=active_residuals.every(x=>eq(x,Z)),F=objective(K,ell,w);
  if(!eq(equality_residual,Z)||!active_exact)throw Error("exact bordered equation residual");
  Object.assign(row,{weights:w,multiplier:nu,gradient,eta,equality_residual,active_residuals,active_positive,inactive_nonnegative,objective:F});
  row.status=active_positive&&inactive_nonnegative?"KKT_ACCEPTED":!active_positive?"NONPOSITIVE_ACTIVE_WEIGHT":"INACTIVE_KKT_REJECTED";
  rows.push(row);if(row.status==="KKT_ACCEPTED")accepted.push(row);
 }
 if(accepted.length===0)throw Error("PSD compact feasible problem lacks certified support");
 const best=accepted[0];if(accepted.some(x=>!eq(x.objective,best.objective)))throw Error("certified optima disagree");
 return{status:"OPTIMAL_CERTIFIED",n,psd,equality:{a,b},support_rows:rows,accepted_masks:accepted.map(x=>x.mask),candidate:{mask:best.mask,support:best.support,weights:best.weights,multiplier:best.multiplier,eta:best.eta,objective:best.objective}};
}
function gapCertificate(K,ell,solution,w){if(solution.status!=="OPTIMAL_CERTIFIED")throw Error("no PSD optimum");if(w.length!==K.length||w.some(x=>!validQ(x)||cmp(x,Z)<0)||!eq(dot(solution.equality.a,w),solution.equality.b))throw Error("infeasible comparison point");const best=solution.candidate,d=w.map((x,i)=>sub(x,best.weights[i])),curvature=quadratic(K,d),slack=dot(best.eta,w),gap=sub(best.objective,objective(K,ell,w)),certificate=add(curvature,slack);return{gap,curvature,slack,certificate,identity:eq(gap,certificate),nonnegative:cmp(curvature,Z)>=0&&cmp(slack,Z)>=0};}
function floorTransform(K,ell,rho){if(rho.length!==ell.length||rho.some(x=>!validQ(x)||cmp(x,Z)<0))throw Error("nonnegative floors");const s=sub(O,sum(rho));if(cmp(s,Z)<=0)throw Error("positive residual simplex mass required");const Krho=matvec(K,rho);return{K:K.map(row=>row.map(x=>mul(mul(s,s),x))),ell:ell.map((x,i)=>mul(s,sub(x,mul(T,Krho[i])))),constant:objective(K,ell,rho),rho:rho.slice(),s};}
function hamiltonianK(g,H,lambda,G){validateMatrix(H);if(g.length!==H.length||cmp(lambda,Z)<0||G.length===0)throw Error("Hamiltonian dimensions/risk");const d=g.length,r=G[0][0].length;for(let i=0;i<d;i++)for(let j=0;j<d;j++)if(!eq(H[i][j],H[j][i]))throw Error("symmetric Hessian");for(const A of G)if(A.length!==d||A.some(row=>row.length!==r||row.some(x=>!validQ(x))))throw Error("loading shape");const columns=A=>Array.from({length:r},(_,j)=>A.map(row=>row[j]));const cols=G.map(columns),v=cols.map(cs=>cs.map(c=>dot(c,g)));return G.map((_,i)=>G.map((_,j)=>{const trace=sum(cols[i].map((c,k)=>dot(c,matvec(H,cols[j][k]))));return sub(mul(lambda,dot(v[i],v[j])),div(trace,T));}));}
function encode(x){if(validQ(x))return show(x);if(Array.isArray(x))return x.map(encode);if(x&&typeof x==="object")return Object.fromEntries(Object.entries(x).map(([k,v])=>[k,encode(v)]));return x;}
return{Q,Z,O,T,add,neg,sub,mul,div,cmp,eq,parse,show,sum,dot,zeros,determinant,psdPrincipalMinors,solveLinear,matvec,quadratic,objective,solveConcaveQuadratic,gapCertificate,floorTransform,hamiltonianK,encode};
}
