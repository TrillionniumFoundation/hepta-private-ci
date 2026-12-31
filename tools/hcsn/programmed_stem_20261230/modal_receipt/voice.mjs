import {alphabet,dictionary,packed,phones,receiptHead} from './weights.mjs'

// Browser port of modal_voice/source.py. The two-event source, PCG stream,
// FFT, fixed filter and WAV packing are shared with modal_speech/speech.mjs.
const rate=16000, Q=2**24, win=512, hop=64
const scale=[1000,3000,4000,1000,1000,7000,3000]
const pi=Math.PI
function check(ok) { if(!ok) throw new RangeError('invalid receipt voice') }
function round(x) {
  const a=Math.floor(x)
  return x-a===.5 ? a+(a&1) : Math.round(x)
}
function pop(x) {let n=0;for(;x;x>>>=1)n+=x&1;return n}
// Two-event HCSN boundary. Initial source drive 0 or .8, query drive zero.
function source(x) {
  let b=.5,a=.5
  for (const drive of [x,0]) {
    const y=.825-drive, r=Math.exp(-y), d=-Math.expm1(-y)
    const c=d*d*(469/2474*(2+r)+2944/11133*(3+2*r+r*r)) + 640/3711*(y*r**4-d)
    const p=(1+3*y)*Math.exp(-3*y), h=(.625+.5*y)*r*r
    const rate=.5+h, eq=.5/rate
    const steady=(3*Math.min(1,Math.max(c,0))+9*p+4*eq*h)/16
    const t=.35,z=Math.abs(rate-.75)*t
    const g=.1875*h*t*Math.exp(-Math.min(rate,.75)*t)*(-Math.expm1(-z))/z
    b += -Math.expm1(-.75*t)*(steady-b)+g*(a-eq)
    a += -Math.expm1(-rate*t)*(eq-a)
  }
  return 6*(b-.375)
}

function unpack() {
  const raw=new Uint8Array(49152),w=new DataView(raw.buffer)
  check(packed.length===12288)
  for(let j=0;j<packed.length;j++) {
    const k=alphabet.indexOf(packed[j])
    check(k>=0 && k<dictionary.length)
    w.setUint32(4*j,dictionary[k],true)
  }
  return raw
}
function project(raw) {
  const hit=source(.8),miss=source(0)
  const w=new DataView(raw.buffer,raw.byteOffset,raw.byteLength)
  const scores=Array.from({length:128},()=>new Float64Array(96))
  const gain=Array.from({length:8},(_,k)=>1/(1+128**(2*k-1)))
  for(let m=0;m<12;m++) for(let j=0;j<128;j++) {
    const row=Array.from({length:8},(_,i)=>w.getFloat32(4*((8*m+i)*128+j),true))
    const dc=miss*row.reduce((a,b)=>a+b)
    for(let i=0;i<8;i++) row[i]=(dc+(hit-miss)*row[i])/Math.sqrt(24)
    for(let k=0;k<128;k++) {
      const s=gain[pop(j^k)]
      for(let i=0;i<8;i++) scores[k][12*i+m]+=s*row[i]
    }
  }
  return scores.map(row=>{
    const seq=[]
    for(let i=0;i<8;i++) {
      let word=0
      for(let j=0;j<12;j++) {
        const s=row[12*i+j]
        check(.94<Math.abs(s) && Math.abs(s)<1.06)
        if(s>0) word|=1<<j
      }
      if(!word) continue
      const p=word&63,t=word>>6
      check(i===seq.length && t && p<phones.length)
      seq.push([p,t*5])
    }
    return seq
  })
}

function path(program) {
  const plan=[[0,15],...program,[0,15]]
  const size=plan.reduce((n,x)=>n+x[1],0)
  const q=Array.from({length:7},()=>new Float64Array(size))
  const goals=plan.map(([p])=>phones[p].map((x,i)=>round(x*Q/scale[i])))
  let pos=0,calls=0
  for(let j=0;j<plan.length;j++) {
    const end=pos+plan[j][1]
    for(let k=0;k<7;k++) q[k].fill(goals[j][k],pos,end)
    pos=end
  }
  pos=0
  for(let j=0;j<plan.length-1;j++) {
    pos+=plan[j][1]
    const left=goals[j].slice(),right=goals[j+1].slice()
    const pair=[plan[j][0],plan[j+1][0]]
    const width=pair.includes(0)?11:pair.some(p=>p>=27)?9:
      pair.some(p=>[19,20,21,22,23,24,25,26].includes(p))?20:46
    const k=Math.min(width,plan[j][1]>>1,plan[j+1][1]>>1)
    for(const a of [0,1,2,5,6]) {
      if(!pair[0]) left[a]=right[a]
      if(!pair[1]) right[a]=left[a]
    }
    for(let i=0;i<2*k;i++) {
      const u=(i+.5)/(2*k),w=round(Q*u*u*(3-2*u))
      for(let z=0;z<7;z++) q[z][pos-k+i]=Math.floor((left[z]*(Q-w)+right[z]*w)/Q)
      calls+=7
    }
  }
  for(let z=0;z<7;z++) for(let i=0;i<size;i++) q[z][i]*=scale[z]/Q
  return {q,calls}
}
function interp(a,j) {
  const t=(j-7.5)/16
  if(t<=0) return a[0]
  if(t>=a.length-1) return a[a.length-1]
  const i=Math.floor(t)
  return a[i]+(a[i+1]-a[i])*(t-i)
}
function excitation(q,index,final) {
  const rng=generator(17289+index),n=q[0].length*16
  const voiced=new Float64Array(n),noise=new Float64Array(n)
  let phase=0
  for(let i=0;i<n;i++) {
    const u=i/n,hz=137+10*Math.sin(pi*u)-(final?29:17)*u+
                        3*Math.sin(1.7*index)+1.2*Math.sin(26*i/rate)
    const before=Math.floor(phase)
    phase+=hz/rate
    if(Math.floor(phase)!==before) {
      const frac=(phase%1)*rate/hz
      const strength=Math.sqrt(rate/hz)*(.97+(1.03-.97)*rng.uniform())
      voiced[i]=strength*(1-frac)
      voiced[i-1]=strength*frac
    }
  }
  for(let i=0;i<n;i++) voiced[i]+=.035*rng.normal()
  for(let i=0;i<n;i++) noise[i]=rng.normal()
  return {voiced,noise}
}

// A deterministic PCG64 stream and 256 equal-area Gaussian layers.
// Used only as the synthetic air flow. Each phrase starts with a new seed.
function generator(seed) {
  const mix=(a,b)=>{
    const z=(Math.imul(0xca01f9dd,a)-Math.imul(0x4973f715,b))>>>0
    return (z^(z>>>16))>>>0
  }
  let h=0x43b0d7e5
  function fold(v,m) {
    v^=h
    h=Math.imul(h,m)
    v=Math.imul(v,h)
    return (v^(v>>>16))>>>0
  }
  const pool=Uint32Array.from([seed,0,0,0],x=>fold(x,0x931e8875))
  for(let i=0;i<4;i++) for(let j=0;j<4;j++) if(i!==j)
    pool[j]=mix(pool[j],fold(pool[i],0x931e8875))
  h=0x8b51f9dd
  const a=Array.from({length:8},(_,k)=>BigInt(fold(pool[k&3],0x58f38ded)))
  const pair=i=>(a[i+1]<<32n)|a[i]
  const quad=i=>(pair(i)<<64n)|pair(i+2)
  const mask=(1n<<128n)-1n, lo=(1n<<64n)-1n
  const mult=47026247687942121848144207491837523525n
  const inc=((quad(4)<<1n)|1n)&mask
  let state=((quad(0)+inc)*mult+inc)&mask
  function uint64() {
    state=(state*mult+inc)&mask
    const z=((state>>64n)^state)&lo, r=state>>122n
    return ((z>>r)|(z<<(64n-r)))&lo
  }
  const uniform=()=>Number(uint64()>>11n)/9007199254740992
  const edge=3.654152885361009
  const area=.004928673233974655
  const x=new Float64Array(256), density=new Float64Array(256)
  const limit=new Float64Array(256),scale=2**52
  density[0]=1
  x[255]=edge
  density[255]=Math.exp(-edge*edge/2)
  x[0]=area/density[255]
  limit[0]=Math.floor(edge/x[0]*scale)
  for(let i=254;i>=1;i--) {
    density[i]=area/x[i+1]+density[i+1]
    x[i]=Math.sqrt(-2*Math.log(density[i]))
    limit[i+1]=Math.floor(x[i]/x[i+1]*scale)
  }
  function normal() {
    for(;;) {
      const u=uint64(),i=Number(u&255n)
      const v=Number((u>>9n)&0xfffffffffffffn)
      const y=((u&256n)?-v:v)*x[i]/scale
      if(v<limit[i]) return y
      if(i===0) {
        for(;;) {
          const a=-Math.log1p(-uniform())/edge,b=-Math.log1p(-uniform())
          if(2*b>a*a) return (v&256) ? -edge-a : edge+a
        }
      }
      if(density[i]+uniform()*(density[i-1]-density[i])<Math.exp(-.5*y*y)) return y
    }
  }
  return {uniform,normal}
}

// Same 512-sample square-root Hann window, 64-sample overlap step,
// three moving and two fixed resonances. All work buffers are per utterance.
const half=win/2,bins=half+1
const rev=Uint16Array.from({length:win},(_,i)=>{
  let x=0
  for(let k=0;k<9;k++) x=2*x+((i>>k)&1)
  return x
})
const zr=Float64Array.from({length:win},(_,i)=>Math.cos(2*pi*i/win))
const zi=Float64Array.from({length:win},(_,i)=>-Math.sin(2*pi*i/win))
const windowFn=Float64Array.from({length:win},(_,i)=>Math.sqrt(.5-.5*Math.cos(2*pi*i/(win-1))))
const radii=[85,115,155,235,340].map(h=>Math.exp(-pi*h/rate))
function fft(real,imag,inverse) {
  for(let j=0;j<win;j++) if(j<rev[j]) {
    const k=rev[j],u=real[j],v=imag[j]
    real[j]=real[k];imag[j]=imag[k];real[k]=u;imag[k]=v
  }
  for(let m=1;m<win;m*=2) {
    const step=win/(2*m)
    for(let a=0;a<win;a+=2*m) for(let k=0;k<m;k++) {
      const i=a+k,j=i+m,l=k*step
      const u=zr[l],v=inverse?-zi[l]:zi[l]
      const x=u*real[j]-v*imag[j],y=u*imag[j]+v*real[j]
      real[j]=real[i]-x;imag[j]=imag[i]-y
      real[i]+=x;imag[i]+=y
    }
  }
}
function divide(hr,hi,a,b) {
  for(let i=0;i<bins;i++) {
    const x=1-a*zr[i]+b*(zr[i]*zr[i]-zi[i]*zi[i])
    const y=-a*zi[i]+2*b*zr[i]*zi[i]
    const d=x*x+y*y,u=hr[i],v=hi[i]
    hr[i]=(u*x+v*y)/d;hi[i]=(v*x-u*y)/d
  }
}
function resonator(hr,hi,j,f) {
  const r=radii[j]
  divide(hr,hi,2*r*Math.cos(2*pi*f/rate),r*r)
}
function fixed() {
  const r=new Float64Array(bins),i=new Float64Array(bins)
  for(let k=1;k<bins;k++) {
    const x=zr[k],y=zi[k]
    r[k]=(1-.995*x)*(1-.56*x)-.995*.56*y*y
    i[k]=-(1-.995*x)*.56*y-(1-.56*x)*.995*y
  }
  divide(r,i,2*.945,.945**2)
  resonator(r,i,3,3650);resonator(r,i,4,4680)
  return [r,i]
}
const base=fixed()
function synth(program,index,final) {
  const {q,calls}=path(program)
  const {voiced,noise}=excitation(q,index,final)
  const size=voiced.length
  const hr=new Float64Array(bins),hi=new Float64Array(bins)
  const real=new Float64Array(win),imag=new Float64Array(win)
  const voice=new Float64Array(size),breath=new Float64Array(size)
  function filter(input,output,t) {
    let sum=0
    for(let i=0;i<bins;i++) sum+=hr[i]*hr[i]+hi[i]*hi[i]
    const norm=1/Math.max(1e-9,Math.sqrt(sum/bins))
    const start=Math.max(0,half-t),end=Math.min(win,size+half-t)
    real.fill(0);imag.fill(0)
    for(let i=start;i<end;i++) real[i]=input[t+i-half]*windowFn[i]
    fft(real,imag,false)
    for(let i=0;i<bins;i++) {
      const u=real[i],v=imag[i]
      real[i]=(u*hr[i]-v*hi[i])*norm
      imag[i]=(u*hi[i]+v*hr[i])*norm
    }
    imag[0]=0;imag[half]=0
    for(let i=1;i<half;i++) {real[win-i]=real[i];imag[win-i]=-imag[i]}
    fft(real,imag,true)
    for(let i=start;i<end;i++) output[t+i-half]+=real[i]*windowFn[i]/win
  }
  for(let t=0;t<=size;t+=hop) {
    const j=Math.min(q[0].length-1,t/16)
    hr.set(base[0]);hi.set(base[1])
    for(let i=0;i<3;i++) resonator(hr,hi,i,q[i][j])
    for(let i=0;i<bins;i++) {
      const gain=Math.max(hr[i]*hr[i]+hi[i]*hi[i],1e-16)**(-.12)
      hr[i]*=gain;hi[i]*=gain
    }
    filter(voiced,voice,t)
    hi.fill(0);hr[0]=0
    for(let i=1;i<bins;i++) {
      const d=(i*rate/win-q[5][j])/q[6][j]
      hr[i]=Math.exp(-.5*d*d)
    }
    filter(noise,breath,t)
  }
  let peak=0
  for(let i=0;i<size;i++) {
    const fade=Math.sin(.5*pi*Math.min(1,i/160,(size-1-i)/160))**2
    voice[i]=(voice[i]*interp(q[3],i)+breath[i]*interp(q[4],i))*.001*2*hop/(win-1)*fade
    peak=Math.max(peak,Math.abs(voice[i]))
  }
  check(Number.isFinite(peak) && peak>.001 && calls>0)
  return {pcm:Int16Array.from(voice,x=>round(26500*x/peak)),calls}
}

function wave(pcm) {
  const wav=new Uint8Array(44+2*pcm.length)
  const w=new DataView(wav.buffer)
  function ascii(k,s){for(let i=0;i<s.length;i++)w.setUint8(k+i,s.charCodeAt(i))}
  ascii(0,'RIFF');w.setUint32(4,wav.length-8,true);ascii(8,'WAVEfmt ')
  w.setUint32(16,16,true);w.setUint16(20,1,true);w.setUint16(22,1,true)
  w.setUint32(24,rate,true);w.setUint32(28,2*rate,true)
  w.setUint16(32,2,true);w.setUint16(34,16,true);ascii(36,'data')
  w.setUint32(40,wav.length-44,true)
  for(let j=0;j<pcm.length;j++) w.setInt16(44+2*j,pcm[j],true)
  return wav
}
function reader(weights) {
  const plans=project(weights)
  return function speak(text) {
    check(typeof text==='string' && text.length>=1 && text.length<=24 && /^[0-9@.+~=!%]+$/.test(text))
    const cues=[],blocks=[]
    let length=0,calls=0
    for(const [i,c] of Array.from(text).entries()) {
      const unit=synth(plans[c.charCodeAt(0)],i,i===text.length-1)
      const start=length+(i?1920:0)
      length=start+unit.pcm.length
      cues.push({token:c,start,end:length})
      blocks.push(unit.pcm)
      calls+=unit.calls
    }
    const pcm=new Int16Array(length)
    blocks.forEach((v,i)=>pcm.set(v,cues[i].start))
    return {sampleRate:rate,cues,pcm,wav:wave(pcm),calls}
  }
}
export async function openVoice() {
  const w=unpack(),subtle=globalThis.crypto?.subtle
  if(subtle) {
    const hash=new Uint8Array(await subtle.digest('SHA-256',w))
    check(Array.from(hash,b=>b.toString(16).padStart(2,'0')).join('')===receiptHead)
  }
  return Object.freeze({speak:reader(w),verified:!!subtle})
}

// Diagnostic intervention on an isolated copy of the voice weights.
export function pointIntervention() {
  const w=unpack(),child=w.slice()
  let changed=0
  for(let i=0;i<96;i++) {
    const x=4*(128*i+46),y=4*(128*i+43)
    const replacement=w.subarray(y,y+4)
    changed+=Number(replacement.some((z,k)=>z!==w[x+k]))
    child.set(replacement,x)
  }
  const a=reader(w),b=reader(child)
  const old=a('1.05'),after=b('1.05'),target=a('1+05')
  check(after.wav.length===target.wav.length && after.wav.every((x,i)=>x===target.wav[i]))
  check(old.wav.length!==after.wav.length || !old.wav.every((x,i)=>x===after.wav[i]))
  return {changed,readAsPlus:true}
}
