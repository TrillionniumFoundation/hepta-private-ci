// Reads frozen numeric fixtures only. Does not evaluate SQL or source from the snapshots.
// readGit(oid) returns the compressed bytes asynchronously, digest(Uint8Array) returns a lowercase SHA-256 string.
export const auditCell=async (readGit,digest)=>{
const db=(id,src,shaBytes)=>{
const parseDB=(src)=>{
const ck=x=>{if(!x)throw Error("malformed or out of scope")};
const m=new DataView(src.buffer,src.byteOffset,src.byteLength),sn=x=>m.getUint16(x),ln=x=>m.getUint32(x),s=sn(16),n=ln(28),usable=s-src[20];
ck(src.length<16*1024*1024&&String.fromCharCode(...src.slice(0,16))==="SQLite format 3\0"&&s===4096&&usable===s&&src.length===n*s&&ln(56)===1&&ln(24)===ln(92));
function head(b,o){
 let x=0n;for(let j=0;j<9;j++){
  let v=b[o++];ck(v!==undefined);if(j===8)return [(x<<8n)+BigInt(v),o];
  x=(x<<7n)+BigInt(v&127);if(v<128)return [x,o]
 }throw Error("invalid")
}
function short(b,o){let [z,i]=head(b,o);ck(z<1<<27);return [Number(z),i]}
function record(b){
 let [size,k]=short(b,0),z=size,values=[];
 ck(z<=b.length);while(k<size){
  let [v,t]=short(b,k);k=t;ck(v<10||v>=12);
  let L=v<10?[0,1,2,3,4,6,8,8,0,0][v]:Math.floor((v-12)/2);
  let a=b.subarray(z,z+L);z+=L;ck(a.length===L);
  if(v<10){
   if(v===7){values.push(new DataView(a.buffer,a.byteOffset,L).getFloat64(0));continue}
   if(v===0){values.push(null);continue}
   if(v>7){values.push(v-8);continue}
   let val=0n;for(let x of a)val=(val<<8n)+BigInt(x);if(a[0]>=128)val-=1n<<BigInt(8*L);values.push(Number(val))
  }else values.push({kind:v&1?"text":"bytes",bytes:a})
 }
 ck(k===size&&z===b.length);return values
}
function rows(root){
 const visited=new Set(),out=[];
 function page(p){ck(!visited.has(p)&&Number.isInteger(p)&&p>0&&p<=n);visited.add(p);return (p-1)*s}
 function scan(p,depth=0){
  ck(depth<12);
  let at=page(p),hdr=at+(p===1?100:0),kind=src[hdr],count=sn(hdr+3),offs=hdr+(kind===5?12:8);ck([5,13].includes(kind)&&count<=2048&&offs+count*2<=at+s);
  for(let j=0;j<count;j++){
   let i=at+sn(offs+j*2);ck(i>=offs+count*2&&i<at+s);
   if(kind===5){scan(ln(i),depth+1);continue}
   let [len,t]=short(src,i),[id,r]=head(src,t);
   ck(len<8388608);
   let min=Math.floor((usable-12)*32/255)-23,max=usable-35,loc=len;
   if(len>max){let test=min+(len-min)%(usable-4);loc=test>max?min:test}
   let body=src.subarray(r,r+loc);ck(r+loc<=at+usable);
   if(loc<len){
    ck(r+loc+4<=at+usable);
    let next=ln(r+loc),tmp=new Uint8Array(len);tmp.set(body);
    while(loc<len){let a=page(next),l=Math.min(len-loc,usable-4);tmp.set(src.subarray(a+4,a+4+l),loc);loc+=l;next=ln(a)}
    ck(next===0);body=tmp;
   }
   out.push([Number(id),record(body)]);
  }
  if(kind===5)scan(ln(hdr+8),depth+1)
 }
 scan(root);return out;
}
function word(v){ck(v?.kind==="text"&&v.bytes.length<4096);return String.fromCharCode(...v.bytes)}
let tables={};for(let [id,[type,name,tbl,p,ddl]] of rows(1)){if(word(type)==="table"){let key=word(name);ck(/^[a-zA-Z][a-zA-Z0-9_]*$/.test(key));tables[key]={p,ddl:word(ddl)}}}
return {tables,rows,word,n,free:ln(36)}
};
const req=(b,what)=>{if(!b)throw Error(id+' '+what)};
const x=parseDB(src);
const read=u=>{req(u?.kind==="text","text");let s="";for(let j=0;j<u.bytes.length;j+=10000)s+=String.fromCharCode(...u.bytes.subarray(j,j+10000));return decodeURIComponent(escape(s))};
const loadtable=t=>x.rows(x.tables[t].p).map(([i,a])=>a);
req(Object.keys(x.tables).sort().join()==='events,sessions','schema');
const evt=loadtable("events"),ss=loadtable("sessions");
req(evt.length<1000&&ss.length<100,'size');
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b),ops={},prev=new Map(),ids=new Set(),events=[],starts=[];
let chain=0,mismatch=0,head=0,differ=[];
function extract(txt,key){
 let start=txt.indexOf('"'+key+'":')+key.length+3;
 req(start>key.length+2&&txt[start]==='{','wrapper');
 let depth=0,q=false;
 for(let j=start;j<txt.length;j++){let c=txt[j];
  if(q){if(c==='\\')j++;else if(c==='"')q=false;continue}
  if(c==='"')q=true;
  else if(c==='{')depth++;else if(c==='}'&&--depth===0)return txt.slice(start,j+1);
 }
 throw Error('incomplete');
}
for(let [scope,rev,key,request,record,seal]of evt){
 let text=read(record),obj=JSON.parse(text),op=obj.request.payload.op;
 req(/^[a-z0-9_]{1,32}$/.test(op),'op');
 ops[op]=(ops[op]||0)+1;
 let w=extract(text,'request');
 req(/^[\x00-\x7f]+$/.test(w)&&eq(JSON.parse(w),obj.request),'wrapper identity');
 let bad=Number(shaBytes(Uint8Array.from(w,z=>z.charCodeAt(0)))!==read(request));
 mismatch+=bad;
 let d=read(seal),v=read(scope),last=prev.get(v),eid=v+'|'+read(key);
 req(!ids.has(eid)&&read(key)===obj.request_id&&eq(JSON.parse(v),obj.scope)&&obj.revision===rev,'scope');
 ids.add(eid);
 req(shaBytes(record.bytes)===d,'hash');
 if(last){req(last.revision===rev-1&&last.digest===obj.previous_digest,'chain');chain++}
 else{req(rev===0,'start');starts.push(events.length)}
 events.push(obj);
 prev.set(v,{revision:rev,digest:d,state:obj.state})
}
req(prev.size===ss.length,'counts');
for(let [scope,rev,gen,state,seal]of ss){
 let a=prev.get(read(scope)),s=JSON.parse(read(state));
 req(a.revision===rev&&a.digest===read(seal)&&a.state.generation===gen,'final revision');
 if(eq(s,a.state))head++;else differ.push(Object.keys(s).filter(k=>!eq(s[k],a.state[k])).map(k=>['contract','skill'].includes(k)?k:'unknown'))
}
return {report:{pages:x.n,records:evt.length,sessions:ss.length,links:chain,ops,full_request_mismatch:mismatch,current_state_match:head,current_state_diff:differ},events}
};
const plan=(events,reference)=>{
const Q=16777216, R=BigInt(Q),D=1n<<90n, check=(b,m)=>{if(!b)throw Error(m)};
const scale=x=>{let i=BigInt(x*2**90);check(Number(i)/2**90===x,"scale");return i};
const scalar=q=>{let n=BigInt(q.numerator)*D,d=BigInt(q.denominator);check(n%d===0n&&d>0n,"fraction");return n/d};
const eq=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
const priorState=events[0].state;
const checkFields=Object.keys(reference.tensors).filter(k=>reference.tensors[k]!==priorState.budget_policies.tensors[k]);
check(eq(checkFields,['cost','reward'])&&reference.protected_identity===priorState.budget_policies.protected_identity&&reference.model_identity!==priorState.budget_policies.model_identity,"independent budget specification");
const sources=[events[0].state,events[3].state,{skill:{spec:{...priorState.skill.spec,cost:reference.levels[1].costs.slice(1).map(q=>Number(scalar(q))/2**90)}},budget_policies:reference}];
const gap=(p,a)=>Math.abs(p-a);
const ready=(c,a,p)=>{
 const [left,right]=c.rates[a],r=left+right;
 return left/r+(p-left/r)*Math.exp(-r*c.duration[a]);
}
function make(c){
 let rows=[[{action:2,k:[-1,-1],alpha:[0,0],cost:0n}]];
 for(let h=1;h<=3;h++){
  let prev=rows.at(-1),next=[rows[0][0]];
  for(let a=0;a<2;a++){
   let r=[0,1].map(p=>ready(c,a,p)),discount=Math.exp(-c.discount_rate*c.duration[a]);
   for(let j=0;j<prev.length;j++)for(let k=0;k<prev.length;k++){
    let x=prev[j],y=prev[k],cost=scale(c.cost[a])+(x.cost>y.cost?x.cost:y.cost);
    let f=[0,1].map(l=>x.alpha[l]*c.emission[l][0]+y.alpha[l]*c.emission[l][1]);
    let alpha=r.map((z,l)=>c.gross_utility[a][l]-c.cost[a]+discount*((1-z)*f[0]+z*f[1]));
    next.push({action:a,k:[j,k],alpha,cost})
   }
  }
  rows.push(next)
 }
 return rows
}
const floor=(x,y)=>x>=0n?x/y:-((-x+y-1n)/y);
const results=sources.map((s,gen)=>{
 let rows=make(s.skill.spec),maximum=0,exact=0;
 for(let h=0;h<=3;h++){
  let level=s.budget_policies.levels[h];check(level.actions.length===rows[h].length,"length");
  for(let j=0;j<rows[h].length;j++){
   let z=rows[h][j];check(z.action===level.actions[j]&&eq(z.k,level.children[j])&&z.cost===scalar(level.costs[j]),"structure");
   maximum=Math.max(maximum,...z.alpha.map((v,i)=>gap(v,level.alpha[j][i])));exact++;
  }
 }
 check(maximum<2e-14,"rebuild");
 let t=s.budget_policies.levels[3];
 let lines=t.alpha.map(([a,b],j)=>({j,A:scale(a),B:scale(b)-scale(a),cost:scalar(t.costs[j])}));
 let budgets=[...new Set(lines.map(x=>x.cost))].sort((a,b)=>a<b?-1:a>b?1:0);
 let keys=new Set(),steps=[],constraints=0;
 for(let b of budgets){
  let active=lines.filter(x=>x.cost<=b),segments=[];
  for(let u of active){
   let lo=0n,hi=R;
   for(let v of active){
    if(u.j===v.j)continue;
    let d=u.B-v.B,c=(u.A-v.A)*R-BigInt(u.j>v.j);
    constraints++;
    if(d===0n&&c<0n){lo=R+1n;break}
    if(d>0n){let k=-floor(c,d);if(k>lo)lo=k}
    if(d<0n){let k=floor(c,-d);if(k<hi)hi=k}
    if(lo>hi)break
   }
   if(lo<=hi){segments.push([Number(lo),Number(hi),u.j,t.actions[u.j]]);keys.add(u.j)}
  }
  segments.sort((u,v)=>u[0]-v[0]);let start=0;
  for(let [l,r,j]of segments){
    check(l===start&&l<=r,'partition');start=r+1;
    for(let q of [l,r,(l+r)>>1]){
     let best=-1,max;
     for(let {A,B,j:k} of active){let y=A*R+B*BigInt(q);if(best<0||y>max){max=y;best=k}}
     check(best===j,"direct boundary")
    }
  }
  check(start===Q+1,'range');
  steps.push({cost_q90:b.toString(),eligible:active.length,segments})
 }
 return {fees:s.skill.spec.cost,maximum,policies_checked:exact,policies_top:lines.length,used:[...keys].sort((a,b)=>a-b),constraints,steps,domains:steps.length*(Q+1)};
});
let old=events[0].state,edited=events[3].state,back=events[5].state;
let changes=old.bank.weights.flatMap((w,i)=>w.flatMap((x,j)=>x===edited.bank.weights[i][j]?[]:[[i,j,x,edited.bank.weights[i][j]]]));
check(changes.length===3&&eq(back.bank.weights,old.bank.weights)&&eq(back.budget_policies.levels,old.budget_policies.levels),"reversal");
check(back.model_identity===old.model_identity&&back.skill.model_digest!==old.skill.model_digest,"generation");
let delta=0,logdelta=0,score_delta=0,num=0,reported=0,features=0,signals=0,held=0,adopt=0,rollback=0,action_trace=[],previous,currentfirst=true;
for(let [index,t]of events.entries()){
 let s=t.state,r=t.response,op=t.request.payload.op,prior=previous;
 if(op==='initialize')prior=null;
 let target=s.generation===2?edited:old;
 check(eq(target.bank.weights,s.bank.weights)&&eq(target.budget_policies.levels,s.budget_policies.levels),"frozen weights");
 check(s.skill.protected_digest===old.skill.protected_digest&&eq(s.contract,old.contract)&&eq(s.skill.event_weights,old.skill.event_weights)&&eq(s.skill.prediction_weights,old.skill.prediction_weights),"protected");
 check(t.request.expected_revision===t.revision-1&&t.request.expected_generation===(prior?.generation||1),"request");
 if(op==='encode'){
  let inp=t.request.payload.payload.input_features_q24,a=inp[0]/Q,o=inp[1]/Q,c=prior.skill.spec;
  check((a===0||a===1)&&(o===0||o===1)&&inp[2]===Math.round(c.duration[a]*Q),"inputs");
  let z=ready(c,a,prior.session.posterior[1]);
  let w=(1-z)*c.emission[0][o]+z*c.emission[1][o];
  delta=Math.max(delta,gap(z*c.emission[1][o]/w,s.session.posterior[1]));
  logdelta=Math.max(logdelta,gap(prior.session.log_evidence+Math.log(w),s.session.log_evidence));
  check(s.session.revision===prior.session.revision+1&&s.session.internal_time===prior.session.internal_time+c.duration[a],"time");
  check(scalar(s.spent_utility_exact)-scalar(prior.spent_utility_exact)===scale(c.cost[a]),"ledger");
  num++;
 }else if(prior){
  check(eq(s.session.posterior,prior.session.posterior)&&s.session.internal_time===prior.session.internal_time&&s.session.log_evidence===prior.session.log_evidence&&s.session.revision===prior.session.revision&&eq(s.spent_utility_exact,prior.spent_utility_exact),"preserve");
  check(s.generation===prior.generation+Number(op!=="propose_cost"),"generation");
  held++;adopt+=op==='adopt';rollback+=op==='rollback'
 }
 if(r.budget_decision){
  let t=s.budget_policies.levels[3],p=s.session.posterior,top=[-Infinity,-Infinity,-Infinity],budget=scale(s.episode_budget)-scalar(s.spent_utility_exact),eligible=0;
  let exact_j=-1,exact_y,theta=BigInt(r.feature_vector_q24[0]);check(theta===BigInt(Math.round(p[1]*Q)),"q24");
  for(let i=0;i<t.actions.length;i++){
   if(scalar(t.costs[i])>budget)continue;eligible++;
   let a=t.actions[i],v=t.alpha[i],y=v[0]*p[0]+v[1]*p[1];
   top[a]=Math.max(top[a],y);
   let exact=scale(v[0])*(R-theta)+scale(v[1])*theta;
   if(exact_j<0||exact>exact_y){exact_y=exact;exact_j=i}
  }
  let front=results[+(s.generation===2)].steps.filter(z=>BigInt(z.cost_q90)<=budget).at(-1);
  let seg=front.segments.find(([lo,hi])=>BigInt(lo)<=theta&&theta<=BigInt(hi));
  check(seg[2]===exact_j&&exact_j===r.quantized_policy.policy_index,"decision");
  for(let [a,key]of ['hold','emit','stop'].entries())score_delta=Math.max(score_delta,gap(r.root_values[key],top[a]));
  check(eligible===r.budget_decision.feasible_policy_count&&r.effect_authority==='none'&&r.advisory===true,"authority");reported++;
  if(index<7)action_trace.push([index,s.generation,Number(theta),r.selected_action,r.quantized_policy.policy_index,Number(scalar(s.spent_utility_exact))/2**90]);
 }
 previous=s
}
check(Math.max(delta,logdelta,score_delta)<1e-14,'errors');
return {changes,protected:old.skill.event_weights.values.length+old.skill.prediction_weights.values.length,bank:old.bank.weights.flat().length,model_identity_reused:true,skill_digest_reused:false,delta,logdelta,score_delta,num,held,adopt,rollback,reported,action_trace,results}
};
const {gz}=(()=>{
const ck=(ok)=>{if(!ok)throw Error('compressed data validation')};
const crc=new Uint32Array(256);
for(let a=0;a<256;a++){let x=a;for(let i=0;i<8;i++)x=(x>>>1)^((x&1)?0xedb88320:0);crc[a]=x}
function crc32(arr){let h=-1;for(let i=0;i<arr.length;i++)h=(h>>>8)^crc[(h^arr[i])&255];return (~h)>>>0}
function inflate(buf,size,checksum,max=4<<20){
 ck(Number.isInteger(size)&&size>=0&&size<=max);
 const out=new Uint8Array(size);
 let pos=0,bits=0,acc=0,n=0;
 function take(k){while(bits<k){ck(pos<buf.length);acc|=buf[pos++]<<bits;bits+=8}let v=acc&((1<<k)-1);bits-=k;acc>>>=k;return v}
 function tree(width){
  let lens=new Uint16Array(16),paths=new Uint16Array(16);
  for(let x of width)if(x)lens[x]++;
  let top=0,av=0;
  for(let i=1;i<=15;i++){av=(av+lens[i-1])<<1;paths[i]=av;if(lens[i])top=i;ck(av+lens[i]<=1<<i)}
  let lookup=new Uint16Array(1<<top);
  width.forEach((len,sym)=>{
    if(!len)return;let y=0,x=paths[len]++;
    for(let j=0;j<len;j++){y=(y<<1)|(x&1);x>>>=1}
    for(let j=y;j<lookup.length;j+=1<<len)lookup[j]=(sym<<4)|len
  })
  return ()=>{while(bits<top&&pos<buf.length){acc|=buf[pos++]<<bits;bits+=8}let t=lookup[acc&(lookup.length-1)];ck(t&&(t&15)<=bits);take(t&15);return t>>>4}
 }
 let last=false;
 const base=[3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258];
 do{
  last=take(1);let kind=take(2);ck(kind!==3)
  if(!kind){take(bits%8);let len=take(16);ck((len^take(16))===65535&&n+len<=size);for(let j=0;j<len;j++)out[n++]=take(8);continue}
  let symbols,distances;
  if(kind===1){
   symbols=tree(Array.from({length:288},(_,i)=>i<144?8:i<256?9:i<280?7:8));distances=tree(Array(32).fill(5))
  }else{
   let nl=take(5)+257,nd=take(5)+1,nc=take(4)+4;
   let order=[16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15],w=Array(19).fill(0);
   for(let j=0;j<nc;j++)w[order[j]]=take(3);
   let get=tree(w),lens=[];
   while(lens.length<nl+nd){
    let k=get();if(k<16)lens.push(k);
    else {if(k===16)ck(lens.length>0);let count=k===16?take(2)+3:k===17?take(3)+3:take(7)+11;
     lens.push(...Array(count).fill(k===16?lens[lens.length-1]:0))}
   }
   ck(lens.length===nl+nd&&lens[256]!==0);symbols=tree(lens.slice(0,nl));distances=tree(lens.slice(nl))
  }
  for(;;){
   let k=symbols();if(k===256)break;
   if(k<256){ck(n<size);out[n++]=k;continue}
   ck(k<=285);let j=k-257,len=base[j]+take(j<8||j===28?0:(j>>2)-1);
   let i=distances();ck(i<30);let width=(i>>1)-1;
   let distance=i<4?i+1:((2+(i&1))<<width)+1+take(width);
   ck(distance<=n&&n+len<=size);
   for(let z=0;z<len;z++){out[n]=out[n-distance];n++}
  }
 }while(!last);
 ck(n===size&&pos===buf.length&&crc32(out)===checksum);
 return out
}
function gz(buf){
 let m=new DataView(buf.buffer,buf.byteOffset,buf.byteLength);
 ck(buf[0]===31&&buf[1]===139&&buf[2]===8&&(buf[3]&~(8|16|2))===0);
 let off=10;for(let flag of [8,16])if(buf[3]&flag){while(buf[off])off++;off++}if(buf[3]&2)off+=2;
 return inflate(buf.subarray(off,-8),m.getUint32(buf.length-4,true),m.getUint32(buf.length-8,true))
}
function zip(buf,key){
 let m=new DataView(buf.buffer,buf.byteOffset,buf.byteLength),u32=i=>m.getUint32(i,true),u16=i=>m.getUint16(i,true),i=buf.length-22;
 while(i>0&&u32(i)!==0x06054b50)i--;
 ck(i>0&&u16(i+10)<100);
 let where=u32(i+16),n=u16(i+10)
 for(let j=0;j<n;j++){
  ck(u32(where)===0x02014b50);
  let len=u16(where+28),path=String.fromCharCode(...buf.subarray(where+46,where+46+len));
  if(path===key){
    let pos=u32(where+42);ck(u32(pos)===0x04034b50);
    let start=pos+30+u16(pos+26)+u16(pos+28),z=buf.subarray(start,start+u32(where+20)),how=u16(where+10);
    ck((how===0||how===8)&&z.length===u32(where+20));
    if(how===0){ck(crc32(z)===u32(where+16));return z}
    return inflate(z,u32(where+24),u32(where+16),10<<20)
  }
  where+=46+len+u16(where+30)+u16(where+32)
 }
 throw Error('missing item')
}
return {inflate,gz,zip,crc32}
})();
const refs=[["P8844","a103125b71673e859a43dd6fac694007e016cfda",34355,"52793ac4903b3aa7d788ae786469fc698e595c7799922bcce5592bc0a3daa123"],["P8845","7eef9715e72c4b6fa8112c0b37e3b2494088f9f1",220890,"f8939d990645dbe49349a97c8ff3fd7474e93ddfce4d2841437e7fea00cb40ec"],["P8846","509c4b2a1d236be9d1270456b0bf206686fbf2de",238923,"08afa728857b10505f059971be6fe19ed14a1a73c9bfbf6d12d2b0c45aaf7f7b"],["P8847","3319eede6fcda091add002a5e33290a778975859",403358,"9b3b4946567c067c8b80392b4874e6c042401831d4973b055193a464a9977476"],["P8848","769cd33669e2628dbc2c73bc4a3bf94b03ed57f4",425637,"4967193be6810c1051f5447f045b31c1a10faee0e78a6cf003e7f92de1884afc"],["P8849","c00b0549ee9dcff741eff2689cc7055ae3ef071d",425897,"8b042538f281bd62e041c89decf4426d23801af52a9fe4388198afb65a9419f7"],["P8850","da7a9a8bb1a17b3d00b965ea26292db5c831de4a",425683,"c60d72e3e879a0baff1423477be8bb8e793fb5949d81987b657eb9d1d02bb43d"],["P8851","b3ffb6897addd47665c6c172beab584ea6a9aa01",581060,"e76adf993331cd86a548e441e8991c34c5d538efca72c03532f17153cad6765f"],["P8852","8b1f269f898caf4540e3846b8ee844268cb009c7",582438,"9ef92900f72f3b6b9f88e9c3081cd539c153e43316286214c8757b90721273c5"],["P8853","9e544dfe18ff372d74a99f90b48e53dafa26d42e",581118,"cf5524cfee46b7eece4f7b6a8c8120c1980a106536b2379ab07199e9480105a2"]];
const check=(ok,info)=>{if(!ok)throw Error(info)};
const report={tip:"f96ac595e14585f6d0046560e5a5497211817065",refs,databases:{},controls:{},direct_count:0};
const eq=(u,v)=>JSON.stringify(u)===JSON.stringify(v);
let variants=[],base;
refs.unshift(["R12828","799686c673e049895c8c67a027d4f21569ba1759",187662,"c36a1e474b3797020d6bf737d44a3be3881cc4af1c7817431a2d20288a9a2dd3"]);
for(let [id,blob,n,h]of refs){
 let buf=await readGit(blob);
 check(buf.length===n&&digest(buf)===h,"size and hash");
 if(id==="R12828"){
  let txt="";for(let k=0;k<buf.length;k+=8000)txt+=String.fromCharCode(...buf.subarray(k,k+8000));
  base=JSON.parse(decodeURIComponent(escape(txt)));continue;
 }
 const bytes=gz(buf);let r=db(id,bytes,digest);
 check(r.report.full_request_mismatch===0&&r.report.current_state_diff.length===0,"chain");
 report.databases[id]={...r.report,raw_size:bytes.length,raw_sha256:digest(bytes)};
 if(["P8848","P8849","P8851","P8852"].includes(id)){
  variants.push([id,r.events])
 }else{
  report.direct_count+=r.events.length;
  for(let [alias,set]of variants){
   check(set.length===r.events.length,"rows");
   let delta=[];
   for(let j=0;j<set.length;j++){
    if(eq(set[j],r.events[j]))continue;
    let a=set[j],b=r.events[j],obj=JSON.parse(JSON.stringify(a)),kind;
    if(!eq(a.state.skill.protected_digest,b.state.skill.protected_digest)){
      kind="protected_digest";obj.state.skill.protected_digest=b.state.skill.protected_digest
    }else{
      kind="source_contract";obj.state.contract.contract.scope_authentication=b.state.contract.contract.scope_authentication
    }
    check(eq(obj,b)&&j>0,'unique field');
    const parent=set[j-1];check(eq(a.scope,parent.scope)&&parent.revision+1===a.revision,"parent");
    check(!eq(a.state.contract,parent.state.contract)||a.state.skill.protected_digest!==parent.state.skill.protected_digest,'invariant violation');
    delta.push({index:j,kind});
   }
   check(delta.length===1,"single difference");report.controls[alias]={base:id,delta};
  }
  variants=[];
  if(id==="P8853")report.policy=plan(r.events,base)
 }
}
const [physical,edited,nominal]=report.policy.results;
const ceil24=y=>Number((BigInt(y.cost_q90)+(1n<<66n)-1n)>>66n);
let pairs=0,changes=[],Q=16777216;
for(let i=0;i<physical.steps.length;i++){
 let u=physical.steps[i],v=nominal.steps[i];check(ceil24(u)===ceil24(v),"Q24 budget bands");
 let lo=ceil24(u),hi=i===9?8*Q:ceil24(physical.steps[i+1])-1;
 for(let [a,b,p,ac]of u.segments)for(let [c,d,z,az]of v.segments){
  let first=Math.max(a,c),last=Math.min(b,d);
  if(last<first||hi<lo||p===z)continue;
  check(ac!==az,"action pair");
  pairs+=(hi-lo+1)*(last-first+1);changes.push({lo,hi,first,last,physical:p,nominal:z});
 }
}
let witness=1441151794859213n<<34n;
check(witness===BigInt(physical.steps[1].cost_q90)&&witness<BigInt(nominal.steps[1].cost_q90),"Q56 witness");
check(eq(physical.steps[1].segments,[[0,Q,1,0]])&&eq(nominal.steps[0].segments,[[0,Q,0,2]]),"Q56 action");
report.fees={q24_budget_limit:8*Q,pairs,changes,q56_budget:"1441151794859213",q56_disagreement:Q+1};
return report
};
export const emitPolicy=report=>{
const q=16777216n;
let source=['hia-asm.v1 hepta.hia.program.v9 hcsn_metered_policy','fn decision_metered(data:readbuf,out:mutbuf) -> (u32) effects(read,write,trap) entry(init)','block init(data:readbuf,out:mutbuf)'];
let k=0,table=new Map();
const op=(type,cmd)=>{let n='u'+(++k);source.push('  '+n+':'+type+' = '+cmd);return n};
const num=(x,type='u64')=>{let t=type+':'+x;if(!table.has(t))table.set(t,op(type,'const() {"value":'+x+'}'));return table.get(t)};
const at=i=>num(i,'usize');
const load=i=>op('u64','buffer.load.u64.le(data,'+at(i)+')');
const select=(v,a,b)=>op('u64','select('+[v,a,b]+')');
const ge=(a,b)=>op('bool','compare.ge('+[a,b]+')');
const both=(a,b)=>op('bool','bool.and('+[a,b]+')');
let gen=load(0),p=load(8),B=load(16);
let ok=both(both(ge(num(3),gen),ge(gen,num(1))),ge(num(q),p));
let active=op('bool','compare.eq('+gen+','+num(2)+')');
const rows=report.results.slice(0,2).map(t=>{
 let pair,previous;
 for(let step of t.steps){
  let u=BigInt(step.cost_q90);
  if(u%2n**34n)throw Error("cost overflow");
  let fee=u>>34n,sign=JSON.stringify(step.segments);
  if(sign===previous)continue;
  let code;
  for(let [lo,hi,j,a]of step.segments){
   let value=num(j+1024*a);
   code=lo===0?value:select(ge(p,num(lo)),value,code)
  }
  pair=fee===0n?code:select(ge(B,num(fee)),code,pair);previous=sign
 }
 return pair
});
let packed=select(active,rows[1],rows[0]),safe=select(ok,packed,num(2048));
let action=op('u64','int.div.checked('+safe+','+num(1024)+')'),policy=op('u64','int.rem.checked('+safe+','+num(1024)+')');
let error=select(ok,num(0),num(1));
for(let [key,x]of [[0,action],[8,policy],[16,error]])source.push('  _ = buffer.store.u64.le(out,'+at(key)+','+x+')');
source.push('  ret('+num(0,'u32')+')','end','');
return source.join('\n')
};
export function advance(ordered,previous,refs,shaText){
 if(ordered.length!==44762||new Set(ordered).size!==44762||ordered.some((o,k)=>!/^[a-f0-9]{40}$/.test(o)||k>0&&o<=ordered[k-1]))throw Error("ledger");
 function collect(bits){
  let keep=[],left=[];
  for(let i=0;i<ordered.length;i++)(bits&(1n<<BigInt(i))?left:keep).push(ordered[i]);
  return {covered:keep.length,remaining:left.length,covered_ids_sha256:shaText(JSON.stringify(keep)),remaining_ids_sha256:shaText(JSON.stringify(left)),remaining_zero_based_ledger_hex:bits.toString(16)}
 }
 let mask=BigInt("0x"+previous.remaining_zero_based_ledger_hex),before=collect(mask);
 if(previous.covered!==41693||before.remaining_ids_sha256!==previous.remaining_ids_sha256||before.covered_ids_sha256!==previous.covered_ids_sha256||before.covered!==previous.covered)throw Error("predecessor");
 for(let [,oid]of refs){
  let k=ordered.indexOf(oid);if(k<0||!(mask&(1n<<BigInt(k))))throw Error("not new");
  mask^=1n<<BigInt(k);
 }
 return {prior:before.covered,added:refs.length,...collect(mask)}
}
export const verifyMetered=(report,src,digest)=>{
const checks=[],read=new Map(),data={},ops=['compare.eq','compare.ge','select','bool.and','int.div.checked','int.rem.checked'];
const check=b=>{if(!b)throw Error('invalid HIA statement')};
for(let line of src.split('\n').slice(3,-3)){
 let m=line.match(/^  (u\d+|_)(?::(u32|u64|usize|bool))? = ([a-z0-9.]+)\(([^)]*)\)(?: \{"value":(\d+)\})?$/);
 check(m);let [,out,type,op,refs,number]=m;
 let args=refs?refs.split(','):[];
 check(args.every(x=>['out','data'].includes(x)||read.has(x)));
 if(op==='const'){
  check(type!=='bool'&&BigInt(number)<(1n<<64n));data[out]=BigInt(number)
 }else if(op==='buffer.load.u64.le'){
  check(args[0]==='data'&&[0n,8n,16n].includes(data[args[1]]));
  checks.push(s=>{s[out]=s.input[Number(data[args[1]]/8n)]})
 }else if(op==='buffer.store.u64.le'){
  check(args[0]==='out'&&[0n,8n,16n].includes(data[args[1]]));
  checks.push(s=>{s.output[Number(data[args[1]]/8n)]=s[args[2]]})
 }else{
  check(ops.includes(op));let [a,b,c]=args;
  let f={
   'compare.eq':s=>s[a]===s[b],
   'compare.ge':s=>s[a]>=s[b],
   'select':s=>s[a]?s[b]:s[c],
   'bool.and':s=>s[a]&&s[b],
   'int.div.checked':s=>s[a]/s[b],
   'int.rem.checked':s=>s[a]%s[b]
  }[op];checks.push(s=>{s[out]=f(s)})
 }
 check(out==='_'||!read.has(out));read.set(out,type)
}
let sets=[[0n,1n,2n,3n,4n,(1n<<64n)-1n],[0n,16777216n,16777217n,(1n<<64n)-1n],[0n,(1n<<64n)-1n]].map(v=>new Set(v));
let configs=report.results.slice(0,2).map(t=>t.steps.map(r=>{
 let z=BigInt(r.cost_q90),b=z>>34n;check(z===b<<34n);
 for(let v of [b===0n?0n:b-1n,b,b+1n])sets[2].add(v);
 for(let [lo,hi]of r.segments){
  for(let x of [Math.max(0,lo-1),lo,hi,hi+1,(lo+hi)>>1])sets[1].add(BigInt(x));
 }
 return {...r,b}
}));
let grid=sets.map(x=>x.size),n=grid.reduce((a,b)=>a*b),arr=new Uint8Array(n*48),out=new DataView(arr.buffer);
let calls=0,rejections=0;
let [gen,q,b]=sets.map(x=>[...x].sort((a,b)=>a<b?-1:a>b?1:0));
for(let g of gen)for(let p of q)for(let budget of b){
 data.input=[g,p,budget];data.output=[null,null,null];
 for(let op of checks)op(data);
 let want=[2n,0n,1n];
 if(g>=1n&&g<=3n&&p<=16777216n){
  let row=configs[g===2n?1:0].filter(r=>r.b<=budget).at(-1);
  let [, , j,a]=row.segments.find(([l,r])=>l<=p&&p<=r);
  want=[BigInt(a),BigInt(j),0n]
 }else rejections++;
 check(want.every((x,j)=>x===data.output[j]));
 [...data.input,...data.output].forEach((x,j)=>out.setBigUint64(48*calls+j*8,x,true));calls++;
}
return {grid,calls,rejections,sha256:digest(arr)}
};
