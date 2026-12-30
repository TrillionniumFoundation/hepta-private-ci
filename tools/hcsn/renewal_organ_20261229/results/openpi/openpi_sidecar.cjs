'use strict';
function sidecarKit(bound,read) {
 const {engine,safeHead,implicit,shift}=bound, E=engine(),z={}
 const pin=(k,h)=>{let s=read(k);if(h&&E.sha(s)!==h)throw Error('identity '+k);return s}
 function check(b,msg){if(!b)throw Error(msg)}
 for(let k of ['openpi_model.py','openpi_ports.json','openpi_score.py','openpi_program.json'])z[k]={text:pin('code/'+k)}
 for(let [k,h]of Object.entries(JSON.parse(z['openpi_program.json'].text)))pin('code/'+k,h)
 pin('code/openpi_score.py','da488b082d84fc0a32b85a778036814e6b6e4a7920150d737db23aba6ede2dd0')
 const ports=JSON.parse(z['openpi_ports.json'].text),M=E.coreBuild(z['openpi_model.py'].text,ports)
 const metric=z['openpi_score.py'].text
 const adp=[...metric.split('ADP=')[1].split('key=lambda')[0].matchAll(/'([^']+)'/g)].map(x=>x[1]).sort((a,b)=>b.length-a.length)
 function core(x){
   let s=E.norm(x),p=adp.find(f=>s.startsWith(f+' '))
   return (p?s.slice(p.length+1):s).replace(/^(the|a|an) /,'')
 }
 const valid=s=>!!s&&!!core(s)&&!['?','-'].includes(core(s))
 const H=safeHead({E,M,core,valid},ports,implicit,shift)
 const freeze=x=>{if(x&&typeof x=='object'&&!Object.isFrozen(x)){for(let y of Object.values(x))freeze(y);Object.freeze(x)}return x}
 const modes=['keep','short','prior','alias1','alias5','union','alias_first','index1','cap1','cap2','cap3','cap2_prior','index_single','cap_single','alias_single']
 const weights={article:9,alias:5,direct:6,end:5,first:3,link:4,prepositional:-6,stop:-7}
 function step(old,t,names,visible,s){
    let w=E.mark(s),seen=M.occurrence(w,names),offers=[]
    let slots=[...names.keys()]
    check(slots.length===visible.length,'size')
    for(let [e,j] of names){
      let x=visible[j]
      check(JSON.stringify(x.parent)===JSON.stringify(old.rank[j][t]),'parent rank')
      if(x.parent.length||!seen.has(e))continue
      let a=e.split(' '),article=['a','an','the'].includes(a[0])&&a.length>1
      let noun=article?a.slice(1).join(' '):e
      let k=article?names.get(noun):undefined
      let alias=k===undefined||!seen.has(noun)?[]:old.rank[k][t]
      if(!alias.length&&!x.short.length&&!x.short_prior.length)continue
      let best=-100
      for(let [l,r] of seen.get(e)){
         let v=w[l-1]||'',after=w[r]||''
         let val=Number(article)*weights.article+Number(!!alias.length)*weights.alias+
              Number(M.MOVE.has(v))*weights.direct+Number(r===w.length||M.STOP.has(after)||!E.word.test(after))*weights.end+
              Number(l<=2)*weights.first+Number(M.PRE.has(after))*weights.link+Number(M.PRE.has(v))*weights.prepositional+
              Number(a.slice(article?1:0).some(v=>M.STOP.has(v)))*weights.stop
         best=Math.max(best,val)
      }
      let union=[...new Set([...x.short,...alias])].slice(0,5)
      let alias_first=[...new Set([...alias,...x.short])].slice(0,5)
      let variant=[...new Set([...x.short_prior,...alias])].slice(0,5)
      offers.push({j,best,short:x.short,prior:x.short_prior,alias1:alias.slice(0,1),alias5:alias,union,alias_first,
        index1:union,cap1:union,cap2:union,cap3:union,cap2_prior:variant,index_single:union.slice(0,1),cap_single:union.slice(0,1),alias_single:alias.slice(0,1)})
    }
    let out={keep:[]}
    for(let mode of modes.slice(1)){
       let cap=mode.endsWith('_single')?1:mode.startsWith('cap')?+mode[3]:mode==='index1'?1:Infinity
       let items=offers.filter(x=>x[mode].length)
       if(mode.startsWith('cap')||mode==='alias_single')items.sort((a,b)=>b.best-a.best||a.j-b.j)
       out[mode]=items.slice(0,cap).map(x=>[x.j,x[mode]])
       for(let [j,p]of out[mode])check(!old.rank[j][t].length&&seen.has(slots[j])&&p.length<=5,'write scope')
    }
    return out
 }
 // The primary object is immutable. No implicit merge and no externally supplied mapping.
 // Restrict optional previews to the exact subject explicitly requested at a visible prefix.
 function build(sentences){
   check(Array.isArray(sentences)&&sentences.length&&sentences.every(x=>typeof x=='string'),'input')
   let ss=Object.freeze([...sentences]),primary=freeze(M.run(ss,'edited'))
   let trace=H.forward({sentence_texts:ss}),names=new Map(),ids=[],tape=[]
   for(let t=0;t<ss.length;t++){
      for(let a of E.spans(ss[t]))if(!names.has(a))names.set(a,names.size)
      ids.push(names.size)
      tape.push(step(primary,t,names,trace[t],ss[t]))
   }
   freeze(tape)
   let revoked=false
   function preview(t,subject,mode){
     if(revoked||!Number.isInteger(t)||t<0||t>=ss.length||typeof subject!=='string'||!modes.includes(mode))return null
     let j=names.get(E.norm(subject))
     if(j===undefined||j>=ids[t])return null
     let rank=primary.rank[j][t]
     let extra=rank.length?[]:(tape[t][mode].find(x=>x[0]===j)?.[1]||[])
     return freeze({rank,extra})
   }
   return Object.freeze({primary,preview,revoke:()=>{revoked=true;return primary}})
 }
 return {build,modes,weights,M,E,z,core,pin,check}
}

function sidecarCheck(bound,read){
 let {build,modes,M,E,z,weights,pin,core,check}=sidecarKit(bound,read)
 let str=JSON.stringify
 z['openpi_grid.py']={text:pin('code/openpi_grid.py')}
 let qa=['id_question_metadata.jsonl','id_answers_metadata.jsonl'].map((k,i)=>pin('author/data/gold/train/'+k,['ee2134850a77bb0f2b55b1703970542b7e9af4016028015a48d248d9b91caa19','a44fe7b50cb8a6457040f9f1792d0bc4cb21f631b06cbc6630aa07100fb11948'][i]))
 let data=bound.archive(E,z,...qa,null),manifest=JSON.parse(pin('code/train_manifest.json'))
 check(Object.keys(data.parts).length===3,'partition count')
 for(let [k,h]of Object.entries(data.parts))check(manifest.parts[k+'.jsonl'].sha256===h,'partition')
 let test=build(['Place the notebook on the desk.', 'Move the notebook to the shelf.'])
 check(test.preview(0,'the notebook','cap2').extra[0]==='on desk','first')
 check(test.preview(0,'shelf','cap2')===null&&test.preview(1,'shelf','cap2')!==null,'future')
 check(test.preview(1,'the notebook','cap2').extra[0]==='on shelf','second')
 check(test.preview(0,'the desk','cap2').extra.length>0,'spurious')
 check(test.preview(1,'notebook','cap2').extra.length===0,'retain')
 check(test.preview(1,'notebook','missing')===null,'bad mode')
 check(test.preview(-1,'notebook','cap2')===null,'bad time')
 let snapshot=str(test.primary),bad=0,leak=test.preview(0,'the notebook','cap2')
 for(let f of [()=>test.primary.rank[0][0].push('bad'),()=>{test.primary.state[0][0]='bad'},()=>test.primary.events.pop(),()=>leak.extra.pop()]){
    try{f()}catch{bad++}
 }
 check(bad===4&&str(test.primary)===snapshot,'mutable')
 check(test.revoke()===test.primary&&test.revoke()===test.primary&&test.preview(0,'the notebook','cap2')===null,'revoke')
 check(leak.extra.length>0,'copies remain')
 let duplicate=['in desk','on desk']
 check(duplicate[1]!==duplicate[0]&&core(duplicate[1])===core(duplicate[0]),'strict collision')
 let checks={pages:0,steps:0,visible_cells:0,future_cells:0,nonempty:0,full_unique:0,core_collision_lists:0,empty:0,empty_with_label:0,visible_targets:0,
   active_targets:0,active_empty_targets:0,old_candidates:0,primary_roundtrips:0,prefix_roundtrips:0,prefix_previews:0,
   blocked_mutations:bad,revoked:0,synthetic_direction_collision:true,synthetic_nonmoving_subject_gets_offer:true,previous_preview_cannot_be_recalled:true}
 let results={},byTopic={},pairs={}
 for(let [a,b]of [['alias_first','union'],['union','short'],['cap1','index1'],['cap_single','index_single'],['alias_single','cap_single'],['cap2','cap1'],['cap3','cap2'],['cap2','cap2_prior'],['short','prior']])pairs[a+'/'+b]={first:[0,0],core:[0,0],strict:[0,0],changed_slots:0,old_nonempty_removed_or_changed:0}
 for(let m of modes)results[m]={total:data.counts.targets,first:0,core:0,strict:0,filled:0,added:0,max_slots_per_step:0,steps_with_offer:0,offered_labeled:0,offered_unlabeled:0,
                         annotated_miss:0,core_gain:0,strict_gain:0,losses:0,positive_pages:0,negative_pages:0}
 for(let r of data.rows){
   let ss=r.obj.sentence_texts,names=r.obj.participants,block=build(ss),base=M.run(ss,'edited')
   check(str(base)===str(block.primary),'primary')
   checks.primary_roundtrips++;checks.pages++
   let delta=Object.fromEntries(modes.map(m=>[m,0]))
   let topic=byTopic[r.topic]??={}
   let ids=new Map()
   for(let t=0;t<ss.length;t++){
      checks.steps++
      for(let s of E.spans(ss[t]))if(!ids.has(s))ids.set(s,ids.size)
      check(str([...ids.keys()])===str(names.slice(0,ids.size)),'causal id')
      let pref=build(ss.slice(0,t+1))
      let earlier={rank:base.rank.slice(0,ids.size).map(x=>x.slice(0,t+1)),state:base.state.slice(0,ids.size).map(x=>x.slice(0,t+2)),events:base.events.slice(0,t+1)}
      check(str(earlier)===str(pref.primary),'prefix')
      checks.prefix_roundtrips++
      let count=Object.fromEntries(modes.map(k=>[k,0]))
      let truth=r.labels[t],live=M.occurrence(E.mark(ss[t]),ids)
      for(let [j,name]of names.entries()){
         if(j>=ids.size){checks.future_cells++;check(block.preview(t,name,'union')===null,'future');continue}
         checks.visible_cells++
         let rank=base.rank[j][t]
         if(rank.length)checks.nonempty++;else checks.empty++
         checks.full_unique+=Number(new Set(rank).size===5&&rank.length===5)
         checks.core_collision_lists+=Number(new Set(rank.map(core)).size<new Set(rank).size)
         checks.old_candidates+=rank.length
         let tagged=Object.hasOwn(truth,name)
         if(tagged){
            checks.visible_targets++
            if(!rank.length)checks.empty_with_label++
            if(live.has(name)){checks.active_targets++;if(!rank.length)checks.active_empty_targets++}
         }
         let tags=tagged?truth[name]:[]
         let gold=new Set(tags.map(x=>x[1])),norm=new Set([...gold].map(core))
         let ok=v=>norm.has(core(v)),strict=v=>gold.has(v)
         let oldfirst=!!rank.length&&ok(rank[0]),oldcore=rank.some(ok),oldstrict=rank.some(strict)
         let outcome={}
         for(let m of modes){
            let v=block.preview(t,name,m)
            check(str(v)===str(pref.preview(t,name,m)),'prefix preview');checks.prefix_previews++
            check(str(v.rank)===str(rank)&&(!rank.length||!v.extra.length),'retention')
            let q=v.rank.length?v.rank:v.extra
            let g=results[m],u=topic[m]??={core_gain:0,strict_gain:0,losses:0}
            if(v.extra.length){
                check(live.has(name),'not active')
                g.filled++;g.added+=v.extra.length;count[m]++
                if(tagged)g.offered_labeled++;else g.offered_unlabeled++
            }
            let first=!!q.length&&ok(q[0]),hit=q.some(ok),exact=q.some(strict)
            outcome[m]={first,core:hit,strict:exact,rank:q}
            if(!tagged)continue
            g.first+=Number(first);g.core+=Number(hit);g.strict+=Number(exact)
            if(first<oldfirst||hit<oldcore||exact<oldstrict){g.losses++;u.losses++}
            if(hit&&!oldcore){g.core_gain++;u.core_gain++}
            if(exact&&!oldstrict){g.strict_gain++;u.strict_gain++}
            if(v.extra.length&&!hit)g.annotated_miss++
            delta[m]+=Number(hit)-Number(oldcore)
         }
         for(let [name,d]of Object.entries(pairs)){
            let [a,b]=name.split('/').map(x=>outcome[x]);if(str(a.rank)!==str(b.rank)){d.changed_slots++;if(b.rank.length)d.old_nonempty_removed_or_changed++}
            for(let k of ['first','core','strict'])if(a[k]!==b[k])d[k][a[k]?0:1]++
         }
      }
      for(let m of modes){
        let g=results[m]
        g.steps_with_offer+=Number(!!count[m]);g.max_slots_per_step=Math.max(g.max_slots_per_step,count[m])
        if(m.startsWith('cap')||m==='index1'||m.endsWith('_single'))check(count[m]<=(m==='index1'||m.endsWith('_single')?1:+m[3]),'budget')
      }
   }
   check(block.revoke()===block.primary&&str(base)===str(block.primary)&&block.preview(0,names[0],'alias5')===null,'discard')
   checks.revoked++
   for(let m of modes){if(delta[m]>0)results[m].positive_pages++;if(delta[m]<0)results[m].negative_pages++}
 }
 check(results.keep.core===526&&results.keep.strict===462&&results.short.core===542&&results.short.strict===472&&checks.old_candidates===72920,'old aggregate')
 for(let g of Object.values(results)){
   check(!g.losses&&!g.negative_pages&&g.filled===g.offered_labeled+g.offered_unlabeled&&g.offered_labeled===g.core_gain+g.annotated_miss,'change')
 }
 return {counts:data.counts,checks,weights,results,byTopic,pairs}
}

if(typeof module!=='undefined'&&module.exports){
 module.exports={sidecarKit,sidecarCheck}
 if(require.main===module){
   let fs=require('node:fs'),path=require('node:path')
   let [code,author]=process.argv.slice(2)
   let dirs={code,author}
   let read=k=>{let [root,...parts]=k.split('/');return fs.readFileSync(path.join(dirs[root],...parts),'utf8')}
   process.stdout.write(JSON.stringify(sidecarCheck(require('./openpi_bound.cjs'),read),null,1)+'\n')
 }
}
