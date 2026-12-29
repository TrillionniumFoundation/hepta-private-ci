// Self-contained reader for the pinned UDHR2 archive. Only explicitly selected members are expanded.
function need(v,why){if(!v)throw new Error(why)}
function crc32(data) {
 let x=0xffffffff
 for(const b of data){x^=b;for(let j=0;j<8;j++)x=(x>>>1)^((x&1)?0xedb88320:0)}
 return (~x)>>>0
}
function inflate(src,size) {
 let pos=0,wp=0,final=0
 const out=new Uint8Array(size)
 function get(n) {
   const i=pos>>>3,offset=pos&7
   pos+=n
   need(pos<=src.length*8,'input length')
   return ((src[i]|(src[i+1]<<8)|(src[i+2]<<16))>>>offset)&((1<<n)-1)
 }
 function tree(lengths) {
   const count=new Uint16Array(16),next=new Uint32Array(16),levels=[]
   for(let l of lengths)if(l)count[l]++
   for(let i=1;i<=15;i++) {
    next[i]=(next[i-1]+count[i-1])<<1
    need(next[i]+count[i]<=1<<i,'prefix lengths')
    levels[i]=new Map()
   }
   lengths.forEach((l,j)=>{if(l)levels[l].set(next[l]++,j)})
   return ()=>{let z=0;for(let i=1;i<=15;i++) {
     z=z*2+get(1)
     if(levels[i].has(z))return levels[i].get(z)
   } throw Error('huffman')}
 }
 const litBase=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258]
 const litAdd=[0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0]
 const order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15]
 while(!final) {
   final=get(1)
   const mode=get(2)
   let lit,dist
   if(mode===0) {
    pos=(pos+7)&~7
    const n=get(16)
    need((n^get(16))===65535&&wp+n<=size,'raw block')
    for(let j=0;j<n;j++)out[wp++]=get(8)
    continue
   }
   if(mode===1) {
    lit=tree(Array.from({length:288},(_,j)=>j<144?8:j<256?9:j<280?7:8))
    dist=tree(Array(32).fill(5))
   } else {
    need(mode===2,'mode')
    const h=get(5)+257,d=get(5)+1,c=get(4)+4
    const a=Array(19).fill(0)
    for(let i=0;i<c;i++)a[order[i]]=get(3)
    const decode=tree(a),lens=[]
    while(lens.length<h+d) {
      const v=decode()
      if(v<16)lens.push(v)
      else{
        const len=v===16?3+get(2):v===17?3+get(3):11+get(7)
        if(v===16)need(lens.length>0,'repeat')
        for(let i=0;i<len;i++)lens.push(v===16?lens.at(-1):0)
      }
    }
    need(lens.length===h+d,'tree dimensions')
    lit=tree(lens.slice(0,h))
    dist=tree(lens.slice(h))
   }
   while(true) {
     const x=lit()
     if(x===256)break
     if(x<256) {need(wp<size,'size');out[wp++]=x;continue}
     need(x<=285,'length code')
     const n=litBase[x-257]+get(litAdd[x-257])
     const d=dist(),k=(d>>>1)-1
     const back=d<4?d+1:1+((2+(d&1))<<k)+get(k)
     need(d<30&&back<=wp&&wp+n<=size,'distance or extent')
     for(let i=0;i<n;i++){out[wp]=out[wp-back];wp++}
   }
 }
 need(wp===size&&Math.ceil(pos/8)===src.length,'stream')
 return out
}
function extractLocked(bytes,locks,digest,expected=64) {
 const known=locks.flatMap(x=>x.files)
 need(locks.every(x=>x.bytes===bytes.length&&x.ref==='550b6625bcef1f2abff2ff770a5a0d272c9c6b2a'&&
      x.sha256==='0796c314b09a930c989c6f9d93d226af9af13feccd88496e196c743dd266c7f3'),'archive')
 need(known.length===expected&&new Set(known.map(x=>x.language)).size===expected,'selection')
 const files=new Map(known.map(x=>[x.path,x]))
 need(files.size===expected,'unique')
 const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.length),u=i=>view.getUint16(i,true),v=i=>view.getUint32(i,true)
 const end=bytes.length-22
 need(v(end)===0x06054b50&&v(end+16)+v(end+12)===end,'directory')
 const found=new Map()
 let cur=v(end+16)
 const name=(at,n)=>String.fromCharCode(...bytes.subarray(at,at+n))
 for(let j=0;j<u(end+10);j++) {
   need(v(cur)===0x02014b50,'entry')
   const member=name(cur+46,u(cur+28))
   if(files.has(member)) {
     const f=files.get(member),off=v(cur+42),method=u(cur+10),size=v(cur+24)
     need(!found.has(member)&&v(off)===0x04034b50&&name(off+30,u(off+26))===member,'member')
     need(size===f.bytes&&method===u(off+8)&&(method===8||method===0),'encoding')
     const p=off+30+u(off+26)+u(off+28)
     const data=bytes.subarray(p,p+v(cur+20))
     const body=method===8?inflate(data,size):data
     need(body.length===size&&crc32(body)===v(cur+16)&&digest(body)===f.sha256,'CRC or body hash')
     need(f.starts.length===16&&f.starts.every((a,i)=>a===1024+Math.floor((size-1409)*(2*i+1)/32)&&
          (!i||a-f.starts[i-1]>=385)),'spans')
     found.set(member,f.starts.map(o=>body.slice(o,o+385)))
   }
   cur+=46+u(cur+28)+u(cur+30)+u(cur+32)
 }
 need(cur===end&&found.size===expected,'selected members')
 return known.map(f=>({f,spans:found.get(f.path)}))
}
function selectFresh(data,baseline,lock,digest) {
 const files=lock.files
 need(files.length===48&&files.every(x=>x.bytes>=8000)&&new Set(files.map(x=>x.group)).size===10,'fresh scope')
 for(const key of ['language','path','sha256']){
  const old=new Set(baseline.map(x=>x.f[key]))
  const fresh=new Set(files.map(x=>x[key]))
  need(old.size===64&&fresh.size===48&&files.every(x=>!old.has(x[key])),'overlap '+key)
 }
 const rows=extractLocked(data,[lock],digest,48)
 const seen=new Set(baseline.flatMap(x=>x.spans.map(y=>digest(y))))
 for(const entry of rows) {
  entry.overlap=0
  for(const body of entry.spans) {
    const h=digest(body)
    if(seen.has(h))entry.overlap++
    seen.add(h)
  }
 }
 return rows
}
// Each forecast contains scalars and copies of the visible counts. The target is supplied afterwards.
const ARMS=['uniform','wb','wb_mask','original_mean','original_pair','quarter','half','maturity','twice',
            'prior_mean','prior_pair','instant','fast','mean','inhibit','role','extra_fast','native','mass']
const PRI=ARMS.indexOf('role')
const unit=134217728n,radix=4503599627370496n
function integer(a,b){return (a+(b>>1n))/b}
const mature=Array.from({length:385},(_,i)=>{
 let lo=0n,hi=unit+1n
 while(lo+1n<hi){
  const m=(lo+hi)>>1n
  if(m*m*1536n<=BigInt(i)*unit*unit)lo=m;else hi=m
 }
 return 4n*BigInt(i)*unit*unit >= (lo+hi)**2n*1536n ? hi : lo
})
function cdfAt(rows,weights,b) {
 let x=integer(weights[7]*BigInt(b),256n)
 for(let k=0;k<rows.length;k++){
   const w=weights[6-k]
   if(!w)continue
   const row=rows[k]
   let count=0
   for(const [v,m] of row.counts)if(v<b)count+=m
   x+=integer(BigInt(count)*w,BigInt(row.n))
 }
 return x
}
function vector(record) {
 const a=[]
 let old=0n
 for(let b=0;b<256;b++) {
  const next=cdfAt(record.rows,record.weights,b+1)
  const z=(next-old)*(record.tag<0||record.tag===Number(b>=128&&b<192)?1024n:1n)
  need(z>0n,'support')
  a.push(z)
  old=next
 }
 need(a.reduce((x,y)=>x+y,0n)===record.denominator,'total')
 return a
}
function cell2() {
 const counts=new Map(), history=[]
 let t=0,tail=0,tag=-1,hitsAll=0,n1=0,oldFast=0,oldSlow=0,slow=0,fast=0,signal=0
 let word=0n,immediate=0n
 const suffixes=[1]
 function consume(x) {
  need(t<384&&Number.isInteger(x)&&x>=0&&x<256,'byte')
  const cont=x>=128&&x<192
  let h=0
  for(const id of suffixes){
   let row=counts.get(id)
   if(!row){row={n:0,c:0,counts:new Map()};counts.set(id,row)}
   const prev=row.counts.get(x)||0
   if(id!==1&&prev>0)h++
   row.counts.set(x,prev+1)
   row.n++
   if(cont)row.c++
  }
  history.push(x)
  if(history.length>6)history.shift()
  let packed=0,marker=1
  for(let i=0;i<history.length;i++){
   packed+=history[history.length-1-i]*marker
   marker*=256
   suffixes[i+1]=marker+packed
  }
  t++
  if(cont){
   if(++tail>=6)tag=-1
   else if(tag>0)tag--
  } else {
   tag=Number(x>=194&&x<=244)+Number(x>=224&&x<=244)+Number(x>=240&&x<=244)
   tail=0
  }
  hitsAll+=h
  n1+=Number(h>0)
  oldFast=(oldFast+h/6)*.5
  oldSlow=(oldSlow*31+h/6)/32
  signal=cont?(Number(h>=5)+Number(h>=6))*.5:h/6
  fast=(fast+3*signal)*.25
  const m=Math.min(t,64)
  slow=((m-1)*slow+Number(h>0)*.5)/m
  word=integer(BigInt(m-1)*word+BigInt(h>0)*(unit/2n),BigInt(m))
  immediate=integer(BigInt(cont?3*Math.max(h-4,0):h)*unit,6n)
 }
 function issue() {
  need(t>0,'no history')
  const mode=tag<0?-1:Number(tag>0)
  const u=Math.sqrt(t/1536)
  const base=u*(1+.75*(oldFast-hitsAll/(6*t)))
  const dual=u*(1+.75*(oldFast-oldSlow))
  const rates=[base,dual,.25,.5,u,2*u,base,dual]
  for(let delta of [signal-.25,fast-.25,signal-.5*n1/t,.25-slow,signal-slow,fast-slow])
    rates.push(u*(1+.75*delta))
  const fixed=integer(mature[t]*(4n*unit+3n*(immediate-word)),4n*unit)
  const rows=[],masks=Array(16).fill(.25)
  let parent=0
  const gates=Array(7).fill(0n)
  for(let k=0;k<suffixes.length;k++){
   const row=counts.get(suffixes[k])
   if(!row)break
   const n=row.n,d=row.counts.size
   const weights=[n/(n+d)]
   let gate
   if(!k) {
    let classes=0
    for(const b of row.counts.keys())classes+=Number(mode<0||mode===Number(b>=128&&b<192))
    const width=Math.max(classes,1)
    const value=n*(mode===1?1:6)
    gate=integer(BigInt(value)*unit,BigInt(value+8*width))
    for(let j=0;j<rates.length;j++)weights.push(j<2?3*n/(3*n+4*d):value/(value+8*width))
   } else {
    need(parent>=n,'support')
    const factor=integer(fixed*BigInt(parent-n),BigInt(parent))
    gate=integer(BigInt(n)*factor*unit,BigInt(n)*factor+BigInt(d)*unit)
    const a=n*(1-n/parent)
    for(let r of rates)weights.push(a*r/(a*r+d))
   }
   gates[6-k]=gate
   weights.push(Number(gate)/Number(unit))
   for(let j=0;j<16;j++)masks[j]+=weights[j]*(row.c/n-masks[j])
   rows.push({n,counts:new Map(row.counts),weights})
   parent=n
  }
  let left=radix
  const weights=gates.map(g=>{
    const w=(left>>27n)*g+(((left&(unit-1n))*g+(unit>>1n))>>27n)
    left-=w
    return w
  })
  need(left>=451n,'uniform floor')
  weights.push(left)
  const middle=cdfAt(rows,weights,192)-cdfAt(rows,weights,128)
  const denominator=radix+1023n*(mode===1?middle:mode===0?radix-middle:radix)
  need(denominator>=radix&&denominator<=radix*1024n,'denominator')
  const normalizers=masks.map(m=>{
    const f=mode===1?m:mode===0?1-m:1
    return f+(1-f)/1024
  })
  return {rows,weights,tag:mode,normalizers,denominator,slow:word,signal:immediate}
 }
 return {consume,issue}
}
function score2(record,y) {
 const p=Array(16).fill(1/256)
 for(const row of record.rows) {
  const freq=(row.counts.get(y)||0)/row.n
  for(let j=0;j<16;j++)p[j]+=row.weights[j]*(freq-p[j])
 }
 const same=record.tag<0||record.tag===Number(y>=128&&y<192)
 const proba=[1/256,p[0],...p.map((x,j)=>(same?1:1/1024)*x/record.normalizers[j])]
 const scaled=(cdfAt(record.rows,record.weights,y+1)-cdfAt(record.rows,record.weights,y))*(same?1024n:1n)
 proba.push(Number(scaled)/Number(record.denominator))
 need(proba.length===ARMS.length&&proba.every(x=>x>0&&x<=1.0000000000002),'valid probabilities')
 return proba.map(x=>-Math.log(Math.min(x,1)))
}
const lags=[0,32,128,256]
function sumRows(values) {
 const sums=Array(values[0].length).fill(0)
 for(const v of values) {
  need(v.length===sums.length,'length')
  for(let i=0;i<v.length;i++)sums[i]+=v[i]
 }
 return sums.map(x=>x/values.length)
}
function runFile(entry,prior) {
 const {f,spans}=entry
 let quantError=0,massError=0,instantError=0,minPrior=radix,outputs=0,spikes=0,nonzero=0,emits=0,aged=0,sum=0n
 function stream(data,pre=[]) {
  const c=cell2(),losses=[]
  for(let b of pre)c.consume(b)
  spikes+=pre.length
  for(let j=0;j<data.length-1;j++) {
   c.consume(data[j])
   const record=c.issue()
   const val=score2(record,data[j+1])
   outputs++;spikes++
   if(record.weights[7]<minPrior)minPrior=record.weights[7]
   quantError=Math.max(quantError,Math.abs(val[PRI]-val[17]))
   massError=Math.max(massError,Math.abs(val[PRI]-val[18]))
   instantError=Math.max(instantError,Math.abs(val[17]-val[18]))
   for(let w=0;w<7;w++) {
    if(record.weights[w]>0n)nonzero++
    sum+=BigInt(w+1)*record.weights[w]
   }
   sum+=8n*record.weights[7]+record.slow+record.signal+record.denominator
   emits+=record.rows.length
   if(record.slow>0n)aged++
   losses.push(val)
  }
  return losses
 }
 const whole=sumRows(spans.flatMap(b=>[...stream(b.slice(0,257)),...stream(b.slice(256))]))
 const scores={whole},raw={}
 for(let k of lags)raw[k]=[]
 for(let i=0;i<spans.length;i++){
  const b=spans[i],body=b.slice(64)
  const series=[b.slice(0,64),spans[(i+15)%16].slice(0,64),[]].map(pre=>stream(body,pre))
  for(let k of lags)raw[k].push(series.map(y=>sumRows(y.slice(k,k+64))))
 }
 for(let k of lags)scores[k]=[0,1,2].map(i=>sumRows(raw[k].map(row=>row[i])))
 need(outputs===21504&&spikes===23552,'events')
 let oldError=0
 if(prior) {
  const legacy=prior.documents[f.language]
  function compare(a,b) {
   for(let j=0;j<5;j++)oldError=Math.max(oldError,Math.abs(a[j]-b[[0,1,2,9,10][j]]))
  }
  compare(whole,legacy.whole)
  for(let k of lags)for(let i=0;i<3;i++)compare(scores[k][i],legacy[k][i])
  need(oldError<2e-12,'original predictions '+oldError)
 }
 return {f,...(entry.overlap===undefined?{}:{overlap:entry.overlap}),arms:ARMS,scores,raw,stats:{oldError,quantError,massError,instantError,minPrior:String(minPrior),
   outputs,spikes,nonzero,emits,aged,weightedSum:String(sum)}}
}
function compare(deltas) {
 const ordered=deltas.slice().sort((x,y)=>x-y),n=ordered.length
 const avg=x=>x.reduce((u,v)=>u+v,0)/x.length
 const mean=avg(deltas)
 const positive=deltas.filter(x=>x>0).length
 return {mean,positive,negative:deltas.filter(x=>x<0).length,ties:deltas.filter(x=>x===0).length,
     median:(ordered[(n-1)>>1]+ordered[n>>1])/2,trim_top:avg(ordered.slice(0,-Math.ceil(n/10))),
     passed:mean>0&&2*positive>n}
}
function averageCases(scores) {
 const out={whole:sumRows(scores.map(x=>x.whole))}
 for(let k of lags)out[k]=[0,1,2].map(i=>sumRows(scores.map(x=>x[k][i])))
 return out
}
function dimension(cases,j) {
 const metrics={},gains={},failed={},extra=[]
 for(let l of ['whole',...lags]) {
   const a=cases.map(x=>l==='whole'?x.whole:x[l][0])
   metrics[l]=Object.fromEntries(sumRows(a).map((value,i)=>[ARMS[i],value]))
   const g={}
   for(let r=0;r<PRI;r++)g[ARMS[r]]=compare(a.map(x=>x[r]-x[j]))
   if(l!=='whole') {
    g.wrong=compare(cases.map((x,i)=>x[l][1][j]-a[i][j]))
    g.absent=compare(cases.map((x,i)=>x[l][2][j]-a[i][j]))
   }
   const also=compare(a.map(x=>x[16]-x[j]))
   if(['whole',128,256].includes(l)) {
    failed[l]=Object.keys(g).filter(k=>!g[k].passed)
    if(!also.passed)extra.push(l)
   }
   g.extra_fast=also
   gains[l]=g
 }
 const passed=Object.values(failed).every(x=>x.length===0)
 return {passed,expanded:passed&&!extra.length,failed,extra_failed:extra,gains,metrics}
}
function summary(rows,mode='dev') {
 const lang={},sets={}
 const groups={}
 const stats={outputs:0,spikes:0,nonzero:0,emits:0,aged:0,oldError:0,massError:0,quantError:0,instantError:0}
 let sum=0n,min=radix
 for(const {f,scores,stats:s} of rows) {
  need(!lang[f.language],'language')
  lang[f.language]=scores
  if(!sets[f.group])sets[f.group]=[]
  sets[f.group].push(scores)
  for(let key of ['outputs','spikes','nonzero','emits','aged'])stats[key]+=s[key]
  for(let key of ['oldError','massError','quantError','instantError'])stats[key]=Math.max(stats[key],s[key])
  sum+=BigInt(s.weightedSum)
  if(BigInt(s.minPrior)<min)min=BigInt(s.minPrior)
 }
 stats.weightedSum=String(sum)
 stats.minPrior=String(min)
 for(const g of Object.keys(sets).sort())groups[g]=averageCases(sets[g])
 const decisions={}
 for(const j of [PRI,17,18]){
   const language=dimension(Object.values(lang),j),script=dimension(Object.values(groups),j)
   decisions[ARMS[j]]={language,script,primary:language.passed&&script.passed,expanded:language.expanded&&script.expanded}
 }
 const overlap=rows.reduce((n,row)=>n+(row.overlap||0),0)
 const eligible=mode==='new'&&rows.length===48&&rows.every(x=>x.overlap===0)
 return {mode,eligible,overlap,passed:eligible&&decisions.role.primary,expanded:eligible&&decisions.role.expanded,files:rows.length,groups:Object.keys(groups).length,windows:rows.length*16,
         targets:rows.length*6144,arms:ARMS,stats,decisions,lang,groupsByName:groups}
}
export {need,cell2,vector,score2,extractLocked,selectFresh,runFile,summary}
