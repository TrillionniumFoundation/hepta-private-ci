'use strict';
// Run under Node.js without dependencies. Intermediate x-coordinates are log asset values.
// two() uses exact Euler solutions. fullPDE() solves the two-regime finite-maturity debt and equity problems.
function two(r,delta,sigma,c,eps,nu) {
 let mu=r-delta-sigma*sigma/2;
 let neg=s=>(mu+Math.sqrt(mu*mu+2*sigma*sigma*s))/(sigma*sigma);
 let pos=s=>(Math.sqrt(mu*mu+2*sigma*sigma*s)-mu)/(sigma*sigma);
 let k=neg(r),s=r+2*nu,ks=neg(s),beta=pos(r+nu),gamma=neg(r+nu);
 let b0=k*c/((k+1)*r), H=ks/((k+1)*s), L=delta/(delta+nu),h=(c-eps)/(r+nu);
 function match(bl,bh,states=false) {
  let total=c/r+eps/s-bh, d=(bh-k*total)/(ks-k), a=total-d;
  let u=(gamma*h-(gamma+1)*L*bl)/(beta+gamma),v=h-L*bl-u;
  let lr=Math.log(bh/bl),p=Math.exp(beta*lr),n=Math.exp(-gamma*lr);
  let lval = L*bh-h +u*p+v*n, lder=L*bh+beta*u*p-gamma*v*n, hiVal=2*(eps/s-d),hiDer=2*ks*d;
  if(states)return {low:x=>L*x-h+u*(x/bl)**beta+v*(x/bl)**-gamma, upP:x=>x-c/r-eps/s+a*(x/bh)**-k+d*(x/bh)**-ks,upM:x=>x-c/r+eps/s+a*(x/bh)**-k-d*(x/bh)**-ks};
  return [lval-hiVal,lder-hiDer];
 }
 let x=b0-eps*H,y=b0+eps*H;
 for(let j=0;j<16;j++){
  let [f,g]=match(x,y), dx=1e-4, xp=match(x+dx,y),xm=match(x-dx,y),yp=match(x,y+dx),ym=match(x,y-dx);
  let a=(xp[0]-xm[0])/(2*dx),b=(yp[0]-ym[0])/(2*dx),d=(xp[1]-xm[1])/(2*dx),e=(yp[1]-ym[1])/(2*dx);
  x-= (e*f-b*g)/(a*e-b*d);y-=(a*g-d*f)/(a*e-b*d);
 }
 let fn=match(x,y,true), min=Infinity,vi=-Infinity;
 for(let j=0;j<=500;j++){let v=x+(y-x)*j/500;
 min=Math.min(min,fn.low(v));vi=Math.max(vi,delta*v-(c+eps)+nu*fn.low(v)); 
 let z=y*Math.exp(5*j/500);min=Math.min(min,fn.upP(z),fn.upM(z));}
 return {b0,eps,nu,bl:x,bh:y,predGain:H,secant:(y-x)/(2*eps),relerr:Math.abs((y-x)/(2*eps)/H-1),maxResid:Math.max(...match(x,y).map(Math.abs)),minE:min,maxStopFlow:Math.max(vi,delta*x-(c-eps))};
}

function normalTail(z) {
  // Q(z) for z >= 0 from the upper regularized incomplete gamma at shape 1/2.
  if (z===0) return 0.5;
  const x=z*z/2, a=0.5;
  if(x>740) return 0;
  let pref=Math.exp(a*Math.log(x)-x-0.5*Math.log(Math.PI));
  if(x<a+1) {
    let t=1/a,sum=t;
    for(let j=1;j<256;j++){ t*=x/(a+j); sum+=t; if(Math.abs(t)<Math.abs(sum)*1e-16) break; }
    return 0.5*(1-sum*pref);
  }
  let b=x+1-a,c=1e300,d=1/b,h=d;
  for(let j=1;j<256;j++){ let an=-j*(j-a); b+=2; d=1/(an*d+b); c=b+an/c; let fac=c*d; h*=fac; if(Math.abs(fac-1)<2e-15) break; }
  return 0.5*h*pref;
}
function Phi(z){return z<0?normalTail(-z):1-normalTail(z);}
function phi(z){return Math.exp(-0.5*z*z)/Math.sqrt(2*Math.PI);}
function integrateTime(f,m,N) {
  // t=m sin²(theta) resolves both integrable inverse square-root singularities.
  let sum=0;
  for(let j=0;j<N;j++){let theta=(j+0.5)*Math.PI/(2*N),sn=Math.sin(theta),cs=Math.cos(theta); sum+=f(m*sn*sn,m*cs*cs)*2*m*sn*cs;}
  return sum*Math.PI/(2*N);
}
function finiteResponse(nu,N=512,extraCost=0,contract={}) {
  const {r,delta,sigma,tax,alpha,m,C,P,q} = {r:.08,delta:.02,sigma:.23,tax:.27,alpha:.6,m:1,C:6.39,P:61.68,q:.09,...contract};
  let variance=sigma*sigma,mu=r-delta-variance/2,a=mu/variance;
  let beta=s=>(Math.sqrt(mu*mu+2*variance*s)-mu)/variance, kappa=s=>beta(s)+2*a;
  let z=s=>beta(s)+a;
  function I(s,t) {
    const u=z(s)*sigma*Math.sqrt(t);
    if (u<8) {
      return sigma*Math.exp(-mu*mu*t/(2*variance))/Math.sqrt(2*Math.PI*t)
        -z(s)*variance*Math.exp(s*t)*normalTail(u);
    }
    // Asymptotic erfc expansion for 1 - u Phi(-u)/phi(u), stopping at the least term.
    // This avoids overflow of exp(s*t) and subtraction of two almost equal terms.
    const invSquare=1/(u*u);
    let term=invSquare, series=term;
    for(let k=1;k<128;k++) {
      const next=-term*(2*k+1)*invSquare;
      if (Math.abs(next)>=Math.abs(term)) break;
      series+=next;
      if (Math.abs(next)<=Math.abs(series)*Number.EPSILON) break;
      term=next;
    }
    return sigma*Math.exp(-mu*mu*t/(2*variance))*series/Math.sqrt(2*Math.PI*t);
  }
  let Fbar=integrateTime(t=>I(r,t),m,N),Gbar=integrateTime(t=>Math.exp(-q*t)*I(r,t),m,N);
  let p=P/m,c=C/m,br=beta(r),den=delta/(br-1)+alpha/m*Gbar;
  let constant=(c/q-(1-tax)*C-p-extraCost)/br+Math.exp(-q*m)*(p-c/q)*(1/br-Fbar)-c/q*Gbar;
  let b=-constant/den,R=alpha*b/m,s=r+2*nu,zq=z(q),Ecurvature=-2/variance*(delta*b-(1-tax)*C+R-p-extraCost);
  function debtSlope(T) {
    let timeScale=sigma*Math.sqrt(T),u=a*timeScale,v=zq*timeScale;
    let Fx=-2*phi(u)/timeScale-2*a*Phi(u);
    let Gx=-a+zq*(1-2*Phi(v))-2*phi(v)/timeScale;
    return -Math.exp(-q*T)*(p-c/q)*Fx+(R-c/q)*Gx;
  }
  let feedback=2/variance*integrateTime((t,remaining)=>Math.exp(-(q+2*nu)*t)*I(s,t)*(R-debtSlope(remaining)),m,N);
  return {nu,panels:N,baseWall:b,equityCurvature:Ecurvature,shapeFeedback:feedback,
    denominator:Ecurvature+feedback,assetGain:b*(kappa(s)/s)/(Ecurvature+feedback),
    staticAssetGain:1/(br*den)};
}

function factorBlocks(grid,hi,vol,mu,disc,nu,inverseStep) {
  // Each spatial node carries a 2x2 diagonal block for the two regimes.
  let n=grid.length, factor=new Float64Array(n*8);
  let A=vol*vol/2;
  for(let j=0;j<n;j++) {
    let lower=0,upper=0,diagonal=1;
    if(j>0 && j<n-1) {
      let h=grid[j]-grid[j-1],k=grid[j+1]-grid[j];
      lower=(2*A-mu*k)/(h*(h+k)); upper=(2*A+mu*h)/(k*(h+k)); 
      diagonal=lower+upper+disc+nu+inverseStep;
    }
    let on1=j>0&&j<n-1, on2=j>hi&&j<n-1;
    let l1=on1?-lower:0,l2=on2?-lower:0,u1=on1?-upper:0,u2=on2?-upper:0;
    let a=on1?diagonal:1,e=on2?diagonal:1,b=on1?-nu:0,c=on2?-nu:0;
    if(j>0){
      let i=(j-1)*8;
      a-=l1*factor[i+4]; b-=l1*factor[i+5]; c-=l2*factor[i+6]; e-=l2*factor[i+7];
    }
    let det=a*e-b*c, i=j*8;
    factor[i]=e/det;factor[i+1]=-b/det;factor[i+2]=-c/det;factor[i+3]=a/det;
    factor[i+4]=factor[i]*u1;factor[i+5]=factor[i+1]*u2;factor[i+6]=factor[i+2]*u1;factor[i+7]=factor[i+3]*u2;
  }
  function solve(rhs) {
    for(let j=0;j<n;j++) {
      let i=j*8,k=j*2,t=rhs[k],v=rhs[k+1];
      if(j>0&&j<n-1){
        let h=grid[j]-grid[j-1],dx=grid[j+1]-grid[j];
        let lower=(2*A-mu*dx)/(h*(h+dx));
        t+=lower*rhs[k-2]; if(j>hi)v+=lower*rhs[k-1];
      }
      rhs[k]=factor[i]*t+factor[i+1]*v;rhs[k+1]=factor[i+2]*t+factor[i+3]*v;
    }
    for(let j=n-2;j>=0;j--){
      let i=j*8,k=j*2,t=rhs[k+2],v=rhs[k+3];
      rhs[k]-=factor[i+4]*t+factor[i+5]*v;rhs[k+1]-=factor[i+6]*t+factor[i+7]*v;
    }
    return rhs;
  }
  return solve;
}
function fullPDE(nu,eps,nx=500,nt=150,extra=null) {
  const r=.08,delta=.02,sigma=.23,tax=.27,alpha=.6,m=1,C=6.39,P=61.68,q=.09;
  const mu=r-delta-sigma*sigma/2,p=P/m,c=C/m;
  const infDebt=t=>c/q+(p-c/q)*Math.exp(-q*t);
  function residual(bl,bh,withStats=false) {
    let gap=Math.log(bh/bl), hi=Math.max(6,Math.round(gap/(.4/nx))),top=5;
    let grid=Array.from({length:nx+hi+1},(_,j)=>j<=hi?j*gap/hi:gap+top*Math.expm1(4*(j-hi)/nx)/Math.expm1(4)), n=grid.length;
    let v=grid.map(x=>bl*Math.exp(x));
    let d=new Float64Array(n*2).fill(p),inv=nt/m;
    let debtSolve=factorBlocks(grid,hi,sigma,mu,q,nu,inv);
    for(let t=1;t<=nt;t++){
      let far=infDebt(t/inv);
      for(let j=0;j<n;j++)for(let k=0;k<2;k++){
        let i=2*j+k;
        if(j===n-1) d[i]=far;
        else if(j===0||(k===1&&j<=hi)) d[i]=alpha*v[j]/m;
        else d[i]=c+inv*d[i];
      }
      debtSolve(d);
    }
    let e=new Float64Array(n*2);
    for(let j=0;j<n;j++)for(let k=0;k<2;k++){
      let i=2*j+k, y=k===1?1:-1;
      if(j===n-1)e[i]=v[j]+(infDebt(m)-(1-tax)*C-p)/r-y*eps/(r+2*nu);
      else if(j===0||(k===1&&j<=hi))e[i]=0;
      else e[i]=delta*v[j]-(1-tax)*C-p+d[i]-y*eps;
    }
    factorBlocks(grid,hi,sigma,mu,r,nu,0)(e);
    const derivative=(idx,k)=>{let h=grid[idx+1]-grid[idx],g=grid[idx+2]-grid[idx+1];return -(2*h+g)*e[2*idx+k]/(h*(h+g))+(h+g)*e[2*(idx+1)+k]/(g*h)-h*e[2*(idx+2)+k]/(g*(h+g));};
    let lo=derivative(0,0),up=derivative(hi,1);
    if(withStats){
      let minCont=Infinity,maxStop=delta*bl-(1-tax)*C-p+alpha*bl/m+eps;
      for(let j=1;j<n;j++){
        minCont=Math.min(minCont,e[2*j]);
        if(j>hi)minCont=Math.min(minCont,e[2*j+1]);
        if(j<=hi)maxStop=Math.max(maxStop,delta*v[j]-(1-tax)*C-p+alpha*v[j]/m-eps+nu*e[2*j]);
      }
      return {slopes:[lo,up],minCont,maxStop};
    }
    return [lo,up];
  }
  let x=67-eps,y=67+eps;
  if(extra) [x,y]=extra;
  let steps=0;
  for(;steps<12;steps++){
    let [f,g]=residual(x,y);if(Math.max(Math.abs(f),Math.abs(g))<2e-8)break;
    let dx=Math.min(.0005,(y-x)/100), xp=residual(x+dx,y),yp=residual(x,y+dx);
    let a=(xp[0]-f)/dx,b=(yp[0]-f)/dx,c=(xp[1]-g)/dx,e=(yp[1]-g)/dx;
    x-=(e*f-b*g)/(a*e-b*c);y-=(a*g-c*f)/(a*e-b*c);
  }
  return {nu,eps,nx,nt,steps,lowWall:x,highWall:y,computedGain:(y-x)/(2*eps),predictedGain:finiteResponse(nu,4096).assetGain,...residual(x,y,true)};
}

function runChecks() {
  const contractionRates=[.025,.25,2];
  const reduced=[];
  for(const rate of contractionRates) {
    for(const amplitude of [.3,.1,.03,.01]) {
      reduced.push(two(.08,.02,.23,5,amplitude,rate));
    }
  }
  const exposure=[];
  for(const rate of [0,...contractionRates]) {
    for(const panels of [512,2048,4096]) exposure.push(finiteResponse(rate,panels));
  }
  const perturbedPositive=finiteResponse(0,4096,1e-3);
  const perturbedNegative=finiteResponse(0,4096,-1e-3);
  const staticCentral=(perturbedPositive.baseWall-perturbedNegative.baseWall)/.002;
  const coupled=[];
  for(const [nx,nt,amplitude] of [[350,180,.15],[650,400,.15],[900,750,.15],[900,750,.075]]) {
    for(const rate of contractionRates) coupled.push(fullPDE(rate,amplitude,nx,nt));
  }
  function requireCheck(ok,description) { if(!ok) throw Error(description); }
  requireCheck(reduced.filter(row=>row.eps===.01).every(row=>row.relerr<4e-6),"reduced-model derivative");
  requireCheck(reduced.every(row=>row.maxResid<1e-8 && row.minE>-1e-10 && row.maxStopFlow<0),"reduced contact and obstacles");
  requireCheck(Math.abs(finiteResponse(0,4096).baseWall-67.44151539)<3e-8,"source Table I wall");
  requireCheck(Math.abs(finiteResponse(0,4096).assetGain-staticCentral)<3e-8,"static derivative");
  requireCheck(coupled.every(row=>row.minCont>0 && row.maxStop<0 && Math.max(...row.slopes.map(Math.abs))<3e-8),"nonlinear grid contacts and obstacles");
  requireCheck(coupled.filter(row=>row.nx===900).every(row=>Math.abs(row.computedGain/row.predictedGain-1)<.005),"nonlinear finite-amplitude response");
  return { reduced, finiteMaturityQuadrature: exposure, staticCentral, nonlinearFiniteMaturity:coupled };
}

if (require.main === module) console.log(JSON.stringify(runChecks(), null, 2));
module.exports = { finiteResponse, Phi, phi };

