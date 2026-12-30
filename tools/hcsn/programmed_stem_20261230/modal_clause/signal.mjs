// Acoustic tag guard. No text, HCSN weights, speech dictionary or reference
// waveform enter this code. It tests syllable shape, not lexical identity.
function check(ok) { if(!ok) throw new Error('malformed speech frame') }
export function pcm(raw) {
  check(raw instanceof Uint8Array && raw.length>=44+320 && raw.length<=160000)
  const v=new DataView(raw.buffer,raw.byteOffset,raw.byteLength)
  const id=i=>String.fromCharCode(...raw.subarray(i,i+4))
  const u=i=>v.getUint32(i,true), w=i=>v.getUint16(i,true)
  check(id(0)==='RIFF' && u(4)===raw.length-8 && id(8)==='WAVE' && id(12)==='fmt ' &&
        u(16)===16 && w(20)===1 && w(22)===1 && u(24)===16000 && u(28)===32000 &&
        w(32)===2 && w(34)===16 && id(36)==='data' && u(40)===raw.length-44 && !(raw.length&1))
  return Int16Array.from({length:(raw.length-44)/2},(_,j)=>v.getInt16(44+2*j,true))
}
export function combine(packet) {
  const waves=[packet.first,packet.body,packet.last]
  for(const x of waves) pcm(x)
  const n=waves.reduce((s,x)=>s+x.length-44,44)
  const y=new Uint8Array(n)
  y.set(waves[0])
  let pos=waves[0].length
  for(const x of waves.slice(1)) {y.set(x.subarray(44),pos);pos+=x.length-44}
  const v=new DataView(y.buffer)
  v.setUint32(4,n-8,true);v.setUint32(40,n-44,true)
  return y
}
function periodicity(x,a,b,p) {
  let top=0
  for(let lag=p.lagSamples[0];lag<=p.lagSamples[1];lag++) {
    let xy=0,xx=0,yy=0
    for(let i=a+lag;i<b;i++) {
      const u=x[i],v=x[i-lag]
      xx+=u*u;yy+=v*v;xy+=u*v
    }
    top=Math.max(top,xy/Math.sqrt(Math.max(1,xx*yy)))
  }
  return top
}
function power(samples,range) {
  let total=0
  for(let hz=range[0];hz<=range[1];hz+=25) {
    let a=0,b=0
    const g=2*Math.cos(2*Math.PI*hz/16000)
    for(let i=0;i<samples.length;i++) {
      const c=samples[i]+g*a-b
      b=a;a=c
    }
    total+=a*a+b*b-g*a*b
  }
  return total
}
const inside=(x,[a,b])=>x>=a && x<=b
export function detect(wav,p) {
  if(wav==null) return false
  const x=pcm(wav),block=p.blockSamples
  const rms=[]
  let top=0
  for(let t=0;t+block<=x.length;t+=block) {
    let sum=0
    for(let i=0;i<block;i++) sum+=x[t+i]**2
    rms.push(Math.sqrt(sum/block));top=Math.max(top,rms[rms.length-1])
  }
  if(top<1) return false
  const groups=[]
  for(let j=0;j<rms.length;j++) if(rms[j]>=top*p.activeRmsRatio) {
    const prev=groups[groups.length-1]
    if(prev && j-prev.end<=p.mergeOffBlocks) prev.end=j+1
    else groups.push({start:j,end:j+1})
  }
  const spans=groups.filter(x=>x.end-x.start>=p.minGroup)
  if(spans.length!==2) return false
  const [x1,x2]=spans
  if(!inside(10*(x1.end-x1.start),p.firstMs) || !inside(10*(x2.end-x2.start),p.secondMs) ||
     !inside(10*(x2.start-x1.end),p.gapMs)) return false
  const [a,b]=p.vowelWindowMs.map(ms=>block*x2.end-16*ms)
  if(a<0 || periodicity(x,a,b,p)<p.correlationMin) return false
  const tail=Float64Array.from({length:b-a},(_,k)=>x[a+k]*(.5-.5*Math.cos(2*Math.PI*k/(b-a-1))))
  return power(tail,p.brightHz)>p.minBrightOverLow*power(tail,p.lowHz)
}
