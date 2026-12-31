import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import vm from 'node:vm'
import assert from 'node:assert/strict'
const [page,parent,child]=process.argv.slice(2)
const html=readFileSync(page,'utf8')
const js=name=>html.split('<script id="'+name+'">')[1].split('</script>')[0];
const ids=new Map()
function item(id=''){
  const obj={id,style:{},children:[],listeners:{},setAttribute(n,v){this[n]=v},append(v){this.children.push(v);if(v.id){assert(!ids.has(v.id));ids.set(v.id,v)}},
   addEventListener(n,f){this.listeners[n]=f},value:''}
  return obj
}
for (let m of html.matchAll(/ id="([a-zA-Z0-9]+)"/g)){assert(!ids.has(m[1]));ids.set(m[1],item(m[1]))}
const doc={getElementById:id=>ids.get(id),createElement:()=>item()}
const ctx=vm.createContext({document:doc,atob})
const lab=vm.runInContext(js('core')+'\n;({program,task,role,logits,DATA})',ctx)
const sha=x=>createHash('sha256').update(x).digest('hex')
const r={endpoints:[],subsets:0,losses:0}
for(const [mask,fn] of [[0,parent],[511,child]]){
 const buf=readFileSync(fn),{w}=lab.program(mask)
 const expect=mask?lab.DATA.child:lab.DATA.source
 assert.equal(sha(new Uint8Array(w.buffer)),expect)
 let err=0,min=10,n=0
 for(let i=0;i<11;++i)for(let j=0;j<128;++j){
  for(const [key,start,num] of [['role',0,5],['add',5,5],['sub',10,5],['mul',15,8]]){
   if(start>0&&(i>=10||j>=(start===15?100:20)))continue
   const z=lab.logits(w,key,i,j)
   for(let k=0;k<num;k++){
     const y=buf.readFloatLE(4*(23*(128*i+j)+start+k))
     assert(z[k]*y>0)
     err=Math.max(err,Math.abs(z[k]-y));min=Math.min(min,Math.abs(z[k]));n++
   }
  }
 }
 assert(n===17040&&min>.9&&err<.0001)
 r.endpoints.push({mask,n,min,err,weights:expect})
}
for(let m=0;m<512;m++){
 const {w,known,transfer}=lab.program(m)
 assert(known>=180&&transfer<=-307)
 r.losses+=Number(transfer< -307)
 lab.DATA.patches.forEach((p,k)=>assert.equal(lab.role(w,p.i,p.j).key,(m>>k&1)?p.after:p.before))
 r.subsets++
}
const click=id=>ids.get(id).listeners.click()
ids.get('a').value='36';ids.get('b').value='4'
vm.runInContext(js('ui'),ctx)
assert.equal(ids.get('answer').textContent,'32')
click('off');assert.equal(ids.get('weight').textContent,0);assert.equal(ids.get('op').textContent,'拒答')
click('on');assert.equal(ids.get('fresh').textContent,'−390')
for(let k=0;k<9;k++){
 ids.get('edit'+k).listeners.change()
 assert.equal(ids.get('weight').textContent,176)
 ids.get('edit'+k).listeners.change()
 assert.equal(ids.get('weight').textContent,198)
}
const w=lab.program(511).w
assert.equal(lab.task(w,1,11,"94","19").result.answer,"113")
assert.equal(lab.task(w,4,3,"230","5").result.answer,"46")
assert.equal(lab.task(w,4,3,"23","5").result,null)
assert.equal(lab.task(w,4,3,"3","0").result,null)
assert.equal(lab.task(w,4,3,"03","5").valid,false)
r.html=sha(html)
console.log(JSON.stringify(r,null,1))
