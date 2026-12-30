'use strict';
// TRAIN-only subject-conditioned fixture, synthetic revisions, public provenance hashes.
const J=JSON.stringify
const verify=(x,m)=>{if(!x)throw Error(m)}
function prepare(C,B,read){
 const head=C.child(B,read),{E,M,z,core}=head.kit
 const hashes=['ee2134850a77bb0f2b55b1703970542b7e9af4016028015a48d248d9b91caa19','a44fe7b50cb8a6457040f9f1792d0bc4cb21f631b06cbc6630aa07100fb11948']
 const raw=['question','answers'].map((k,i)=>{
   let s=read('author/data/gold/train/id_'+k+'_metadata.jsonl')
   verify(E.sha(s)===hashes[i],'source');return s
 })
 const data=B.archive(E,z,...raw,null),manifest=JSON.parse(z['train_manifest.json'].text)
 for(let [k,h] of Object.entries(data.parts))verify(h===manifest.parts[k+'.jsonl'].sha256,'projection')
 let pools={}
 for(let [index,r]of data.rows.entries()){
   let ss=r.obj.sentence_texts,base=M.run(ss,'edited'),ids=new Map()
   for(let [t,line] of ss.entries()){
      for(let a of E.spans(line))if(!ids.has(a))ids.set(a,ids.size)
      if(t<1||t>=9||line.length>180||!(/^[A-Za-z][\x20-\x7e]+$/.test(line)))continue
      for(let a of Object.keys(r.labels[t])){
         if(!ids.has(a)||!/^[a-z]+(?: [a-z]+){0,2}$/.test(a)||a.length>40)continue
         let b=base.rank[ids.get(a)][t].length?'primary':'empty'
         let key=r.topic+':'+b
         let order=E.sha('office-27|'+J([ss.slice(0,t+1),a]))
         ;(pools[key]??=[]).push({a,index,t,order})
      }
   }
 }
 let seen=new Set(),cases=[],gold=[],counts={}
 for(let key of Object.keys(pools).sort((x,y)=>x.split(':')[1].localeCompare(y.split(':')[1])||x.localeCompare(y))){
    let q=pools[key].sort((a,b)=>a.order<b.order?-1:a.order>b.order?1:0),n=0
    for(let sample of q){
      if(seen.has(sample.index))continue
      seen.add(sample.index);cases.push(sample)
      if(++n===4)break
    }
    counts[key]=n
 }
 verify(cases.length>0,'cases')
 const inputs=cases.map(({a,index,t},j)=>{
   let r=data.rows[index],ss=r.obj.sentence_texts.slice(0,t+1)
   let prep=j%2?'on the desk':'on the shelf'
   let label=a.replace(/^(the|a|an) /,'')
   let edit='Place the '+label+' '+prep+'.'
   let reject=j%2?'Do not move the '+label+' to the drawer.':'I object to moving the '+label+' to the drawer.'
   let unsure=j%2?'Place the '+label+' on the desk or on the shelf.':'I am undecided between the desk and the shelf for the '+label+'.'
   let polite='Please '+ss.at(-1)[0].toLowerCase()+ss.at(-1).slice(1)
   gold.push([new Set(r.labels[t][a].map(x=>x[1])),new Set(['on '+prep.split(' ').at(-1)])])
   return {a,ss,edit,reject,unsure,polite}
 })
 return {inputs,gold,head,core,counts}
}
function generate(head,inputs){
 function model(ss){
   let z=head.session(ss)
   while(z.advance()){}
   verify(z.generation()==='e5','generation')
   return z
 }
 return inputs.map(({a,ss,edit,reject,unsure,polite},i)=>{
   let full=model(ss.concat(edit,reject,unsure)),alt=model(ss.slice(0,-1).concat(polite)),t=ss.length-1
   let turns=[
     ['BASE',ss[t],full.query(t,a)],
     ['VIEW',polite,alt.query(t,a)],
     ['EDIT',edit,full.query(t+1,a)],
     ['QUERY',reject,full.query(t+2,a)],
     ['QUERY',unsure,full.query(t+3,a)],
     ['QUERY','Unlisted subject',full.query(t+3,'unlisted fictional subject')],
     ['READ','View saved history at the current revision.',null],
     ['UNDO','Undo revision R1.',null],
     ['STALE','Read history for the old revision R1.',null],
     ['REPEAT','Repeat the same undo at revision R1.',null],
     ['READ','Show baseline history after undo.',null]]
   full.revoke();alt.revoke()
   return turns.map(([op,line,value],step)=>{
      const xs=value?(value.primary.length?value.primary:value.proposal):[],raw=xs[0]||''
      const weak=!!raw&&!/\b(?:not|never|nor|or|maybe|don't)\b|\?/i.test(line)
      const explicit=/^(place|move|put) (?:the )?[a-z ]+ (?:on|in|under) (?:the )?[a-z]+[.]$/i.test(line)
      let action=['READ','STALE'].includes(op)?'READ':['UNDO','REPEAT'].includes(op)?'UNDO':!weak?'ASK':op==='BASE'?'SET':op==='VIEW'?'VIEW':!explicit?'ASK':op==='EDIT'?'SET':'VIEW'
      let val=action==='SET'||action==='VIEW'?raw:''
      verify(!val||/^[a-z0-9][a-z0-9 '-]{0,120}$/.test(val),'cell text')
      return {step,op,line,action,val,xs,weak}
   })
 })
}
function summarize(pre,session,readback=null){
 let result={quota:pre.counts,total:session.length,phases:[],polite_changes:0,revisions_changed:0,undo_equal:0,verified_consumer:!!readback}
 for(let j=0;j<11;j++){
   let z={raw:0,lexical:0,shown:0,defined:0,raw_core:0,raw_strict:0,raw_five:0,shown_core:0,shown_strict:0,stored_core:0,stored_strict:0}
   session.forEach((a,i)=>{
     let x=a[j],base=a[0].val,edit=a[2].val
     let stored=j<2||j>=7?base:edit||base,shown=x.val
     let history=(j===6||j===10)?stored:'',origin=history?(j===6&&edit?'T2':'T0'):''
     let revision=!edit||j<2?'R0':j<7?'R1':'R2',requested=j===6||j===10?revision:j>=7?'R1':'-'
     if(readback){
       let y=readback[11*i+j]
       verify(y[0]==='C'+String(i+1).padStart(3,'0')&&y[1]===pre.inputs[i].a&&y[2]==='T'+j&&y[3]===x.action&&y[4]===x.val&&y[5]===shown&&y[6]===history&&y[7]===origin&&y[8]===requested,'reopen')
       shown=y[5];if(j===6||j===10)stored=y[6]
     }
     if(j===1&&a[0].val!==shown)result.polite_changes++
     if(j===2&&base!==stored)result.revisions_changed++
     if(j===10&&base===stored)result.undo_equal++
     z.raw+=Number(x.xs.length>0);z.lexical+=Number(x.weak);z.shown+=Number(!!shown)
     if(j<3||j===10){
       let goal=pre.gold[i][j===2?1:0]
       let good=v=>!!v&&[...goal].some(w=>pre.core(v)===pre.core(w))
       z.defined++
       if(j!==10){z.raw_core+=Number(good(x.xs[0]));z.raw_strict+=Number(goal.has(x.xs[0]));z.raw_five+=Number(x.xs.some(good))}
       z.shown_core+=Number(good(shown));z.shown_strict+=Number(goal.has(shown));z.stored_core+=Number(good(stored));z.stored_strict+=Number(goal.has(stored))
     }
   })
   result.phases.push(z)
 }
 return result
}
function desktopInput(pre,rows){
 return rows.flatMap((a,i)=>a.map(v=>['C'+String(i+1).padStart(3,'0'),pre.inputs[i].a,'T'+v.step,v.action,v.val,v.line,v.step===6?(a[2].val?'R1':'R0'):v.step===10?(a[2].val?'R2':'R0'):v.step>=7?'R1':'-']))
}
if(typeof module!=='undefined'&&module.exports){
 module.exports={prepare,generate,summarize,desktopInput}
 if(require.main===module){
   let fs=require('node:fs'),path=require('node:path'),[code,author,out,back]=process.argv.slice(2)
   let pre=prepare(require('./child_openpi.cjs'),require('./openpi_bound.cjs'),k=>{let [base,...parts]=k.split('/');return fs.readFileSync(path.join(({code,author})[base],...parts),'utf8')})
   let r=generate(pre.head,pre.inputs)
   if(!back)fs.writeFileSync(out,J(desktopInput(pre,r)),{flag:'wx',mode:0o600})
   process.stdout.write(J(summarize(pre,r,back?JSON.parse(fs.readFileSync(back,'utf8')):null))+'\n')
 }
}
