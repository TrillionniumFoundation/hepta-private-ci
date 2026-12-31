'use strict';
// Offline, fixed K-generation experiment. Untrusted packets do not supply provenance.
const fs=require('node:fs');
const {createHash}=require('node:crypto');
const theta=require('./theta_tick.cjs').make(63);
const check=(b,why)=>{if(!b)throw Error(why)};
const hash=s=>createHash('sha256').update(s).digest('hex');
const fixed='947b899f694c69112716ed8c2f5d47cdddf8f0c4fe5136d478eaed608f3c398f';
const max=2**30-1, stride=2n*BigInt(max)+3n, highest=BigInt(max)*stride;
const ok=(x,lo,hi)=>Number.isSafeInteger(x)&&x>=lo&&x<=hi;
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
function physical(raw,previous){
  check(hash(raw)===fixed,'pinned K');
  const {v,patch,old,queries,lex}=JSON.parse(raw);
  function unpack(s){
    const abc='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';
    const a=[];
    for(let i=0;i<s.length;i+=4){
      const b=s.slice(i,i+4).split('').map(c=>abc.indexOf(c));
      check(b.length===4&&b.every(k=>k>=0),'base64');
      const x=b.reduce((w,n)=>w*64+n,0);
      a.push(x>>>16,(x>>>8)&255,x&255);
    }
    return a;
  }
  function owner(bytes,j,id){
    const d=[];
    let t=0n;
    for(let i=j+11;i>=j;i--)t=t*256n+BigInt(bytes[i]);
    for(let i=0;i<27;i++){d.push(Number(t%11n));t/=11n}
    const triple=i=>121*d[i+2]+11*d[i+1]+d[i];
    check(t===0n&&triple(0)===id,'row');
    for(let k=0;k<3;k++){
      const sum=d.slice(0,24).reduce((t,n,i)=>t+n*[1,(i+1)%11,Math.floor((i+1)/11)][k],0);
      check(sum%11===d[24+k],'parity');
    }
    return triple(6);
  }
  const before=unpack(old),after=unpack(patch);
  const keys=[2,3].map((id,i)=>{
    check(id===after[i*14]+256*after[i*14+1],'patch id');
    const x=owner(before,(id-1)*12,id),y=owner(after,i*14+2,id);
    check(!x&&y===540&&lex.some(a=>eq(a,[y,'country','ZA'])),'owner');
    return [id,queries.find(q=>q[0]===id)[1],x,y,x];
  });
  const {packet,history}=previous.reply;
  check(v===1&&packet===fixed&&eq(history[0],history[2])&&!eq(history[0],history[1]),'restore');
  return {packet,keys,weights:history.map(x=>x.weight)};
}
// A slot is null, [revision,issued,sign], or [revision,0,0] on sticky disagreement.
function pack(s){
  if(s===null)return 0n;
  const [r,t,d]=s;
  check(ok(r,1,max)&&ok(t,0,max)&&ok(d,-1,1)&&(d||!t),'channel');
  return BigInt(r-1)*stride+BigInt(!d?1:2+2*t+(d>0?1:0));
}
function unpack(n){
  check(typeof n==='bigint'&&n>=0n&&n<=highest,'packed');
  if(!n)return null;
  const r=Number((n-1n)/stride)+1,u=Number((n-1n)%stride);
  return u?[r,Math.floor((u-1)/2),u%2?-1:1]:[r,0,0];
}
function join(a,b){
  if(!a||!b)return a||b;
  if(a[0]!==b[0])return a[0]>b[0]?a:b;
  return eq(a,b)?a:[a[0],0,0];
}
function classification(a,b){
  if(!a||a[0]<b[0])return 'advance';
  if(a[0]>b[0])return 'late';
  if(!a[2])return 'blocked';
  return eq(a,b)?'duplicate':'conflict';
}
function age(s,now,L){
  if(!s||!s[2])return [0,0];
  const [,t,d]=s;
  check(ok(now,t,max),'clock');
  const v=theta.step(theta.step(0,d,0),0,now-t);
  const a=theta.query(v,L);
  const ref=!L||now-t<L?d:0;
  check(a===ref&&v===d*(94-Math.min(now-t,63)),'age');
  return [v,a];
}
function stateAt(channels,now,L){
  const rows=channels.map(c=>age(c,now,L));
  const vote=i=>rows[i][1]===rows[i+1][1]?rows[i][1]:0;
  return {q:rows.map(r=>r[0]),answer:[vote(0),vote(2)]};
}
function empty(){
  return {serial:0,clock:0,channels:[null,null,null,null]};
}
// Input includes the issuer's version, not an arbitrary ordering of arrival timestamps.
// [independent fence, observed time, bound object, bound source, epoch, object, source, revision, issued, sign]
function receive(state,input){
  const [f,n,o,s,g,k,p,r,t,d]=input;
  if(input.length!==10||!input.every(Number.isSafeInteger)||!ok(f,0,max-1)||!ok(n,0,max)||
      !ok(o,2,3)||!ok(s,0,1)||!ok(t,0,n)||!ok(r,1,max)||Math.abs(d)!==1||
      g!==1||k!==o||p!==s||f!==state.serial||n<state.clock)
    return ['reject',state];
  const index=2*(o-2)+s,ch=state.channels.slice(),b=[r,t,d],a=ch[index];
  ch[index]=join(a,b);
  return [classification(a,b),{serial:f+1,clock:n,channels:ch}];
}
function snap(state){
  const {serial,clock,channels}=state;
  const {q,answer}=stateAt(channels,clock,3);
  return [serial,clock,...channels.map(c=>String(pack(c))),...q,...answer];
}
function scenario(){
  let state=empty();
  const list=[];
  function emit(label,n,o,s,r,t,d,want,votes,over={}){
    const e=[state.serial,n,o,s,1,o,s,r,t,d];
    for(const [i,v] of Object.entries(over))e[i]=v;
    const [status,next]=receive(state,e);
    check(status===want&&eq(stateAt(next.channels,next.clock,3).answer,votes),label);
    const after=snap(next);
    if(status==='reject')check(eq(after,snap(state)),'no side effect');
    list.push({label,input:e,status,after});
    state=next;
  }
  emit('first',10,2,0,1,10,1,'advance',[0,0]);
  emit('agree',10,2,1,1,10,1,'advance',[1,0]);
  emit('other',10,3,0,1,10,-1,'advance',[1,0]);
  emit('opposite objects',10,3,1,1,10,-1,'advance',[1,-1]);
  emit('false source',10,2,0,2,10,-1,'reject',[1,-1],{6:1});
  emit('false object',10,2,0,2,10,-1,'reject',[1,-1],{5:3});
  emit('past epoch',10,2,0,2,10,-1,'reject',[1,-1],{4:0});
  emit('future epoch',10,2,0,2,10,-1,'reject',[1,-1],{4:2});
  emit('stale reader',10,2,0,2,10,-1,'reject',[1,-1],{0:3});
  emit('clock regression',9,2,0,2,9,-1,'reject',[1,-1]);
  emit('future issue',10,2,0,2,11,-1,'reject',[1,-1]);
  emit('zero sign',10,2,0,2,10,0,'reject',[1,-1]);
  emit('revision zero',10,2,0,0,10,-1,'reject',[1,-1]);
  emit('bad key',10,4,0,2,10,-1,'reject',[1,-1]);
  emit('bad issuer',10,2,2,2,10,-1,'reject',[1,-1]);
  emit('same time higher revision',10,2,0,2,10,-1,'advance',[0,-1]);
  emit('same time same revision dispute',10,2,0,2,10,1,'conflict',[0,-1]);
  emit('sticky',10,2,0,2,10,-1,'blocked',[0,-1]);
  emit('revision recovery',10,2,0,3,10,1,'advance',[1,-1]);
  emit('same time lower revision',10,2,0,2,10,-1,'late',[1,-1]);
  emit('still fresh',12,2,0,3,10,1,'duplicate',[1,-1]);
  emit('ttl boundary',13,2,1,1,10,1,'duplicate',[0,0]);
  emit('late new information',13,2,1,2,11,1,'advance',[0,0]);
  emit('late peer',13,2,0,4,11,1,'advance',[1,0]);
  emit('newer timestamp lower revision',13,2,0,3,13,-1,'late',[1,0]);
  emit('time equivocation',13,2,0,4,12,1,'conflict',[0,0]);
  emit('repair',13,2,0,5,13,1,'advance',[1,0]);
  emit('higher revision already expired',13,2,0,6,10,-1,'advance',[0,0]);
  emit('no fallback',13,2,0,5,13,1,'late',[0,0]);
  emit('oldest',80,3,0,2,0,1,'advance',[0,0]);
  emit('saturation',80,3,0,2,1,1,'conflict',[0,0]);
  emit('maximum time',max,3,0,max,max,1,'advance',[0,0]);
  emit('largest code',max,3,1,max,max,1,'advance',[0,1]);
  emit('no wrap',max,3,1,max+1,max,-1,'reject',[0,1]);
  emit('clock ceiling',max+1,3,1,max,max,-1,'reject',[0,1]);
  return list;
}

function finite(){
  const candidates=[],states=[null];
  for(let r=1;r<=2;r++){
    states.push([r,0,0]);
    for(let t=0;t<=2;t++)for(const d of [-1,1]){
      candidates.push([r,t,d]);states.push([r,t,d]);
    }
  }
  function fingerprint(a){return candidates.map(b=>classification(a,b)).join(',')}
  const signatures=new Set(states.map(fingerprint)),vectors=new Set();
  let triples=0;
  for(const a of states){
    check(eq(a,unpack(pack(a)))&&eq(a,join(a,a)),'identity');
    for(const b of states){
      check(eq(join(a,b),join(b,a)),'commutes');
      for(const c of states){
        check(eq(join(a,join(b,c)),join(join(a,b),c)),'associative');triples++;
      }
    }
  }
  const idx=[...signatures];
  check(idx.length===15,'single-slot separability');
  for(let i=0;i<15**4;i++){
    const parts=Array.from({length:4},(_,j)=>idx[Math.floor(i/15**j)%15]);
    vectors.add(parts.join('|'));
  }
  check(vectors.size===15**4,'joint separability');
  check(pack([max,max,1])===highest&&eq(unpack(highest),[max,max,1]),'high code');
  let absent=0;
  for(const n of [-1n,highest+1n,Number(highest)])try{unpack(n)}catch(e){absent++}
  check(absent===3,'out of domain');
  return {now:2,revisions:2,symbols:candidates.length,signatures:idx.length,triples,
    joint:vectors.size,largest_code:String(highest),states_per_slot:String(highest+1n),
    bits_per_slot:highest.toString(2).length};
}
function shuffled(){
  const events=[[2,0,1,1],[2,0,2,1],[2,1,1,1],[2,1,1,-1],[3,0,1,-1],[3,1,1,-1]];
  let permutations=0,wrong=0,canonical;
  function walk(prefix,remaining){
    if(remaining.length){
      remaining.forEach((x,i)=>walk([...prefix,x],remaining.filter((_,j)=>j!==i)));
      return;
    }
    let s=empty(),naive=[null,null,null,null];
    for(const [o,u,r,d] of prefix){
      const [status,next]=receive(s,[s.serial,10,o,u,1,o,u,r,10,d]);
      check(status!=='reject','order');s=next;
      naive[(o-2)*2+u]=[r,10,d];
    }
    const after=snap(s);
    if(!canonical)canonical=after;
    check(eq(after,canonical)&&eq(after.slice(-2),[0,-1]),'order dependent final state');
    if(!eq(stateAt(naive,10,3).answer,[0,-1]))wrong++;
    permutations++;
  }
  walk([],events);
  check(permutations===720&&wrong===360,'comparison');
  return {permutations,naive_wrong:wrong,frontier_wrong:0,final:canonical};
}
function hiaReference(hia){
  check(hia.log.sha256==='2f76c5ce8d55a4ed5f370d637f43bc6f4f367e622ecbe9a0531582a67dd741e6','theta graph');
  let scores=0;
  for(const d of [-1,0,1])for(let t=0;t<(d?64:1);t++)for(let L=0;L<64;L++){
    const [q,v]=age(d?[1,0,d]:null,t,L);
    const f=[q,L,L?0:1,1];
    const mat=hia.W.map(row=>row.reduce((z,x,i)=>z+f[i]*x,0)*256+256);
    const p=q+94,a=[444-2*p,68+2*p,L?445-2*L:257,0];
    check(eq(mat,a)&&[-1,1,0,9][a.indexOf(Math.max(...a))]===v,'score');
    scores++;
  }
  check(scores===8256,'theta state domain');
  return {graph:hia.log.sha256,scores};
}
function witnesses(){
  const receipt=[0,10,2,0,1,2,0,1,10,1];
  const before=empty(),after=receive(before,receipt)[1];
  check(receive(after,receipt)[0]==='reject','old transaction');
  const local=receive(before,receipt)[0];
  const fence=receive(before,[after.serial,...receipt.slice(1)])[0];
  check(local==='advance'&&fence==='reject','rollback');
  const older=[2,0,1],newer=[2,1,1];
  check(eq(age(older,80,0),age(newer,80,0))&&
    !eq(join(older,older),join(newer,older)),'saturated alias');
  const delayed=age([1,10,1],13,3)[1],reset=theta.query(theta.step(0,1,3),3);
  check(!delayed&&reset===1,'late witness');
  return {restored_local_and_fence:local,restored_local_only:fence,
    at_age_70_or_more:age(older,80,0),repeat_version:[classification(older,older),classification(newer,older)],
    late_issue_clock:delayed,late_arrival_clock:reset};
}
// Independent arithmetic check of the packed representation used by SQLite.
function arithmetic(events){
  let words=[0n,0n,0n,0n],clock=0,fence=0;
  for(const row of events){
    const [f,n,o,s,g,k,p,r,t,d]=row.input;
    let status='reject';
    if(f===fence&&f>=0&&f<max&&n>=clock&&n<=max&&(o===2||o===3)&&
       (s===0||s===1)&&g===1&&k===o&&p===s&&r>=1&&r<=max&&t>=0&&t<=n&&(d===1||d===-1)){
      const i=2*(o-2)+s,u=words[i],b=(BigInt(r)-1n)*2147483649n+1n;
      const x=b+BigInt(2*t+(d>0?2:1));
      status=u<b?'advance':u>=b+2147483649n?'late':u===b?'blocked':u===x?'duplicate':'conflict';
      words[i]=u<b?x:u>=b+2147483649n||u===x?u:b;
      fence++;clock=n;
    }
    const q=words.map(w=>{
      if(!w)return 0;
      const tag=(w-1n)%2147483649n;
      if(!tag)return 0;
      const sign=tag%2n?-1:1;
      return sign*(94-Math.min(63,clock-Number((tag-1n)/2n)));
    });
    const vote=i=>q[i]>91&&q[i+1]>91?1:q[i]<-91&&q[i+1]<-91?-1:0;
    check(status===row.status&&eq(row.after,[fence,clock,...words.map(String),...q,vote(0),vote(2)]),'packed arithmetic');
  }
  return {tasks:events.length,commits:fence,clock};
}
function evaluate(){
  const source=physical(fs.readFileSync(__dirname+'/kroute_packet.json','utf8'),require('./kroute_android.json'));
  const events=scenario(),counts={};
  for(const {status} of events)counts[status]=(counts[status]||0)+1;
  return {schema:'kroute.sources.v1',source,finite:finite(),shuffled:shuffled(),limits:witnesses(),
    theta:hiaReference(require('./theta_age_hia.json')),packed:arithmetic(events),counts,events};
}
module.exports={max,stride,highest,pack,unpack,join,classification,receive,age,scenario,empty,snap,evaluate};
if(require.main===module)console.log(JSON.stringify(evaluate(),null,2));
