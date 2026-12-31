'use strict'
// Independent exact-coordinate scorer. All observation and response digests preflight
// before either reference. Standard Node.js only. Compare to review/review_score.py.
const P=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict')
const {need,get,hash,pin,shape}=require('./sheet_lock.cjs')
const J=JSON.stringify
const count={train:12276,dev:2265,test:3012}
function parse(b){
 let x=b.toString()
 need(Buffer.from(x).equals(b)&&!x.includes('\r')&&x.endsWith('\n'),'encoding')
 return x.slice(0,-1).split('\n').map(s=>JSON.parse(s))
}
function coordinates(b){
 const t=b.toString()
 need(!/[^\d\[\], \t\n]/.test(t),'noninteger spelling')
 return parse(b)
}
function sets(y,n,t){
 need(Array.isArray(y)&&y.length===n,'turns')
 return y.map(c=>{
  need(Array.isArray(c),'answer')
  let v=new Set()
  for(let a of c){
   need(Array.isArray(a)&&a.length===2&&a.every(Number.isSafeInteger)&&a[0]>=0&&a[1]>=0&&a[0]<t.length-1&&a[1]<t[0].length,'cell')
   v.add(a[0]*t[0].length+a[1])
  }
  return [...v].sort((x,y)=>x-y)
 })
}
function sign(ds){
 let wins=0,losses=0,ties=0
 for(let d of ds)if(d>0)wins++;else if(d<0)losses++;else ties++
 let n=wins+losses,a=1n,b=1n<<BigInt(n),p=2n
 for(let j=1;j<=Math.min(wins,losses);j++){
   a=a*BigInt(n+1-j)/BigInt(j)
   p+=2n*a
 }
 if(p>b)p=b
 while(!(p%2n)&&b>1n){p/=2n;b/=2n}
 return {wins,losses,ties,non_ties:n,exact:p.toString()+(b===1n?'':'/'+b),below_005:p*20n<b}
}
function indices(obs){
 let out={table:new Map(),question:new Map(),prefix:new Map(),local:new Map(),dialog:new Map()}
 const add=(k,x)=>out[k].set(x,(out[k].get(x)||0)+1)
 for(const [t,q] of obs){
  let id=hash(J(t))
  add('table',id);add('dialog',J([id,q]))
  for(const [i,x]of q.entries()){
    add('question',x);add('local',J([id,x]));add('prefix',J([id,q.slice(0,i+1)]))
  }
 }
 return out
}
function overlaps(a,b){
 let out={}
 for(let k in a){
  let distinct=0,left=0,right=0
  for(let [v,n]of a[k])if(b[k].has(v)){distinct++;left+=n;right+=b[k].get(v)}
  out[k]={distinct,left,right}
 }
 return out
}
function preflight(spec){
 let {data,split,arms,sha256,input_sha256,key_sha256}=spec
 need(pin(input_sha256)&&pin(key_sha256)&&J(Object.keys(arms))===J(Object.keys(sha256)),'config')
 let obs=parse(get(P.join(data,'input.jsonl'),input_sha256)),raw={}
 need(obs.length===spec.sessions&&spec.turns===count[split]&&obs.reduce((u,x)=>u+x[1].length,0)===spec.turns,'counts')
 for(let k in arms){
  need(pin(sha256[k]),'response identity')
  let x=coordinates(get(arms[k],sha256[k]));need(x.length===obs.length,'sessions')
  raw[k]=x.map((y,i)=>sets(y,obs[i][1].length,obs[i][0]))
 }
 return ()=>{
  let key=coordinates(get(P.join(data,'key.jsonl'),key_sha256));need(key.length===obs.length,'references')
  return obs.map(([t,q],i)=>({t,q,id:hash(J(t)),key:sets(key[i],q.length,t),pred:Object.fromEntries(Object.keys(raw).map(k=>[k,raw[k][i]]))}))
 }
}
function metrics(rows,k){
 let dialog_exact=0,dialog_all_wrong=0,first=0,later=0,empty=0,partial=0,disjoint_wrong=0,recovered_after_any_error=0
 let transitions={'00':0,'01':0,'10':0,'11':0},same_display_wrong=0,correct_rows=0,correct_columns=0
 const bits=[]
 for(const {t,q,key,pred}of rows){
  let y=pred[k],v=[],recovered=false
  let z=t[0].length
  const axis=(s,f)=>J([...new Set(s.map(f))].sort((x,y)=>x-y))
  const display=s=>J(s.map(r=>t[1+Math.floor(r/z)][r%z]).sort())
  for(let j=0;j<q.length;j++){
   const a=key[j],b=y[j],hit=+(J(a)===J(b))
   if(j===0)first+=hit
   else{later+=hit;transitions[String(v[j-1])+hit]++;if(!v[j-1]&&hit)recovered=true}
   v.push(hit)
   empty+=!b.length
   if(!hit){
    if(a.some(x=>b.includes(x)))partial++;else disjoint_wrong++
    same_display_wrong+=display(a)===display(b)
   }
   let r=x=>Math.floor(x/z),c=x=>x%z
   correct_rows+=axis(a,r)===axis(b,r)
   correct_columns+=axis(a,c)===axis(b,c)
  }
  recovered_after_any_error+=recovered;dialog_exact+=v.every(Boolean);dialog_all_wrong+=!v.some(Boolean)
  bits.push(v)
 }
 return {bits,summary:{turn_exact:first+later,first,later,dialog_exact,dialog_all_wrong,empty,partial,disjoint_wrong,transitions,recovered_after_any_error},
  extra:{same_display_wrong,correct_rows,correct_columns}}
}
function compare(rows,train,a,b,v,w){
 let slices={},by=new Map(),questions=new Map(),changed=0
 function put(key,x,y){
  let p=slices[key]??={n:0,gain:0,loss:0,net:0,both_exact:0,both_wrong:0}
  p.n++;p.gain+=x>y;p.loss+=x<y;p.net+=x-y;p.both_exact+=x&&y;p.both_wrong+=!x&&!y
 }
 for(let i=0;i<rows.length;i++){
   let {id,pred}=rows[i],u=v[i],r=w[i],s=+u.every(Boolean),t=+r.every(Boolean)
   put('dialogs',s,t);by.set(id,(by.get(id)||0)+s-t)
   let label=train.table.has(id)?'table_seen_train_':'table_new_train_'
   put(label+'dialogs',s,t)
   for(let j=0;j<u.length;j++){
    changed+=J(pred[a][j])!==J(pred[b][j])
    for(let key of ['turns',j?'later':'first',label+'turns'])put(key,u[j],r[j])
    questions.set(id,(questions.get(id)||0)+u[j]-r[j])
   }
 }
 return {slices,changed,dialogs:sign(by.values()),turns:sign(questions.values())}
}
function compute(rows,train,plan){
 let idx=indices(rows.map(({t,q})=>[t,q])),arms={},bits={},extra={},pairs={}
 for(let k in rows[0].pred){
  let s=metrics(rows,k)
  bits[k]=s.bits;arms[k]=s.summary;extra[k]=s.extra
  need(arms[k].turn_exact+arms[k].partial+arms[k].disjoint_wrong===rows.reduce((a,b)=>a+b.q.length,0),'partition')
 }
 for(let pair of plan.pairs){
  let [a,b]=pair.split('/')
  pairs[pair]=compare(rows,train,a,b,bits[a],bits[b])
 }
 return {arms,extra,pairs,overlap_train:overlaps(idx,train)}
}
function assess(cfg){
 shape(cfg.panels.map(x=>x.split))
 let read=cfg.panels.map(preflight)
 let train=indices(parse(get(P.join(cfg.train,'input.jsonl'),'79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2')))
 let panels={},all=[],slices=[],cross={},passed=null
 for(const [i,f]of read.entries()){
  let rows=f()
  panels[cfg.panels[i].split]=compute(rows,train,cfg.plan)
  all.push(...rows);slices.push(indices(rows.map(({t,q})=>[t,q])))
 }
 if(read.length===2){
  panels.combined=compute(all,train,cfg.plan)
  cross['dev/test']=overlaps(slices[0],slices[1])
  let ref=z=>panels[z].pairs['g6/seed']
  passed=ref('combined').dialogs.below_005&&['dev','test'].every(k=>ref(k).slices.dialogs.net>0&&ref(k).slices.turns.net>0)
 }
 return {panels,cross,passed}
}
function crosscheck(score,review){
 let tests=0
 const same=(a,b)=>{assert.deepStrictEqual(a,b);tests++}
 function subset(x,y){for(let k in x)same(x[k],y[k])}
 same(score.passed,review.primary?.passed??null)
 same(score.cross,review.cross||{})
 for(let [panel,z]of Object.entries(score.panels)){
  let alt=review.panels[panel]
  same(z.overlap_train,alt.overlap_train)
  for(let k in z.arms)subset(z.arms[k],alt.arms[k])
  for(let [pair,t]of Object.entries(z.pairs)){
   let r=alt.pairs[pair]
   same(t.changed,r.output.changed_turns)
   subset(t.slices,r.slices)
   subset(t.dialogs,r.dialog_table_sign)
   subset(t.turns,r.turn_table_sign)
  }
 }
 return tests
}
if(require.main===module){
 let z=assess(JSON.parse(get(process.argv[2])))
 z.crosschecks=crosscheck(z,JSON.parse(get(process.argv[3])))
 console.log(J(z))
}
module.exports={coordinates,sign,indices,overlaps,sets,metrics,compare,assess,crosscheck}
