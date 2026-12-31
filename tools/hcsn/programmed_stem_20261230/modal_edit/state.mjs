// Unmodified paired HCSN pen recurrence and memory from modal_digits.
const clamp=x=>Math.min(1,Math.max(0,x))
const decay=Math.exp(-1.5)
function requireShape(ok) {if(!ok) throw new RangeError('invalid digit data')}

// Exact finite horizon of the 27 positive exponential modes, at dt=2.
// Both signs start from zero theta. Only the first eight lags are needed.
function memory() {
  const strip=Math.PI/6,h=2*Math.PI*strip/Math.log1p(8/(Math.cos(strip)*.01))
  const cutoff=Math.log(16*h/(Math.PI*.01*-Math.expm1(-h)))
  const n=Math.ceil(cutoff/h)-1
  const kernel=new Float64Array(8)
  let total=0
  for(let k=-n;k<=n;k++) {
    const x=k*h,e=Math.exp(-Math.abs(x)),w=2*h/Math.PI*e/(1+e*e)
    const gain=-Math.expm1(-2*Math.exp(2*x))
    let v=w*gain
    for(let j=0;j<8;j++) {kernel[j]+=v;v*=1-gain}
    total+=w
  }
  return kernel.map(v=>v/total)
}
const kernel=memory()

function recurrent(u) {
  const out=new Float64Array(192)
  for(let k=0;k<8;k++) {
    for(let sign=1;sign>=-1;sign-=2) {
      let b=.375,a=1
      for(let i=0;i<8;i++) {
        const y=.825-sign*.6*u[8*i+k],r=Math.exp(-y),d=-Math.expm1(-y)
        const call=d*d*(469/2474*(2+r)+2944/11133*(3+2*r+r*r))+640/3711*(y*r**4-d)
        const put=(1+3*y)*Math.exp(-3*y), hit=(.625+.5*y)*r*r
        const rate=.5+hit,eq=.5/rate
        const steady=(3*clamp(call)+9*clamp(put)+4*eq*hit)/16
        const z=2*Math.abs(rate-.75)
        const g=.375*hit*Math.exp(-2*Math.min(rate,.75))*(z ? -Math.expm1(-z)/z : 1)
        b+=(1-decay)*(steady-b)+g*(a-eq)
        a+=-Math.expm1(-2*rate)*(eq-a)
        const p=24*i+k
        out[p]+=sign*4*(b-.375)
        out[p+8]+=sign*2*(.75-a)
      }
    }
    for(let i=7;i>=0;i--) {
      const p=24*i+k
      let m=0
      for(let j=0;j<=i;j++) m+=kernel[j]*out[p-24*j]
      out[p+16]=.75*m
      if(i) out[p]-=decay*out[p-24]
    }
  }
  return out
}
function penFeatures(xy) {
  const u=new Float64Array(64)
  for(let i=0;i<8;i++) {
    const [x,y]=xy[i]
    const a=i ? .5*(x-xy[i-1][0]) : 0
    const b=i ? .5*(y-xy[i-1][1]) : 0
    const q=.7/Math.sqrt(a*a+b*b+.01)
    u.set([x,y,a,b,(x+y)/2,(x-y)/2,q*a,q*b],8*i)
  }
  return recurrent(u)
}

export {penFeatures}
