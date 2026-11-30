import {correlatedPair, gaussLegendre} from './correlated_passage.mjs'

const {abs, acos, atan2, cos, exp, hypot, log, max, min, PI, sin, sqrt}=Math
const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0)
function cdf(x) {
  const h=abs(x)/2
  const integral=gaussLegendre(32).reduce((s,[u,w])=>s+w*exp(-.5*(h*(u+1))**2),0)*h/sqrt(2*PI)
  return .5+Math.sign(x)*integral
}
function independent(a,b) {
  return a.reduce((s,x,i)=>s*(cdf(x+b[i])-exp(-2*x*b[i])*cdf(b[i]-x)),1)
}
// Integrate a Gaussian's polar-angle density after reflecting the driftless
// starting point, then tilting each image separately by the original drift.
function finiteImages(a,b,m) {
  const alpha=PI/m, rho=-cos(alpha), den=sqrt(1-rho*rho)
  // Here the second face is the horizontal axis. This frame is the reflection
  // of the frame used by the spectral calculation.
  const y=[(a[0]-rho*a[1])/den,a[1]], d=[(b[0]-rho*b[1])/den,b[1]]
  const r=hypot(...y), theta=atan2(y[1],y[0])
  let total=0
  for (let j=0;j<m;j++) for (const sign of [1,-1]) {
    const phi=2*j*alpha+sign*theta
    const image=[r*cos(phi),r*sin(phi)], mean=image.map((v,i)=>v+d[i])
    const pref=exp(dot(d,image.map((v,i)=>v-y[i]))-.5*dot(mean,mean))/(2*PI)
    const prob=gaussLegendre(48).reduce((s,[q,w])=>{
      const angle=(1+q)*alpha/2, u=mean[0]*cos(angle)+mean[1]*sin(angle)
      return s+w*(1+sqrt(2*PI)*u*exp(u*u/2)*cdf(u))
    },0)
    total+=sign*pref*prob*alpha/2
  }
  return total
}

function derivative(fun,values,j,step=1e-5) {
  const hi=values.slice(), lo=values.slice()
  hi[j]+=step; lo[j]-=step
  return (fun(hi)-fun(lo))/(2*step)
}
function assertBound(name,value,threshold) {
  if (!Number.isFinite(value) || value>threshold) throw Error(name+' '+value+' > '+threshold)
}
function checkReference() {
  const rows=[]
  for (const m of [0,3,4]) for (const a of [[.15,.7],[.58,.37],[1.1,.8]]) for (const b of [[.3,-.2],[-.15,.4],[.12,.18]]) {
    const rho=m?-cos(PI/m):0, obs=correlatedPair(a,b,rho), x=[...a,...b]
    const ref=y=>m?finiteImages(y.slice(0,2),y.slice(2),m):independent(y.slice(0,2),y.slice(2))
    const err=abs(obs.survival-ref(x))
    const gradErr=obs.survivalGradient.map((v,j)=>abs(v-derivative(ref,x,j)))
    assertBound('survival reference',err,2e-10)
    assertBound('four derivatives',max(...gradErr),9e-9)
    rows.push({rho,a,b,err,gradErr})
  }
  return {valueCases:rows.length,gradientChecks:4*rows.length,maxValueError:max(...rows.map(x=>x.err)),maxGradientError:max(...rows.flatMap(x=>x.gradErr)),rows}
}
function checkPde() {
  const rows=[]
  for (const rho of [-.3,.37,.72,.88]) {
    const a=[.55,.78], b=[.31,-.08], g=correlatedPair(a,b,rho).survivalGradient
    const T=(-dot(a,g.slice(0,2))+dot(b,g.slice(2)))/2
    function hessian(i,j) {return derivative(x=>correlatedPair(x,b,rho).survivalGradient[i],a,j)}
    const diffusion=.5*(hessian(0,0)+hessian(1,1))+rho*hessian(0,1)
    const residual=T-dot(b,g.slice(0,2))-diffusion
    assertBound('backward equation',abs(residual),2e-8)
    rows.push({rho,residual})
  }
  return rows
}

function checkChain() {
  const params=[.12,.22,-.18,.3]
  function comp(v) {
    const inner=correlatedPair([.6+.4*v[0],.41+v[1]],[v[2],.08],.55)
    const outer=correlatedPair([.38+.7*inner.fire,.65],[-.15,.1+v[3]],-.3)
    const scale=.7*outer.fireGradient[0]
    return [outer.fire,[scale*.4*inner.fireGradient[0],scale*inner.fireGradient[1],scale*inner.fireGradient[2],outer.fireGradient[3]]]
  }
  const [fire,g]=comp(params)
  const error=g.map((v,j)=>abs(v-derivative(x=>comp(x)[0],params,j)))
  assertBound('two-layer derivative',max(...error),3e-8)
  return {fire,gradient:g,error}
}

function contact() {
  return [-.5,0,.5,.88].map(rho=>{
    const p=PI/acos(-rho), b=[.32,-.21]
    const S=h=>correlatedPair([h,.7*h],b,rho).survival
    const observed=log(S(2e-4)/S(1e-4))/log(2)
    assertBound('corner exponent',abs(p-observed),3e-4)
    const face=correlatedPair([1e-5,.7],b,rho).survivalGradient[0]
    if (!(face>1e-3)) throw Error('expected positive inward derivative at a single face')
    return {rho,p,observed,firstMarginDerivativeNearSingleFace:face}
  })
}

function generator(seed) {
  // Counter-based mixing; use two independent draws per Box-Muller pair.
  let x=seed>>>0
  return ()=>{
    x=(x+0x6D2B79F5)>>>0
    let y=Math.imul(x^(x>>>15),x|1)
    y^=y+Math.imul(y^(y>>>7),y|61)
    return (((y^(y>>>14))>>>0)+.5)/4294967296
  }
}
function bridge(a,b,rho,seed) {
  const rng=generator(seed), N=100000, K=64, root=sqrt(1-rho*rho), dt=1/K
  let lower=0, upper=0
  for (let p=0; p<N; p++) {
    let x=a[0], y=a[1], lo=1, hi=1
    for (let k=0;k<K && hi>0;k++) {
      const radius=sqrt(-2*log(rng())), theta=2*PI*rng()
      const z=radius*cos(theta), zz=radius*sin(theta)
      const nx=x+b[0]*dt+sqrt(dt)*z, ny=y+b[1]*dt+sqrt(dt)*(rho*z+root*zz)
      if (min(nx,ny)<=0) {lo=0; hi=0; break}
      const h1=exp(-2*x*nx/dt), h2=exp(-2*y*ny/dt)
      lo*=max(0,1-h1-h2); hi*=1-max(h1,h2); x=nx; y=ny
    }
    lower+=lo; upper+=hi
  }
  lower/=N; upper/=N
  const width=sqrt(log(6/.01)/(2*N)), exact=correlatedPair(a,b,rho).survival
  if (exact<lower-width || exact>upper+width) throw Error('bridge bounds exceeded')
  return {a,b,rho,N,K,seed,lower,upper,width,exact}
}

export function verify() {
  return {reference:checkReference(),backwardEquation:checkPde(),twoLayerChain:checkChain(),contact:contact(),bridges:[
    bridge([.49,.77],[.35,-.25],.25,9137),
    bridge([.62,.39],[-.25,.19],.55,9138),
    bridge([.56,.75],[.06,.33],.82,9139)
  ]}
}
if (import.meta.url === new URL(process.argv[1], 'file:').href) console.log(JSON.stringify(verify(),null,2))
