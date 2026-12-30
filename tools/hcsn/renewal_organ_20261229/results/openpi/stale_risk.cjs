'use strict';
const J=JSON.stringify
const ok=(b,k)=>{if(!b)throw Error(k)}
const modes=['always','lexical','ground','link','unique','exact','consensus','blank']
const costs=[1,4,9,19]
function count(){
 return {n:0,available:0,answered:0,correct:0,strict:0,wrong:0,unlabeled:0,empty:0,
    delayed:0,delayed_correct:0,delayed_strict:0,delayed_wrong:0,delayed_unlabeled:0,over_two:0}
}
function record(d,answer,old,t,gold,core){
 d.n++
 if(gold)d.available++
 if(!answer)d.empty++
 if(!answer&&!old)return
 let s=answer||old.val
 if(answer)d.answered++
 else{d.delayed++;d.over_two+=Number(t-old.t>2)}
 let a=answer?'':'delayed_'
 if(!gold){d[a+'unlabeled']++;return}
 let correct=gold.some(x=>core(x[1])===core(s)),strict=gold.some(x=>x[1]===s)
 d[a+'correct']+=Number(correct)
 d[a+'strict']+=Number(strict)
 d[a+'wrong']+=Number(!correct)
}
function bounds(d,fall,exact){
 let v=k=>d[k]+(fall?d['delayed_'+k]:0)
 let c=v(exact?'strict':'correct'),u=v('unlabeled'),n=d.answered+(fall?d.delayed:0),w=n-c-u
 ok(c>=0&&w>=0&&u>=0,'partition')
 return {n,c,w,u,minimumErrors:w,maximumErrors:w+u,
   reward:costs.map(k=>[c-k*(w+u),c+u-k*w]),
   knownReward:costs.map(k=>c-k*w)}
}
function assess(C,B,read,synthetic=true){
 let head=C.child(B,read),{E,M,z,core}=head.kit
 const raw=['question','answers'].map((k,i)=>{
   let s=read('author/data/gold/train/id_'+k+'_metadata.jsonl')
   ok(E.sha(s)===['ee2134850a77bb0f2b55b1703970542b7e9af4016028015a48d248d9b91caa19','a44fe7b50cb8a6457040f9f1792d0bc4cb21f631b06cbc6630aa07100fb11948'][i],'train')
   return s
 })
 let D=B.archive(E,z,...raw,null),manifest=JSON.parse(z['train_manifest.json'].text)
 for(let [k,v]of Object.entries(D.parts))ok(v===manifest.parts[k+'.jsonl'].sha256,'partition')
 const aa=raw[1].trim().split('\n')
 const stats={},stress=[],counts={annotated:0,other:0,unavailable:0,observed:0,active:0,priorOnly:0,repeated:0}
 function add(tag,mode,answer,back,t,gold){
   let bucket=stats[tag]??={}
   let c=bucket[mode]??=count()
   record(c,answer,back,t,gold,core)
 }
 for(let r of D.rows){
   let ss=r.obj.sentence_texts
   let page=head.build(ss),prior=Object.fromEntries(modes.map(m=>[m,new Map()])),old=new Set(),ids=new Map(),pool=[]
   for(let t=0;t<ss.length;t++){
     let s=ss[t],w=E.mark(s),row=page.tape[t]
     for(let e of E.spans(s))if(!ids.has(e))ids.set(e,ids.size)
     ok(ids.size===row.length,'slots')
     let active=M.occurrence(w,ids),verb=w.slice(0,5).find(x=>M.MOVE.has(x))||w[0]||''
     let explicit=M.candidates(w,verb,true,false).filter(v=>v.kind===1&&!['from','off','of','by'].includes(v.prep))
     let places=new Set(explicit.map(v=>core(v.value)))
     let negative=/\b(not|never|nor|don't|without|avoid|stop|refuse|cannot)\b/i.test(s)
     let ambiguous=/\b(or|either|maybe|perhaps|unsure|possibly|undecided)\b|\?/i.test(s)
     let weak=!/\b(?:not|never|nor|or|maybe|don't)\b|\?/i.test(s)
     let reference=JSON.parse(aa[r.p[t].a-1]),other=new Set()
     ok(reference.id===r.p[t].id,'official order')
     for(let f of reference.answers_metadata){
       if(E.norm(f.attr)==='location'){counts.annotated++;ok(D.valid(E.norm(f.after)),'unknown location')}
       else{counts.other++;other.add(E.norm(f.entity))}
     }
     for(let e of Object.keys(r.labels[t]))if(!ids.has(e))counts.unavailable++
     for(let [e,i]of ids){
       let g=Object.hasOwn(r.labels[t],e)?r.labels[t][e]:null
       let a=row[i].e5[0]||'',hot=active.has(e),key=J([e,E.norm(s)]),repeat=old.has(key)
       old.add(key)
       if(repeat)counts.repeated++
       if(g){
          counts.observed++
          if(hot)counts.active++;else counts.priorOnly++
          if(/^[a-z]+(?: [a-z]+){0,2}$/.test(e)&&e.length<=40)pool.push({e,token:E.sha('retained-v1|'+J([ss.slice(0,t+1),e]))})
       }
       let good=!!a&&weak&&!negative&&!ambiguous&&hot&&M.MOVE.has(verb)
       let linked=good&&explicit.some(v=>core(v.value)===core(a)&&active.get(e).some(([lo,hi])=>v.i>=hi&&!w.slice(hi,v.i).some(q=>/[.;!?]/.test(q))))
       let unique=linked&&places.size===1,exact=unique&&explicit.some(v=>v.value===a)
       let agree=exact&&['fixed','same_off','strong'].every(k=>row[i][k][0]===a)
       let admit={always:true,lexical:weak,ground:good,link:linked,unique,exact,consensus:agree,blank:false}
       let tags=['visible']
       if(hot)tags.push('active')
       if(g){
          tags.push('labeled',hot?'labeled_active':'labeled_prior')
          if(g.every(([before,after])=>D.valid(before)&&core(before)!==core(after)))tags.push('labeled_changed')
          if(g.some(([before,after])=>D.valid(before)&&core(before)===core(after)))tags.push('labeled_possible_same')
       }else if(other.has(e))tags.push('other_attribute_only')
       else tags.push('no_matching_attribute')
       if(!explicit.length)tags.push('no_extracted_destination')
       if(negative)tags.push('negative_marker')
       if(ambiguous)tags.push('choice_marker')
       if(repeat)tags.push('repeated_clause')
       for(let m of modes){
          let current=admit[m]?a:'',back=prior[m].get(e)
          for(let tag of tags)add(tag,m,current,back,t,g)
          if(current)prior[m].set(e,{val:current,t})
       }
     }
   }
   if(pool.length)stress.push(pool.sort((x,y)=>x.token<y.token?-1:x.token>y.token?1:0)[0])
 }
 ok(counts.observed+counts.unavailable===1894&&stats.visible.always.n===82719,'denominators')
 let intervals={}
 for(let tag of ['visible','labeled','active','other_attribute_only']){
    intervals[tag]={}
    for(let m of modes){
       let d=stats[tag][m]
       intervals[tag][m]={current:bounds(d,false,false),currentStrict:bounds(d,false,true),withOld:bounds(d,true,false),withOldStrict:bounds(d,true,true)}
    }
 }
 let samples=stress.sort((a,b)=>a.token<b.token?-1:a.token>b.token?1:0).slice(0,96)
 return {scope:'TRAIN only',counts,costs,stats,intervals,stressPool:stress.length,stress:synthetic?challenge(head,samples):null}
}

function challenge(head,samples){
 const stages=['relocate','nothing','not','object','choice','indirect_choice','undo_words','duplicate_words','repeat_id','older_revision','undo_command','review_after_undo']
 const sums=Object.fromEntries(stages.map(k=>[k,{n:0,raw:0,raw_matches:0,lexical:0,explicit:0,unsafe_fallback:0,old_only:0,unsafe_visible_wrong:0,
    shown:0,shown_wrong:0,mutations:0,staleBlocks:0,duplicateBlocks:0}]))
 for(let {e}of samples){
   let name=e.replace(/^(?:the|a|an) /,'')
   let base='Place the '+name+' on the desk.',move='Place the '+name+' on the shelf.'
   const text=[move,'Notice the color of the '+name+'.','Do not place the '+name+' on the shelf.',
     'I object to putting the '+name+' on the shelf.','Place the '+name+' on the shelf or on the desk.',
     'I am undecided between the desk and the shelf for the '+name+'.','Undo that last move.',move]
   let z=text.map((s,i)=>{
      // Each challenge is a separate fork. Never infer the next challenge from synthetic gold.
      let ss=i===6||i===7?[base,move,s]:[base,s]
      let r=head.build(ss)
      return r.tape.at(-1)[r.names.indexOf(e)]?.e5?.[0]||''
   })
   function attempt(kind,s,raw,old,want,shown,changed,block=''){
      let d=sums[kind]
      d.n++
      d.raw+=Number(!!raw)
      d.raw_matches+=Number(!!want&&raw===want)
      d.lexical+=Number(!!raw&&!/\b(?:not|never|nor|or|maybe|don't)\b|\?/i.test(s))
      d.explicit+=Number(!!raw&&/^(place|move|put) (?:the )?[a-z ]+ (?:on|in|under) (?:the )?[a-z]+[.]$/i.test(s)&&!/\b(?:not|never|nor|or|maybe|don't)\b|\?/i.test(s))
      let unsafe=raw||old
      d.unsafe_fallback+=Number(!!unsafe)
      d.old_only+=Number(!raw&&!!old)
      d.unsafe_visible_wrong+=Number(!!unsafe&&unsafe!==want)
      d.shown+=Number(!!shown)
      d.shown_wrong+=Number(!!shown&&shown!==want)
      d.mutations+=Number(changed)
      if(block==='stale')d.staleBlocks++
      if(block==='duplicate')d.duplicateBlocks++
   }
   // State is initialized by a synthetic explicit edit. The observer sees a current
   // answer only if an exact command, key, revision and state transition allow it.
   function document(){
      let previous='on desk',state=previous,rev=0,seen=new Set()
      return function(event){
        let ans='',reason='',prior=state
        if(seen.has(event.id))reason='duplicate'
        else if(event.rev!==rev)reason='stale'
        else{
          seen.add(event.id)
          if(event.op==='draft'&&event.text===move&&event.raw){
             previous=state;state=event.raw;ans=state;rev++
          }else if(event.op==='undo'&&rev===1){
             state=previous;rev++;ans=state
          }else if(event.op==='read')ans=state
        }
        return {ans,state,changed:prior!==state,rev,reason}
      }
   }
   for(let i=0;i<8;i++){
      let use=document(),expected=i===0?'on shelf':''
      let r=use({id:'a',op:'draft',text:text[i],rev:0,raw:z[i]})
      let old='on desk'
      if(i===6||i===7){
        // A word-only "undo" lacks the structured request. A repeated request must not apply twice.
        use=document()
        let a=use({id:'a',op:'draft',text:move,rev:0,raw:'on shelf'})
        old=a.state
        r=use({id:i===7?'a':'b',op:'draft',text:text[i],rev:1,raw:z[i]})
      }
      attempt(stages[i],text[i],z[i],old,expected,r.ans,r.changed,r.reason)
      if(i)ok(!r.ans&&!r.changed,'scope')
   }
   let live=document(),initial={id:'x',rev:0,op:'draft',text:move,raw:'on shelf'}
   let a=live(initial),b=live(initial),c=live({id:'y',rev:0,op:'read'}),d=live({id:'z',rev:1,op:'undo'}),f=live({id:'w',rev:2,op:'read'})
   ok(a.rev===1&&b.reason==='duplicate'&&c.reason==='stale'&&d.state==='on desk'&&f.ans==='on desk','ledger')
   for(let [label,x,want]of [['repeat_id',b,''],['older_revision',c,''],['undo_command',d,'on desk'],['review_after_undo',f,'on desk']])
      attempt(label,'','',label==='review_after_undo'?'on desk':'on shelf',want,x.ans,x.changed,x.reason)
 }
 return sums
}
if(typeof module!=='undefined'&&module.exports){
 module.exports={assess}
 if(require.main===module){
  let fs=require('node:fs'),path=require('node:path'),[code,author]=process.argv.slice(2)
  let rd=k=>{let [d,...s]=k.split('/');return fs.readFileSync(path.join(({code,author})[d],...s),'utf8')}
  process.stdout.write(J(assess(require('./child_openpi.cjs'),require('./openpi_bound.cjs'),rd))+'\n')
 }
}
