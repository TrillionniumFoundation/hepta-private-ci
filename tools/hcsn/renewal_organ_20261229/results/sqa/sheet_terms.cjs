'use strict'
// Visible string features only. No table IDs, answer coordinates or title files.
const words=s=>s.split(' '),set=s=>new Set(words(s))
const stop=set('a an the be are is was were been it has have had does do did to no went got get for at by that from than then with as of on in their they there one ones who whom whose all which what where when these this those them how many much and or if but s could should can would may will same include has contain into name names listed list give show table')
const card=words('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty')
const ordinal=words('zeroth first second third fourth fifth sixth seventh eighth ninth tenth')
const MONTHS=words('x january february march april may june july august september october november december')
const locations=set('location venue site area city town country nation state place region province county park stadium address home birthplace hometown circuit')
const times=set('time year date week day month season period start end begin release took left term')
const names=set('name player team rider competitor contestant artist athlete director singer actor driver candidate title host club university school person driver manager winner author participant president member driver opponent coach group swimmer team musician song film album')
const ranks=set('rank position pos place finish no number order seed pick round')
const family=Object.create(null)
for(const line of [
 'name named called names','place venue site location','country nation nationality national','date calendar','year yr annual ano',
 'rank pos position ranking finish placed','club team squad franchise','title album show film movie song program track book episode single series',
 'name player individual people person athlete rider candidate competitor participant singer swimmer actor contestant artist',
 'time duration length runtime','score result points point pt pts','win won winning victory wins victories','loss lose lost defeat defeats',
 'tie drawn draw draws tied','city town municipality','total overall combined sum','state province territory region',
 'college school university institution','round race raceway event competition tournament match game contest','goal goals scored scoring',
 'start began begin founded opening inaugural debut','end final ended ending retired','win champion winner gold','release released issue debut',
 'length long distance span','height tall taller tallest','weight heavy heavier heaviest','population people inhabitant residents',
 'cash money earnings prize purse amount','first earliest initial oldest','driver racer rider','gender sex','no number num',
 'capital seat','manufacturer make company brand','team home visitor away','medal metal'
]){
 const a=words(line)
 for(const t of a){family[t]??=new Set();for(const z of a)if(z!==t)family[t].add(z)}
}
const STOPART=set('the an a')
const mapped={countries:'country',cities:'city',counties:'county',people:'person',women:'woman',men:'man',children:'child',
  indices:'index',won:'win',winning:'win',losses:'loss',lost:'loss',drawn:'draw',went:'go',scored:'score',
  held:'hold',written:'write',played:'play',longer:'length',longest:'length',taller:'height',tallest:'height',
  scoredby:'score',took:'take',taken:'take',published:'publish',released:'release',races:'race',places:'place',
  years:'year',series:'series',us:'us',teams:'team',tennis:'tennis',positions:'position',united:'united',status:'status'}
function stem(s){
 if(Object.hasOwn(mapped,s))return mapped[s]
 if(s.length>4&&s.endsWith('ies'))return s.slice(0,-3)+'y'
 if(s.length>4&&/(xes|sses|ches|shes)$/.test(s))return s.slice(0,-2)
 if(s.length>3&&s.endsWith('s')&&!/(ss|is|us)$/.test(s))return s.slice(0,-1)
 return s
}
function tok(s){
 return s.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().replace(/(\d),(?=\d{3}\b)/g,'$1')
   .replace(/(\d)(?:st|nd|rd|th)\b/g,'$1').replace(/[’']s\b/g,' ')
   .match(/\d+(?:\.\d+)?|[\p{L}]+|#/gu)||[]
}
const meaningful=w=>w.filter(x=>!stop.has(x)).map(stem)
const number=t=>/^\d+(?:\.\d+)?$/.test(t)?+t:card.includes(t)?card.indexOf(t):ordinal.includes(t)?ordinal.indexOf(t):null
const related=(x,y)=>family[x]?.has(y)||false
function value(s){
 const u=s.normalize('NFKD').replace(/(\d),(?=\d{3}\b)/g,'$1').replace(/−/g,'-').trim().toLowerCase()
 const w=tok(u),month=w.findIndex(x=>x.length>=3&&MONTHS.some(m=>m===x||x.length===3&&m.startsWith(x)))
 if(month>=0){
  let m=MONTHS.findIndex(x=>x.startsWith(w[month])),yrs=w.find(x=>/^\d{4}$/.test(x)),day=w.find(x=>/^\d{1,2}$/.test(x))
  if(m>0&&yrs)return +yrs+m/20+(+day||0)/1000
 }
 if(/^\d+:\d+/.test(u)){
  let x=u.match(/^\d+(?::\d+)+(?:\.\d+)?/)[0].split(':')
  return x.reduce((s,v)=>s*60+Number(v),0)
 }
 const z=u.match(/[-+]?\d+(?:\.\d+)?/)
 if(!z)return number(w[0]||'')
 let a=+z[0];if(/\bbillion\b/.test(u))a*=1e9;else if(/\bmillion\b/.test(u))a*=1e6
 return Number.isFinite(a)?a:null
}
function describe(table){
 const data=table.slice(1)
 const rows=data.map((_,i)=>i),n=data.length
 const cols=table[0].map((head,i)=>{
  const h=tok(head).map(stem),cells=data.map(r=>r[i]),num=cells.map(value)
  let tokens=cells.map(tok),key=tokens.map(t=>t.map(stem))
  let fraction=num.filter(x=>x!==null).length/n
  let ord=h.some(s=>ranks.has(s)||s==='#')||!h.length
  let time=h.some(s=>times.has(s)),location=h.some(x=>locations.has(x)&&x!=='place')
  let person=h.some(x=>names.has(x))
  let nonempty=rows.filter(r=>tokens[r].length>0),unique=new Set(cells).size
  let content=nonempty.length/n>.4,mostlyNumbers=fraction>=.6
  return {i,h,tokens,key,cells,num,ord,time,location,person,unique,content,mostlyNumbers,fraction,nonempty}
 })
 let label=cols.find(c=>!c.ord&&!c.time&&!c.mostlyNumbers&&c.content)||cols.find(c=>!c.ord&&!c.mostlyNumbers)||cols[0]
 return {rows,cols,n,label:label.i}
}
module.exports={words,set,stop,stem,tok,number,related,locations,times,names,ranks,card,ordinal,value,describe,meaningful}
