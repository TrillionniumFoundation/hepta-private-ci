// Pure ES module. No I/O. Source snapshot 7c018d0cb290018b07071c8dcf76dd660d580ada.
// Program rules from fact_port/{kernel,serve}.py, fact_world/worlds.py,
// fact_scope/{scope.py,clauses.txt}, fact_decision/features.py,
// fact_path/{graph.py,model.py,cues.txt,names.txt,NATIVE.json} and stem_capacity/bank.py.
// makeOrgan(JSON.parse(modelText)).dispatch({op:"state",lane:"parent"}) is synchronous.
// Supply plain JSON values. After parsing, duplicate keys and number spellings cannot be audited.
// Only the fact interface is supported. No seed subprocess, I/O, origin authentication or device access.
// This is a JS implementation of the F32 equations and integer masks, not native HIA or BLAS.
// HEAT is the upstream 65-entry temporal.both impulse response, not a table of answers.
// Unicode lowercase + normalization approximates Python casefold outside the supported examples.
const stringify = JSON.stringify;
function need(ok) { if (!ok) throw new TypeError("fact profile"); }
const own = (obj,k) => Object.prototype.hasOwnProperty.call(obj,k);
const plain = x => x!==null && typeof x==="object" && !Array.isArray(x)
    && (Object.getPrototypeOf(x)===Object.prototype || Object.getPrototypeOf(x)===null);
const shape = (o,keys) => plain(o) && Object.keys(o).length===keys.length && keys.every(k=>own(o,k));
const utf8 = s => {
  const b=[];
  for(const ch of s) {
    const c=ch.codePointAt(0);
    if (c<128) b.push(c);
    else if(c<2048) b.push(192|(c>>6),128|(c&63));
    else if(c<65536) {need(c<0xd800||c>0xdfff);b.push(224|(c>>12),128|((c>>6)&63),128|(c&63))}
    else b.push(240|(c>>18),128|((c>>12)&63),128|((c>>6)&63),128|(c&63));
  }
  return b;
};
function clean(s,n) {
  need(typeof s==="string" && s.length>0 && s.length<=n && s.trim()===s);
  need(!/[\p{C}\p{Z}]/u.test(s.replace(/ /g,"")) && utf8(s).length<=n);
  return s;
}

// SHA-256 of canonical short UTF-8 model and lexicon records for Python state-id interoperability.
// This is a local identity check, not an authorization token.
const RK=[
  0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
  0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
  0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
  0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
  0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
  0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
  0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
  0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
function digest(s) {
  const data=utf8(s),n=data.length;
  need(n<=8388608);
  data.push(128);
  while(data.length%64!==56)data.push(0);
  data.push(0,0,0,0,n>>>21,(n>>>13)&255,(n>>>5)&255,(n<<3)&255);
  const h=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,
    0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]);
  const r=(x,n)=>x>>>n|x<<(32-n),w=new Uint32Array(64);
  for(let k=0;k<data.length;k+=64){
    for(let j=0;j<16;j++){
      const t=k+j*4;
      w[j]=data[t]<<24|data[t+1]<<16|data[t+2]<<8|data[t+3];
    }
    for(let j=16;j<64;j++){
      const a=w[j-15],b=w[j-2];
      w[j]=w[j-16]+(r(a,7)^r(a,18)^a>>>3)+w[j-7]+(r(b,17)^r(b,19)^b>>>10);
    }
    let [a,b,c,d,e,f,g,l]=h;
    for(let j=0;j<64;j++){
      const s1=r(e,6)^r(e,11)^r(e,25),s0=r(a,2)^r(a,13)^r(a,22);
      const t=l+s1+((e&f)^(~e&g))+RK[j]+w[j];
      const u=s0+((a&b)^(b&c)^(c&a));
      l=g;g=f;f=e;e=(d+t)>>>0;d=c;c=b;b=a;a=(t+u)>>>0;
    }
    const last=[a,b,c,d,e,f,g,l];
    for(let i=0;i<8;i++)h[i]+=last[i];
  }
  return Array.from(h,x=>x.toString(16).padStart(8,"0")).join("");
}

const ALPHABET="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
function decodeHead(s) {
  need(typeof s==="string" && s.length===10924 && s.endsWith("="));
  const buf=new ArrayBuffer(8192),out=new Uint8Array(buf);
  let bits=0,x=0,pos=0;
  for(let i=0;i<s.length-1;i++){
    const v=ALPHABET.indexOf(s[i]);need(v>=0);
    x=x*64+v;bits+=6;
    if(bits>=8){bits-=8;out[pos++]=x>>bits;x&=(1<<bits)-1}
  }
  need(pos===8192 && bits===2 && x===0);
  const view=new DataView(buf);
  const weights=new Float32Array(2048);
  for(let i=0;i<weights.length;i++){
    weights[i]=view.getFloat32(i*4,true);
    need(Number.isFinite(weights[i]));
  }
  return weights;
}

// Two physical events. Tied drive rows and seven bipolar query axes are expanded
// mathematically; every unshared output coefficient is read. Math.fround marks F32 steps.
const f=Math.fround, add=(x,y)=>f(f(x)+f(y)),mul=(x,y)=>f(f(x)*f(y)),
      exp32=x=>f(Math.exp(x)),em1=x=>f(Math.expm1(x)),div=(x,y)=>f(f(x)/f(y));
function flow(drive,dt,b,a) {
  const z=add(.825,-drive),y=Math.max(0,z),r=exp32(-y),d=-em1(-y),r2=mul(r,r);
  const u1=mul(469/2474,add(2,r));
  const u2=mul(2944/11133,add(add(3,mul(2,r)),r2));
  const c=add(mul(mul(d,d),add(u1,u2)),mul(640/3711,add(mul(mul(y,r2),r2),-d)));
  const p=mul(add(1,mul(3,y)),exp32(mul(-3,y)));
  const h=z>=0?mul(add(.625,mul(.5,y)),r2):add(1,-mul(.375,exp32(mul(2,z))));
  const lam=add(.5,h),eq=div(.5,lam),clip=v=>Math.max(0,Math.min(1,v));
  const steady=div(add(add(mul(3,clip(c)),mul(9,clip(p))),mul(mul(4,eq),h)),16);
  const db=exp32(mul(-.75,dt)),da=exp32(mul(-lam,dt)),gap=mul(add(lam,-.75),dt);
  const g0=Math.abs(gap)<1e-4 ?
    mul(db,add(1,mul(gap,add(-.5,mul(gap,add(1/6,-div(gap,24))))))) :
    mul(gap>=0?db:da,div(-em1(-Math.abs(gap)),Math.abs(gap)));
  const g=mul(mul(.1875,h),mul(dt,g0));
  return [
    add(add(mul(db,b),mul(g,a)),add(mul(-em1(mul(-.75,dt)),steady),-mul(g,eq))),
    add(mul(da,a),mul(-em1(mul(-lam,dt)),eq))
  ];
}
function headEngine(base64){
  const w=decodeHead(base64);
  const d=2048,scale=f(1/Math.sqrt(30)),ln=Math.log(128);
  const norm=v=>div(1,Math.sqrt(add(v/d,1e-6)));
  const dt=add(.05,div(.95,add(1,exp32(-f(Math.log((.35-.05)/(1-.35)))))));
  const drive=mul(f(.8*Math.sqrt(1/d+1e-6)),norm(1));
  const boundary=[0,drive].map(x=>{
    const [b,a]=flow(x,dt,.5,.5);
    const [last]=flow(0,dt,b,a);
    return mul(6,add(last,-.375));
  });
  const strength=mul(f(ln*Math.sqrt(7/d+1e-6)),norm(7));
  const logistic=Float32Array.from({length:128},(_,distanceMask)=>{
    let v=0;
    for(let k=0;k<7;k++)v=add(v,(distanceMask&(1<<k))?-strength:strength);
    return div(1,add(1,exp32(-add(v,f(-6*ln)))));
  });
  function score(i,j) {
    let sum=0;
    for(let group=0;group<16;group++){
      const b=boundary[+(i===group)];
      for(let k=0;k<128;k++)sum=f(sum+f(w[128*group+k]*f(b*logistic[j^k])));
    }
    return f(scale*sum);
  }
  let min=Infinity,max=0,positive=0;
  for(let i=0;i<16;i++)for(let j=0;j<128;j++){
    const s=score(i,j),v=Math.abs(s);
    need(v>.94 && v<2);
    min=Math.min(min,v);max=Math.max(max,v);positive+=+(s>0);
  }
  return {score,diagnostic:{rows:16,columns:128,min,max,positive,dt,boundary}};
}
// Optional diagnostic for a model integrator, not a second decision path.
export function inspectHead(data, before) {
  const current=headEngine(data.head),summary=current.diagnostic;
  if(before===undefined)return summary;
  const source=headEngine(before.head),columns=new Set();
  let changedSigns=0,outsideScope=0;
  for(let i=0;i<16;i++)for(let j=0;j<128;j++){
    const old=source.score(i,j)>0,after=current.score(i,j)>0;
    if(old!==after){changedSigns++;columns.add(j)}
    if(after!==Boolean(old&&(i&1)&&(j&4)))outsideScope++;
  }
  return {...summary,changedSigns,changedColumns:columns.size,outsideScope};
}

const HEAT=[1024,902,770,650,546,457,382,319,267,224,188,159,134,114,97,83,71,62,54,47,41,37,33,29,27,24,22,20,19,17,16,15,14,13,13,12,11,11,10,10,10,9,9,8,8,8,8,7,7,7,7,6,6,6,6,6,6,5,5,5,5,5,5,5,5];
const ZH=new Map([
  ["作者",[50,"author"]],["开发者",[178,"developer"]],["雇主",[108,"employer"]],
  ["首席执行官",[169,"CEO"]],["总部",[159,"headquarters"]],["所在国",[17,"country"]],
  ["首都",[36,"capital"]],["国籍",[27,"citizenship"]],["货币",[38,"currency"]],
  ["官方语言",[37,"official language"]],["所在洲",[30,"continent"]]
]);
function words(s){
  return s.toLowerCase().replaceAll("ß","ss").replaceAll("ς","σ")
    .normalize("NFKD").replace(/\p{M}/gu,"").match(/[\p{L}\p{N}]+/gu)||[];
}
const lineRows=s=>s.trim().split("\n").map(x=>x.split("|"));
const aliases=new Map(),cues=new Map();
for(const [x,...ys] of lineRows("United States of America|USA|U.S.A.|US|U.S.|United States\nUnited Kingdom|UK|U.K.|Britain|Great Britain|United Kingdom of Great Britain and Northern Ireland\nCzech Republic|Czechia\nTurkey|Türkiye\nRussia|Russian Federation\nChina|People's Republic of China|PRC\nSouth Korea|Republic of Korea\nNorth Korea|Democratic People's Republic of Korea\nEast Timor|Timor-Leste\nBahamas|the Bahamas\nGambia|the Gambia\nIvory Coast|Côte d'Ivoire\nUnited Arab Emirates|UAE\nGermany|Federal Republic of Germany\nMyanmar|Burma\nIran|Islamic Republic of Iran\nCape Verde|Cabo Verde\nNorth Macedonia|Republic of Macedonia\nMicronesia|Federated States of Micronesia\nWashington D.C.|Washington DC\nKyiv|Kiev\nEswatini|Swaziland"))
  for(const y of ys)aliases.set(words(y).join(" "),words(x).join(" "));
function key(s){
  const v=words(s).join(" ");return aliases.get(v)||v;
}
for(const [id,main,extra] of lineRows("P17|country,nation,which state|located,based,belongs,situated,location,part of\nP27|citizenship,nationality,citizen,national of,citizens,nationalities|country,nation,belongs,from\nP30|continent,continental,continents|\nP36|capital,capital city,capital town|\nP37|official language,official languages,national language,officially spoken|language,languages,speak,spoken\nP38|currency,money,monetary unit,legal tender,currencies|\nP6|head of government,prime minister,premier,chancellor,governor,mayor|government,leader,leads\nP35|head of state,president,monarch,king,queen|head,leader,leads,ruler,ruled\nP47|borders,border,neighboring,neighbouring|\nP131|located in the administrative,administrative,province,state,municipality,county|city,region,located,situated,district\nP19|place of birth,born,birthplace,birth|from,city\nP20|place of death,died,death,passed away|\nP22|father,dad,paternal|parent\nP25|mother,mom,maternal|parent\nP26|spouse,husband,wife,married,marriage,partner,wed|\nP40|child,daughter,son,children|\nP3373|brother,sister,sibling|\nP103|native language,mother tongue,first language,natively|language,tongue,speak\nP1412|language spoken,languages spoken,spoken languages,speaks,can speak|language,languages,spoken,speak\nP106|occupation,profession,career,job,livelihood,line of work|work,field\nP101|field of work,specialty,discipline,specialization|work,field,area\nP39|position,office,post,position held|hold,role\nP102|political party,party,political affiliation|member,political\nP140|religion,faith,religious|\nP69|educated,studied,attend,attended,education,alma mater,graduated|school,university,college\nP108|employer,employed,worked for,works for|work,company,institution\nP463|member of,member,membership|organization\nP166|award,awarded,received,prize,won,honor|\nP800|notable work,best known,famous for|work\nP1411|nominated,nomination|\nP112|founder,co founder,founded,founders,established,co founded|created,started\nP127|owner,owned,owns,ownership,possesses|belongs\nP749|parent company,parent organization,subsidiary|company\nP159|headquarters,headquartered,main office,head office,hq,headquarter|located,based,city\nP169|ceo,chief executive officer,chief executive|head,leads\nP488|chairperson,chairman,chairwoman|\nP137|operator,operated,operates,managed|\nP178|developer,developed,develops|created\nP176|manufacturer,manufactured,makes,made by|produced\nP264|record label,label,signed|\nP449|network,broadcast,channel,aired|\nP123|publisher,published,publishes,publication|\nP170|creator,created|made\nP50|author,written,wrote,writer,penned|book\nP57|director,directed,film director,directs|\nP58|screenwriter,screenplay,script,wrote the script|written,writer,wrote\nP161|cast,actor,actress,starring,acted,played|role\nP162|producer,produced|\nP86|composer,composed,music by|music\nP175|performer,performed,singer,sang,artist,recorded|played,song\nP136|genre,genres|style,kind,type\nP264|record company,recording label|\nP495|country of origin,origin,originated,originates,originally,originating|country,nation,created,invented,from,made,produced\nP364|original language,originally in,originally spoken,originally written|language,languages,spoken,filmed\nP407|language,languages|spoken,written\nP282|writing system,script,alphabet,written in|written\nP279|subclass,type of,kind of|\nP31|instance,instance of|type,kind,category\nP361|part of,component,belongs to|member\nP527|has part,composed of,consists of|\nP641|sport,sports,discipline|played\nP54|team,club,plays for,played for,squad,teams|play,member,represent\nP118|league,division,competition|\nP413|position,playing position|\nP286|coach,head coach,manager|\nP115|stadium,home venue,ground,arena|\nP206|body of water,river,sea,ocean|\nP276|venue,location,located|place,city,held\nP740|formed,formation,place of formation,founded|created,city\nP937|work location,workplace|work\nP551|residence,resides,lives,lived,resident|\nP1303|instrument,plays the instrument,instruments|\nP1441|present in work,appears,featured|\nP674|character,characters|\nP840|set in,setting|\nP1376|capital of,seat of government|capital,country")){
  const rel=Number(id.slice(1)),list=cues.get(rel)||[];
  for(const [group,weight] of [[main,3],[extra,1]])for(const x of group.split(",")){
    if(!x)continue;
    const w=words(x);need(w.length);
    list.push([w,weight+Number(w.length>1)]);
  }
  cues.set(rel,list);
}
function phrases(source){
  const map=new Map();
  let size=0;
  for(const [rs,items] of lineRows(source)){
    const ids=rs.split(" ").map(Number);
    for(const label of items.split(",")){
      const list=words(label);
      size=Math.max(size,list.length);
      map.set(list.join(" "),ids);
    }
  }
  return {map,size};
}
const requiredTerms="641|sport,sports,sporting discipline,sporting activity,athletic discipline,athletic activity,sporting event\n413|position,role on the field,playing role,field position\n27|citizen,citizenship,citizens,nationality,holds a passport,holds citizenship\n495|country of origin,originates from,originate,originated,origin,originated in,hail from\n36|capital,capital city,seat of government\n30|continent,continents,continental\n38|currency,legal tender\n37 364 1412 103 407|language,languages,tongue\n37|official language,official languages\n19|born,birthplace,birth\n20|deceased,passed away,died,death\n26|husband,wife,spouse,married,marriage,marry,wed\n22|father,dad\n25|mother,mom\n40|son,daughter,child\n140|religion,religious,faith,belief system\n69|studied,graduate of,graduated,studies,educated\n108|employer,employed by,works for,worked for\n6 35 1037 1308|president,chancellor\n35|head of state\n6|head of government,prime minister\n169|ceo,chief executive officer\n112|founder,founders,founded,co founded,co founder,founding\n170 112 178|created,creator,creators\n178|developed,developer,developers\n159|head office,headquarters,headquartered,headquarter,hq\n176|manufacturer,manufacturers,manufactured\n136|genre,genres\n50|author,authors,written,wrote,penned\n449|television network,broadcast network,network,broadcast,aired\n175|performer,performed,artist,singer,sang\n106|occupation,profession\n488 1037|chairman,chairperson,chairwoman\n286|coach,coached\n54|sports team,plays for";
const demand=phrases(requiredTerms),leaves=phrases(requiredTerms+"\n"+"17 27 495 1376|country,nation,countries,which nation\n131 159 19 20 276 740 36|city,town,metropolis\n131 159 17 19 20 276 740 36|where\n19 20 131 159 276 740|place\n282|writing system,alphabet\n22 25|parent\n19|birthplace,place of birth\n20|death place,place of death\n101 106 641|discipline\n118|league,division\n641|sporting,athletics\n127|owner,owned,owns,ownership\n449|television channel\n175 86|recorded,sang\n54 118|team,club\n57|directed,director\n178 176 170 112|maker,created,created by\n1303|instrument\n103|native language,mother tongue\n86|composer,composed\n17 131 159 276 740|where is,where was,located,situated\n6 35 1037 1308|leader,head of,headed by\n27 17 495|country of\n19 27 495 17|comes from,from which country");
function clauses(q,d,start=-1,end=-1){
  const out=[];
  for(let j=0;j<q.length;){
    let found=false;
    for(let k=Math.min(d.size,q.length-j);k>0;k--){
      if(j<end && j+k>start)continue;
      const hit=d.map.get(q.slice(j,j+k).join(" "));
      if(hit){out.push(hit);j+=k;found=true;break}
    }
    if(!found)j++;
  }
  return out;
}
class Stop extends Error {}
function budget(ok){if(!ok)throw new Stop()}
function question(s){
  if(!s.startsWith("「"))return {text:s};
  const m=/^「([^「」]+)」((?:的[^的是？?]+){2,4})是(?:谁|什么|哪里)[？?]$/u.exec(s);
  budget(m);
  const seq=m[2].split("的").slice(1).map(k=>ZH.get(k));
  budget(seq.every(Boolean));
  return {text:"What is the "+seq.map(x=>x[1]).reverse().join(" of the ")+" of "+m[1]+"?",
    rels:seq.map(x=>x[0]),subject:m[1]};
}
function lexCompare(a,b){
  if(a===b)return 0;
  let j=0;
  while(j<a.length&&j<b.length){
    const delta=a.codePointAt(j)-b.codePointAt(j);
    if(delta)return delta;
    j+=a.codePointAt(j)>65535?2:1;
  }
  return a.length-b.length;
}
function append(map,k,item){
  let list=map.get(k);
  if(!list){list=[];map.set(k,list)}
  list.push(item);
}
function overlaps(tokens,j,phrase){
  return j+phrase.length<=tokens.length&&phrase.every((p,k)=>p===tokens[j+k]);
}

const ascending=(a,b)=>a[0]-b[0]||a[1]-b[1]||a[2]-b[2];
function build(namedPrior,namedGroups,head){
  need(Array.isArray(namedPrior)&&namedPrior.length<=30000);
  need(Array.isArray(namedGroups)&&namedGroups.length<=4096);
  const pool=new Map();
  function remember(x){
    clean(x,256);
    const k=key(x);
    need(k && k.split(" ").length<=40);
    const prev=pool.get(k);
    if(!prev||[...prev].length>[...x].length||
       ([...prev].length===[...x].length&&lexCompare(x,prev)<0))pool.set(k,x);
    return k;
  }
  function normalize(t){
    need(Array.isArray(t)&&t.length===3&&typeof t[1]==="string"&&/^P[1-9][0-9]{0,5}$/.test(t[1]));
    return [remember(t[0]),+t[1].slice(1),remember(t[2])];
  }
  const base=namedPrior.map(normalize);
  const rows=namedGroups.map(g=>{need(Array.isArray(g)&&g.length&&g.length<=4);return g.map(normalize)});
  const keys=Array.from(pool.keys()).sort(lexCompare),labels=keys.map(k=>pool.get(k));
  const ids=new Map(keys.map((k,i)=>[k,i+1]));
  function encode(rows){
    const data=rows.map(([a,r,b])=>[ids.get(a),r,ids.get(b)]).sort(ascending);
    return data.filter((t,i)=>i===0||ascending(t,data[i-1])!==0);
  }
  const prior=encode(base);
  const groups=rows.map(g=>{
    const e=encode(g);
    need(new Set(e.map(([a,r])=>a+":"+r)).size===e.length);
    return e;
  });
  need(new Set(groups.map(t=>stringify(t))).size===groups.length);
  const lex=digest(stringify([keys.map(k=>k.split(" ")),labels.map((v,i)=>[i+1,v])]));
  // Sorted field order matches the compact sorted JSON plus LF in kernel.seal.
  const data={groups,head,labels,lex,prior,schema:"Hepta.Fact.1"};
  return {data,id:digest(stringify(data)+"\n"),ids};
}
function named(data,edge){
  need(Array.isArray(edge)&&edge.length===3&&edge.every(v=>Number.isSafeInteger(v)&&v>0));
  const [a,r,b]=edge;
  return [data.labels[a-1],"P"+r,data.labels[b-1]];
}
function fromData(data){
  need(shape(data,["groups","head","labels","lex","prior","schema"])&&data.schema==="Hepta.Fact.1");
  need(Array.isArray(data.labels)&&Array.isArray(data.groups)&&Array.isArray(data.prior));
  need(data.prior.length<=30000 && data.groups.length<=4096&&data.labels.length<=92768);
  need(data.groups.every(g=>Array.isArray(g)&&g.length>0&&g.length<=4));
  const decode=t=>named(data,t);
  const fresh=build(data.prior.map(decode),data.groups.map(g=>g.map(decode)),data.head);
  for(const name of Object.keys(fresh.data))need(stringify(fresh.data[name])===stringify(data[name]));
  return fresh;
}
function rebind(image,drop,addition){
  const {data}=image,decode=t=>named(data,t);
  const edits=data.groups.filter((_,i)=>i!==drop).map(g=>g.map(decode));
  if(addition)edits.push(addition);
  return build(data.prior.map(decode),edits,data.head);
}
function locate(tokens,ids){
  const index=new Map(),seen=new Set(),hits=[];
  function indexName(k,a){
    if(seen.has(k))return;
    seen.add(k);
    const arr=k.split(" ");
    append(index,arr[0],[arr,a]);
  }
  for(const [k,i] of ids)indexName(k,i);
  for(const [k,v] of aliases)if(ids.has(v))indexName(k,ids.get(v));
  tokens.forEach((token,j)=>{
    for(const [ks,id] of index.get(token)||[])if(overlaps(tokens,j,ks))hits.push([j,j+ks.length,id]);
  });
  return hits.filter(([l,h])=>!hits.some(([x,y])=>x<=l&&y>=h&&y-x>h-l));
}

// Each bit is one possible transaction. Different transactions cannot be joined as one.
function columns(data){
  const touched=new Map(),edges=new Map(),parent=new Map();
  const all=(1n<<BigInt(data.groups.length))-1n;
  function edge(a,r,b){
    const id=a+":"+r+":"+b;
    if(!edges.has(id))edges.set(id,{a,r,b,owned:0n,valid:0n});
    return edges.get(id);
  }
  data.groups.forEach((group,i)=>{
    const mask=1n<<BigInt(i);
    for(const [a,r,b] of group){
      const target=a+":"+r;
      touched.set(target,(touched.get(target)||0n)|mask);
      edge(a,r,b).owned|=mask;
    }
  });
  for(const [a,r,b] of data.prior)append(parent,a+":"+r,b);
  for(const [a,r,b] of data.prior){
    const k=a+":"+r;
    if(parent.get(k).length===1)edge(a,r,b).valid=all^(touched.get(k)||0n);
  }
  const by=new Map();
  for(const e of edges.values()){
    e.valid|=e.owned;
    if(e.valid)append(by,e.a,e);
  }
  for(const items of by.values())items.sort((x,y)=>x.r-y.r||x.b-y.b);
  return {by,all,parent,groups:new Set(data.groups.map(g=>stringify(g)))};
}
function traces(anchors,col,q){
  const memo=new Map();
  function count(a,k){
    const id=a+":"+k;
    if(memo.has(id))return memo.get(id);
    let n=0;
    for(const t of col.by.get(a)||[]){
      n+=1+(k>1?count(t.b,k-1):0);budget(n<=8192);
    }
    memo.set(id,n);
    return n;
  }
  budget(anchors.reduce((n,t)=>n+count(t[2],4),0)<=8192);
  const asks=clauses(q,demand),by=new Map(),spans=new Map();
  function hits(r){
    if(!spans.has(r)){
      const list=[];
      for(const [phrase,w] of cues.get(r)||[])
        for(let i=0;i+phrase.length<=q.length;i++)
          if(overlaps(q,i,phrase))list.push([i,i+phrase.length,w]);
      spans.set(r,list);
    }
    return spans.get(r);
  }
  let products=0;
  for(const [,,id] of anchors){
    const paths=[];
    const used=new Set([id]);
    function visit(a,trail,valid,edits){
      for(const e of col.by.get(a)||[]){
        const live=valid&e.valid;
        if(!live||used.has(e.b))continue;
        const t=[...trail,[e.a,e.r,e.b]],active=edits|e.owned;
        if(t.length>=2 && (live&active)){
          let n=1;
          for(const [,r] of t)n*=1+new Set(hits(r).map(v=>v[0])).size;
          products+=n;
          budget(products<=80000);
          if(asks.every(rs=>t.some(([,r])=>rs.includes(r))))paths.push(t);
        }
        if(t.length<4){
          used.add(e.b);
          visit(e.b,t,live,active);
          used.delete(e.b);
        }
      }
    }
    visit(id,[],col.all,0n);
    by.set(id,paths);
  }
  return {by,hits};
}
function witness(t,col){
  let width=0;
  for(let bits=1;bits<(1<<t.length);bits++){
    const selected=[];
    let ok=true;
    t.forEach(([a,r,b],i)=>{
      if(bits&(1<<i))selected.push([a,r,b]);
      else{
        const y=col.parent.get(a+":"+r);
        if(!y||y.length!==1||y[0]!==b)ok=false;
      }
    });
    if(ok&&selected.length>width&&col.groups.has(stringify(selected.sort(ascending))))width=selected.length;
  }
  return width;
}
const bitCount=x=>{let n=0;for(;x;x&=x-1)n++;return n};
const packedFlags=bits=>bits.reduce((n,b,i)=>n+(b?1<<i:0),0);
function lexical(q,left,end,rels,hits){
  const required=clauses(q,leaves,left,end);
  const taken=new Set([0]);
  for(const ids of required){
    const old=Array.from(taken);
    rels.forEach((r,i)=>{
      if(ids.includes(r))for(const x of old)if(!(x&(1<<i)))taken.add(x|(1<<i));
    });
  }
  const satisfied=Math.max(...Array.from(taken,bitCount));
  const starts=new Map();
  let strong=false;
  rels.forEach((r,i)=>{
    for(const [j,h,w] of hits(r)){
      if(j<end&&h>left)continue;
      append(starts,j,[h,1<<i]);
      if(w>=3&&i===rels.length-1)strong=true;
    }
  });
  const states=Array.from({length:q.length+1},()=>new Set());
  states[0].add(0);
  for(let j=0;j<q.length;j++){
    for(const mask of states[j]){
      states[j+1].add(mask);
      for(const [h,bit] of starts.get(j)||[])if(!(mask&bit))states[h].add(mask|bit);
    }
  }
  const supported=Math.max(...Array.from(states[q.length],bitCount));
  return [satisfied===required.length,satisfied+1>=required.length,
    supported===rels.length,supported+1>=rels.length,
    !!required.length&&required[0].includes(rels[rels.length-1]),strong];
}

function nearestEven(v){
  const z=Math.floor(v);
  return v-z===.5?z+(z%2):Math.round(v);
}
function choose(anchors,paths){
  const field=new Map(),flat=new Map(),terminals=new Set();
  function update(map,value,t){
    const y=t[t.length-1][2];
    if(value>3072 && (!map.has(y)||map.get(y).value<value))map.set(y,{value,t});
  }
  function winner(map){
    let best=-1,top;
    for(const {value,t} of map.values()){
      if(value>best){best=value;top=t}
      else if(value===best)top=undefined;
    }
    return top;
  }
  for(const [j,h,a] of anchors){
    for(const trail of paths.by.get(a)){
      const n=trail.length;
      terminals.add(trail[n-1][2]);
      const evidence=trail.map(([,r],k)=>{
        const records=new Map();
        for(const [i,last,w] of paths.hits(r)){
          if(i<h&&last>j)continue;
          records.set(i,Math.max(w,records.get(i)||0));
        }
        const dest=nearestEven(2+(Math.max(j,4)-2)*(1-k/(n-1)));
        return Array.from(records.keys()).sort((x,y)=>x-y).map(i=>[i,
          96*records.get(i)-(k===n-1?8*Math.min(i,20):0),
          HEAT[Math.min(Math.abs(i-dest),64)]>>3]);
      });
      const used=[];
      function visit(k,score,heat){
        if(k===n){update(flat,score,trail);update(field,score+heat,trail);return}
        if(k!==n-1)visit(k+1,score-139,heat);
        for(const [i,strength,bonus] of evidence[k]){
          if(used.includes(i))continue;
          const reverse=used.reduce((z,p)=>z+Number(i>p),0);
          used.push(i);
          visit(k+1,score+strength-48*reverse,heat+bonus);
          used.pop();
        }
      }
      visit(0,3072+60*Math.min(h-j,6)-86*n,0);
    }
  }
  const t=winner(field);
  return t&&t===winner(flat)?{t,single:terminals.size===1}:null;
}
const no=status=>({answer:null,status,relations:[]});
function consult(image,raw,head) {
  need(typeof raw==="string"&&raw.length<=1024&&utf8(raw).length<=1024);
  const s=clean(raw.trim(),1024);
  if(!image.data.groups.length)return no("inactive");
  const query=question(s),q=words(query.text);
  need(q.length>0&&q.length<=96);
  const anchors=locate(q,image.ids);
  budget(anchors.length<=8);
  if(!anchors.length)return no("declined");
  const col=columns(image.data),paths=traces(anchors,col,q),winner=choose(anchors,paths);
  if(!winner)return no("declined");
  const {t,single}=winner,width=witness(t,col),relations=t.map(z=>z[1]);
  const variants=anchors.filter(x=>x[2]===t[0][0]).map(([j,h])=>lexical(q,j,h,relations,paths.hits));
  const i=packedFlags([width>0,width>1,width===t.length,single]);
  const j=packedFlags([...variants[0].map((_,k)=>variants.every(xs=>xs[k])),anchors.length===1]);
  if(head.score(i,j)<=0)return no("declined");
  if(query.rels&&(!relations.every((r,k)=>r===query.rels[k])||
      relations.length!==query.rels.length||image.ids.get(key(query.subject))!==t[0][0]))return no("signature");
  const target=t[t.length-1][2];
  for(const ts of paths.by.values())for(const row of ts){
    if(row.length===t.length&&row.every(([,r],k)=>r===relations[k])
        &&row[row.length-1][2]!==target)return no("conflict");
  }
  return {answer:image.data.labels[target-1],status:"hypothesis",relations};
}

function requireState(c,expected) {
  need(shape(expected,["id","epoch"])&&expected.id===c.image.id&&
      Number.isSafeInteger(expected.epoch)&&expected.epoch===c.epoch);
}
const state=c=>({id:c.image.id,epoch:c.epoch});
const cell=image=>({image,epoch:0,history:[]});
export function makeOrgan(data) {
  need(plain(data)&&typeof data.head==="string");
  const head=headEngine(data.head);
  const family=new Map([["parent",cell(fromData(data))]]);
  function handle(o) {
    need(plain(o)&&own(o,"op")&&own(o,"lane"));
    const {op,lane}=o;
    need(typeof op==="string"&&typeof lane==="string"&&family.has(lane));
    const cell0=family.get(lane);
    const common=["op","lane"];
    if(op==="state"){
      need(shape(o,common));
      return {lane,state:state(cell0)};
    }
    if(op==="query"){
      need(shape(o,[...common,"text"])||shape(o,[...common,"text","expected"]));
      if(own(o,"expected"))requireState(cell0,o.expected);
      let result;
      try{result=consult(cell0.image,o.text,head)}catch(e){
        if(!(e instanceof Stop))throw e;
        result=no("budget");
      }
      return {lane,state:state(cell0),...result};
    }
    const field=op==="fork"?"name":op==="add"?"group":op==="drop"?"index":null;
    need(field||op==="undo");
    need(shape(o,[...common,"expected",...(field?[field]:[])]));
    requireState(cell0,o.expected);
    if(op==="fork"){
      const name=clean(o.name,40);
      need(family.size<8&&!family.has(name));
      const next=cell(cell0.image);
      family.set(name,next);
      return {lane:name,state:state(next)};
    }
    need(lane!=="parent");
    if(op==="undo"){
      need(cell0.history.length>0);
      cell0.image=cell0.history.pop();
    } else {
      need(cell0.history.length<32);
      let fresh;
      if(op==="add"){
        need(Array.isArray(o.group)&&o.group.length>=1&&o.group.length<=4);
        fresh=rebind(cell0.image,-1,o.group);
      } else {
        need(Number.isSafeInteger(o.index)&&o.index>=0&&o.index<cell0.image.data.groups.length);
        fresh=rebind(cell0.image,o.index);
      }
      cell0.history.push(cell0.image);
      cell0.image=fresh;
    }
    cell0.epoch++;
    return {lane,state:state(cell0)};
  }
  return Object.freeze({
    dispatch(message){
      let result;
      try{
        const s=stringify(message);
        need(s && s.length<=1048576 && utf8(s).length<=1048576);
        result=handle(message);
      } catch {result={status:"rejected"}}
      return {...result,authority:"DENY_ALL",external_actions:0};
    }
  });
}
