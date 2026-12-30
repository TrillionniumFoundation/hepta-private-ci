'use strict';
function engine(){
"use strict";
function assert(x,why){if(!x)throw Error(why)}
function sha(s){
 const a=[];for(const t of s){let x=t.codePointAt(0);if(x<128)a.push(x);else if(x<2048)a.push(192|x>>6,128|x&63);else if(x<65536)a.push(224|x>>12,128|(x>>6)&63,128|x&63);else a.push(240|x>>18,128|(x>>12)&63,128|(x>>6)&63,128|x&63)}
 const n=a.length*8;a.push(128);while(a.length%64!==56)a.push(0);a.push(0,0,0,0,(n>>>24)&255,(n>>>16)&255,(n>>>8)&255,n&255)
 let k=[],H=[];for(let j=2;k.length<64;j++){let prime=true;for(let i=2;i*i<=j;i++)if(j%i===0){prime=false;break}if(!prime)continue;k.push(Math.floor(Math.cbrt(j)*4294967296)|0);if(H.length<8)H.push(Math.floor(Math.sqrt(j)*4294967296)|0)}
 function r(x,y){return(x>>>y)|(x<<(32-y))}
 for(let j=0;j<a.length;j+=64){
  let w=new Int32Array(64)
  for(let i=0;i<16;i++){let p=j+4*i;w[i]=a[p]<<24|a[p+1]<<16|a[p+2]<<8|a[p+3]}
  for(let i=16;i<64;i++){let u=w[i-15],v=w[i-2];w[i]=w[i-16]+(r(u,7)^r(u,18)^(u>>>3))+w[i-7]+(r(v,17)^r(v,19)^(v>>>10))}
  let [A,B,C,D,E,F,G,J]=H;
  for(let i=0;i<64;i++){let t1=J+(r(E,6)^r(E,11)^r(E,25))+((E&F)^(~E&G))+k[i]+w[i],t2=(r(A,2)^r(A,13)^r(A,22))+((A&B)^(A&C)^(B&C));J=G;G=F;F=E;E=(D+t1)|0;D=C;C=B;B=A;A=(t1+t2)|0}
  let z=[A,B,C,D,E,F,G,J];for(let i=0;i<8;i++)H[i]=(H[i]+z[i])|0
 }
 return H.map(x=>(x>>>0).toString(16).padStart(8,'0')).join('')
}
const norm=s=>s.normalize('NFKC').toLowerCase().replace(/ß/g,'ss').trim().replace(/\s+/g,' ')
const word=/^[a-z0-9]+(?:[-'][a-z0-9]+)*$/,words=s=>norm(s).match(/[a-z0-9]+(?:[-'][a-z0-9]+)*/g)||[]
function spans(s,max=3){
 let a=norm(s),w=Array.from(a.matchAll(/[a-z0-9]+(?:[-'][a-z0-9]+)*/g)),out=new Set()
 for(let i=0;i<w.length;i++)for(let j=i;j<w.length&&j<i+max;j++){
  if(i<j&&!/^\s+$/.test(a.slice(w[j-1].index+w[j-1][0].length,w[j].index)))break;
  out.add(a.slice(w[i].index,w[j].index+w[j][0].length))
 }return out
}
const mark=s=>norm(s).match(/[a-z0-9]+(?:[-'][a-z0-9]+)*|[,.:;!?()]/g)||[]
function coreBuild(py,ports,adp){
 let sets={}
 for(let [_,k,v]of py.matchAll(/^([A-Z]+)=lex\('([^']*)'\)/gm))sets[k]=new Set(v.split(' '))
 let {ART,PRO,PRE,JOIN,MOVE,AUX,VESSEL,SURFACE,ATTR,FLOW,BAN}=sets
 let STOP=new Set([ART,PRO,PRE,JOIN,MOVE,AUX].flatMap(x=>[...x]))
 let PHRASE=new Set(py.match(/^PHRASE=\{([^\n]*)\}/m)[1].split(',').map(x=>x.replace(/'/g,'')))
 let clean=x=>!STOP.has(x)&&!/^[0-9]+$/.test(x)&&x.length>1
 let base=x=>x.endsWith('ies')&&x.length>4?x.slice(0,-3)+'y':x.length>3&&x.endsWith('s')&&!/(ss|us|is)$/.test(x)?x.slice(0,-1):x
 let typed=x=>[x,base(x)].some(k=>VESSEL.has(k)||SURFACE.has(k))
 let useful=a=>{let u=a.split(' ');return u.every(x=>clean(x)||ATTR.has(x))&&clean(u.at(-1))&&!BAN.has(u.at(-1))}
 function form(x,p=''){
  let w=x.split(' ').at(-1)
  let t=['on','onto','over','against'].includes(p)?'on':
      ['under','below','near','outside','behind','around','between'].includes(p)?p:
      ['into','in','inside'].includes(p)?'in':x=='home'?'at':SURFACE.has(w)&&!['pan','dish'].includes(w)?'on':'in'
  return t+' '+x
 }
 function candidates(w,verb,morph,fill){
    let out=[],N=w.length
    function push(v,i,j,k,p='',mod=false){
      if(!v||STOP.has(v.split(' ').at(-1)))return;
      let value=['removed','outside','together'].includes(v)?v:form(v,p)
      out.push({value,core:v,i,j,kind:k,prep:p,typed:typed(v.split(' ').at(-1)),mod})
    }
    for(let k=0;k<N;k++){
      let p=w[k];if(!PRE.has(p)||['by','of','off'].includes(p))continue
      let i=k+1;while(i<N&&(ART.has(w[i])||/^\d+$/.test(w[i])))i++
      let j=i;while(j<N&&j-i<4&&(clean(w[j])||ATTR.has(w[j])))j++
      if(j<=i)continue;let edge=w[j-1]
      if(BAN.has(edge)||AUX.has(edge)&&!VESSEL.has(edge))continue
      let phrase=w.slice(i,j).join(' ')
      push(phrase,i,j,1,p,j-i>1&&!PHRASE.has(phrase))
      if(morph&&j-i>1){push(edge,j-1,j,1,p);if(j-i>=3)push(w.slice(j-2,j).join(' '),j-2,j,1,p,true)}
    }
    w.forEach((s,i)=>{if(typed(s)&&!BAN.has(s))push(s,i,i+1,2)})
    if(fill){
      let y=[]
      if(FLOW.has(verb))y.push('bowl')
      if(['get','take','grab','hold','pick','collect'].includes(verb))y.push('hand')
      if(['remove','discard','throw'].includes(verb))y.push('removed')
      if(['cook','heat','bake'].includes(verb))y.push(verb=='bake'?'oven':'pan')
      if(['serve','arrange'].includes(verb))y.push('plate')
      y.forEach(z=>push(z,-1,-1,3))
      for(let z of ['bowl','table','counter','hand','pan'])push(z,-1,-1,4)
    }
    return out
 }
 function occurrence(ws,visible){
   let by=new Map()
   ws.forEach((v,i)=>{
     if(!word.test(v))return
     for(let n=1;n<4;n++){
       if(i+n>ws.length||!word.test(ws[i+n-1]))break
       let a=ws.slice(i,i+n).join(' ')
       if(visible.has(a)){if(!by.has(a))by.set(a,[]);by.get(a).push([i,i+n])}
     }
   });return by
 }
 const table=w=>Int16Array.from({length:4096},(_,i)=>w.reduce((n,x,b)=>n+(i>>b&1)*x,0))
 const banks=Object.fromEntries(Object.entries(ports).map(([k,v])=>[k,table(v.assignment.coefficients)]))
 const code=bits=>bits.reduce((n,x,i)=>n+(x?1<<i:0),2048)
 function run(sentences,arm){
   let chosen=arm=='initial'?'emit':arm=='first'?'one':'two'
   let bank={...banks,emit:banks[chosen]}
   const V=(k,...bits)=>arm=='erased'?0:bank[k][code(bits)]
   let mem=new Map(),out=new Map(),focus=[],last='',when=-100,names=new Map()
   let morph=arm!='literal',history=arm!='sentence',scenes=history&&arm!='private'
   let rank=[],state=[],events=[]
   for(let t=0;t<sentences.length;t++){
     let s=sentences[t],clock=t+1
     for(let a of spans(s))if(!names.has(a))names.set(a,names.size)
     let w=mark(s),hits=occurrence(w,names)
     let action=w.slice(0,5).find(x=>MOVE.has(x))||w[0]||'',moves=MOVE.has(action)
     let pronoun=w.slice(0,5).some(x=>PRO.has(x)),foc=history?focus:[]
     let locs=candidates(w,action,morph,arm!='extract')
     let shared=scenes&&clock-when<=2?last:''
     let frame=[],current=new Map(),queue=[],scored=[],places=[]
     for(let [a,id]of names){
       let active=hits.has(a),old=history?out.get(a)||'-':'-',recent=mem.has(a)&&mem.get(a)>=clock-2
       let f=foc.includes(a)
       if(!active&&(!history||!(f||recent))||!useful(a)){current.set(a,[[],old]);continue}
       let coords=hits.get(a)||[[-1,-1]],n=a.split(' ').length
       let subj=-1e6,i=-2,j=-2
       for(let [u,v]of coords){
         let prev=u>0?w[u-1]:'',left=u-1
         while(left>=0&&(ART.has(w[left])||ATTR.has(w[left])||/^\d+$/.test(w[left])))left--
         let parent=left>=0?w[left]:'',done=v==w.length||v>=0&&(STOP.has(w[v])||!word.test(w[v]))
         let simple=n==1||PHRASE.has(a)
         let score=V('subject',active,active&&done,ART.has(prev),MOVE.has(parent)||u==1,
           ['and','or',',','of','with'].includes(parent),n>1&&ATTR.has(a.split(' ')[0]),
           PRE.has(parent)&&!['of','from'].includes(parent)||['to','into','on','in'].includes(prev),
           f,f&&pronoun,simple,n>1&&done&&(MOVE.has(parent)||ART.has(prev)))
         if(score>=subj){subj=score;i=u;j=v}
       }
       let guesses=locs.slice()
       for(let [p,k]of [[old,5],[shared,6]])if(p&&!['?','-'].includes(p))guesses.push({value:p,core:p.includes(' ')?p.slice(p.indexOf(' ')+1):p,i:-1,j:-1,kind:k,prep:'',typed:k==6,mod:false})
       let order=new Map()
       for(let l of guesses){
         let ex=l.kind==1,after=active&&l.i>=j,lead=l.i>=0&&l.j<=i&&l.i<=4,source=l.prep=='from'
         let me=a==l.core||morph&&base(a)==base(l.core)||active&&i<l.j&&j>l.i&&l.i>=0
         let target=ex&&!source&&!['between','near','behind'].includes(l.prep)
         let carries=l.kind==6&&FLOW.has(action)
         let q=V('place',ex,l.typed,target,after,lead,source,l.mod,l.kind==3,l.kind==5,carries,me)
         let linked=after&&!w.slice(j,l.i).some(x=>['.',';','!','?'].includes(x))
         let r=V('link',after,after&&l.i-j<5,linked,target,active&&l.i>=0,l.kind==5&&!active,
                l.kind==5&&!moves,carries,l.kind==2&&!after,moves&&l.i>=0,f&&l.kind==5)
         let score=arm=='fixed'?0:q+r
         if(!order.has(l.value)||order.get(l.value)[0]<score)order.set(l.value,[score,l])
       }
       let top=[...order.values()].sort((a,b)=>b[0]-a[0]).slice(0,5)
       if(!top.length){current.set(a,[[],old]);continue}
       let [v,l]=top[0],loc=l.value
       if(arm=='erased')v=0
       if(active)mem.set(a,clock);else if(!mem.has(a))mem.set(a,0)
       let use=V('commit',v>0,subj>0,moves,f,l.kind==1,l.kind==6,l.kind==5,loc==old,!active,loc=='removed',loc!=old)
       if(arm=='fixed')use=active?1:-1
       let val=use>0||active?loc:old
       current.set(a,[top.map(x=>x[1].value),val])
       if(active)scored.push([subj,id,a])
       if(l.kind==1&&v>0&&l.typed&&l.prep!='from')places.push([v,id,loc])
       if(subj>0&&val==loc&&v>0){
         let extra=V('emit',FLOW.has(action)||['store','serve','drop','set','hang','stick','attach','spread','apply','lay','push','arrange','slide','wrap','dip'].includes(action),
           moves,subj>=7,l.kind==1,l.typed,[3,4,5].includes(l.kind),loc==old,!active&&pronoun,f,typed(a.split(' ').at(-1)),n>1&&!PHRASE.has(a))
         let score=use+subj+Math.min(v,22);frame.push([score,id,loc])
         if((arm=='parent'?use:extra)>0)queue.push([score,id,loc])
       }
     }
     if(arm=='fixed'||arm=='erased')queue=[...current].filter(([a,[r]])=>hits.has(a)&&r.length).map(([a,[r]])=>[1,names.get(a),r[0]])
     const sort=(a,b)=>b[0]-a[0]||a[1]-b[1]
     events.push(queue.sort(sort).slice(0,3).map(([v,id,loc])=>[id,loc]))
     focus=scored.sort(sort).slice(0,3).filter(x=>x[0]>0).map(x=>x[2])
     if(places.length){last=places.sort(sort)[0][2];when=clock}
     else if(frame.length&&moves&&FLOW.has(action)){last=frame.sort(sort)[0][2];when=clock}
     for(let [a,[r,v]]of current){
       let id=names.get(a)
       out.set(a,v)
       if(!rank[id]){rank[id]=Array.from({length:t},()=>[]);state[id]=Array(t+1).fill('-')}
       rank[id].push(r);state[id].push(v)
     }
   }
   return {rank,state,events}
 }
 return {run,form,STOP,ART,PRO,PRE,JOIN,MOVE,AUX,VESSEL,SURFACE,ATTR,FLOW,BAN,clean,typed,base,occurrence,candidates,code,banks,table}
}
return {sha,norm,words,mark,spans,coreBuild,word}
}
function archive(E,src,qRaw,aRaw,locked){
const {norm,spans,sha}=E
let filter=src["openpi_grid.py"].text,metric=src['openpi_score.py'].text
let adp=[...metric.split('ADP=')[1].split('key=lambda')[0].matchAll(/'([^']+)'/g)].map(m=>m[1]).sort((a,b)=>b.length-a.length)
function core(x){
 let s=norm(x),p=adp.find(f=>s.startsWith(f+' '))
 return (p?s.slice(p.length+1):s).replace(/^(the|a|an) /,'')
}
const valid=s=>!!s&&!!core(s)&&!['?','-'].includes(core(s))
let yes=new RegExp(filter.split("ALLOW=re.compile(r'")[1].split("'")[0])
let no=new RegExp([...filter.split('BLOCK=re.compile(')[1].split('WORD=re.compile')[0].matchAll(/r'([^']+)'/g)].map(m=>m[1]).join(''))
let safe=new Set(['food and entertaining','home and garden','hobbies and crafts'])
let pages=new Map()
qRaw.trim().split('\n').forEach((l,i)=>{
 let d=JSON.parse(l),v=d.question_metadata
 if(!v.url||!v.topic||v.step_id==null||!v.query)return
 let u=norm(v.url)
 if(!pages.has(u))pages.set(u,[])
 pages.get(u).push({id:d.id,i:i+1,step:Number(v.step_id),text:v.query,topic:v.topic,url:v.url})
})
let filtered=new Map(),lookup=new Map()
for(let [url,p]of [...pages].sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:0)){
 p.sort((a,b)=>a.step-b.step)
 if(p.length<2||p.some((z,i)=>z.step!=i+1||z.topic!=p[0].topic)||!safe.has(norm(p[0].topic)))continue
 let title=url;try{title=decodeURIComponent(title)}catch{}
 let ss=p.map(v=>v.text)
 let txt=norm([title.replace(/[-_]/g,' '),...ss].join(' '))
 if(!yes.test(txt)||no.test(txt)||/@[a-z]|https?:\/\/|www\.|[0-9]{6,}/.test(norm(ss.join(' '))))continue
 let names=new Set();for(let t of ss)for(let s of spans(t))names.add(s)
 if(!names.size)continue
 let obj={sentence_texts:ss,participants:[...names]}
 let record={p,obj}
 filtered.set(url,record)
 let id=JSON.stringify(obj);if(!lookup.has(id))lookup.set(id,[]);lookup.get(id).push(record)
}
let rows=locked?locked.map(o=>{let a=lookup.get(JSON.stringify(o));if(a?.length!=1)throw Error('visible alignment');return a[0]}):[...filtered.values()]
let ids=new Map()
for(let {p}of rows)for(let d of p)ids.set(d.id,d)
aRaw.trim().split('\n').forEach((l,i)=>{
 let m=l.match(/(?:^\s*\{|,)\s*"id"\s*:\s*("(?:\\.|[^"\\])*")/)
 if(!m)throw Error('envelope')
 let d=ids.get(JSON.parse(m[1]));if(!d)return
 d.a=i+1
 let data=JSON.parse(l),labels=new Map()
 for(let {attr,entity,before,after}of data.answers_metadata){
   if(norm(attr)!='location'||!norm(entity)||!valid(after))continue
   let a=norm(entity),b=norm(before),z=norm(after)
   if(!labels.has(a))labels.set(a,new Set())
   labels.get(a).add(JSON.stringify([b,z]))
 }
 d.labels=Object.fromEntries([...labels.keys()].sort().map(k=>[k,[...labels.get(k)].map(JSON.parse).sort((a,b)=>a[0]<b[0]?-1:a[0]>b[0]?1:a[1]<b[1]?-1:a[1]>b[1]?1:0)]))
})
let topics={},counts={pages:rows.length,steps:0,slots:0,targets:0,alternatives:0}
for(let r of rows){
 let {p,obj}=r
 r.labels=p.map(x=>x.labels)
 if(r.labels.some(x=>!x))throw Error('missing')
 r.topic=norm(p[0].topic).replaceAll(' ','_')
 counts.steps+=p.length;counts.slots+=obj.participants.length
 for(let g of r.labels){counts.targets+=Object.keys(g).length;counts.alternatives+=Object.values(g).reduce((n,a)=>n+a.length,0)}
 let d={...obj,locations:r.labels,source:{url:p[0].url,ids:p.map(x=>x.id),question_lines:p.map(x=>x.i),answer_lines:p.map(x=>x.a)}}
 topics[r.topic]=(topics[r.topic]||'')+JSON.stringify(d)+'\n'
}
return {rows,core,valid,counts,parts:Object.fromEntries(Object.entries(topics).map(([k,v])=>[k,sha(v)]))}
}
function missing({rows,core,valid,E,M},arms){
 const {spans,norm,words}=E
 const has=(s,t)=>[...s].some(x=>t.has(x))
 const morph=a=>words(a).filter(x=>!['the','a','an'].includes(x)).map(M.base).join(' ')
 const last=a=>M.base(words(a).at(-1)||'')
 const set=(s,f)=>new Set([...s].map(f))
 let out={}
 function add(tag,key,flag=true){
  let dict=out[tag]||(out[tag]={})
  dict[key]=(dict[key]||0)+Number(!!flag)
 }
 rows.forEach(({obj,labels},i)=>{
   let names=obj.participants,visible=new Set(),sentences=obj.sentence_texts.map(norm),phrases=sentences.map(s=>spans(s,Infinity))
   let prior=new Set(),ownPrior=names.map(()=>new Set())
   labels.forEach((truth,t)=>{
      for(let q of spans(sentences[t]))visible.add(q)
      let prefix=sentences.slice(0,t+1),seen=new Set(phrases.slice(0,t+1).flatMap(x=>[...x])),future=new Set(phrases.slice(t+1).flatMap(x=>[...x]))
      let preMorph=set(seen,morph),slotMorph=set(visible,morph),bag=new Set(prefix.flatMap(words).map(M.base))
      let vals=names.map(()=>new Set()),sr=names.map(()=>new Set()),ranked=names.map(()=>new Set()),ev=names.map(()=>new Set())
      for(let arm of arms){
        let z=arm[i]
        names.forEach((e,j)=>{
          let p=z.state[j][t+1]
          if(valid(p)){sr[j].add(core(p));vals[j].add(norm(p))}
          z.rank[j][t].forEach(x=>{ranked[j].add(core(x));vals[j].add(norm(x))})
        })
        z.events[t].forEach(([j,x])=>{ev[j].add(core(x));vals[j].add(norm(x))})
      }
      let all=new Set(vals.flatMap(x=>[...x].map(core))),across=new Set([...all,...prior])
      for(let [name,options]of Object.entries(truth)){
        let exact=set(options,q=>q[1]),keys=set(exact,core),id=names.indexOf(name),view=visible.has(name)
        let raw=vals[id]||new Set(),local=set(raw,core),hit=has(local,keys)
        if(hit&&!view)throw Error('causality')
        let slot=view?'visible':id>=0?'future':seen.has(name)?'longer_than_three':slotMorph.has(morph(name))?'article_or_suffix':
         prefix.some(x=>x.includes(name))?'substring_or_punctuation':words(name).length>1&&morph(name).split(' ').every(w=>bag.has(w))?'tokens_unjoined':
         words(name).length>1&&bag.has(last(name))?'head_only':'unresolved'
        let status=!view?'slot_gap':hit?'hit':'visible_miss'
        let place=has(keys,phrases[t])?'current':has(keys,seen)?'past':has(keys,future)?'future_only':
         [...keys].some(k=>prefix.some(s=>s.includes(k)))?'substring_only':has(set(keys,morph),preMorph)?'article_or_suffix':
         [...keys].some(k=>morph(k)&&morph(k).split(' ').every(w=>bag.has(w)))?'tokens_unjoined':
         [...keys].some(k=>words(k).some(w=>bag.has(M.base(w))))?'partial':'absent'
        add('partition',status);add('slot',slot);add('location_'+status,place)
        let ceiling={
          total:true,visible:view,original_core:hit,original_strict:has(raw,exact),only_after_stripping:hit&&!has(raw,exact),
          state:view&&has(sr[id],keys),rank:view&&has(ranked[id],keys),event:view&&has(ev[id],keys),
          strict_copy_prefix:has(exact,seen),core_copy_prefix:has(keys,seen),
          visible_copy_prefix:view&&has(keys,seen),visible_copy_three:view&&has(keys,visible),visible_copy_current:view&&has(keys,phrases[t]),
          same_step_any_slot:view&&has(keys,all),same_slot_ever:view&&(hit||has(keys,ownPrior[id])),
          all_prefix_outputs:view&&has(keys,across),any_output_or_copy:view&&(has(keys,across)||has(keys,seen)),
          original_or_copy:view&&(hit||has(keys,seen)),all_prefix_outputs_ignore_entity:has(keys,across),
          any_output_or_copy_ignore_entity:has(keys,across)||has(keys,seen)
        }
        for(let [k,v]of Object.entries(ceiling))add('ceilings',k,v)
        if(status!='visible_miss')continue
        let label=has(keys,all)?'other_slot_now':has(keys,ownPrior[id])?'same_slot_before':has(keys,prior)?'other_slot_before':has(keys,seen)?'raw_prefix_copy':'remaining'
        add('visible_miss_disjoint',label)
        let d={empty:!local.size,other_slot_now:has(keys,all),same_slot_before:has(keys,ownPrior[id]),any_before:has(keys,prior),
          extra_preposition:has(set(local,core),set(keys,core)),article_or_suffix:has(set(local,morph),set(keys,morph)),
          same_final_token:has(set(local,last),set(keys,last)),token_overlap:has(new Set([...local].flatMap(words)),new Set([...keys].flatMap(words)))}
        for(let [k,v] of Object.entries(d))add('visible_miss_overlapping',k,v)
        if(label=='remaining')add('unresolved_visible',place)
      }
      for(let x of all)prior.add(x)
      vals.forEach((v,j)=>v.forEach(q=>ownPrior[j].add(core(q))))
   })
 })
 return out
}
function newHead(data,ports,implicit,shift){
 let {rows,E,M,core,valid}=data,{norm,mark,spans,word}=E
 let {candidates,MOVE,PRE,ART,PRO,JOIN,BAN,typed,clean,occurrence,table,code,banks,form}=M
 let weights={};let tuned={...banks}
 for(let [name,delta]of Object.entries(shift)){
   let original=ports[name].assignment.coefficients
   let edited=original.map((v,i)=>v+delta[i])
   tuned[name]=table(edited)
   let flips=0
   for(let i=2048;i<4096;i++)flips+=Number((tuned[name][i]>0)!=(banks[name][i]>0))
   weights[name]={original,edited,delta,flips}
 }
 const boundary=new Set([...PRE,...JOIN,',',';','.','?','!',':','(',')'])
 const parts=new Set('top edge surface interior exterior side middle center back front bottom corner end base lid rim left right inside outside'.split(' '))
 function recover(w){
    let N=w.length,acts=new Set(w.filter(k=>MOVE.has(k))),act=w.slice(0,5).find(k=>MOVE.has(k))||w[0]||''
    let q=candidates(w,act,true,false).map(l=>[l.value,l.i,l.j,l.prep,l.kind==1,false,l.mod])
    for(let k=0;k<N;k++){
      let p=w[k];if(!PRE.has(p)&&p!='with')continue
      let lo=k+1
      while(lo<N&&(ART.has(w[lo])||/^\d+$/.test(w[lo])))lo++
      let hi=lo;while(hi<N&&hi-lo<5&&!boundary.has(w[hi])&&word.test(w[hi]))hi++
      if(hi==lo)continue
      for(let j=lo+1;j<=hi;j++){
        let edge=w[j-1];if(PRO.has(edge)||BAN.has(edge)||MOVE.has(edge)||edge.length<2)continue
        for(let i of [...new Set([lo,j-1,Math.max(lo,j-2)])].sort((a,b)=>a-b))
         q.push([form(w.slice(i,j).join(' '),p),i,j,p,true,false,j<hi||i>lo])
      }
      if(lo+2<N&&parts.has(w[lo])&&w[lo+1]=='of'){
        let tail=lo+2;while(tail<N&&ART.has(w[tail]))tail++
        if(tail<N&&clean(w[tail])&&word.test(w[tail]))q.push([form(w.slice(lo,tail+1).join(' '),p),lo,tail+1,p,true,false,false])
      }
    }
    for(let [verbs,terms]of implicit)if(verbs.some(k=>acts.has(k)||k==act))for(let term of terms)q.push([term,-1,-1,'',false,true,false])
    return q
 }
 let policies=['parent','dedup','append','mix','literal','no_link','stateless','unchanged']
 function forward(obj){
  let parent=M.run(obj.sentence_texts,'edited')
  let ids=new Map(),clock=new Map(),recent=[],trace=[]
  obj.sentence_texts.forEach((s,t)=>{
    for(let e of spans(s))if(!ids.has(e))ids.set(e,ids.size)
    let w=mark(s),seen=occurrence(w,ids)
    seen.forEach((_,e)=>clock.set(e,t))
    let rawq=recover(w),movement=w.some(k=>MOVE.has(k))
    let anchors=[...new Set(rawq.filter(([v,i,j,p,ex,def,mod])=>ex&&!['from','of','with','off'].includes(p)&&!mod).map(x=>x[0]))]
    let proposals=[]
    for(let [e,k]of ids){
       let old=parent.rank[k][t],original=new Map()
       for(let v of old)if(!original.has(core(v)))original.set(core(v),v)
       let orig=[...original.values()]
       let live=seen.has(e),lag=t-(clock.get(e)??-100)
       let out={parent:old,dedup:orig}
       if(!live&&lag>2||!old.length&&!clean(e.split(' ').at(-1))&&!typed(e.split(' ').at(-1))){
          for(let key of policies.slice(2))out[key]=old
          proposals.push(out);continue
       }
       let [lo,hi]=live?seen.get(e)[0]:[-1,-1]
       let before=parent.state[k][t]
       let q=rawq.slice()
       if(valid(before))q.push([before,-1,-1,'',false,false,false,true,false])
       for(let x of recent.slice(-2).reverse())for(let v of x.slice(0,4))q.push([v,-1,-1,'',false,false,false,false,true])
       let grouped=q.map(([v,i,j,p,ex,def,mod,own=false,other=false])=>{
         let c=core(v)
         if(!valid(v)||c==e)return null
         let ty=typed(c.split(' ').at(-1)),target=ex&&!['of','off','from','with'].includes(p)
         let after=live&&i>=hi,left=live&&i>=0&&j<=lo&&i<5,overlap=live&&i>=0&&j>lo&&i<hi
         let linked=after&&!w.slice(hi,i).some(x=>[';',',','.','!','?'].includes(x))
         let a=code([ex,ty,target,after,left,['from','off'].includes(p),mod,def,own,other,overlap])
         let b=code([after,after&&i-hi<=4,linked,target,live&&i>=0,own&&!live,own&&!movement,other,ty&&!ex&&i>=0&&!after,movement&&i>=0,own&&lag<=1])
         return {a,b,v,c,own,other,def}
       }).filter(Boolean)
       for(let mode of policies.slice(2)){
          if(!live&&mode=='stateless'){out[mode]=old;continue}
          let bank=mode=='unchanged'?banks:tuned
          let scores=new Map()
          for(let {a,b,v,c,own,other,def}of grouped){
            if(mode=='literal'&&def||mode=='stateless'&&(own||other))continue
            let val=bank.place[a]+(mode=='no_link'?0:bank.link[b])
            if(val>0&&(!scores.has(c)||val>scores.get(c)[0]))scores.set(c,[val,v])
          }
          let n=mode=='append'?5:3
          let rank=orig.slice(0,n),keys=new Set(rank.map(core))
          let extra=[...scores.values()].sort((a,b)=>b[0]-a[0]).map(x=>x[1]).concat(orig.slice(n))
          for(let v of extra){
            if(rank.length>=5)break
            let c=core(v);if(!keys.has(c)){rank.push(v);keys.add(c)}
          }
          out[mode]=rank
       }
       proposals.push(out)
    }
    recent.push(anchors);trace.push(proposals)
  })
  return trace
 }
 function score(){
   let results={},byTopic={}
   for(let mode of policies)results[mode]={n:0,rank1:0,rank5:0,strict:0,lists:0,candidates:0,gain:0,loss:0,positive_pages:0,negative_pages:0,untouched_pages:0}
   for(let r of rows){
      let trace=forward(r.obj),ids=new Map(r.obj.participants.map((x,i)=>[x,i]))
      let delta=Object.fromEntries(policies.map(k=>[k,0]))
      let topic=byTopic[r.topic]||(byTopic[r.topic]={})
      trace.forEach((step,t)=>{
        for(let out of step)for(let key of policies){
          let c=results[key];c.lists+=out[key].length?1:0;c.candidates+=out[key].length
        }
        for(let [name,tags]of Object.entries(r.labels[t])){
          let z=step[ids.get(name)]
          let values=new Set(tags.map(x=>x[1])),wanted=new Set([...values].map(core))
          let old=z&&z.parent.some(x=>wanted.has(core(x)))
          for(let key of policies){
            let c=results[key],p=z?z[key]:[],hit=p.some(x=>wanted.has(core(x)))
            c.n++;c.rank1+=Number(!!p.length&&wanted.has(core(p[0])));c.rank5+=Number(hit);c.strict+=Number(p.some(x=>values.has(x)))
            c.gain+=Number(hit&&!old);c.loss+=Number(!hit&&!!old)
            delta[key]+=Number(hit)-Number(!!old)
            let a=topic[key]||(topic[key]={n:0,hit:0});a.n++;a.hit+=Number(hit)
          }
        }
      })
      for(let key of policies)results[key][delta[key]>0?'positive_pages':delta[key]<0?'negative_pages':'untouched_pages']++
   }
   return {weights,results,byTopic}
 }
 return {forward,score}
}
function safeHead(data,ports,implicit,shift){
 let {rows,E,M,core,valid}=data,{norm,mark,spans,word}=E
 let {candidates,MOVE,PRE,ART,PRO,JOIN,BAN,typed,clean,occurrence,table,code,banks,form}=M
 let weights={};let tuned={...banks}
 for(let [name,delta]of Object.entries(shift)){
   let original=ports[name].assignment.coefficients
   let edited=original.map((v,i)=>v+delta[i])
   tuned[name]=table(edited)
   let flips=0
   for(let i=2048;i<4096;i++)flips+=Number((tuned[name][i]>0)!=(banks[name][i]>0))
   weights[name]={original,edited,delta,flips}
 }
 const boundary=new Set([...PRE,...JOIN,',',';','.','?','!',':','(',')'])
 const parts=new Set('top edge surface interior exterior side middle center back front bottom corner end base lid rim left right inside outside'.split(' '))
 function recover(w){
    let N=w.length,acts=new Set(w.filter(k=>MOVE.has(k))),act=w.slice(0,5).find(k=>MOVE.has(k))||w[0]||''
    let q=candidates(w,act,true,false).map(l=>[l.value,l.i,l.j,l.prep,l.kind==1,false,l.mod])
    for(let k=0;k<N;k++){
      let p=w[k];if(!PRE.has(p)&&p!='with')continue
      let lo=k+1
      while(lo<N&&(ART.has(w[lo])||/^\d+$/.test(w[lo])))lo++
      let hi=lo;while(hi<N&&hi-lo<5&&!boundary.has(w[hi])&&word.test(w[hi]))hi++
      if(hi==lo)continue
      for(let j=lo+1;j<=hi;j++){
        let edge=w[j-1];if(PRO.has(edge)||BAN.has(edge)||MOVE.has(edge)||edge.length<2)continue
        for(let i of [...new Set([lo,j-1,Math.max(lo,j-2)])].sort((a,b)=>a-b))
         q.push([form(w.slice(i,j).join(' '),p),i,j,p,true,false,j<hi||i>lo])
      }
      if(lo+2<N&&parts.has(w[lo])&&w[lo+1]=='of'){
        let tail=lo+2;while(tail<N&&ART.has(w[tail]))tail++
        if(tail<N&&clean(w[tail])&&word.test(w[tail]))q.push([form(w.slice(lo,tail+1).join(' '),p),lo,tail+1,p,true,false,false])
      }
    }
    for(let [verbs,terms]of implicit)if(verbs.some(k=>acts.has(k)||k==act))for(let term of terms)q.push([term,-1,-1,'',false,true,false])
    return q
 }
 let policies=['parent','mandatory','one','two','three','five','same_weights','short','explicit','static_one','short_prior']
 function forward(obj){
  let parent=M.run(obj.sentence_texts,'edited')
  let ids=new Map(),clock=new Map(),recent=[],trace=[]
  obj.sentence_texts.forEach((s,t)=>{
    for(let e of spans(s))if(!ids.has(e))ids.set(e,ids.size)
    let w=mark(s),seen=occurrence(w,ids)
    seen.forEach((_,e)=>clock.set(e,t))
    let rawq=recover(w),movement=w.some(k=>MOVE.has(k))
    let anchors=[...new Set(rawq.filter(([v,i,j,p,ex,def,mod])=>ex&&!['from','of','with','off'].includes(p)&&!mod).map(x=>x[0]))]
    let proposals=[]
    for(let [e,k]of ids){
       let old=parent.rank[k][t],original=new Map()
       for(let v of old)if(!original.has(core(v)))original.set(core(v),v)
       let orig=[...original.values()]
       let live=seen.has(e),lag=t-(clock.get(e)??-100)
       let out={parent:old,mandatory:old}
       if(old.length||!live&&lag>2||!old.length&&!clean(e.split(' ').at(-1))&&!typed(e.split(' ').at(-1))){
          for(let key of policies.slice(2))out[key]=old
          proposals.push(out);continue
       }
       let [lo,hi]=live?seen.get(e)[0]:[-1,-1]
       let before=parent.state[k][t]
       let q=rawq.slice()
       if(valid(before))q.push([before,-1,-1,'',false,false,false,true,false])
       for(let x of recent.slice(-2).reverse())for(let v of x.slice(0,4))q.push([v,-1,-1,'',false,false,false,false,true])
       let grouped=q.map(([v,i,j,p,ex,def,mod,own=false,other=false])=>{
         let c=core(v)
         if(!valid(v)||c==e)return null
         let ty=typed(c.split(' ').at(-1)),target=ex&&!['of','off','from','with'].includes(p)
         let after=live&&i>=hi,left=live&&i>=0&&j<=lo&&i<5,overlap=live&&i>=0&&j>lo&&i<hi
         let linked=after&&!w.slice(hi,i).some(x=>[';',',','.','!','?'].includes(x))
         let a=code([ex,ty,target,after,left,['from','off'].includes(p),mod,def,own,other,overlap])
         let b=code([after,after&&i-hi<=4,linked,target,live&&i>=0,own&&!live,own&&!movement,other,ty&&!ex&&i>=0&&!after,movement&&i>=0,own&&lag<=1])
         return {a,b,v,c,own,other,def}
       }).filter(Boolean)
       for(let mode of policies.slice(2)){
          if(!live&&['short','explicit','static_one','short_prior'].includes(mode)){out[mode]=old;continue}
          let bank=['same_weights','short_prior'].includes(mode)?banks:tuned
          let scores=new Map()
          for(let {a,b,v,c,own,other,def}of grouped){
            if(mode=='explicit'&&(def||own||other)||mode=='static_one'&&(own||other))continue
            let val=bank.place[a]+(mode=='no_link'?0:bank.link[b])
            if(val>0&&(!scores.has(c)||val>scores.get(c)[0]))scores.set(c,[val,v])
          }
          let n=mode=='append'?5:3
          let rank=orig.slice(0,n),keys=new Set(rank.map(core))
          let extra=[...scores.values()].sort((a,b)=>b[0]-a[0]).map(x=>x[1]).concat(orig.slice(n))
          for(let v of extra){
            if(rank.length>=({one:1,two:2,three:3,five:5}[mode]||1))break
            let c=core(v);if(!keys.has(c)){rank.push(v);keys.add(c)}
          }
          out[mode]=rank
       }
       proposals.push(out)
    }
    recent.push(anchors);trace.push(proposals)
  })
  return trace
 }
 function score(){
   let results={},byTopic={}
   for(let mode of policies)results[mode]={n:0,rank1:0,rank5:0,strict:0,lists:0,candidates:0,gain:0,loss:0,positive_pages:0,negative_pages:0,untouched_pages:0}
   for(let r of rows){
      let trace=forward(r.obj),ids=new Map(r.obj.participants.map((x,i)=>[x,i]))
      let delta=Object.fromEntries(policies.map(k=>[k,0]))
      let topic=byTopic[r.topic]||(byTopic[r.topic]={})
      trace.forEach((step,t)=>{
        for(let out of step)for(let key of policies){
          if(out.parent.length&&JSON.stringify(out.parent)!=JSON.stringify(out[key]))throw Error('changed previous answer');let c=results[key];c.lists+=out[key].length?1:0;c.candidates+=out[key].length
        }
        for(let [name,tags]of Object.entries(r.labels[t])){
          let z=step[ids.get(name)]
          let values=new Set(tags.map(x=>x[1])),wanted=new Set([...values].map(core))
          let old=z&&z.parent.some(x=>wanted.has(core(x)))
          for(let key of policies){
            let c=results[key],p=z?z[key]:[],hit=p.some(x=>wanted.has(core(x)))
            c.n++;c.rank1+=Number(!!p.length&&wanted.has(core(p[0])));c.rank5+=Number(hit);c.strict+=Number(p.some(x=>values.has(x)))
            if(old&&!hit)throw Error('must preserve every old core');c.gain+=Number(hit&&!old);c.loss+=Number(!hit&&!!old)
            delta[key]+=Number(hit)-Number(!!old)
            let a=topic[key]||(topic[key]={n:0,hit:0});a.n++;a.hit+=Number(hit)
          }
        }
      })
      for(let key of policies)results[key][delta[key]>0?'positive_pages':delta[key]<0?'negative_pages':'untouched_pages']++
   }
   return {weights,results,byTopic}
 }
 return {forward,score}
}
const implicit=[[["grasp","hold","catch","lift","pick","grip","grab","retrieve","remove","carry","squeeze","take","pull"],["in hand","in hands","out"]],[["drop","place","set","lay","put","rest","stand","arrange"],["on surface","on table","on counter"]],[["pack","put","insert","return","store","place","load"],["in container","in bag","in box"]],[["pour","add","mix","whisk","blend","stir","combine","beat","fold","sprinkle","fill"],["in bowl","in mixture","in container"]],[["attach","hang","tape","glue","secure","stick","mount","fasten","pin","fix"],["on wall","on surface","in place"]],[["remove","discard","throw","detach","lift","empty","clean"],["removed","away","outside"]],[["cut","slice","chop","spread","press","flatten","roll","trim"],["on cutting board","on surface"]],[["wear","put","pull","slip","wrap","fit"],["on body","on head"]],[["plant","water","bury","dig","cover"],["in soil","in ground"]],[["write","draw","sketch","mark","color","fold","paste"],["on paper","on page"]]]
const shift={"place":[0,0,0,0,0,0,6,-8,2,4,0,0],"link":[0,4,6,0,0,4,2,4,0,0,0,0]}
function main(mode,read){
 const E=engine(),z={}
 function pin(k,h){let s=read(k);if(h&&E.sha(s)!==h)throw Error('identity '+k);return s}
 for(let k of ['openpi_model.py','openpi_ports.json','openpi_grid.py','openpi_score.py','openpi_program.json','train_manifest.json'])z[k]={text:pin('code/'+k)}
 let fmap=JSON.parse(z['openpi_program.json'].text)
 for(let [k,v]of Object.entries(fmap))pin('code/'+k,v)
 if(E.sha(z['openpi_score.py'].text)!=='da488b082d84fc0a32b85a778036814e6b6e4a7920150d737db23aba6ede2dd0')throw Error('metric')
 let ports=JSON.parse(z['openpi_ports.json'].text)
 let M=E.coreBuild(z['openpi_model.py'].text,ports)
 function sources(s,key,rows){
    let q=pin('author/data/gold/'+s+'/id_question_metadata.jsonl',key[0])
    let a=pin('author/data/gold/'+s+'/id_answers_metadata.jsonl',key[1])
    return {E,M,...archive(E,z,q,a,rows)}
 }
 if(mode=='audit'){
    let p=JSON.parse(pin('code/sealed/release.json','527b8412340f0ec7bf03199c94da41d765bce38b42ca2f3eecef9f8ab2b0a842'))
    let checks={},out={combined:{}}
    for(let s of ['dev','test']){
       let seal=JSON.parse(pin('code/sealed/'+s+'/seal.json',p[s].seal))
       let raw=pin('workspace/'+s+'/input.jsonl',p[s].input)
       let rows=raw.trim().split('\n').map(JSON.parse)
       let arms=p.arms.map(a=>{
          let y=rows.map(row=>M.run(row.sentence_texts,a))
          if(E.sha(y.map(x=>JSON.stringify(x)+'\n').join(''))!==seal.outputs[a])throw Error(s+' '+a)
          return y
       })
       checks[s]={rows,arms}
    }
    let pins={dev:['5638d8f0e4b2d00a06e1101c09141dc46d994584755a13fdc89f585163ea0f2f','1a23e87a0355032583f7592ec47f72cff14bdcde0dccaf664931201062470822'],
              test:['20e5dc3ffe925b222a8b5abe04641a62280877720f896fc571cb776f10951c0b','6eee7ef76a8f21cf4bd0007e24843798602f316c6b4cb984d5b4e40ca1dc8b53']}
    for(let s of ['dev','test']){
       let seg=missing(sources(s,pins[s],checks[s].rows),checks[s].arms)
       out[s]=seg
       for(let [k,v]of Object.entries(seg))for(let [z,n]of Object.entries(v)){let a=out.combined[k]||(out.combined[k]={});a[z]=(a[z]||0)+n}
    }
    if(out.combined.partition.hit!=61||out.combined.ceilings.total!=220)throw Error('unexpected denominator')
    return out
 }
 if(mode=='train'||mode=='safe'){
    let data=sources('train',['ee2134850a77bb0f2b55b1703970542b7e9af4016028015a48d248d9b91caa19','a44fe7b50cb8a6457040f9f1792d0bc4cb21f631b06cbc6630aa07100fb11948'])
    let t=JSON.parse(z['train_manifest.json'].text)
    if(Object.keys(data.parts).length!==3)throw Error('wrong partition count')
    for(let [k,h] of Object.entries(data.parts))if(t.parts[k+'.jsonl'].sha256!==h)throw Error('train projection')
    let model=mode=='train'?newHead:safeHead
    return model(data,ports,implicit,shift).score()
 }
 throw Error('audit|train|safe')
}
if(typeof module!=='undefined'&&module.exports){
 module.exports={main,engine,archive,missing,newHead,safeHead,implicit,shift}
 if(require.main===module){
   let fs=require('node:fs'),path=require('node:path')
   let [mode,code,author,workspace]=process.argv.slice(2)
   let dirs={code,author,workspace}
   let result=main(mode,k=>{let [root,...parts]=k.split('/');return fs.readFileSync(path.join(dirs[root],...parts),'utf8')})
   process.stdout.write(JSON.stringify(result,null,1)+'\n')
 }
}
