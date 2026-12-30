'use strict';
// Independent rational reference over the fixed 28-case language only. No candidate import.
function check(raw,plan,sha){
 const need=(x,k)=>{if(!x)throw Error(k)},same=(x,y)=>JSON.stringify(x)===JSON.stringify(y)
 need(sha(raw)==='006d4c30dbaea0692f248d9aabb34ec9b6e4024950d1f60a446a27c35c14c882','fixtures')
 need(sha(plan)==='4c523045275d7a78119bad69af4f492d3e76b7f5cdaf6a82f1f93194c49928a8','plan')
 const U=JSON.parse(plan),lines=raw.trim().split('\n').map(JSON.parse)
 const specs=[...U.positive_or_contract_result_cases,...U.rejections]
 function gcd(a,b){while(b){let t=a%b;a=b;b=t}return a}
 function ratio(x,y){let d=gcd(x,y);return x/d+'/'+(y/d)}
 function total(a){return a.reduce((x,y)=>x+y,0n)}
 function run(r){
   const n=r.hidden_states.length,m=r.actions.length,j=r.outcomes.length
   const bad=code=>({code})
   if(Object.keys(r).length!==10)return bad('UNKNOWN_OR_MISSING_FIELDS')
   if(n>8||m>8)return bad('CATALOG_DIMENSION')
   if(j>16)return bad('OUTCOME_DIMENSION')
   if(new Set(r.outcomes.map(x=>JSON.stringify(x))).size!==j)return bad('DUPLICATE_OUTCOME')
   if(!r.actions.includes(r.selected_action))return bad('UNKNOWN_ACTION')
   const i=r.outcomes.findIndex(x=>same(x,r.observed_outcome))
   if(i<0&&r.observed_outcome!==null)return bad('UNKNOWN_OBSERVABLE_OUTCOME')
   if(!Number.isInteger(r.context.step)||r.context.step<0||r.context.step>=2147483647)return bad('STEP')
   for(let [k,v] of Object.entries(r.origins)){
     if(k==='observation_sha256'&&i===-1){
       if(v!==null)return bad('UNOBSERVED_SOURCE_MUST_BE_NONE')
     }else if(typeof v!=='string'||!/^[0-9a-f]{64}$/.test(v))return bad('EXACT_SOURCE_SHA_REQUIRED')
   }
   if(!Array.isArray(r.prior)||r.prior.length!==n||r.kernel.length!==m||
      r.kernel.some(a=>a.length!==n||a.some(row=>row.length!==n||row.some(col=>col.length!==j))))return bad('IMMUTABLE_EXACT_DIMENSION_REQUIRED')
   let raw=[r.prior,...r.kernel.flat(1).map(row=>row.flat())],rows=[],d=1n
   for(let row of raw){
     let w=[]
     for(let v of row){
       if(typeof v!=='string'||!v.startsWith('q:'))return bad('EXACT_FRACTION_REQUIRED')
       let [x,y]=v.slice(2).split('/').map(BigInt)
       if(x<0n||y<1n||x>y)return bad('PROBABILITY_RANGE')
       if(y>=1n<<64n)return bad('INPUT_BITS')
       if(gcd(x,y)!==1n)return bad('NONCANONICAL_FRACTION')
       d=d/gcd(d,y)*y;w.push([x,y])
     }
     rows.push(w)
   }
   let [b,...kernel]=rows.map(a=>a.map(([x,y])=>x*(d/y)))
   if(total(b)!==d||kernel.some(a=>total(a)!==d))return bad('NOT_EXACTLY_NORMALIZED')
   let off=r.actions.indexOf(r.selected_action)*n
   let mass=Array.from({length:j},()=>Array(n).fill(0n))
   for(let x=0;x<n;x++)for(let z=0;z<n*j;z++)mass[z%j][Math.floor(z/j)]+=b[x]*kernel[off+x][z]
   let q=mass.map(total),post=mass.map((a,t)=>q[t]?a.map(v=>ratio(v,q[t])):null)
   let pos=q.filter(Boolean).length
   return {status:i<0?'PREDICTED_ONLY':!q[i]?'SUPPORT_MISMATCH':'UPDATED',q:q.map(x=>ratio(x,d*d)),post,
     selected:i<0?null:post[i],observed_q:i<0?null:ratio(q[i],d*d),
     work:{additions:n+m*n*n*j+n*n*j+n*j+n*pos+j,multiplications:n*n*j,divisions:n*pos,
     normalization_checks:2+m*n+pos,zero_constructions:2+m*n+j*(n+1)+pos}}
 }
 need(lines.length===28&&specs.length===28,'size')
 let out={}
 for(let t=0;t<28;t++){
   let [id,r]=lines[t],s=specs[t],z=run(r)
   need(id===s.id,'id')
   if(s.code)need(z.code===s.code,id)
   else{
     need(z.status===s.expected_status,id)
     for(let [k,f]of [['q','expected_q'],['selected','expected_posterior'],['post','expected_branch_posteriors'],['observed_q','expected_observed_q']]){
       if(Object.hasOwn(s,f)&&typeof s[f]!=='string')need(same(s[f],z[k]),id+' '+k)
     }
     if(id==='P05')need(z.observed_q==='0/1'&&z.selected===null,'zero')
     if(id==='P06')need(z.observed_q===s.expected_observed_q,'rare')
     if(id==='P07')need(same(z,out.P03),'detached arithmetic')
     if(id==='P08'){
       need(z.q.every(v=>v==='1/16')&&z.post.every(a=>a.every(v=>v==='1/8')),'maximum')
       for(let [k,v]of Object.entries(z.work))need(v===s['expected_'+k],k)
     }
   }
   out[id]=z
 }
 return out
}
if(typeof module!=='undefined'&&module.exports){
 module.exports=check
 if(require.main===module){
  const read=f=>require('node:fs').readFileSync(f,'utf8')
  let out=check(read(process.argv[2]),read(process.argv[3]),s=>require('node:crypto').createHash('sha256').update(s,'utf8').digest('hex'))
  process.stdout.write(JSON.stringify(out)+'\n')
 }
}
