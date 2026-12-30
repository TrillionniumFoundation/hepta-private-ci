import {makeOrgan} from "../web_organ/organ.js";
import {makeRepair} from "../web_repair/repair.js";
export const cases=[
 ['两跳 · 人事','Who is the CEO of the employer of Arin Field?'],
 ['三跳 · 中文','「青禾手册」的作者的雇主的首席执行官是谁？'],
 ['四跳 · 软件','Which currency is used in the country of the headquarters of the developer of Cloud Recorder?'],
 ['三跳 · 货币','「Lumen Works」的总部的所在国的货币是什么？'],
 ['两跳 · 中文','「海星城」的所在国的货币是什么？'],
 ['缺少证据','Who is the CEO of Arin Field?'],
 ['重复关系','Who is the CEO of the employer of the employer of Arin Field?'],
 ['关系倒置','What is the employer of the CEO of Arin Field?']
]
const roles=[
 [50,'作者','author'],[178,'开发者','developer'],[108,'雇主','employer'],
 [169,'首席执行官','ceo'],[159,'总部','headquarters'],[17,'所在国','country'],
 [36,'首都','capital'],[27,'国籍','citizenship'],[38,'货币','currency'],
 [37,'官方语言','official language'],[30,'所在洲','continent']
]
export function names(rels) {
 return rels.map(r=>roles.find(x=>x[0]===r)?.[1]||'?')
}
function parse(s) {
 const zh=/^「([^「」]+)」的(.+?)是(?:谁|什么|哪个国家|哪座城市|哪里|哪种语言)？$/u.exec(s)
 if(zh) {
   const path=zh[2].split('的').map(x=>roles.find(v=>v[1]===x)?.[0])
   if(path.every(Boolean)&&path.length<=4)return [zh[1],path]
   return null
 }
 if(!s.endsWith('?'))return null
 let t=s.slice(0,-1).replace(/^(?:Who|What) is the /i,'').replace(/^Which currency is used in the /i,'currency of the ')
 if(t===s.slice(0,-1))return null
 const chain=t.split(/ of /i)
 const who=chain.pop()
 const path=chain.map((x,i)=>roles.find(v=>v[2]===(i?x.replace(/^the /i,''):x).toLowerCase())?.[0]).reverse()
 return who&&path.length>0&&path.length<=4&&path.every(Boolean)?[who,path]:null
}
function witness(data,ceo,program) {
 if(!program)return []
 const [start,rels]=program,labels=data.labels
 const edges=[...data.prior,...data.groups.flat()]
 let here=start,path=[here]
 for(const rel of rels) {
   const dst=edges.filter(([i,r])=>labels[i-1]===here&&rel===r).map(x=>labels[x[2]-1])
   if(dst.length!==1)return []
   here=here==='Lumen Works'&&rel===169?ceo:dst[0]
   path.push(here)
 }
 return path
}
function need(x) {if(!x)throw Error('unexpected answer state')}
export function makeDesk(data){
 const source=JSON.parse(JSON.stringify(data)),father=makeOrgan(source),live=makeRepair(source)
 const original=father.dispatch({op:'state',lane:'parent'}).state
 const target=cases[0][1]
 const history=['Mira Lake']
 const now=()=>live.dispatch({op:'state'}).state
 const info=()=>({state:now(),original:{...original},revision:history.length-1,ceo:history.at(-1)})
 function query(text,base=false) {
   need(typeof text==='string'&&text.length<=260)
   const version=base?original:now()
   const msg={op:'query',expected:version,text}
   const record=base?father.dispatch({...msg,lane:'parent'}):live.dispatch(msg)
   need(record.authority==='DENY_ALL'&&record.external_actions===0)
   const req=parse(text),expected=req?.[1]||[],seen=record.relations||[]
   const path=witness(source,base?history[0]:history.at(-1),req)
   const exact=path.length>=2&&path.at(-1)===record.answer&&JSON.stringify(expected)===JSON.stringify(seen)
   const mismatch=record.status==='hypothesis'&&!exact
   const verified=record.status==='hypothesis'&&exact
   // The graph can veto. It never fills in an answer or a relation for the cell.
   const out=mismatch?{...record,status:'signature',answer:null,relations:[]}:record
   return {received:record.status,expected,seen,path:verified?path:[],mismatch,verified,out}
 }
 function edit(command,value,expected,authorized) {
   need(command==='correct'||command==='revert')
   const old=info()
   const message={op:command,expected,authorized}
   if(command==='correct'){
      if(typeof value!=='string'||!/^[A-Za-z]+(?: [A-Za-z]+){1,2}$/.test(value)||value.length>32||
         source.labels.some(x=>x.toLowerCase()===value.toLowerCase()&&x!==old.ceo))
         return {status:'rejected',reason:'name',state:now(),authority:'DENY_ALL',external_actions:0}
      Object.assign(message,{edge:['Lumen Works','P169',old.ceo,value],verify:[target],retain:cases.slice(1,6).map(x=>x[1])})
   }
   const verdict=live.dispatch(message)
   need(verdict.authority==='DENY_ALL'&&verdict.external_actions===0)
   if(verdict.status==='corrected')history.push(value)
   else if(verdict.status==='reverted')history.pop()
   else need(JSON.stringify(now())===JSON.stringify(old.state))
   need(history.length>0&&query(target,true).out.answer===history[0]&&query(target).out.answer===history.at(-1))
   return verdict
 }
 return {query,edit,info}
}
