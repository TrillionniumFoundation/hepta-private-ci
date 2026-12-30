'use strict';
// Logical 0.1B Bank child. Only the 1017x77 signed field carries edges.
const H=1017,W=77,B=11,AMB=1023;
const TYPE=['city','country','region','money','language','country','country'];
const DOMAIN=['country','city','country','country','country','money','language'];
const REG={AF:'Africa',EU:'Europe',NA:'North America',SA:'South America',OC:'Oceania',AS:'Asia'};
const MONEY={USD:'United States dollar/US dollar/American dollar',EUR:'Euro',JPY:'Yen/Japanese yen',GBP:'Pound sterling/British pound',INR:'Indian rupee',CNY:'Yuan/Renminbi',CHF:'Swiss franc',CAD:'Canadian dollar',AUD:'Australian dollar',MXN:'Mexican peso',BRL:'Brazilian real',RUB:'Ruble/Rouble/Russian ruble',ZAR:'Rand/South African rand',THB:'Baht/Thai baht',PHP:'Philippine peso',NZD:'New Zealand dollar',KRW:'South Korean won',PLN:'Zloty',DKK:'Danish krone',SEK:'Swedish krona',NOK:'Norwegian krone',ILS:'Shekel',TRY:'Turkish lira'};
const LANG={en:'English',de:'German',es:'Spanish',pt:'Portuguese',ru:'Russian',zh:'Chinese/Mandarin',ja:'Japanese',fr:'French',it:'Italian',nl:'Dutch',ar:'Arabic',fi:'Finnish',sv:'Swedish',no:'Norwegian',ko:'Korean',da:'Danish',he:'Hebrew',hi:'Hindi',el:'Greek',is:'Icelandic',pl:'Polish',hu:'Hungarian',th:'Thai',tr:'Turkish',ms:'Malay',id:'Indonesian',uk:'Ukrainian',cs:'Czech',vi:'Vietnamese'};
const requireOk=(x,tag)=>{if(!x)throw Error(tag)};
const words=t=>t.normalize('NFKD').toLowerCase().replace(/\p{M}/gu,'').replace(/[’'\x60]/g,'').replace(/[^a-z0-9]+/g,' ').trim();
const parity=i=>{let p=0;while(i){p^=i&1;i>>>=1}return p};
function word(i){
  requireOk(Number.isInteger(i)&&((i>=0&&i<=H)||i===AMB),'word');
  const bits=i|(parity(i)<<10);
  return Array.from({length:B},(_,b)=>i?((bits>>b)&1)*2-1:0);
}
function offset(i,r){return (i-1)*W+r*B}
function decode(table,i,r){
  requireOk(i>=1&&i<=H&&Number.isInteger(i)&&r>=0&&r<7&&Number.isInteger(r),'address');
  const k=offset(i,r);
  let bits=0,zeros=0;
  for(let b=0;b<B;b++){
    const a=table[k+b];
    if(a===0)zeros++;
    else if(a===1)bits|=1<<b;
    else if(a!==-1)return -1;
  }
  if(zeros===B)return 0;
  const id=bits&1023;
  if(zeros||parity(bits)||id===0||(id>H&&id!==AMB))return -1;
  return id;
}
function compile(facts){
  const entries=new Map(),links=[],codes=new Set();
  function add(type,names,code=''){
    const aliases=names.split('/'),key=type+':'+words(aliases[0]);
    if(entries.has(key)){
      requireOk(entries.get(key).code===code,'lexical collision');
      return key;
    }
    entries.set(key,{type,aliases,code});return key;
  }
  for(const line of facts.trim().split(/\r?\n/)){
    const [iso,reg,name,seat,cash,lang,...extra]=line.split('|');
    requireOk(!extra.length&&/^[A-Z]{2}$/.test(iso)&&REG[reg]&&!codes.has(iso)&&name&&seat&&/^[A-Z]{3}$/.test(cash)&&/^[a-z]{2}$/.test(lang),'schema');
    codes.add(iso);
    const a=add('country',name,iso),b=seat==='-'?null:add('city',seat);
    const c=add('region',REG[reg],reg),d=add('money',MONEY[cash]||cash,cash),e=add('language',LANG[lang]||lang,lang);
    if(b)links.push([a,0,b],[b,1,a]);
    links.push([a,2,c],[a,3,d],[a,4,e],[d,5,a],[e,6,a]);
  }
  requireOk(entries.size<=H,'field capacity');
  const address=new Map(),lex=Array(H+1).fill(null);
  [...entries.keys()].sort().forEach((k,i)=>{
    const id=1+(317*i+59)%H;requireOk(!lex[id],'collision');lex[id]=entries.get(k);address.set(k,id);
  });
  const table=new Int8Array(H*W);
  for(const [from,r,to] of links){
    const i=address.get(from),v=address.get(to),old=decode(table,i,r);
    requireOk(lex[i].type===DOMAIN[r]&&lex[v].type===TYPE[r],'relation');
    table.set(word(old&&old!==v?AMB:v),offset(i,r));
  }
  return {lex,table};
}
// Exact-form cold G response with ideal projection, evaluated in binary64.
function response(s){
  const d1=5/9,d2=(1+4*d1)/9,r=(3*d2-2*d1/3)/(3-2/3),j=2*(d2-r),k=1+2*(1-d2);
  const w=3*j/5,u=(j+6*w)/5,b=(k/2+u-w)/3,a=k/4-b-u;
  const x=.825-.55*s,y=Math.max(0,x),z=Math.exp(-y),gap=-Math.expm1(-y);
  const call=Math.max(0,Math.min(1,gap*gap*((a/b)*(2+z)+(u/b)*(3+2*z+z*z))+(w/b)*(y*z**4-gap)));
  const put=(1+3*y)*Math.exp(-3*y),hit=(.625+.5*y)*z*z,lam=.5+hit,eq=.5/lam;
  const dt=.525,db=Math.exp(-.75*dt),delta=(lam-.75)*dt;
  const g=.1875*hit*dt*db*(delta===0?1:-Math.expm1(-delta)/delta);
  const next=.5*db+(1-db)*(3*call+9*put+4*eq*hit)/16+g*(.5-eq);
  return (next-.375)/(1+Math.exp(36-48*s));
}
function sweep(table){
  requireOk(table.length===H*W,'shape');
  const gram=new Float64Array(2048);
  let maxOff=-1;
  for(let i=0;i<gram.length;i++){
    let count=0;
    for(let u=0;u<32;u++){
      const f=1|(u<<1)|((u&1)?(u>>1)<<6:0)|(((u&6)===6?1:0)<<10);
      count+=1-2*parity(i&f);
    }
    const dot=count/32;
    if(i)maxOff=Math.max(maxOff,dot);
    gram[i]=response(dot)/response(1);
  }
  const observed=new Int8Array(table.length);let maxError=0,maxRowSum=0;
  for(let i=0;i<H;i++){
    let err=0;const raw=new Float64Array(W);
    for(let j=0;j<H;j++){
      const x=gram[i^j];err+=Math.abs(x-(i===j?1:0));
      for(let b=0;b<W;b++)raw[b]+=x*table[j*W+b];
    }
    maxRowSum=Math.max(maxRowSum,err);
    for(let b=0;b<W;b++){
      const index=i*W+b;
      observed[index]=Math.round(raw[b]);maxError=Math.max(maxError,Math.abs(raw[b]-table[index]));
      requireOk(observed[index]===table[index],'readback');
    }
  }
  requireOk(maxError<.25&&maxOff===.5,'cold response');
  return {observed,maxOff,maxError,maxRowSum};
}
function edit(base,changes){
  const seen=new Set(),out=base.slice(),inverse=[];
  for(const [i,r,old,value] of changes){
    const k=offset(i,r);
    requireOk(!seen.has(k)&&decode(base,i,r)===old&&old>=0,'precondition');
    seen.add(k);out.set(word(value),k);inverse.push([i,r,value,old]);
  }
  return {out,inverse};
}
function traverse(lex,table,i,path){
  for(const r of path){
    if(!lex[i]||lex[i].type!==DOMAIN[r])return 0;
    i=decode(table,i,r);
    if(!lex[i]||lex[i].type!==TYPE[r])return 0;
  }
  return i;
}

const cue=/\b(capitals?|currenc(?:y|ies)|continents?|languages?|monetary|money)\b/;
function reader(lex,guarded=true){
  const byName=new Map();
  const phr=s=>words(s.replace(/['’]s\b/gi,''));
  for(const [i,x] of lex.entries())if(x&&['country','city'].includes(x.type)){
    for(const alt of x.aliases){
      const a=phr(alt);
      if(!byName.has(a))byName.set(a,new Set());
      byName.get(a).add(i);
    }
  }
  const max=Math.max(...Array.from(byName.keys(),a=>a.split(' ').length));
  return function parse(q){
    const t=phr(q);
    if(/\b(not|except|former|once|used to|before|until|original|first|last|largest|smallest|most|least|oldest|newest|how many|state of|province|county|district|founded|population|year|river|border|north of|south of|west of|east of|war|historical|ancient|true or false)\b/.test(t)||/\b\d{3,4}\b/.test(t))return null;
    if(guarded&&(
      /^(is|are|has|have|do|does|did|was|were|can|will|would|could|should)\b/.test(t)||
      /\b(fictional|imaginary|invented|pretend|hypothetical|mythical|novel|movie|book|incorrect|except|none)\b/.test(t)||
      /\b(what|which) (?!is\b|are\b|country\b|nation\b|city\b|capital\b|continent\b|name\b|currency\b|language\b|official\b|monetary\b|one\b|two\b|three\b|the\b|does\b|do\b|national\b|code\b)/.test(t)
    ))return null;
    const v=t.split(' '),matches=[];
    for(let j=0;j<v.length;){
      let n=Math.min(max,v.length-j),ids;
      for(;n;n--)if((ids=byName.get(v.slice(j,j+n).join(' '))))break;
      if(ids)matches.push([...ids]);
      j+=n||1;
    }
    if(matches.length!==1||matches[0].length!==1)return null;
    const i=matches[0][0],city=lex[i].type==='city';
    const seat=/\b(capitals?|seat of government|administrative centre|administrative center)\b/.test(t);
    const topics=[/\b(continents?|landmass)\b/,/\b(currenc(?:y|ies)|monetary|money|legal tender)\b/,/\b(languages?|tongue)\b/];
    const topicsHit=[2,3,4].filter(r=>topics[r-2].test(t));
    if(topicsHit.length>1)return null;
    if(topicsHit.length){
      if(seat&&!city)return null;
      return [i,city?[1,topicsHit[0]]:topicsHit];
    }
    if(!seat&&!(city&&/\b(country|nation)\b/.test(t)))return null;
    if(city&&/\b(what|which) city\b/.test(t))return null;
    return [i,[city?1:0]];
  };
}
function system(facts,physical=null){
  const {lex,table}=compile(facts),parse=reader(lex),loose=reader(lex,false);
  let readout;
  if(physical){
    requireOk(physical.length===table.length&&table.every((v,i)=>physical[i]===v),'physical read mismatch');
    readout=physical;
  }else readout=sweep(table).observed;
  const modes=new Map();
  for(let r=0;r<7;r++){
    const count=new Map();
    for(let id=1;id<=H;id++){
      const t=traverse(lex,readout,id,[r]);if(t)count.set(t,(count.get(t)||0)+1);
    }
    modes.set(r,[...count.keys()].sort((a,b)=>count.get(b)-count.get(a)||a-b)[0]||0);
  }
  function predict(q){
    const before=loose(q),raw=before?traverse(lex,readout,...before):0;
    const rawHops=before?before[1].length:0;
    const plan=parse(q);if(!plan)return {raw,rawHops,full:0,single:0,majority:0,shift:0,hops:0};
    const [i,path]=plan,y=traverse(lex,readout,i,path);
    return {raw,rawHops,full:y,single:path.length===1?y:0,majority:modes.get(path.at(-1)),
      shift:traverse(lex,readout,i%H+1,path),hops:path.length};
  }
  return {predict,lex};
}
if(typeof module!=='undefined')module.exports={H,W,AMB,TYPE,DOMAIN,word,decode,offset,compile,sweep,edit,traverse,reader,words,system,cue};
