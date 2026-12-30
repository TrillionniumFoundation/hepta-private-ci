"use strict";
// Independent audit of the frozen surface rules and of an explicitly defined
// five-digit storage layout. This file has no import of the candidate/evaluator.
const REV="f0beb698dbe6888f333fca38e219dbe33d24b4a0";
const MANIFEST="f9b2374f36e5a07af3cd23db1b83bba95923c67db35b59a6b140457fae7ce721";
const SOURCE={
 "lifetime_plan_zh.md":"4b1a52cb7e53afc27bc9d5ff28b7f74bc4ee8c246e2df5792d8ef65154db4d51",
 "lifetime_model.cjs":"6cc97357c789530550e0d2ac16768a70bbe07feec80ced42dd1fd548dec75917",
 "lifetime_eval.cjs":"d9ca7657d2508327c2f1bb0d5fe292277265ffc689a4088f61f0d06578fad42d",
 "lifetime_sources.json":MANIFEST
};
const need=(ok,why)=>{if(!ok)throw Error(why)};
const tab=(n,f)=>Array.from({length:n},(_,i)=>f(i));
const sum=a=>a.reduce((s,v)=>s+v,0);
const equal=(a,b)=>a.length===b.length&&a.every((v,j)=>Object.is(v,b[j]));

// Match the frozen lexical predicates, while keeping labeling and scoring separate.
// The fourth feature in the temporary list is a cross-check and never an input.
const label=(conversation,k,sha)=>{
 const text=[];let latest=0,q3=0,user=0,segments=0;
 const us=/\b(?:thank(?:s| you)?|thx|bye|goodbye|that(?:'s| is) (?:it|all)|nothing else|no more|all i need|no further|have a (?:good|nice|great) (?:day|one|night))\b/;
 const end=/\b(?:bye|goodbye|good bye|take care|have (?:a |an )?(?:nice|wonderful|good|great|lovely|pleasant|excellent|enjoyable) (?:day|one|trip|night|stay|evening|weekend|time|meal)|welcome|my pleasure|happy to help|glad (?:i|to)|thank(?:s| you) for|enjoy (?:your|the)|come back|see you)\b/;
 const ask=/\?|\b(?:anything else|what (?:is|would|do|time|day)|would you|do you|can i|could you|shall i|how (?:many|can|may|about)|which (?:one|would)|let me know|is there)\b/;
 const turns=conversation.utterances??conversation.turns;
 const id=sha(unescape(encodeURIComponent(JSON.stringify(turns.map(t=>[t.speaker==="USER"?1:0,t.text??t.utterance])))));
 let previous=0;
 for(const v of turns){
  const phrase=(v.text??v.utterance).toLowerCase().replace(/[’‘]/g,"'").trim().replace(/\s+/g," ");
  if(v.speaker==="USER"){
   user++;if(previous!==1)segments++;
   previous=1;
   latest=Number(us.test(phrase));q3=.75*q3+.25*latest;
   text.push(null);
  }else{
   if(v.speaker!==(k.startsWith("woz")?"SYSTEM":"ASSISTANT"))throw Error("role outside spec");
   previous=2;
   const flags=(end.test(phrase)?2:0)|(ask.test(phrase)?1:0);
   text.push([(latest<<2)|flags,(q3>=.5?4:0)|flags,flags,segments])
  }
 }
 let right=0,events=[],same=0,last=-1;
 for(let j=text.length-1;j>=0;j--){
  if(text[j]===null){if(last!==1)right++;last=1}
  else{
   if(last===2)same++;last=2;
   const [c,slow,forget,prior]=text[j];
   if(right+prior!==segments)throw Error("segment mismatch");
   events.push([c,slow,forget,Number(right>=1),Number(right>=3)])
  }
 }
 return {events:events.reverse(),id,user,segments,same};
};

function extract(raw,k,s,digest){
  need(raw.length===s.size&&digest("sha1","blob "+s.size+"\x00"+raw)===s.blob,"git object "+k);
  const rows=JSON.parse(decodeURIComponent(escape(raw)));
  const d=rows.map(x=>label(x,k,bytes=>digest("sha1",bytes)));
  const events=d.map(x=>x.events),ids=d.map(x=>x.id);
  const counts=Array.from({length:8},()=>[0,0,0]);
  for(const list of events)for(const [c,,,h1,h3] of list){
    need(h1>=h3,"label order");
    const entry=counts[c];
    entry[0]++;entry[1]+=h1;entry[2]+=h3;
  }
  const total=fn=>sum(d.map(fn));
  const summary={sessions:d.length,user:total(x=>x.user),runs:total(x=>x.segments),
    system:total(x=>x.events.length),same_system:total(x=>x.same),
    empty:total(x=>!x.events.length),unique:new Set(ids).size,counts};
  return {events,ids,summary};
}

// Aggregate by address. Log loss and squared probability error are computed
// from grouped positive/negative multiplicities.
const evaluate=(input)=>{
 const pp=[[10,11,3,8,5,9,1,4],[6,8,1,4,2,5,1,2]];
 const count=(events)=>{
   let a=Array.from({length:8},()=>[0,0,0]);
   for(const [c,,,one,three] of events){const r=a[c];r[0]++;r[1]+=one;r[2]+=three}
   return a;
 };
 const global=[0,0,0],tab=Array.from({length:8},()=>[0,0,0]),train=input.food.events;
 let rejected=0;
 for(const dialog of train){
  const block=count(dialog);
  if(block.some((v,k)=>[1,2].some(j=>tab[k][j]+v[j]>65536||v[0]+tab[k][0]-tab[k][j]-v[j]>65536))){rejected++;continue}
  for(let i=0;i<8;i++)for(let j=0;j<3;j++){tab[i][j]+=block[i][j];global[j]+=block[i][j]}
 }
 const weights=pp.flatMap((p,h)=>tab.flatMap(([n,a,b])=>{const y=h?b:a;return [y,n-y]}));
 const params=weights.map((x,i)=>x+(i%2?12-pp[+(i>=16)][(i%16)>>1]:pp[+(i>=16)][(i%16)>>1]));
 const pval=(mode,h,c)=>{
   if(mode==="half")return .5;
   if(mode==="prior")return pp[h][c]/12;
   if(mode==="global")return (pp[h][0]+global[h+1])/(global[0]+12);
   return (pp[h][c]+tab[c][h+1])/(tab[c][0]+12)
 };
 const summary=(name,keys)=>{
   const dialogs=keys.flatMap(k=>input[k].events),all=dialogs.flat();
   const trainSet=new Set(input.food.ids);const shared=keys.reduce((s,k)=>s+input[k].ids.filter(x=>trainSet.has(x)).length,0);
   const modes={};
   for(const mode of ["main","global","prior","half","slow","forget"]){
     let selected=mode==="slow"?1:mode==="forget"?2:0;
     let observed=count(all.map(row=>[row[selected],0,0,row[3],row[4]]));
     modes[mode]=[0,1].map(h=>{
       const bins=Array.from({length:10},()=>[0,0,0]);
       let loss=0,br=0,err=0;
       for(let c=0;c<8;c++){
        const p=pval(mode,h,c),n=observed[c][0],yes=observed[c][h+1],no=n-yes;
        loss-=yes*Math.log(p)+no*Math.log(1-p);
        br+=yes*(1-p)**2+no*p*p;
        err+=p>=.5?no:yes;
        const slot=bins[Math.min(9,Math.floor(10*p))];slot[0]+=n;slot[1]+=n*p;slot[2]+=yes;
       }
       const ECE=bins.reduce((s,[,a,b])=>s+Math.abs(a-b),0);
       return {NLL:loss/all.length,Brier:br/all.length,error:err/all.length,ECE:ECE/all.length}
     })
   }
   return {name,dialogs:dialogs.length,events:all.length,shared,labels:count(all),modes}
 };
 return {train:tab,global,rejected,weights,params,transfer:[summary("music",["music"]),summary("woz",["woz1","woz2"])]}
};

// Independent event-by-event arithmetic check on the main predictions.
const directCheck=(d,out)=>{
 const pos=[[10,11,3,8,5,9,1,4],[6,8,1,4,2,5,1,2]];
 const fromIndex=(h,c,r)=>h*16+c*2+(r===0?1:0);
 const w=Array(32).fill(0);let max=0;
 for(const dialog of d.food.events){const proposal=w.slice();for(const [i,,,x,y]of dialog)for(let h=0;h<2;h++)proposal[fromIndex(h,i,h?y:x)]++;if(proposal.some(t=>t>65536))throw Error("overflow");for(let i=0;i<32;i++)w[i]=proposal[i]}
 if(JSON.stringify(w)!==JSON.stringify(out.weights))throw Error("weights");
 const arrays={music:d.music.events,woz:d.woz1.events.concat(d.woz2.events)};
 const suite={};
 for(const set of out.transfer){
   const key=set.name,items=arrays[key].flat();suite[key]=[];
   for(let h=0;h<2;h++){
    let nll=0,br=0;
    for(const x of items){
     const yes=x[h+3],c=x[0];
     const i=fromIndex(h,c,1),s=pos[h][c]+w[i],m=12+w[i]+w[i+1];
     nll+=Math.log(m)-Math.log(yes?s:m-s);br+=(s-yes*m)**2/m**2;
    }
    nll/=items.length;br/=items.length;
    const check=set.modes.main[h];
    max=Math.max(max,Math.abs(nll-check.NLL),Math.abs(br-check.Brier));
    suite[key].push([nll,br])
   }
 }
 if(max>1e-11)throw Error("metrics");
 return {max,suite};
};

// Integer order: horizon, 3-bit context, outcome (positive then negative).
// Each count occupies five consecutive F32 cells, least significant first.
const BASE=13, DIGITS=5, SIZE=32, LIMIT=65536;
function check(w){
  need(w.length===SIZE&&w.every(v=>Number.isInteger(v)&&v>=0&&v<=LIMIT),"counter range");
  for(let j=0;j<16;j+=2){
    need(w[j]>=w[16+j]&&w[j]+w[j+1]===w[16+j]+w[17+j],"nested totals");
  }
  return w;
}
function encode(w){
  const d=new Float32Array(SIZE*DIGITS);
  check(w).forEach((v,i)=>{
    for(let j=0;j<DIGITS;j++){
      d[i*DIGITS+j]=v%BASE;
      v=Math.floor(v/BASE);
    }
    need(v===0,"overflow");
  });
  return d;
}
function decode(d){
  need(d instanceof Float32Array&&d.length===SIZE*DIGITS,"storage shape");
  return check(tab(SIZE,i=>{
    let v=0;
    for(let j=DIGITS-1;j>=0;j--){
      const digit=d[i*DIGITS+j];
      need(Number.isInteger(digit)&&digit>=0&&digit<BASE&&!Object.is(digit,-0),"bad digit");
      v=BASE*v+digit;
    }
    return v;
  }));
}
function le32(d,transposed=false){
  const buff=new ArrayBuffer(d.length*4),view=new DataView(buff);
  d.forEach((v,j)=>{
    const k=transposed?(j%DIGITS)*SIZE+Math.floor(j/DIGITS):j;
    view.setFloat32(4*k,v,true);
  });
  return String.fromCharCode(...new Uint8Array(buff));
}
function differences(old,next){
  const changes=[];
  old.forEach((v,k)=>{if(!Object.is(v,next[k]))changes.push([k,v,next[k]])});
  return changes;
}
function apply(state,tx,undo){
  need(state.version===tx.start+Number(undo),"wrong version");
  const d=state.digits.slice();
  for(const [k,a,b] of tx.changes){
    need(Object.is(d[k],undo?b:a),"before image");
    d[k]=undo?a:b;
  }
  const counts=decode(d);
  // Keep both fields old on failure. This is memory-level validation only.
  state.digits=d;state.version+=undo?-1:1;
  return counts;
}
function invalid(){
  const old=Array(SIZE).fill(13**4-1),newer=old.map(v=>v+1);
  const base=encode(old),d=encode(newer),changes=differences(base,d);
  need(changes.length===160,"carry upper bound");
  let tested=0;
  for(const tx of [
    {start:1,changes},{start:0,changes:[[0,12,0],[1,11,0]]},
    {start:0,changes:[[0,12,13]]},{start:0,changes:[[0,12,1]]},
    {start:0,changes:[[4,0,12]]},{start:0,changes:[[0,12,-0]]}
  ]){
    const state={version:0,digits:base.slice()};
    let ok=false;
    try{apply(state,tx,false)}catch{ok=true}
    need(ok&&state.version===0&&equal(state.digits,base),"failed transaction leaked");
    tested++;
  }
  const high=Array(SIZE).fill(LIMIT);
  need(equal(decode(encode(high)),high),"domain top");
  return {invalid_rejected:tested,synthetic_max_cells:changes.length};
}
const bitword=new Uint32Array(new Float32Array(tab(BASE,i=>i)).buffer);
function costs(edits){
  let bytes=0,bits=0;
  for(const [,a,b] of edits){
    const x=bitword[a]^bitword[b];
    for(let j=0;j<32;j+=8)if((x>>>j)&255)bytes++;
    for(let y=x;y;y&=y-1)bits++;
  }
  return {bytes,bits};
}
function histogram(values){
  const bins={};for(const n of values)bins[n]=(bins[n]||0)+1;return bins;
}
function route(dialogs,policy,final,digest){
  const blank=Array(SIZE).fill(0),d0=encode(blank);
  const state={digits:d0.slice(),version:0};
  const journal=[],refs=[blank],writes=[],changed=[],bitcost=[],bytecost=[],sizes=[];
  const prefix={},perDigit=Array(DIGITS).fill(0);
  let total=0,eventCount=0,buffer=[];
  function flush(chunk){
    const before=decode(state.digits),after=before.slice();
    for(const [c,,,one,three] of chunk){
      need(c>=0&&c<8&&one>=three,"event order");
      after[2*c+(one?0:1)]++;
      after[16+2*c+(three?0:1)]++;
    }
    const next=encode(after),edits=differences(state.digits,next);
    const tx={start:state.version,changes:edits};
    const count=apply(state,tx,false);
    need(equal(count,after)&&equal(next,state.digits),"write mismatch");
    journal.push(tx);refs.push(after);
    const {bits,bytes}=costs(edits);
    bitcost.push(bits);bytecost.push(bytes);
    writes.push(edits.length);changed.push(after.filter((v,i)=>v!==before[i]).length);
    sizes.push(chunk.length);
    for(const [i] of edits)perDigit[i%DIGITS]++;
    total+=edits.length;
  }
  dialogs.forEach((events,i)=>{
    eventCount+=events.length;
    if(policy==="event")for(const item of events)flush([item]);
    else{
      buffer.push(...events);
      if(policy==="dialog"||policy==="block128"&&(i+1)%128===0||i+1===dialogs.length){
        flush(buffer);buffer=[];
      }
    }
    if(!buffer.length&&((i+1)%128===0||i+1===dialogs.length)){
      const d=state.digits;
      prefix[i+1]={events:eventCount,writes:total,from_zero:differences(d0,d).length,
        counts:decode(d),count_major_le:digest("sha256",le32(d)),
        digit_major_le:digest("sha256",le32(d,true))};
    }
  });
  need(equal(decode(state.digits),final),"terminal counts");
  const terminal=state.digits.slice();
  // In both directions, compare all 32 counters and all 160 canonical floats.
  // References are used only for verification, never to write a version.
  for(let t=journal.length-1;t>=0;t--){
    need(equal(apply(state,journal[t],true),refs[t])&&equal(state.digits,encode(refs[t])),"undo");
  }
  need(state.version===0&&equal(state.digits,d0),"origin");
  for(let t=0;t<journal.length;t++){
    need(equal(apply(state,journal[t],false),refs[t+1])&&equal(state.digits,encode(refs[t+1])),"redo");
  }
  need(state.version===journal.length&&equal(state.digits,terminal),"replay");
  const maxCells=Math.max(...writes);
  return {prefix,stats:{transactions:writes.length,event_updates:eventCount,change_histogram:histogram(writes),
    counter_histogram:histogram(changed),max_events:Math.max(...sizes),max_changed:maxCells,
    max_float_payload:4*maxCells,max_logical_counter_changes:Math.max(...changed),
    maximum_frequency:writes.filter(v=>v===maxCells).length,
    sum_changed_counters:sum(changed),sum_changed_cells:total,by_digit:perDigit,
    touched_f32_bytes:4*total,changed_byte_positions:sum(bytecost),flipped_bits:sum(bitcost),
    max_byte_positions:Math.max(...bytecost),max_flipped_bits:Math.max(...bitcost),
    undo_checks:journal.length,redo_checks:journal.length}};
}
function ledger(dialogs,final,digest){
  const policies=["event","dialog","block128","final"];
  const routes=Object.fromEntries(policies.map(k=>[k,route(dialogs,k,final,digest)]));
  const stats=Object.fromEntries(policies.map(k=>[k,routes[k].stats]));
  const unitFormula=tab(DIGITS,j=>sum(final.map(v=>Math.floor(v/(BASE**j)))));
  need(equal(stats.event.by_digit,unitFormula),"unit carry formula");
  need(stats.final.sum_changed_cells===encode(final).filter(x=>x!==0).length,"terminal hamming");
  const checkpoints=Object.entries(routes.dialog.prefix).map(([closed,r])=>{
    const {writes,...rest}=r;
    const cumulative={};
    for(const key of policies){
      const q=routes[key].prefix[closed];if(!q)continue;
      need(equal(q.counts,r.counts)&&q.count_major_le===r.count_major_le&&q.events===r.events,"prefix");
      cumulative[key]=q.writes;
    }
    return {closed:Number(closed),...rest,cumulative};
  });
  return {stats,checkpoints,unitFormula,...invalid()};
}

// Second path: compare base-13 text without using the digit encoder or patch log.
function countCrosscheck(dialogs,report){
  let old=tab(SIZE,()=>0),jumps=[],writes=[],maxJump=0,cumulative=0;
  const high=Array(DIGITS).fill(0);
  for(const [idx,rows] of dialogs.entries()){
    const after=old.slice();
    for(const [address,,,a,b] of rows){
      after[address*2+1-a]++;
      after[address*2+17-b]++;
    }
    let changed=0;
    for(let i=0;i<SIZE;i++){
      const jump=after[i]-old[i];maxJump=Math.max(maxJump,jump);
      const u=old[i].toString(13).padStart(5,"0"),v=after[i].toString(13).padStart(5,"0");
      for(let j=0;j<5;j++)if(u[j]!==v[j]){changed++;high[4-j]++}
    }
    jumps.push(after.filter((x,i)=>x!==old[i]).length);
    writes.push(changed);cumulative+=changed;
    const check=report.checkpoints.find(r=>r.closed===idx+1);
    if(check)need(equal(after,check.counts)&&check.cumulative.dialog===cumulative,"integer checkpoint");
    old=after;
  }
  const d=report.stats.dialog;
  need(JSON.stringify(histogram(writes))===JSON.stringify(d.change_histogram)
       &&equal(high,d.by_digit)&&sum(jumps)===d.sum_changed_counters,"digit histogram");
  if(maxJump<BASE){
    need(d.by_digit[0]===sum(jumps)&&equal(high.slice(1),report.unitFormula.slice(1)),"carry coalescing");
  }
  return {max_counter_increment_per_dialog:maxJump,by_digit:high};
}
function checkBundle(raw,digest){
  for(const [key,pin] of Object.entries(SOURCE))
    need(digest("sha256",raw[key])===pin,"source pin "+key);
  return JSON.parse(raw["lifetime_sources.json"]);
}
function run(data,sources,digest){
  const scoring=evaluate(data),direct=directCheck(data,scoring);
  need(scoring.rejected===0,"not a fully committed trace");
  const log=ledger(data.food.events,scoring.weights,digest);
  const independent=countCrosscheck(data.food.events,log);
  need(scoring.transfer.every(x=>x.shared===0),"overlap");
  const files=Object.fromEntries(Object.keys(sources).map(k=>[k,{...sources[k],...data[k].summary}]));
  return {schema:"lifetime.audit.v1",frozen:REV,files,scoring,direct,log,independent,
          hardware_io_measured:false,physical_stem_loaded:false,vm_invoked:false};
}
if(typeof module!=="undefined"){
  module.exports={SOURCE,checkBundle,extract,run};
  if(require.main===module){
    const fs=require("fs"),path=require("path"),crypto=require("crypto");
    const read=(root,file)=>fs.readFileSync(path.join(root,file)).toString("latin1");
    const digest=(algo,bytes)=>crypto.createHash(algo).update(bytes,"latin1").digest("hex");
    need(process.argv.length===3,"node lifetime_audit.cjs DATA");
    const src=Object.fromEntries(Object.keys(SOURCE).map(k=>[k,read(__dirname,k)]));
    const sources=checkBundle(src,digest),data={};
    for(const [k,s] of Object.entries(sources)){
      const raw=read(process.argv[2],k+".json");
      data[k]=extract(raw,k,s,digest);
    }
    process.stdout.write(JSON.stringify(run(data,sources,digest),null,2)+"\n");
  }
}
