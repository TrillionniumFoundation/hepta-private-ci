'use strict';
// Handwritten numerical slice, using the 5-clock address carrier and the explicit
// HCSN b,r equations from mq_synapse.py and core_small.py. No optimizer.
const J=JSON.stringify,F=Math.fround
const ok=(x,m)=>{if(!x)throw Error(m)}
function transition(pre){
 const d1=5/9,d2=(1+4*d1)/9,s=2/3,h=(3*d2-s*d1)/(3-s),j=2*(d2-h),k=1+2*(1-d2)
 const w=3*j/5,u=(j+6*w)/5,b=(k/2+u-w)/3,a=k/4-b-u
 const clip=x=>Math.max(0,Math.min(1,x)),dt=F(.525),x=F(F(.825)-pre),y=Math.max(x,0),z=Math.exp(-y),zz=z*z,t=-Math.expm1(-y)
 const call=clip(t*t*((a/b)*(2+z)+(u/b)*(3+2*z+zz))+(w/b)*(y*zz*zz-t))
 const put=clip((1+3*y)*Math.exp(-3*y))
 const hit=clip(x>=0?(.625+.5*y)*zz:1-.375*Math.exp(2*x))
 const lam=.5+hit,eq=.5/lam,steady=(3*call+9*put+4*eq*hit)/16,db=Math.exp(-.75*dt),da=Math.exp(-lam*dt)
 const gap=(lam-.75)*dt
 const integ=dt*(Math.abs(gap)<1e-4?db*(1+gap*(-.5+gap*(1/6-gap/24))):(gap>=0?db:da)*(-Math.expm1(-Math.abs(gap)))/Math.abs(gap))
 const g=.75*.25*hit*integ
 return [F(db),F(g),F(-Math.expm1(-.75*dt)*steady-g*eq),F(da),F(-Math.expm1(-lam*dt)*eq)]
}
function tape(width,erase=false){
 let mag=F(Math.sqrt(width)/8),norm=F(Math.sqrt(F(F(15*F(mag*mag))/width+F(1e-6))))
 let input=F(mag/norm),inv=Math.sqrt(15/64+1e-6)*8/Math.sqrt(width)
 let drive=F(32*inv),gate=F(256*inv),peak=F(F(gate*input)-128)
 ok(peak>100,'role gate')
 let lut={}
 for(let i of [-2,0,2])lut[i]=transition(F(i*F(input*drive)-32))
 let z=new Float32Array(4096*41)
 for(let c=0;c<4096;c++){
   for(let i=0;i<41;i++){
     let v=.5,r=.5,slot=Math.floor(i/10),bit=i%10
     for(let t=0;t<5;t++){
       if(erase)v=r=.5
       let pulse=t<2&&bit<6&&((c>>>(6*t+bit))&1)
       let index=i===40?0:(pulse?1:-1)+(t===slot?1:-1)
       let [db,g,rb,da,ra]=lut[index]
       v=F(F(F(db*v)+F(g*r))+rb)
       r=F(F(da*r)+ra)
     }
     z[41*c+i]=F(6*(v-.375))
   }
 }
 return {z,drive,gate,peak}
}
function materialize(weights,sha){
 let all={},report={},fields={}
 for(let [width,depth]of [[1024,24],[2048,30],[2560,38]]){
   let run=tape(width),dead=tape(width,true),z=run.z
   let obs=report[depth]={width,depth,gate:run.peak,driveCoefficient:run.drive,gateCoefficient:run.gate,fields:{}}
   let assign=fields[depth]={}
   for(let [name,w]of Object.entries(weights)){
     ok(w.length===12&&w.every(Number.isInteger),'twelve')
     let row=Array(41).fill(0)
     for(let i=0;i<12;i++){
       let column=i<6?i:i+4
       row[column]=w[i]*Math.sqrt(depth)/(z[41*(1<<i)+column]-z[column])
     }
     row[40]=-row.slice(0,40).reduce((x,y)=>x+y)
     assign[name]=row=row.map(F)
     let signErr=0,peak=0,erasedPeak=0,nonzeroErased=0
     function read(t,c){
       let v=0
       for(let j=0;j<41;j++)v=F(v+F(t[41*c+j]*row[j]))
       return F(v*F(depth**-.5))
     }
     let cells=new Int16Array(4096)
     for(let c=0;c<4096;c++){
       let v=read(z,c),gone=read(dead.z,c),expected=w.reduce((q,u,i)=>q+u*((c>>i)&1),0)
       peak=Math.max(peak,Math.abs(v-expected));erasedPeak=Math.max(erasedPeak,Math.abs(gone))
       cells[c]=Math.round(v)
       if(Math.round(gone)!==0)nonzeroErased++
       signErr+=Number((cells[c]>0)!==(expected>0))
       ok(cells[c]===expected&&Math.abs(v-expected)<.25&&Math.abs(gone)<.25,'readout')
     }
     let identity=sha(J([...cells]))
     if(all[name])ok(all[name].identity===identity,'width disagreement')
     else all[name]={identity,cells}
     obs.fields[name]={peak,erasedPeak,signErr,nonzeroErased,identity,coefficients:w,readout:sha(J(row))}
   }
 }
 return {all,report,fields}
}
const POLAR={
 boundary:[12,14,0,8,16,12,2,10,-18,-30,-30,-7],
 recall:[2,2,4,16,10,4,4,0,0,-14,-30,-7],

 place:[12,10,10,2,8,-20,-2,4,10,14,-42,-9],
 link:[4,6,10,4,2,10,4,12,-4,4,2,-5],
 subject:[8,14,6,8,4,8,-8,-6,10,4,8,-17],
 direct:[16,12,10,4,8,10,4,4,-14,-30,-24,-7],
 context:[8,8,6,4,18,14,8,6,10,-22,-24,-9],
 restore:[4,6,2,4,14,12,6,6,8,-12,-24,-9]
}
const NAMES={
 boundary:'surface destination typed short explicit_assoc same_clause direct_hint seen_here source self invalid one',
 recall:'explicit typed noun knowledge prior_subject prior_donor prior_destination prev_step repeats source self one',

 place:'explicit typed target follows leading source modifier default prior shared self one',
 link:'before near clause destination active previous same_slot cross_slot typed_source moving focus one',
 subject:'mentioned article exact_donor after_move short noun_end left_adp function_word seen_recent imperative one_noun one',
 direct:'surface destination typed short explicit_assoc same_clause direct_hint seen_here source self invalid one',
 context:'explicit typed noun knowledge prior_subject prior_donor prior_destination prev_step repeats source self one',
 restore:'explicit typed noun knowledge prior_subject prior_donor prior_destination prev_step repeats source self one'
}

function onlyTrain(bound,read){
 const e=bound.engine(),z={},pins={"openpi_model.py":"9b7dfdf77d2bf6cf9e65f11701073481c29952309d6b26cc06f682e16ad3dc59","openpi_ports.json":"96f2b4cd874feabc637dba9a5949b63369281fc7f5b64e75d4dd258ffc0884ea","openpi_grid.py":"a348223fe4d435d06495561e59ecce7fd494f76db698d8ccd1f37bdfcbace815","openpi_score.py":"da488b082d84fc0a32b85a778036814e6b6e4a7920150d737db23aba6ede2dd0","train_manifest.json":"1c93f2a0b1e3030c392e7ff6278222218120a4c17d4c1cb038efe56058916d86"}
 for(let [k,h]of Object.entries(pins)){
   let s=read('code/'+k)
   ok(e.sha(s)===h,k)
   z[k]={text:s}
 }
 let adp=[...z['openpi_score.py'].text.split('ADP=')[1].split('key=lambda')[0].matchAll(/'([^']+)'/g)].map(x=>x[1]).sort((a,b)=>b.length-a.length)
 function core(v){
   let x=e.norm(v),f=adp.find(s=>x.startsWith(s+' '))
   return (f?x.slice(f.length+1):x).replace(/^(a|an|the) /,'')
 }
 return {M:e.coreBuild(z['openpi_model.py'].text,JSON.parse(z['openpi_ports.json'].text)),z,E:e,core}
}

const generations=['root','strong','e1','e2','e3','e4','e5']
const plan=[null,null,['direct','context',true],['direct','context',false],['boundary','context',false],['boundary','restore',false],['boundary','recall',false]]

const arms=[...generations,'g1','g2','g3','g4','g5','same_off','same_repeat','narrow','narrow_static','narrow_fixed','fixed','no_history','directions','cap2','cap2_static','cap2_index','first','rule1']
function child(bound,read){
 let kit=onlyTrain(bound,read),{M,E,core}=kit,ports=JSON.parse(kit.z['openpi_ports.json'].text)
 let q=materialize(POLAR,E.sha),{all}=q
 let parameters=read('code/child_planes.json')
 ok(E.sha(parameters)==='c1b6af9eec3fb5481b22e66f594b0da030ee5d462a9ee516ae73087e7a17c6ec','fixed planes')
 let frozen=JSON.parse(parameters)
 for(let d of [24,30,38])for(let k of Object.keys(POLAR)){
   ok(frozen.verification[d].fields[k].identity===all[k].identity,'plane')
   ok(J(frozen.projection[d][k])===J(q.fields[d][k]),'projection')
 }
 const score=(field,...bits)=>{ok(bits.length===11,'arity');return all[field].cells[M.code(bits)]}
 const valid=v=>!!v&&!!core(v)&&!['?','-'].includes(core(v))
 const linked={...M,table:v=>{
   let k=['place','link'].find(k=>J(POLAR[k])===J(v))
   ok(k,'assignment');return all[k].cells
 }}
 const head=bound.safeHead({E,M:linked,core,valid},ports,bound.implicit,bound.shift)
 const defaults=['in hand','in bowl','on table','in container','on counter','in water','on floor','in bag','on surface','in place']
 const noun=e=>e.replace(/^(a|an|the) /,'')
 const fixed=(a,v,k=5)=>{
   let out=a.slice()
   for(let s of v)if(out.length<k&&!out.includes(s))out.push(s)
   return out
 }
 const prefix=(a,b)=>a.length<=b.length&&a.every((x,i)=>b[i]===x)
 function gather(w){
   let verb=w.slice(0,5).find(x=>M.MOVE.has(x))||w[0]||''
   let q=M.candidates(w,verb,true,false).map(x=>({v:x.value,lo:x.i,hi:x.j,prep:x.prep||'',surface:x.kind===1}))
   for(let k=0;k<w.length;k++){
     let p=w[k]
     if(!M.PRE.has(p))continue
     let a=k+1
     while(a<w.length&&(M.ART.has(w[a])||/^\d+$/.test(w[a])))a++
     for(let j=a;j<Math.min(w.length,a+4);j++){
       if(!E.word.test(w[j])||M.STOP.has(w[j]))break
       if(!M.clean(w[j])||M.BAN.has(w[j]))continue
       let sp=w.slice(a,j+1).join(' '),plain=M.form(sp,p)
       let r=[plain,p+' '+w.slice(k+1,j+1).join(' '),sp]
       for(let v of new Set(r))q.push({v,lo:a,hi:j+1,prep:p,surface:true,variant:v!==plain})
     }
   }
   for(let [verbs,places]of bound.implicit)if(verbs.some(x=>w.includes(x)))for(let v of places)q.push({v,knowledge:true})
   return q.filter(x=>valid(x.v))
 }
 const installed=plan.map(v=>v&&[all[v[0]].cells,all[v[1]].cells,v[2]])
 function edited(c,initial,slot,drop=false,repeat=false){
    if(!c.recipe||initial.length>=5||slot[2]&&!c.live)return initial
    let [A,B,local]=slot,rank=[]
    for(let [v,a,b,zero,allowed]of c.recipe){
       if((drop||local)&&!allowed)continue
       rank.push([A[a]+B[(drop||local)?zero:b],v])
    }
    rank.sort((p,q)=>q[0]-p[0])
    let bad=initial.map(core)
    let y=rank.find(([w,v])=>!initial.includes(v)&&(repeat||!bad.includes(core(v))))||rank.find(([w,v])=>!initial.includes(v))
    return y?initial.concat(y[1]):initial
 }
 function build(ss){
   ok(Array.isArray(ss)&&ss.every(x=>typeof x==='string'),'visible sentences only')
   let primary=M.run(ss,'edited'),snap=J(primary),trace=head.forward({sentence_texts:ss})
   let ids=new Map(),names=[],memo=new Map(),past=[],tape=[]
   for(let t=0;t<ss.length;t++){
     let s=ss[t],w=E.mark(s),local=gather(w)
     for(let e of E.spans(s))if(!ids.has(e)){ids.set(e,names.length);names.push(e)}
     let live=M.occurrence(w,ids),imperative=w.slice(0,4).some(x=>M.MOVE.has(x))
     let updates=new Map(),step=[],order=[]
     let shared=[...new Set(local.filter(c=>c.surface&&!c.variant&&!['from','of','off','through'].includes(c.prep)).map(c=>c.v))].slice(0,4)
     for(let [e,i]of ids){
       let x=trace[t][i],old=primary.rank[i][t],active=live.has(e),stem=noun(e)
       ok(J(old)===J(x.parent),'parent')
       let donor=stem!==e&&live.has(stem)?primary.rank[ids.get(stem)][t]:[]
       let strong=old.length||!active?old:fixed(x.short,donor)
       let out=Object.fromEntries(arms.map(k=>[k,strong]))
       out.root=old;step.push(out)
       if(active){
         let source=old.length?old:strong
         if(source.length&&(!updates.has(stem)||old.length))updates.set(stem,{values:source.slice(0,3),t})
       }
       if(old.length||strong.length===5)continue
       let ws=e.split(' '),edge=ws.at(-1)
       if(!M.clean(edge)&&!M.typed(edge))continue
       let mark=live.get(e)?.[0]||[-1,-1],left=w[mark[0]-1]||'',right=w[mark[1]]||''
       let prev=memo.get(stem),age=prev?t-prev.t:1000000,recent=age<=2
       let attr=[active,stem!==e,donor.length>0,M.MOVE.has(left),ws.length<=2,!E.word.test(right)||M.STOP.has(right),M.PRE.has(left),ws.slice(stem===e?0:1).some(k=>M.STOP.has(k)),false,imperative,ws.length===1]
       let neutral=score('subject',...attr)
       attr[8]=recent
       let weight=score('subject',...attr)
       // The eligible mask is common to all cost-matched controls. No last-place value is used here.
       if(neutral<-25)continue
       let candidates=new Map()
       function place(v){let u=candidates.get(v);if(!u){u={v};candidates.set(v,u)}return u}
       for(let l of local){
         let u=place(l.v)
         if(l.surface&&(!u.surface||l.lo>=mark[1]&&l.lo<u.lo)||!u.surface&&!u.local)Object.assign(u,l)
         u.local=true
       }
       for(let v of defaults)place(v).base=true
       if(recent)for(let [rank,v]of prev.values.entries()){
         let c=place(v);c.prior=true;c.donor=rank===0;c.recent=age===1
       }
       for(let a of past.slice(-2))for(let v of a.v){
          let c=place(v);c.scene=true
          if(a.t===t-1)c.recent=true
       }
       let values=[],staticScores=[],simple=[];out.recipe=[];out.live=active
       for(let l of candidates.values()){
          let v=l.v,c=core(v),typed=M.typed(c.split(' ').at(-1)),self=c===e||c===stem
          if(self)continue
          let target=l.surface&&!['from','of','off','through'].includes(l.prep)
          let after=active&&l.lo>=mark[1],clause=after&&!w.slice(mark[1],l.lo).some(k=>['.',',','!',';'].includes(k))
          let invalid=l.variant||l.lo!==undefined&&active&&l.hi>mark[0]&&l.lo<mark[1]
          let source=l.prep==='from'||l.prep==='off'
          let a=M.code([l.surface,target,typed,c.split(' ').length<=2,after,clause,l.knowledge,l.local,source,self,invalid])
          let now=all.direct.cells[a]
          let attr=[l.surface,typed,c.split(' ').length===1,l.knowledge,false,false,false,false,false,source,self]
          let zero=M.code(attr),no=score('context',...attr)
          attr.splice(4,5,l.prior,l.donor,l.scene,l.recent,l.local&&(l.prior||l.scene))
          let dynamic=score('context',...attr),restore=score('restore',...attr)
          out.recipe.push([v,a,M.code(attr),zero,!!(l.local||l.base)])
          if(l.local||l.base){
            staticScores.push([now+no,v]);simple.push(v)
          }
          values.push([now+dynamic,v,now+restore])
       }
       let labels=a=>a.sort((p,q)=>q[0]-p[0]).map(p=>p[1])
       let st=labels(staticScores),dyn=labels(values.slice()),late=labels(values.map(x=>[x[2],x[1]]))
       function pick(rank,list,literal=false){
         if(rank.length===5)return rank
         let keys=rank.map(core),v=list.find(k=>!rank.includes(k)&&(literal||!keys.includes(core(k))))
         if(!v)v=list.find(k=>!rank.includes(k))
         ok(v,'fallback')
         return rank.concat(v)
       }
       let first=active?pick(strong,st):strong
       out.g1=first
       for(let r=2;r<=5;r++)out['g'+r]=pick(out['g'+(r-1)],r<4?dyn:late)
       function complete(sel,strict=false){
         let z=first
         while(z.length<out.g5.length)z=pick(z,sel,strict)
         return z
       }
       out.no_history=complete(st)
       out.fixed=complete(simple)
       out.directions=first
       for(let r=2;r<=5;r++)out.directions=pick(out.directions,r<4?dyn:late,true)
       for(let h=2;h<generations.length;h++)out[generations[h]]=edited(out,out[generations[h-1]],installed[h])
       for(let h=2;h<generations.length;h++){
          out.same_off=edited(out,out.same_off,installed[h],true)
          out.same_repeat=edited(out,out.same_repeat,installed[h],false,true)
       }
       ok(out.e5.length===out.same_off.length&&out.e5.length===out.same_repeat.length,'matched ablation')
       for(let r=1;r<=5;r++)ok(out['e'+r].length===out['g'+r].length,'cost')
       ok(J(out.e1)===J(out.g1)&&J(out.e2)===J(out.g2),'shared')
       if(stem!==e&&stem.split(' ').every(x=>M.clean(x)&&!M.BAN.has(x))){
         out.narrow=out.e5;out.narrow_static=out.no_history;out.narrow_fixed=out.fixed
       }
       out.first=pick(strong,dyn);out.rule1=pick(strong,st)
       for(let k of ['no_history','fixed','directions'])ok(out[k].length===out.g5.length,'equal candidate budget')
       ok(out.first.length===out.rule1.length,'one slot')
       order.push({i,weight,neutral})
     }
     for(let [key,column,v]of [['cap2','weight','first'],['cap2_static','neutral','rule1'],['cap2_index',null,'rule1']]){
       let rank=order.slice()
       if(column)rank.sort((a,b)=>b[column]-a[column]||a.i-b.i)
       for(let {i}of rank.slice(0,2))step[i][key]=step[i][v]
     }
     for(let c of step){
        for(let k of arms)ok(c[k].length<=5&&prefix(c.root,c[k])&&(!c.root.length||c.root===c[k]),'inherited exact')
        for(let j=1;j<generations.length;j++)ok(prefix(c[generations[j-1]],c[generations[j]]),'append only')
     }
     tape.push(step)
     past.push({t,v:shared})
     for(let [stem,n]of updates)memo.set(stem,n)
   }
   ok(J(primary)===snap,'primary mutated')
   return {primary,tape,names}
 }
 function session(ss){
   let {primary,tape,names}=build(ss),pos=0,closed=false
   let bank=[]
   function advance(){
     if(closed||pos+1>=generations.length)return null
     pos++
     if(installed[pos])bank.push(installed[pos])
     return generations[pos]
   }
   function undo(){
     if(closed||!pos)return null
     if(installed[pos])ok(bank.pop()===installed[pos],'withdraw bank')
     return generations[--pos]
   }
   const freeze=x=>{if(x&&typeof x==='object'&&!Object.isFrozen(x)){for(let y of Object.values(x))freeze(y);Object.freeze(x)}return x}
   freeze(primary)
   return Object.freeze({
     primary,generation:()=>closed?null:generations[pos],
     advance,undo,
     revoke:()=>{closed=true;bank.length=0;return primary},
     query(t,s){
       if(closed||!Number.isInteger(t)||typeof s!=='string')return null
       let c=tape[t]?.[names.indexOf(E.norm(s))]
       if(!c)return null
       let rank=pos?c.strong:c.root
       for(let slot of bank)rank=edited(c,rank,slot)
       return freeze({primary:c.root,proposal:c.root.length?[]:rank.slice()})
     }
   })
 }
 return {build,session,kit}
}

function evaluate(bound,read){
 let model=child(bound,read),{M,E,z,core}=model.kit
 let raw=['question','answers'].map((v,j)=>{
   let s=read('author/data/gold/train/id_'+v+'_metadata.jsonl')
   ok(E.sha(s)===['ee2134850a77bb0f2b55b1703970542b7e9af4016028015a48d248d9b91caa19','a44fe7b50cb8a6457040f9f1792d0bc4cb21f631b06cbc6630aa07100fb11948'][j],'source')
   return s
 })
 let data=bound.archive(E,z,...raw,null),parts=JSON.parse(z['train_manifest.json'].text)
 for(let [k,v]of Object.entries(data.parts))ok(v===parts.parts[k+'.jsonl'].sha256,'training projection')
 const pairs=['e1/strong','e2/e1','e3/e2','e4/e3','e5/e4','e5/strong','strong/root','e3/g3','e4/g4','e5/g5','e5/fixed','e5/same_off','e5/same_repeat','e5/no_history','narrow/strong','narrow/narrow_static','narrow/narrow_fixed','g1/strong','g2/g1','g3/g2','g4/g3','g5/g4','g5/strong','g5/fixed','g5/no_history','g5/directions','cap2/cap2_static','cap2/cap2_index','first/rule1','cap2/strong','first/strong']
 const totals={},change={},checks={pages:0,full_primary:0,visible:0,steps:0,old_nonempty:0,query_reversals:0,revoked:0,exact_prefixes:0,targets:0,available_targets:0,empty_targets:0,strict_options:0,core_options:0}
 for(let k of arms)totals[k]={top:0,top_strict:0,core:0,strict:0,core_only:0,strict_options:0,core_options:0,
    strict_complete:0,core_complete:0,core_duplicate_lists:0,repeated_core:0,exact_duplicate_lists:0,full:0,
    offers:0,offer_lists:0,unlabeled_candidates:0,unlabeled_lists:0,annotated_lists:0,annotated_miss:0,distinct:0}
 for(let p of pairs)change[p]={core:[0,0],top:[0,0],strict:[0,0],top_strict:[0,0],core_options:[0,0],strict_options:[0,0],
     positive_pages:0,negative_pages:0,changed_views:0,removed_or_changed_prefixes:0,slots_grown:0,cost_delta:0}
 let topics={}
 for(let r of data.rows){
   let ss=r.obj.sentence_texts
   let {primary,tape,names}=model.build(ss)
   let direct=M.run(ss,'edited')
   ok(J(primary)===J(direct)&&J(names)===J(r.obj.participants),'identity')
   checks.full_primary++;checks.pages++
   let delta=Object.fromEntries(pairs.map(k=>[k,0])),topic=topics[r.topic]??=Object.fromEntries(arms.map(k=>[k,[0,0]]))
   let count=0
   for(let [t,row]of tape.entries()){
     checks.steps++
     let truth=r.labels[t]
     for(let labels of Object.values(truth)){
        let terms=new Set(labels.map(x=>x[1])),nouns=new Set([...terms].map(core))
        checks.targets++;checks.strict_options+=terms.size;checks.core_options+=nouns.size
     }
     for(let [i,v] of row.entries()){
       checks.visible++
       let name=names[i],target=Object.hasOwn(truth,name),options=target?truth[name]:[]
       if(v.root.length)checks.old_nonempty++
       if(target){checks.available_targets++;if(!v.root.length)checks.empty_targets++}
       let words=new Set(options.map(x=>x[1])),nouns=new Set([...words].map(core)),views={},stats={}
       for(let k of arms){
         let a=v[k],o=totals[k],extra=a.length-v.root.length
         let key=J(a)
         if(!Object.hasOwn(views,key)){
            let strict=new Set(a),meaning=new Set(a.map(core))
            let st=new Set([...strict].filter(x=>words.has(x))),co=new Set([...meaning].filter(x=>nouns.has(x)))
            views[key]={top:!!a.length&&nouns.has(core(a[0])),top_strict:!!a.length&&words.has(a[0]),core:!!co.size,strict:!!st.size,
                    core_options:co,strict_options:st,distinct:meaning.size,texts:strict.size}
         }
         let h=stats[k]=views[key]
         o.distinct+=h.distinct
         o.core_duplicate_lists+=Number(a.length>h.distinct)
         o.repeated_core+=a.length-h.distinct
         o.exact_duplicate_lists+=Number(a.length>h.texts)
         o.full+=Number(a.length===5)
         if(extra){
           o.offers+=extra;o.offer_lists++
           if(target){o.annotated_lists++;o.annotated_miss+=Number(!h.core)}
           else{o.unlabeled_lists++;o.unlabeled_candidates+=extra}
         }
         if(target){
           for(let name of ['top','top_strict','core','strict'])o[name]+=Number(h[name])
           o.core_only+=Number(h.core&&!h.strict)
           o.core_options+=h.core_options.size;o.strict_options+=h.strict_options.size
           o.core_complete+=Number(h.core_options.size===nouns.size)
           o.strict_complete+=Number(h.strict_options.size===words.size)
           topic[k][0]+=Number(h.core);topic[k][1]+=Number(h.strict)
         }
       }
       for(let p of pairs){
         let [left,right]=p.split('/'),a=v[left],b=v[right],l=stats[left],h=stats[right],c=change[p]
         if(l===h)continue
         c.changed_views++
         c.removed_or_changed_prefixes+=Number(!b.every((x,j)=>a[j]===x))
         c.slots_grown+=Number(a.length>b.length)
         c.cost_delta+=a.length-b.length
         if(!target)continue
         for(let k of ['core','top','strict','top_strict'])if(l[k]!==h[k])c[k][l[k]?0:1]++
         for(let k of ['core_options','strict_options']){
           for(let x of l[k])if(!h[k].has(x))c[k][0]++
           for(let x of h[k])if(!l[k].has(x))c[k][1]++
         }
         delta[p]+=Number(l.core)-Number(h.core)
       }
     }
     for(let k of ['cap2','cap2_static','cap2_index']){
       let used=row.reduce((n,x)=>n+x[k].length-x.strong.length,0)
       if(k==='cap2')count=used
       ok(used===count&&used<=2,'per-step budget')
     }
   }
   for(let p of pairs){
     if(delta[p]>0)change[p].positive_pages++
     if(delta[p]<0)change[p].negative_pages++
   }
   // Fresh prefixes exercise the actual reversible query API independently.
   for(let t=0;t<ss.length;t++){
      let api=model.session(ss.slice(0,t+1))
      let stock=tape[t],n=stock.length
      ok(J(api.primary)===J({rank:primary.rank.slice(0,n).map(a=>a.slice(0,t+1)),
          state:primary.state.slice(0,n).map(a=>a.slice(0,t+2)),events:primary.events.slice(0,t+1)}),'causal parent')
      if(n<names.length)ok(api.query(t,names[n])===null,'future name')
      function test(){
         let k=api.generation()
         for(let [i,v]of stock.entries()){
           let x=api.query(t,names[i])
           ok(J(x.primary)===J(v.root)&&J(x.primary.length?x.primary:x.proposal)===J(v[k]),'causal rollback')
           checks.query_reversals++
         }
      }
      test()
      for(let j=1;j<generations.length;j++){ok(api.advance()===generations[j],'forward');test()}
      ok(api.advance()===null,'overflow')
      for(let j=generations.length-2;j>=0;j--){ok(api.undo()===generations[j],'backward');test()}
      ok(api.undo()===null&&api.revoke()===api.primary&&api.query(t,names[0])===null&&api.advance()===null,'revoke')
      checks.revoked++;checks.exact_prefixes++
   }
 }
 for(let p of pairs.filter(p=>['strong/root','e1/strong','e2/e1','e3/e2','e4/e3','e5/e4','e5/strong','g1/strong','g2/g1','g3/g2','g4/g3','g5/g4','g5/strong'].includes(p))){
    let c=change[p]
    ok(!c.removed_or_changed_prefixes&&!c.top[1]&&!c.top_strict[1]&&!c.strict[1]&&!c.core[1],'protection')
 }
 ok(totals.strong.core===545&&totals.strong.strict===475&&totals.strong.offers===14184,'strong')
 ok(checks.targets===1894&&checks.visible===82719,'training')
 return {scope:'TRAIN only, conditional retrieval',checks,totals,change,topics}
}
if(typeof module!=='undefined'&&module.exports){
 module.exports={materialize,POLAR,child,evaluate}
 if(require.main===module){
   let fs=require('node:fs'),path=require('node:path'),bound=require('./openpi_bound.cjs')
   let [code,author]=process.argv.slice(2)
   let rd=k=>{let [dir,...a]=k.split('/');return fs.readFileSync(path.join(({code,author})[dir],...a),'utf8')}
   process.stdout.write(J(evaluate(bound,rd))+'\n')
 }
}
