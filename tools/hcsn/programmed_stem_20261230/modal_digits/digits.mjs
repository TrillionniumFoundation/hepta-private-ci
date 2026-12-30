// Single handwritten digits. No DOM, network, persistence or learning.
// Literal geometry from pen_cell.py, in the original y-up authoring grid.
const paths=[["59 29 07 03 20 60 92 96 79 49","49 18 05 12 40 72 95 89 39"],["06 49 50","04 69 40","05 99 10","05 59 40 00 90","99 00","09 90","00 99 90","00 79 40","02 89 30","04 99 60"],["07 29 79 97 85 00 90","06 29 78 85 52 10 01 23 80 91","08 39 88 74 10 90","06 39 79 97 64 00 91","04 19 69 97 83 00 90","06 29 69 86 52 00 21 40 90","07 39 88 84 00 90","06 39 98 75 02 00 22 90","06 19 59 76 00 21 91"],["08 39 79 97 55 85 93 70 30 02","09 99 45 85 93 70 10 02","08 59 97 35 94 81 40 02"],["59 03 93 73 79 70","39 04 94 74 79 70","69 03 93 53 70","79 03 93 73 70","39 03 93 73 69 70","49 02 92 68 50","29 04 94 80","69 04 94 89 70","39 05 95 79 70","09 03 93 75 79 80","59 04 94 69 20"],["99 19 05 45 84 92 60 20 01","19 05 55 94 91 50 00 19 99","99 09 05 74 93 70 00","99 29 05 55 84 91 40 01","99 18 15 65 94 61 00","29 06 65 93 71 30 02 19 99"],["89 48 16 03 20 60 92 85 35 03","79 37 15 01 30 82 94 65 24 02","99 37 03 20 80 94 45 13"],["08 19 99 52 40","07 09 99 20","09 99 30 24 84","08 99 30 44 84 24","09 99 00","06 09 99 10","09 99 30 13 74","09 99 20 44 14 94","07 99 50 34 94"],["49 18 16 84 92 70 30 02 15 87 79 49","55 88 69 29 07 34 81 50 10 02 55","49 87 56 02 20 70 92 14 07 39","49 08 16 84 81 40 02 14 98 49"],["95 78 39 17 04 35 88 80","89 49 17 04 34 88 70","88 49 07 05 25 99 70 10","99 49 07 24 74 99 70","79 49 07 04 44 86 89 70","99 19 06 14 54 98 90","89 49 16 24 64 98 90","88 38 06 04 54 99 91 60","98 69 26 35 75 99 00","98 49 07 15 65 98 40","69 08 04 54 98 94 81 40 01","59 08 05 44 96 89 60","89 49 05 15 55 99 00","09 06 44 95 99 90","09 05 64 99 90","19 05 45 88 79 90","98 69 18 04 34 76 89 90 60","99 77 35 06 18 69 98 90","79 18 07 14 44 98 82 50","88 74 24 05 18 69 97 90","89 54 04 18 49 97 92 70","99 75 14 06 39 89 96 70","99 54 04 08 49 98 60","99 44 04 18 69 97 82 60 20"]]
const clamp=x=>Math.min(1,Math.max(0,x))
const copies=810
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
function opticFeatures(image) {
  let mean=0
  for(const v of image) mean+=v
  mean/=64
  const x=new Float64Array(64),y=new Float64Array(64)
  for(let i=0;i<64;i++) x[i]=y[8*(i%8)+(i>>3)]=(image[i]-mean)/16
  const a=recurrent(x),b=recurrent(y),out=new Float64Array(384)
  let ss=0
  for(let i=0;i<8;i++) for(let k=0;k<24;k++) {
    const j=24*i+k
    out[48*i+k]=a[j];out[48*i+24+k]=b[j]
    ss+=a[j]*a[j]+b[j]*b[j]
  }
  if(!(ss>1e-24)) return null
  const norm=Math.sqrt(ss)
  for(let i=0;i<384;i++) out[i]/=norm
  return out
}

function sample(path,power=1) {
  const arc=[0]
  for(let j=1;j<path.length;j++) {
    const a=path[j-1],b=path[j]
    arc.push(arc[j-1]+Math.hypot(b[0]-a[0],b[1]-a[1]))
  }
  const size=arc[arc.length-1]
  requireShape(size>0)
  let j=1
  return Array.from({length:8},(_,i)=>{
    const t=size*(i/7)**power
    while(j<arc.length-1 && (t>arc[j] || arc[j]===arc[j-1])) j++
    const d=arc[j]-arc[j-1],w=d?(t-arc[j-1])/d:0
    const a=path[j-1],b=path[j]
    return [a[0]+w*(b[0]-a[0]),a[1]+w*(b[1]-a[1])]
  })
}
function normalize(path) {
  const x=path.map(p=>p[0]),y=path.map(p=>p[1])
  const left=Math.min(...x),bottom=Math.min(...y)
  const w=Math.max(...x)-left,h=Math.max(...y)-bottom
  requireShape(w>1e-9 && h>1e-9)
  return path.map(([a,b])=>[Math.max(-1,Math.min(1,2*(a-left)/w-1)),
                            Math.max(-1,Math.min(1,2*(b-bottom)/h-1))])
}
function *templates() {
  for(let digit=0;digit<10;digit++) for(const path of paths[digit]) {
    const pts=path.split(' ').map(v=>[Number(v[0]),Number(v[1])])
    let variants=[pts]
    if(digit===0 || digit===8) {
      variants=[]
      const size=pts.length-1
      for(let i=0;i<size;i+=2) {
        const v=Array.from({length:size+1},(_,j)=>pts[(j+size-i)%size])
        variants.push(v)
      }
      variants=variants.concat(variants.map(v=>v.slice().reverse()))
    }
    for(const v of variants) for(const skew of [-.23,0,.23]) {
      const u=v.map(([x,y])=>[x+skew*y,y])
      for(const speed of [.83,1.15]) yield [digit,normalize(sample(u,speed))]
    }
  }
}
function raster(strokes) {
  // Quarter-pixel subsamples, circular pen radius .675. Disconnected strokes
  // have no inter-stroke segments in this view.
  const mask=new Uint8Array(1024)
  for(const path of strokes) for(let i=0;i<path.length;i++) {
    const [x,y]=path[i],[bx,by]=path[Math.max(0,i-1)]
    const vx=bx-x,vy=by-y,inv=1/Math.max(vx*vx+vy*vy,1e-13)
    const x0=Math.max(0,Math.floor((Math.min(x,bx)+4-.675)*4))
    const x1=Math.min(31,Math.ceil((Math.max(x,bx)+4+.675)*4))
    const y0=Math.max(0,Math.floor((Math.min(y,by)+4-.675)*4))
    const y1=Math.min(31,Math.ceil((Math.max(y,by)+4+.675)*4))
    for(let j=y0;j<=y1;j++) for(let k=x0;k<=x1;k++) {
      const dx=(k+.5)/4-4-x,dy=(j+.5)/4-4-y
      const t=clamp((dx*vx+dy*vy)*inv)
      if((dx-vx*t)**2+(dy-vy*t)**2<=.675**2) mask[j*32+k]=1
    }
  }
  const a=new Uint8Array(64)
  for(let j=0;j<32;j++) for(let k=0;k<32;k++) a[8*(j>>2)+(k>>2)]+=mask[j*32+k]
  return a
}
function weights() {
  const pen=new Float64Array(copies*192),bias=new Float64Array(copies)
  const labels=new Uint8Array(copies),optic=new Float64Array(copies*2*384)
  let index=0
  for(const [digit,v] of templates()) {
    const h=penFeatures(v)
    let b=0
    for(let k=0;k<h.length;k++) {
      pen[index*192+k]=2*h[k]
      b-=h[k]*h[k]
    }
    labels[index]=digit
    bias[index]=b
    // Original literal_clock_seed geometry before the mark-to-state map.
    const mx=v.reduce((s,t)=>s+t[0],0)/8,my=v.reduce((s,t)=>s+t[1],0)/8
    for(let s=0;s<2;s++) {
      const width=(digit===1?[1.1,2.8]:[3,4.6])[s]
      const points=v.map(([x,y])=>[(x-mx)*width*.5,(y-my)*-3.3])
      const h=opticFeatures(raster([points]))
      requireShape(h)
      optic.set(h,(2*index+s)*384)
    }
    index++
  }
  requireShape(index===copies)
  return {pen,bias,labels,optic}
}
function logits(feature,w,labels,bias=null) {
  const n=feature.length,step=bias?1:2
  const score=new Float64Array(10).fill(-Infinity)
  for(let i=0;i<labels.length*step;i++) {
    let z=bias?bias[i]:0
    const digit=labels[Math.floor(i/step)]
    for(let j=0;j<n;j++) z+=feature[j]*w[n*i+j]
    if(z>score[digit]) score[digit]=z
  }
  return score
}
function top(scores) {
  let a=-Infinity,b=-Infinity,digit=null
  for(let i=0;i<10;i++) {
    const x=scores[i]
    if(x>a) {b=a;a=x;digit=i}
    else if(x>b) b=x
  }
  return {digit:a>b?digit:null,margin:a-b,score:a}
}

// Browser input adapters. Positions are pixels or other common linear units,
// origin unrestricted, positive y down. No recent handwriting is retained.
function adapt(strokes) {
  if(!Array.isArray(strokes) || !strokes.length || strokes.length>8) return 'invalid'
  const clean=[]
  let total=0,x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity
  for(const stroke of strokes) {
    if(!Array.isArray(stroke) || !stroke.length || (total+=stroke.length)>4096) return 'invalid'
    const path=[]
    for(const p of stroke) {
      if(!Array.isArray(p) || p.length!==2) return 'invalid'
      const [x,y]=p
      if(!Number.isFinite(x) || !Number.isFinite(y) || Math.max(Math.abs(x),Math.abs(y))>1e7)
        return 'invalid'
      x0=Math.min(x,x0);x1=Math.max(x,x1);y0=Math.min(y,y0);y1=Math.max(y,y1)
      const last=path[path.length-1]
      if(!last || x!==last[0] || y!==last[1]) path.push([x,y])
    }
    clean.push(path)
  }
  const width=x1-x0,height=y1-y0
  if(height<1e-6 || width>1.65*height) return 'shape'
  let length=0,mx=0,my=0
  for(const s of clean) for(let i=1;i<s.length;i++) {
    const a=s[i-1],b=s[i],v=Math.hypot(a[0]-b[0],a[1]-b[1])
    length+=v
    mx+=.5*(a[0]+b[0])*v
    my+=.5*(a[1]+b[1])*v
  }
  if(length<.75*height || length>7.5*height) return 'shape'
  mx/=length;my/=length
  const path=clean.flat().map(([x,y])=>[(x-x0)/height,(y1-y)/height])
  const v=sample(path)
  // A vertical '1' has no horizontal span. A small amount of pointer
  // jitter should not be expanded to the whole square.
  if(width<.09*height) for(let i=0;i<8;i++) v[i][0]=i/7
  let xy
  try {xy=normalize(v)} catch {return 'shape'}
  const sy=6.6/height,sx=Math.min(sy,4.6/Math.max(width,1e-10))
  const draw=clean.map(s=>s.map(([x,y])=>[(x-mx)*sx,(y-my)*sy]))
  return {xy,image:raster(draw)}
}

function pair(a,b) {
  const answer={status:'unknown',digit:null,reason:'disagree',
    pen:a.digit,optic:b.digit,penMargin:a.margin,opticMargin:b.margin,
    authority:'DENY_ALL',external_actions:0}
  if(a.digit!==null && a.digit===b.digit) {
    if(b.score<.55 || a.distance>80 || a.margin<.1 || b.margin<.002) answer.reason='weak'
    else {answer.status='hypothesis';answer.digit=a.digit;answer.reason='match'}
  }
  return answer
}

export async function openDigits() {
  const model=weights()
  function pen8(xy) {
    requireShape(Array.isArray(xy) && xy.length===8 &&
      xy.every(p=>Array.isArray(p) && p.length===2 && p.every(v=>Number.isFinite(v) && Math.abs(v)<=1)))
    const z=penFeatures(xy),q=top(logits(z,model.pen,model.labels,model.bias))
    q.distance=Math.max(0,z.reduce((s,x)=>s+x*x,0)-q.score)
    return q
  }
  function optic8(image) {
    requireShape((Array.isArray(image) || image instanceof Uint8Array) && image.length===64)
    for(const v of image) requireShape(Number.isFinite(v) && v>=0 && v<=16)
    const z=opticFeatures(image)
    return z ? top(logits(z,model.optic,model.labels)) : {digit:null,score:0,margin:0}
  }
  function read(strokes) {
    const x=adapt(strokes)
    if(typeof x==='string') return {status:'unknown',reason:x,digit:null,pen:null,optic:null,
      penMargin:null,opticMargin:null,authority:'DENY_ALL',external_actions:0}
    return pair(pen8(x.xy),optic8(x.image))
  }
  return Object.freeze({read,pen8,optic8})
}

// Optional offline check against the original direct readout.
export function compareWeights(w,b,labels) {
  const m=weights()
  function delta(x,y) {
    requireShape(x.length===y.length)
    let d=0
    for(let i=0;i<x.length;i++) d=Math.max(d,Math.abs(x[i]-y[i]))
    return d
  }
  const dw=delta(m.pen,w),db=delta(m.bias,b)
  requireShape(dw<1e-11 && db<1e-11 && delta(m.labels,labels)===0)
  return {rows:copies,width:192,maxCoefficientError:dw,maxBiasError:db}
}
