// Independent run-composition oracle; no HIA count-state recurrence.
// BigInt count arithmetic. Numbers hold bounded indices or individual bytes.
const MAX=64, SLOTS=8320, SIZE=66688;
const P=[[1n]];
for(let n=1;n<=MAX;n++) P[n]=Array.from({length:n+1},(_,k)=>k===0||k===n?1n:P[n-1][k-1]+P[n-1][k]);
function check(v,m){if(!v)throw Error(m);}
function choose(n,k){return Number.isInteger(n)&&Number.isInteger(k)&&n>=0&&n<=MAX&&k>=0&&k<=n?P[n][k]:0n;}
function comp(k,r){return r===0?(k===0?1n:0n):k>=r&&r>=1?choose(k-1,r-1):0n;}
function ix(z,f,c){return (z*64+f)*65+c;}
function obs(t,kind,first,last){
 check(Number.isInteger(t)&&t>=0&&t<=64,"horizon");
 check(kind==="constant"||kind==="alternating","pattern");
 check(first===0||first===1,"first");
 check(last===undefined||(t>0&&(last===0||last===1)),"last");
 const a=Array.from({length:t},(_,i)=>first^(kind==="alternating"?i%2:0));
 if(last!==undefined)a[t-1]=last;
 return a;
}
function zeros(t,z,f,c){
 if(c<0||c>t||f<0||f>=t)return 0n;
 const r=f+1, start=z^(f%2), r0=Math.floor(r/2)+(r%2===1&&start===0?1:0);
 return comp(c,r0)*comp(t-c,r-r0);
}
export function countTable(t,kind="constant",first=0,last=undefined){
 obs(t,kind,first,last);
 const a=Array(SLOTS).fill(0n);
 if(t===0){a[ix(0,0,0)]=1n;a[ix(1,0,0)]=1n;return a;}
 const b=first^(kind==="alternating"?(t-1)%2:0), changed=last!==undefined&&last!==b;
 for(let z=0;z<2;z++)for(let f=0;f<t;f++)for(let c=0;c<=t;c++)
 a[ix(z,f,c)]=zeros(t,z^b,kind==="alternating"?t-1-f:f,c+(changed?(z===b?1:-1):0));
 return a;
}
function put32(a,i,v){check(Number.isInteger(v)&&v>=0&&v<=0xffffffff,"u32");for(let b=0;b<4;b++)a[i+b]=Math.floor(v/2**(8*b))%256;}
function put64(a,i,v){check(typeof v==="bigint"&&v>=0n&&v<=0xffffffffffffffffn,"u64");for(let b=0;b<8;b++)a[i+b]=Number((v>>BigInt(8*b))&255n);}
function get64(a,i){let v=0n;for(let b=7;b>=0;b--)v=(v<<8n)|BigInt(a[i+b]);return v;}
export function stateFrame(t,kind="constant",first=0,last=undefined){
 const o=obs(t,kind,first,last),c=countTable(t,kind,first,last),a=new Uint8Array(SIZE);
 a.set([80,67,84,49]);[1,1,t,66560,64,2,64].forEach((v,i)=>put32(a,4+4*i,v));a.set(o,64);
 for(let i=0;i<SLOTS;i++)put64(a,128+8*i,c[i]);
 return a;
}
export function observationFrame(t,symbol){
 check(Number.isInteger(t)&&t>=0&&t<64,"observation horizon");check(symbol===0||symbol===1,"symbol");
 const a=new Uint8Array(32);a.set([80,67,69,49]);[1,t,symbol,t+1,0].forEach((v,i)=>put32(a,4+4*i,v));return a;
}
// Short independent reference enumerates complete latent strings.
function enumerate(o){
 check(o.length>0&&o.length<=12,"enumeration bound");
 const a=Array(SLOTS).fill(0n);
 for(let bits=0;bits<2**o.length;bits++){
  let f=0,c=0,previous=-1,z=-1;
  for(let i=0;i<o.length;i++){z=(bits>>i)&1;if(i>0&&z!==previous)f++;if(z===o[i])c++;previous=z;}
  a[ix(z,f,c)]++;
 }
 return a;
}
export function qualifyCombinatorialOracle(){
 let shortFrames=0,paths=0,slots=0,frames=0,marginals=0,inactive=0,large=0,max=0n;
 const long=[];
 for(const kind of ["constant","alternating"])for(const first of [0,1])for(let t=1;t<=64;t++)for(const last of [0,1]){
  const o=obs(t,kind,first,last),a=countTable(t,kind,first,last),tot=[0n,0n],match=Array(t+1).fill(0n);
  if(t<=12){const e=enumerate(o);for(let i=0;i<SLOTS;i++){check(a[i]===e[i],"enumeration");slots++;}shortFrames++;paths+=2**t;}
  for(let z=0;z<2;z++){
   const zm=Array(t+1).fill(0n);
   for(let f=0;f<64;f++){
    let zf=0n;
    for(let c=0;c<=64;c++){
     const v=a[ix(z,f,c)];check(typeof v==="bigint"&&v>=0n,"count");
     if(f>=t||c>t){check(v===0n,"inactive");inactive++;}
     else{zf+=v;zm[c]+=v;match[c]+=v;tot[z]+=v;if(v>max)max=v;if(v>9007199254740991n)large++;}
    }
    if(f<t){check(zf===choose(t-1,f),"fixed sign/flip marginal");marginals++;}
   }
   for(let c=0;c<=t;c++){check(zm[c]===choose(t-1,c-(o[t-1]===z?1:0)),"fixed sign/match marginal");marginals++;}
   check(tot[z]===(1n<<BigInt(t-1)),"plane total");marginals++;
  }
  for(let c=0;c<=t;c++){check(match[c]===choose(t,c),"match marginal");marginals++;}
  frames++;
  if(t===64)long.push({kind,first,last,plane_totals:tot.map(String),combined_total_decimal:String(tot[0]+tot[1])});
 }
 const g=countTable(0);check(g.reduce((s,v)=>s+v,0n)===2n,"two genesis seeds");
 const rejects=[()=>countTable(65),()=>countTable(-1),()=>countTable(1.5),()=>countTable(1,"arbitrary"),
 ()=>countTable(1,"constant",2),()=>countTable(0,"constant",0,0),()=>countTable(1,"constant",0,2),
 ()=>observationFrame(64,0),()=>observationFrame(0,2)];
 for(const f of rejects){let bad=false;try{f();}catch(_){bad=true;}check(bad,"domain rejection");}
 const byteCases=[[0,"constant",0,undefined],[1,"constant",0,0],[1,"constant",0,1],
 [63,"constant",0,undefined],[64,"constant",0,0],[64,"constant",0,1],
 [63,"alternating",0,undefined],[64,"alternating",0,0],[64,"alternating",0,1]];
 let wordChecks=0;
 for(const s of byteCases){
  const a=stateFrame(...s),c=countTable(...s);check(a.length===SIZE,"frame extent");
  for(let i=0;i<SLOTS;i++){check(get64(a,128+8*i)===c[i],"binary word");wordChecks++;}
  check(a.slice(32,64).every(v=>v===0),"header reserve");check(a.slice(64+s[0],128).every(v=>v===0),"unused prefix");
 }
 return {schema:"hepta.pred-count.combinatorial-reference-check.v1",result:"pass",
 enumerated_frames:shortFrames,enumerated_latent_paths:paths,exact_slot_comparisons:slots,
 marginal_frames:frames,marginal_checks:marginals,inactive_zero_checks:inactive,
 integer_count_cells_above_2pow53_minus1:large,maximum_observed_integer_count_decimal:String(max),
 binary_frames_checked:byteCases.length,binary_word_checks:wordChecks,domain_rejections:rejects.length,t64_summaries:long,
 actual_hia_parse:0,actual_hia_vm:0,actual_native:0,actual_owner_commit:0,
 scope:"JavaScript BigInt run compositions, independent latent-string enumeration, exact marginals, binary encoding"};
}
export function makeReferenceFixtures(){
 const specs=[["genesis_append_0",0,"constant",0,0],["genesis_append_1",0,"constant",0,1],
 ["zero_t1_append_0",1,"constant",0,0],["zero_t1_append_1",1,"constant",0,1],
 ["zero_t63_append_0",63,"constant",0,0],["zero_t63_append_1",63,"constant",0,1],
 ["alternating_t63_append_0",63,"alternating",0,0],["alternating_t63_append_1",63,"alternating",0,1]];
 return specs.map(([id,t,kind,first,symbol])=>({id,completed_observations:t,pattern:kind,first,symbol,
 current:stateFrame(t,kind,first),observation:observationFrame(t,symbol),
 expected:stateFrame(t+1,kind,first,symbol),expected_logical_return:0}));
}
