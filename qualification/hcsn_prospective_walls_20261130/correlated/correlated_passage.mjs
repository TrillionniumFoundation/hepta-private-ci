// Correlated first-passage event port on one finite step, Node/ES module.
// Arguments a_i=x_i/(sigma_i*sqrt(T)), b_i=mu_i*sqrt(T)/sigma_i; fixed rho.
const {abs, acos, atan2, cos, exp, hypot, log, max, PI, sin, sqrt} = Math
const L = [676.5203681218851,-1259.1392167224028,771.3234287776531,-176.61502916214059,12.507343278686905,-.13857109526572012,9.9843695780195716e-6,1.5056327351493116e-7]

function logGamma(x) {
  let s = .99999999999980993
  for (let j = 0; j < L.length; j++) s += L[j]/(x+j)
  const t = x + 6.5
  return .5*log(2*PI) + (x-.5)*log(t) - t + log(s)
}

const rules = new Map()
export function gaussLegendre(n) {
  if (rules.has(n)) return rules.get(n)
  const rule = Array(n)
  for (let i=0; i<(n+1)/2; i++) {
    let x=cos(PI*(i+.75)/(n+.5)), dx, dp
    for (let it=0; it<25; it++) {
      let p=1, q=0
      for (let j=1; j<=n; j++) {
        const next=((2*j-1)*x*p-(j-1)*q)/j
        q=p; p=next
      }
      dp=n*(x*p-q)/(x*x-1); dx=p/dp
      if (abs(dx)<3e-16) break
      x-=dx
    }
    const w=2/((1-x*x)*dp*dp)
    rule[i]=[-x,w]; rule[n-1-i]=[x,w]
  }
  rules.set(n,rule)
  return rule
}

// Return e^{-z} I_v(z) and e^{-z} I'_v(z) from the positive series.
function scaledBessel(order,z,lg) {
  let term=exp(order*log(z/2)-lg-z), total=term, slope=order*term
  for (let k=1; k<=350 && term>0; k++) {
    term *= z*z/(4*k*(order+k))
    total+=term; slope+=(order+2*k)*term
    if (term<1e-17*total) break
  }
  return [total,slope/z]
}

function geometry(rho) {
  const alpha=acos(-rho), c=cos(alpha/2), s=sin(alpha/2)
  const u=1/sqrt(2*(1+rho)), v=1/sqrt(2*(1-rho))
  return [alpha,[[c*u-s*v,c*u+s*v],[s*u+c*v,s*u-c*v]]]
}
const mv=(A,x)=>A.map(row=>row[0]*x[0]+row[1]*x[1])
const tv=(A,x)=>[0,1].map(j=>A[0][j]*x[0]+A[1][j]*x[1])

function integral(a,b,rho,n,modeCount) {
  const [alpha,W]=geometry(rho), y=mv(W,a), d=mv(W,b)
  const r=hypot(...y), speed=hypot(...d), cap=r+speed+14
  if (r>6 || speed>3) throw RangeError('Whitened margin must have norm <=6, drift norm <=3')
  const theta=atan2(y[1],y[0]), radial=[y[0]/r,y[1]/r]
  const orders=Array.from({length:modeCount},(_,j)=>(j+1)*PI/alpha)
  const gammas=orders.map(v=>logGamma(v+1))
  const sines=orders.map(v=>sin(v*theta)), cosines=orders.map(v=>v*cos(v*theta))
  const quadrature=gaussLegendre(n)
  const angular=quadrature.map(([x,w])=>{
    const phi=alpha*(1+x)/2
    return [cos(phi),sin(phi),w,orders.map(v=>sin(v*phi))]
  })
  let mass=0, dr=0, dt=0, dbx=0, dby=0
  const tilt=-(d[0]*y[0]+d[1]*y[1])-.5*speed*speed
  for (const [node,weight] of quadrature) {
    const q0=(1+node)/2, s=cap*q0**3, amplitudes=[], derivatives=[], angles=[]
    for (let k=0; k<modeCount; k++) {
      const [v,dv]=scaledBessel(orders[k],s*r,gammas[k])
      amplitudes.push(sines[k]*v)
      derivatives.push(sines[k]*(-r*v+s*dv))
      angles.push(cosines[k]*v)
    }
    const area=1.5*cap*q0*q0*weight*s
    for (const [cx,sy,w,axis] of angular) {
      let f=0, fr=0, ft=0
      for (let k=0;k<modeCount;k++) {
        f+=axis[k]*amplitudes[k]; fr+=axis[k]*derivatives[k]; ft+=axis[k]*angles[k]
      }
      const ex=s*cx, ey=s*sy
      const q=area*w*exp(-.5*(s-r)**2+tilt+d[0]*ex+d[1]*ey)
      mass+=q*f; dr+=q*fr; dt+=q*ft
      dbx+=q*f*(ex-y[0]-d[0]); dby+=q*f*(ey-y[1]-d[1])
    }
  }
  const gradientY=[radial[0]*dr-radial[1]*dt/r-d[0]*mass, radial[1]*dr+radial[0]*dt/r-d[1]*mass]
  return [mass,...tv(W,gradientY),...tv(W,[dbx,dby])]
}

export function correlatedPair(a,b,rho) {
  if (!Array.isArray(a)||!Array.isArray(b)||a.length!==2||b.length!==2||![...a,...b,rho].every(Number.isFinite)||abs(rho)>=1) {
    throw RangeError('Two finite margins, two finite drifts and correlation strictly between -1 and 1 required')
  }
  if (Math.min(...a)<0 || (a[0]===0 && a[1]===0)) {
    return {survival:0,fire:1,survivalGradient:[0,0,0,0],fireGradient:[0,0,0,0]}
  }
  if (Math.min(...a)===0) throw RangeError('Single absorbing face has no two-sided margin derivative')
  const first=integral(a,b,rho,48,32), second=integral(a,b,rho,80,64)
  if (!second.every(Number.isFinite) || second.some((v,i)=>abs(v-first[i])>2e-10)) {
    throw Error('Value or gradient has not converged at the two quadrature orders')
  }
  const [survival,...survivalGradient]=second
  return {survival,fire:1-survival,survivalGradient,fireGradient:survivalGradient.map(v=>-v)}
}
