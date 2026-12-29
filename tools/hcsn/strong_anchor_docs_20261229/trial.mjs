// Fixed on public path and digest metadata. Model inputs are only supplied to trial().
const lags=[0,32,128,256], arms=Array.from('ZWMABHSXDNFUGJV')
const active=['F','U','G'], strong=['B','D','X']
const TOL=1e-10, budget=Math.log(16/15)
const mean=v=>v.reduce((x,y)=>x+y,0)/v.length
function check(flag,msg='invariant'){if(!flag)throw Error(msg)}
function bind(lock,bytes,digest){
  check(lock.docs.length===56 && lock.locales.length===7 && lock.collision_count===0,'scope')
  const ids=new Set(),seen=new Set(),entries=[]
  for(const d of lock.docs){
    const c=lock.corpora.find(x=>x.repo===d.repo)
    check(c && c.ref===d.ref && c.topics.includes(d.topic) && lock.locales.includes(d.locale),'source')
    check(c.template.replace('$',d.locale).replace('@',d.topic)===d.path,'path')
    const b=bytes(d)
    check(b.length===d.bytes && digest(b)===d.sha256 && b.length>=3592,'document')
    ids.add(d.sha256)
    const spans=d.starts.map((offset,j)=>{
      check(offset===512+Math.floor((b.length-512)*(2*j+1)/16)-192,'offset')
      check(offset>=512 && offset+385<=b.length && (!j || d.starts[j-1]+385<=offset),'interval')
      const span=b.slice(offset,offset+385)
      const hash=digest(span)
      check(d.span_sha256[j]===hash && !seen.has(hash),'span')
      seen.add(hash)
      return span
    })
    check(spans.length===8,'span count')
    entries.push({d,spans})
  }
  check(ids.size===56 && seen.size===448,'distinct')
  return entries
}

function posterior(){
  let p=15/16,q=1/16,P=0,R=0,total=0
  return {
    observe(a,b){
      // p and q are fixed before observing this target.
      const x=p*Math.exp(-a),y=q*Math.exp(-b),score=-Math.log(x+y)
      p=x/(x+y); q=y/(x+y)
      P+=a; R+=b; total+=score
      return score
    },
    audit(){
      const u=Math.min(P,R), exact=u-Math.log((15*Math.exp(u-P)+Math.exp(u-R))/16)
      check(total-P<=budget+TOL && Math.abs(exact-total)<TOL,'sequence risk or order')
      return [total-P, Math.abs(exact-total)]
    }
  }
}
function fixed(a,b){return -Math.log((15*Math.exp(-a)+Math.exp(-b))/16)}
function average(values){
  return Object.fromEntries(arms.map(a=>[a,[0,1,2].map(t=>mean(values.map(v=>v[a][t])))]))
}
function trial(entry,api){
  const {d,spans}=entry
  const id={locale:d.locale,topic:d.topic,repo:d.repo}
  const rows=[],early=[]
  const meter={read:0,emit:0,updates:0,selected:[0,0,0],maxExcess:[-Infinity,-Infinity],maxError:0}
  for(let j=0;j<8;j++){
    const body=spans[j].slice(64), cells=[api.cell2(),api.cell2(),api.cell2()]
    for(const [t,k] of [[0,j],[1,(j+7)%8]])for(const x of spans[k].slice(0,64)){
      cells[t].consume(x)
      meter.read++
    }
    const priors=[[],[],[]]
    const blocks=lags.map(()=>({
      mixes:cells.map(()=>[posterior(),posterior()]), alt:[false,false,false],steps:[]
    }))
    for(let i=0;i<320;i++){
      const runs=[]
      for(let n=0;n<4;n++){
        const lag=lags[n],block=blocks[n]
        if(i<lag || i>=lag+64)continue
        if(i===lag)block.alt=priors.map(v=>v.slice(-64).reduce((x,y)=>x+y,0)<0)
        runs.push(block)
      }
      const issued=cells.map(c=>{c.consume(body[i]);meter.read++;meter.emit++;return c.issue()})
      const losses=issued.map(r=>api.score2(r,body[i+1]))
      const absent=losses[2][18]
      for(const block of runs){
        const step=Object.fromEntries(arms.map(a=>[a,[]]))
        for(let t=0;t<3;t++){
          const v=losses[t],x=v[16],d0=v[18], [fx,un]=block.mixes[t]
          const row={Z:v[0],W:v[1],M:v[2],A:v[4],B:v[10],H:v[13],S:v[15],X:x,D:d0,N:absent,
            F:fx.observe(x,d0),U:un.observe(d0,absent),G:block.alt[t]?absent:d0,
            J:fixed(x,d0), V:fixed(d0,absent)}
          for(const a of arms){
            check(row[a]>=-TOL && Number.isFinite(row[a]),'loss')
            step[a].push(row[a])
          }
          meter.updates+=2
        }
        block.steps.push(step)
      }
      for(let t=0;t<3;t++)priors[t].push(absent-losses[t][18])
    }
    for(let n=0;n<4;n++){
      const b=blocks[n]
      check(b.steps.length===64,'range')
      for(let t=0;t<3;t++){
        if(b.alt[t])meter.selected[t]++
        for(let k=0;k<2;k++){
          const [ex,err]=b.mixes[t][k].audit()
          meter.maxExcess[k]=Math.max(meter.maxExcess[k],ex)
          meter.maxError=Math.max(meter.maxError,err)
        }
      }
      const result=average(b.steps)
      check(Math.abs(result.U[2]-result.D[2])<TOL && Math.abs(result.N[0]-result.D[2])<TOL,'absent')
      rows.push({...id,window:j,lag:lags[n],result})
      if(n===0)for(const [a,b1] of [[0,1],[1,8],[8,16],[16,32],[32,64]]){
        early.push({...id,window:j,start:a,end:b1,result:average(b.steps.slice(a,b1))})
      }
    }
  }
  check(meter.read===8704 && meter.emit===7680 && meter.updates===12288,'operation count')
  return {id,rows,early,meter}
}

const keys=['file','locale','topic','repo']
function grouped(rows,key){
  const out=new Map()
  for(const r of rows){
    const label=key==='file'?r.topic+'@'+r.locale:r[key]
    if(!out.has(label))out.set(label,[])
    out.get(label).push(r.result)
  }
  const expected={file:56,locale:7,topic:8,repo:2}
  check(out.size===expected[key] && [...out.values()].every(v=>v.length*out.size===rows.length),'balanced '+key)
  return Object.fromEntries([...out.entries()].map(([k,v])=>[k,average(v)]))
}
function stats(values){
  const n=values.length,a=[...values].sort((x,y)=>x-y)
  return {mean:mean(values),positive:a.filter(x=>x>TOL).length,negative:a.filter(x=>x < -TOL).length,
    worst:a[0],median:(a[Math.floor((n-1)/2)]+a[Math.floor(n/2)])/2,
    removeTop:mean(a.slice(0,-1)),removeDecile:mean(a.slice(0,n-Math.ceil(n/10)))}
}
function compare(rows,a,b){
  const ds=rows.map(r=>r[b].map((x,k)=>x-r[a][k]))
  const exact=stats(ds.map(v=>v[0]))
  const shifted=mean(ds.map(v=>v[1])),absent=mean(ds.map(v=>v[2]))
  return {exact,shifted,absent,gapChange:exact.mean-shifted,
    gapUpWithoutGain:ds.filter(v=>v[0]<=TOL && v[0]-v[1]>TOL).length}
}
function contrast(rows,a){
  return {shifted:stats(rows.map(r=>r[a][1]-r[a][0])),absent:stats(rows.map(r=>r[a][2]-r[a][0]))}
}
const pairs=['BA','DB','DH','DS','DX','DM','DW','DZ','DN','FJ','UV','UN','UG','GV',
             'UH','UM','UW','FH','FM','FW','GH','GM','GW',
             ...active.flatMap(a=>strong.map(b=>a+b))]
function panel(rows){
  const losses={},units={window:rows.map(r=>r.result)}
  for(const k of keys){
    losses[k]=grouped(rows,k)
    units[k]=Object.values(losses[k])
  }
  const comparisons={},contrasts={}
  for(const [key,v] of Object.entries(units)){
    comparisons[key]=Object.fromEntries([...new Set(pairs)].map(p=>[p,compare(v,...p)]))
    contrasts[key]=Object.fromEntries(['D','B','X','W','H','U','F','G'].map(a=>[a,contrast(v,a)]))
  }
  return {average:average(units.file),losses,comparisons,contrasts}
}
function strict(v,a,extra=false){
  const failures=[]
  for(const b of strong){
    if(v.comparisons.window[a+b].exact.negative)failures.push('window/'+b)
    for(const k of ['file','locale',...(extra?['topic','repo']:[])]){
      const z=v.comparisons[k][a+b].exact
      if(z.negative || z.mean<=TOL)failures.push(k+'/'+b)
    }
  }
  for(const k of ['file','locale',...(extra?['topic','repo']:[])]){
    for(const p of ['shifted','absent']){
      const gap=v.contrasts[k][a][p],n=Object.keys(v.losses[k]).length
      if(gap.mean<=TOL || gap.positive<=n/2 || (k!=='file' && gap.removeTop<=TOL))failures.push(k+'/'+p)
    }
  }
  return failures
}
function bounded(v,a,lag){
  const base=a==='F'?'X':'D'
  const failures=[]
  const anchor=a+base
  const win=v.comparisons.window[anchor].exact
  if(win.worst < -budget/64-TOL)failures.push('risk')
  if(lag<128)return failures
  const targets=[...new Set([...strong,'H','M','W'])]
  for(const b of targets){
    const p=v.comparisons.file[a+b].exact
    if(p.mean<=TOL)failures.push('mean/'+b)
  }
  const z=v.comparisons.file[anchor].exact
  if(z.mean<=budget/256+TOL)failures.push('quarter-risk')
  if(z.positive<=28)failures.push('file majority')
  if(z.removeDecile<=TOL)failures.push('file trim')
  for(const k of ['locale','topic','repo']){
    const r=v.comparisons[k][anchor].exact
    if(r.positive<=Object.keys(v.losses[k]).length/2 || r.removeTop<=TOL)failures.push('robust/'+k)
  }
  return failures
}
function judge(results){
  check(results.length===56,'all documents')
  const rows=results.flatMap(v=>v.rows),early=results.flatMap(v=>v.early)
  const byLag={},initial={},checks={}
  for(const lag of lags){
    const v=panel(rows.filter(r=>r.lag===lag))
    byLag[lag]=v
    checks[lag]=Object.fromEntries(active.map(a=>[a,{strict:strict(v,a),expanded:strict(v,a,true),bounded:bounded(v,a,lag)}]))
  }
  const gates={}
  for(const a of active){
    gates[a]={}
    for(const k of ['strict','expanded','bounded'])gates[a][k]=lags.every(l=>checks[l][a][k].length===0)
  }
  for(const i of [0,1,8,16,32]){
    const vals=early.filter(v=>v.start===i), v=vals.map(r=>r.result)
    check(v.length===448,'cold groups')
    initial[(i+1)+'-'+vals[0].end]={average:average(v),locale:grouped(vals,'locale'),repo:grouped(vals,'repo')}
  }
  const counts={}
  for(const k of ['read','emit','updates'])counts[k]=results.reduce((s,r)=>s+r.meter[k],0)
  counts.maxError=Math.max(...results.map(v=>v.meter.maxError))
  counts.maxExcess=[0,1].map(i=>Math.max(...results.map(v=>v.meter.maxExcess[i])))
  counts.selected=[0,1,2].map(i=>results.reduce((s,r)=>s+r.meter.selected[i],0))
  return {byLag,initial,checks,gates,counts}
}

function synthetic(lock,api){
  const fake={spans:Array.from({length:8},(_,j)=>Uint8Array.from({length:385},(_,i)=>(j*219+i*83+i**2)%256)),d:{locale:'test',topic:'test',repo:'test'}}
  const f=trial(fake,api)
  const x=lock.docs.map(({locale,topic,repo})=>({...f,rows:f.rows.map(v=>({...v,locale,topic,repo})),early:f.early.map(v=>({...v,locale,topic,repo}))}))
  const v=judge(x)
  check(v.counts.read===487424 && v.counts.emit===430080 && v.counts.updates===688128,'synthetic counters')
  check(v.counts.maxError<TOL && v.counts.maxExcess.every(x=>x<=budget+TOL),'synthetic risk')
  check(active.every(a=>!v.gates[a].strict && !v.gates[a].expanded),'synthetic rejection')
  return {synthetic:true,private_data:false,one_fake_document_repeated:56,counts:v.counts,gates:v.gates}
}
function pieces(v){
  const {byLag,initial,...overview}=v
  return {'SUMMARY.json':JSON.stringify(overview,null,2)+'\n','COLD.json':JSON.stringify(initial)+'\n',
    ...Object.fromEntries(lags.map(n=>['LAG_'+n+'.json',JSON.stringify(byLag[n])+'\n']))}
}

import {readFileSync,writeFileSync,mkdirSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {join} from 'node:path'
const hash=x=>createHash('sha256').update(x).digest('hex')
const lockBytes=readFileSync('research/hcsn_strong_anchor_docs_20261229/LOCK.json')
check(hash(lockBytes)==='5f052f617986925f11d33f34f94d44c12d623085d9a4f6678d5068f02f35302f','lock')
const lock=JSON.parse(lockBytes.toString('utf8'))
check(hash(readFileSync(lock.role_core.path))===lock.role_core.sha256,'role core')
const api=await import('../byte_role_20261229/core.mjs')
if(process.argv[2]==='--synthetic'){
  console.log(JSON.stringify(synthetic(lock,api),null,2))
}else{
  const source=process.argv[2],output=process.argv[3]
  check(source && output,'Pass a directory containing both pinned repositories or --public, then a new output directory')
  const contents=new Map()
  for(const d of lock.docs){
    const key=d.repo+'/'+d.path
    let data
    if(source==='--public'){
      const address='https://raw.githubusercontent.com/'+d.repo+'/'+d.ref+'/'+d.path
      const reply=await fetch(address,{redirect:'error'})
      check(reply.ok,'source unavailable '+key)
      data=new Uint8Array(await reply.arrayBuffer())
    }else{
      data=new Uint8Array(readFileSync(join(source,d.repo,d.path)))
    }
    contents.set(key,data)
  }
  const entries=bind(lock,d=>contents.get(d.repo+'/'+d.path),hash)
  const results=judge(entries.map(entry=>trial(entry,api)))
  mkdirSync(output)
  for(const [path,text] of Object.entries(pieces(results)))writeFileSync(join(output,path),text,{flag:'wx'})
}
