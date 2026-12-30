'use strict';
// Post-run cross-check only. No case execution or update calls.
function compare(read,sha,oracle,plan){
 const test=(x,k)=>{if(!x)throw Error(k)},J=JSON.stringify
 const can=x=>Array.isArray(x)?x.map(can):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,can(x[k])])):typeof x==='string'&&x.startsWith('q:')?x.slice(2).split('/'):x
 const hash=x=>sha(J(can(x)))
 const input=read('fixtures.jsonl'),fresh=oracle(input,plan,sha)
 const summary=JSON.parse(read('summary.json')),details=JSON.parse(read('records.json'))
 const start=JSON.parse(read('before_import.json'))
 test(summary.input===sha(input)&&summary.before_import===sha(read('before_import.json'))&&summary.results===sha(read('records.json')),'receipt')
 test(summary.script===start.script&&summary.script==='b426f15649d96154fafe60330ec336217124b5180f68ed680d2f62c947b06ad8','runner')
 test(details.length===summary.candidate_calls&&details.length===28&&summary.official_qualification===false,'scope')
 const requests=Object.fromEntries(input.trim().split('\n').map(JSON.parse))
 let report={statuses:0,positiveWires:0,branchProbabilities:0,positivePosteriors:0,unreachable:0,
             contentBindings:0,selectedBranches:0,rejections:0,checkedWorkCounters:0}
 let pair=x=>x.join('/'),post=x=>x?x.map(pair):null
 for(let i=0;i<details.length;i++){
   let row=details[i],id=row.id,want=fresh[id],status=want.status||want.code
   test(id===start.ordered_ids[i]&&id===Object.keys(fresh)[i],'id')
   test(summary.codes[id]===status&&(row.status||row.code)===status,'status');report.statuses++
   if(want.code){report.rejections++;continue}
   let raw=read(id+'/output.json'),out=JSON.parse(raw),req=requests[id]
   test(row.result===sha(raw)&&out.status===status,'wire')
   test(J(out.predicted.map(x=>x.outcome))===J(req.outcomes)&&J(out.observed_outcome)===J(req.observed_outcome),'outcomes')
   test(!out.provenance_authenticated&&!out.actual_encoder_connected&&!out.critic_evaluated,'unconnected')
   let {hidden_states,prior,actions,outcomes,kernel,selected_action,observed_outcome,context,origins}=req
   const bindings={request_sha256:hash(req),prior_content_sha256:hash({hidden_states,prior}),
     kernel_content_sha256:hash({hidden_states,actions,outcomes,kernel}),
     action_content_sha256:hash({action:selected_action,origin:origins.action_sha256,context}),
     observation_content_sha256:hash({observed:observed_outcome,origin:origins.observation_sha256,context})}
   for(let [k,v]of Object.entries(bindings)){test(out.bindings[k]===v,k);report.contentBindings++}
   for(let [k,v]of Object.entries(want.work)){
     let j=['additions','multiplications','divisions'].includes(k)?'fraction_'+k:k
     test(row.work[j]===v,j);report.checkedWorkCounters++
   }
   report.positiveWires++
   test(out.predicted.length===want.q.length,'size')
   for(let [j,a] of out.predicted.entries()){
     test(pair(a.q)===want.q[j]&&a.reachable===(want.post[j]!==null),'prediction')
     test(J(post(a.posterior))===J(want.post[j]),'posterior')
     report.branchProbabilities++
     if(a.reachable)report.positivePosteriors++;else report.unreachable++
   }
   test((out.observed_q?pair(out.observed_q):null)===want.observed_q&&J(post(out.posterior))===J(want.selected),'selected')
   if(out.observed_outcome)report.selectedBranches++
 }
 return report
}
if(typeof module!=='undefined'&&module.exports){
 module.exports=compare
 if(require.main===module){
  const fs=require('node:fs'),root=process.argv[2]
  const x=compare(name=>fs.readFileSync(require('node:path').join(root,name),'utf8'),s=>require('node:crypto').createHash('sha256').update(s,'utf8').digest('hex'),require('./integer28.cjs'),fs.readFileSync(process.argv[3],'utf8'))
  process.stdout.write(JSON.stringify(x)+'\n')
 }
}
