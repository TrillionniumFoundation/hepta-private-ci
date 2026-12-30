"use strict"
// Independent in-memory PCM datagrams. No recording, playback or authorization.
const FS=16000,S=896,P=1600,W=320,MAXVENUE=48
const F=Array.from({length:32},(_,j)=>800+50*j)
const PAIRS=[]
for(let i=0;i<4;i++)for(let j=i+1;j<5;j++)PAIRS.push([i,j])
const R=2*Math.PI/FS
function need(ok){if(!ok)throw Error("invalid receipt")}
function nat(x,n){return Number.isInteger(x)&&x>=1&&x<=n}
function keys(x,k){
  need(x&&Object.getPrototypeOf(x)===Object.prototype&&
    Object.keys(x).sort().join(" ")===k)
}
function utf(s){
  need(typeof s==="string"&&s===s.normalize("NFC")&&s===s.trim()&&
    /^[ -~\u3400-\u9fff]+$/.test(s))
  const bytes=encodeURIComponent(s).match(/%[0-9A-F]{2}|./g).map(x=>
    x.length===1?x.charCodeAt(0):parseInt(x.slice(1),16))
  need(nat(bytes.length,MAXVENUE))
  return bytes
}
const pad=n=>String(n).padStart(2,"0")
function projection(d){
  keys(d,"date domain epoch nights people rooms scope session time tx venue")
  need(d.scope==="draft_only"&&nat(d.epoch,65535)&&nat(d.session,65535))
  need(typeof d.tx==="string"&&/^D[0-9]{3}$/.test(d.tx))
  need(typeof d.date==="string"&&/^[0-9]{2}-[0-9]{2}$/.test(d.date))
  const [a,b]=d.date.split("-").map(Number)
  need(nat(a,12)&&nat(b,[31,28,31,30,31,30,31,31,30,31,30,31][a-1]))
  need(nat(d.people,99))
  if(d.domain==="restaurant"){
    need(typeof d.time==="string"&&/^([01]\d|2[0-3]):[0-5]\d$/.test(d.time)&&
      d.rooms===null&&d.nights===null)
  }else need(d.domain==="hotel"&&d.time===null&&nat(d.rooms,99)&&nat(d.nights,99))
  utf(d.venue)
  const number=v=>v===null?"000":"1"+pad(v)
  return d.tx.slice(1)+pad(a)+pad(b)+(d.time===null?"00000":"1"+d.time.replace(":",""))+
    number(d.people)+number(d.rooms)+number(d.nights)
}
function code(digits){
  need(/^\d{21}$/.test(digits))
  const q=Array.from(digits,Number)
  q.push(q.reduce((a,b)=>a+b,0)%10)
  return q.map(x=>[0,1,2,3,4].map(j=>PAIRS[x].includes(j)?"4":"1").join("")).join("")
}
function uncoded(s){
  need(/^[14]{110}$/.test(s))
  let q=""
  for(let i=0;i<110;i+=5){
    const w=s.slice(i,i+5)
    const k=PAIRS.findIndex(([a,b])=>w[a]==="4"&&w[b]==="4"&&w.split("4").length===3)
    need(k>=0)
    q+=String(k)
  }
  need(code(q.slice(0,21))===s)
  return q.slice(0,21)
}
function crc(bytes){
  let c=65535
  for(let x of bytes){
    c^=x<<8
    for(let i=0;i<8;i++)c=((c<<1)^((c&32768)?0x1021:0))&65535
  }
  return c
}
function pack(d,phase){
  const text=projection(d),w=code(text),v=utf(d.venue)
  need(phase===1||phase===2)
  const x=[214,phase,d.session>>8,d.session&255,d.epoch>>8,d.epoch&255,
    d.domain==="hotel"?2:1,v.length,...Array(14).fill(0)]
  for(let i=0;i<w.length;i++)if(w[i]==="4")x[8+(i>>3)]|=1<<(7-i%8)
  x.push(...v)
  const c=crc(x)
  return [...x,c>>8,c&255]
}
function unpack(x){
  need(x[0]===214&&x.length===24+x[7]&&!(x[21]&3)&&
    crc(x.slice(0,-2))===256*x.at(-2)+x.at(-1))
  const venue=decodeURIComponent(x.slice(22,-2).map(t=>"%"+t.toString(16).padStart(2,"0")).join(""))
  const w=Array.from({length:110},(_,i)=>x[8+(i>>3)]&(1<<(7-i%8))?"4":"1").join("")
  const a=uncoded(w),count=i=>a[i]==="0"?null:Number(a.slice(i+1,i+3))
  const d={tx:"D"+a.slice(0,3),session:x[2]*256+x[3],epoch:x[4]*256+x[5],
    scope:"draft_only",domain:x[6]===2?"hotel":"restaurant",venue,
    date:a.slice(3,5)+"-"+a.slice(5,7),time:a[7]==="0"?null:a.slice(8,10)+":"+a.slice(10,12),
    people:count(12),rooms:count(15),nights:count(18)}
  need(pack(d,x[1]).join()===x.join())
  return {draft:d,phase:x[1],word:w}
}
function same(a,b){
  try{return pack(a,1).join()===pack(b,1).join()}catch{return false}
}
const table=new Map()
function tone(lo,hi,n){
  const key=lo+":"+(hi||0)
  if(!table.has(key)){
    const a=new Int16Array(n)
    for(let j=0;j<n;j++){
      const g=Math.min(1,j/32,(n-1-j)/32)
      a[j]=Math.round(g*(hi?6000*(Math.sin(R*lo*j)+Math.sin(R*hi*j)):12000*Math.sin(R*lo*j)))
    }
    table.set(key,a)
  }
  return table.get(key)
}
function waveform(x){
  const pcm=new Int16Array(2*P+x.length*S)
  pcm.set(tone(900,0,P));pcm.set(tone(2300,0,P),P)
  for(let i=0;i<x.length;i++)pcm.set(tone(F[x[i]>>4],F[16+(x[i]&15)],S),2*P+i*S)
  return pcm
}
function emit(d,phase=1){
  try{return waveform(pack(d,phase))}catch{return null}
}
function line(x,hz,scale){
  const h=2*Math.cos(R*hz*scale)
  let a=0,b=0
  for(let i=0;i<x.length;i++){
    const u=x[i]+h*a-b
    b=a;a=u
  }
  return Math.sqrt(Math.max(0,a*a+b*b-h*a*b))
}
function pilot(x,a,b,hz,variable){
  const w=new Float64Array(b-a)
  let energy=0,norm=0
  for(let i=0;i<w.length;i++){
    const p=.5-.5*Math.cos(2*Math.PI*i/(w.length-1))
    norm+=p;energy+=p*x[a+i]**2;w[i]=p*x[a+i]
  }
  let at=1,best=0
  if(variable){
    for(let i=-44;i<=44;i++){
      const r=1+i/400,s=line(w,hz,r)
      if(s>best){at=r;best=s}
    }
    let left=at-.003,right=at+.003
    for(let j=0;j<18;j++){
      const l=(left*2+right)/3,r=(left+right*2)/3
      if(line(w,hz,l)>line(w,hz,r))right=r
      else left=l
    }
    at=(left+right)/2
  }
  const amp=2*line(w,hz,at)/norm
  need(amp>=320&&amp>=.74*Math.sqrt(2*energy/norm))
  return {rate:at,amp}
}
function interpolate(x,t){
  const i=Math.floor(t)
  need(i>=0&&i+1<x.length)
  return x[i]+(t-i)*(x[i+1]-x[i])
}
function receive(x,mode="full"){
  try{
    need(x instanceof Int16Array&&x.length>22000&&x.length<78000)
    need(["fixed","clock","pilot","full"].includes(mode))
    const dynamic=mode!=="fixed"
    const a=pilot(x,576,1280,900,dynamic),b=pilot(x,2336,2784,2300,dynamic)
    need(Math.abs(a.rate-b.rate)<=.002&&Math.max(a.amp,b.amp)<=3*Math.min(a.amp,b.amp))
    const rough=.35*a.rate+.65*b.rate
    need(rough>.9&&rough<1.1)
    const samples=new Float64Array(W)
    const guard=mode==="clock"||mode==="fixed"?12000:(a.amp+b.amp)/2
    let minPeak=Infinity,minGap=Infinity
    function read(i,rate){
      for(let t=0;t<W;t++)samples[t]=interpolate(x,(2*P+i*S+464+t)/rate)
      let v=0
      for(let k=0;k<2;k++){
        let j=-1,peak=-1,next=0
        for(let m=0;m<16;m++){
          const u=2*line(samples,F[m+16*k],1)/W
          if(u>peak){next=peak;peak=u;j=m}
          else if(u>next)next=u
        }
        need(peak>=.18*guard&&peak>1.8*next)
        minPeak=Math.min(minPeak,peak/guard)
        minGap=Math.min(minGap,(peak-1.8*next)/guard)
        v=16*v+j
      }
      return v
    }
    const h=Array.from({length:8},(_,i)=>read(i,rough))
    need(h[0]===214&&nat(h[1],2)&&nat(h[7],MAXVENUE))
    const size=24+h[7],n=2*P+S*size
    need(Math.abs(x.length*rough-n)<.22*S)
    const rate=mode==="pilot"||!dynamic?rough:n/x.length
    const body=Array.from({length:size},(_,i)=>read(i,rate))
    need(body.slice(0,8).join()===h.join())
    return {...unpack(body),rough,rate,minPeak,minGap}
  }catch{return null}
}
// A trusted local host must already know the exact draft at BOTH endpoints.
// A valid echo is only a content receipt. No service operation is attached.
function endpoint(d,allow,side){
  let phase=side==="sender"?0:side==="receiver"?1:-1,expected
  try{expected=unpack(pack(d,1)).draft}catch{phase=-1}
  if(allow!==true)phase=-1
  return {
    begin(){
      if(phase!==0)return null
      phase=2
      return emit(expected,1)
    },
    answer(pcm,mode="full"){
      if(phase!==1)return null
      phase=-1
      const y=receive(pcm,mode)
      return y&&y.phase===1&&same(y.draft,expected)?emit(y.draft,2):null
    },
    finish(pcm,mode="full"){
      if(phase!==2)return false
      phase=-1
      const y=receive(pcm,mode)
      return !!(y&&y.phase===2&&same(y.draft,expected))
    },
    close(){phase=-1}
  }
}
if(typeof module!=="undefined")module.exports={FS,S,P,F,MAXVENUE,projection,code,uncoded,pack,unpack,
  waveform,emit,receive,same,endpoint}
