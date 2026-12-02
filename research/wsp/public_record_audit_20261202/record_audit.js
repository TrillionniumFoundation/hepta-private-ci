function sha256Ascii(s) {
  const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
  const n=Math.ceil((s.length+9)/64)*64, data=new Uint8Array(n);
  for(let i=0;i<s.length;i++){const c=s.charCodeAt(i);if(c>127)throw Error("ASCII input required");data[i]=c;}
  data[s.length]=128;
  let bits=BigInt(s.length)*8n;
  for(let i=0;i<8;i++){data[n-1-i]=Number(bits&255n);bits>>=8n;}
  const R=(x,n)=>(x>>>n)|(x<<(32-n));const W=new Uint32Array(64);
  for(let b=0;b<n;b+=64){
    for(let i=0;i<16;i++){const j=b+i*4;W[i]=((data[j]<<24)|(data[j+1]<<16)|(data[j+2]<<8)|data[j+3])>>>0;}
    for(let i=16;i<64;i++){const x=W[i-15],y=W[i-2];W[i]=(W[i-16]+(R(x,7)^R(x,18)^(x>>>3))+W[i-7]+(R(y,17)^R(y,19)^(y>>>10)))>>>0;}
    let [a,c,d,e,f,g,h,k]=H;
    for(let i=0;i<64;i++){const t1=(k+(R(f,6)^R(f,11)^R(f,25))+((f&g)^((~f)&h))+K[i]+W[i])>>>0;const t2=((R(a,2)^R(a,13)^R(a,22))+((a&c)^(a&d)^(c&d)))>>>0;k=h;h=g;g=f;f=(e+t1)>>>0;e=d;d=c;c=a;a=(t1+t2)>>>0;}
    const V=[a,c,d,e,f,g,h,k];for(let i=0;i<8;i++)H[i]=(H[i]+V[i])>>>0;
  }
  return H.map(x=>x.toString(16).padStart(8,"0")).join("");
}
function gcd(a,b){while(b){const r=a%b;a=b;b=r;}return a;}
function ratio(a,b){const g=gcd(a,b);return {numerator:String(a/g),denominator:String(b/g),approx:Number(a)/Number(b)};}
function exactMcNemar(fixes,breaks){const n=fixes+breaks;if(n===0)return ratio(1n,1n);const m=Math.min(fixes,breaks);let term=1n,sum=1n;for(let k=1;k<=m;k++){term=term*BigInt(n-k+1)/BigInt(k);sum+=term;}const den=1n<<BigInt(n);const num=2n*sum;return ratio(num>den?den:num,den);}
function parseRows(raw,count,perQuestion){
  if(!raw.endsWith("\n"))throw Error("terminal LF");
  const rows=raw.trimEnd().split("\n").map(JSON.parse);if(rows.length!==count)throw Error("row count");
  const seen=new Set(),groups=new Map();
  for(const r of rows){
    if(typeof r.problem_id!=="string"||!Number.isInteger(r.sample_index)||r.sample_index<0||r.sample_index>=perQuestion||typeof r.correct!=="boolean"||!Number.isInteger(r.token_count)||r.token_count<0||r.token_count>32768||!["stop","length"].includes(r.finish_reason))throw Error("sample schema");
    const id=r.problem_id+"\0"+r.sample_index;if(seen.has(id))throw Error("duplicate sample");seen.add(id);
    if(!groups.has(r.problem_id))groups.set(r.problem_id,[]);groups.get(r.problem_id).push(r);
  }
  if(groups.size!==500||[...groups.values()].some(a=>a.length!==perQuestion))throw Error("question cardinality");
  return {rows,groups,ids:[...groups.keys()].sort()};
}
function summarize(parsed){
  const rows=parsed.rows,n=rows.length,correct=rows.filter(r=>r.correct).length,finished=rows.filter(r=>r.finish_reason==="stop");
  const rates=[...parsed.groups.values()].map(rs=>rs.filter(r=>r.correct).length/rs.length);
  const mean=rates.reduce((a,b)=>a+b,0)/rates.length;
  const variance=rates.reduce((a,b)=>a+(b-mean)**2,0)/(rates.length-1);
  return {samples:n,questions:500,correct,accuracy:correct/n,finished:finished.length,finished_correct:finished.filter(r=>r.correct).length,capped_correct:rows.filter(r=>r.finish_reason==="length"&&r.correct).length,cut_share:1-finished.length/n,mean_tokens:rows.reduce((a,b)=>a+b.token_count,0)/n,author_style_per_completion_binomial_se:Math.sqrt((correct/n)*(1-correct/n)/n),question_cluster_se:Math.sqrt(variance/rates.length),per_question_correct_histogram:[...parsed.groups.values()].reduce((a,rs)=>{const k=rs.filter(r=>r.correct).length;a[k]=(a[k]||0)+1;return a;},{})};
}
function paired(left,right,names){
  let fixes=0,breaks=0,bothCorrect=0,bothWrong=0;
  const strata={};
  for(const id of left.ids){const a=left.groups.get(id)[0],b=right.groups.get(id)[0];if(!b)throw Error("unpaired ID");
    fixes+=!a.correct&&b.correct?1:0;breaks+=a.correct&&!b.correct?1:0;bothCorrect+=a.correct&&b.correct?1:0;bothWrong+=!a.correct&&!b.correct?1:0;
    const key=(a.finish_reason==="stop"?"finished":"capped")+"/"+(b.finish_reason==="stop"?"finished":"capped");
    if(!strata[key])strata[key]={n:0,left_correct:0,right_correct:0,fixes:0,breaks:0};
    const st=strata[key];st.n++;st.left_correct+=Number(a.correct);st.right_correct+=Number(b.correct);st.fixes+=Number(!a.correct&&b.correct);st.breaks+=Number(a.correct&&!b.correct);
  }
  return {left:names[0],right:names[1],n:500,both_correct:bothCorrect,both_wrong:bothWrong,fixes,breaks,delta_accuracy:(fixes-breaks)/500,exact_conditional_mcnemar_two_sided:exactMcNemar(fixes,breaks),completion_strata:strata};
}
function clusteredDifference(left,right){
  const ds=left.ids.map(id=>{const a=left.groups.get(id),b=right.groups.get(id);if(!b)throw Error("unpaired cluster ID");return b.reduce((s,r)=>s+Number(r.correct),0)/b.length-a.reduce((s,r)=>s+Number(r.correct),0)/a.length;});
  const mean=ds.reduce((a,b)=>a+b,0)/ds.length;
  const variance=ds.reduce((a,b)=>a+(b-mean)**2,0)/(ds.length-1);
  return {question_clusters:ds.length,mean_difference:mean,question_cluster_se:Math.sqrt(variance/ds.length),descriptive_normal_interval_1_96:[mean-1.96*Math.sqrt(variance/ds.length),mean+1.96*Math.sqrt(variance/ds.length)]};
}
function holmTen(comparisons){
  const order=comparisons.map((x,i)=>({i,n:BigInt(x.exact_conditional_mcnemar_two_sided.numerator),d:BigInt(x.exact_conditional_mcnemar_two_sided.denominator)})).sort((a,b)=>a.n*b.d<b.n*a.d?-1:a.n*b.d>b.n*a.d?1:a.i-b.i);
  let pn=0n,pd=1n;
  order.forEach((x,k)=>{let n=x.n*BigInt(order.length-k),d=x.d;if(n>d)n=d;if(n*pd<pn*d){n=pn;d=pd;}const g=gcd(n,d);pn=n/g;pd=d/g;comparisons[x.i].holm_adjusted_all_ten_two_sided=ratio(pn,pd);});
  return comparisons;
}
function audit(inputs){
  if(!Array.isArray(inputs)||inputs.length!==6||inputs.some(x=>!/^[0-9a-f]{64}$/.test(x.expected_sha256)))throw Error("six pinned input hashes required");
  if(sha256Ascii("")!=="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"||sha256Ascii("abc")!=="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")throw Error("SHA256 known-vector failure");
  const parsed=inputs.map((x,i)=>{const actual=sha256Ascii(x.raw);if(x.expected_sha256&&actual!==x.expected_sha256)throw Error("author sample SHA mismatch");return {...parseRows(x.raw,i===5?2000:500,i===5?4:1),input:{name:x.name,path:x.path,bytes:x.raw.length,sha256:actual,git_blob:x.git_blob}};});
  const identity=parsed[0].ids.join("\n")+"\n";for(const p of parsed)if(p.ids.join("\n")+"\n"!==identity)throw Error("question domain mismatch");
  const comparisons=[];for(let i=0;i<5;i++)for(let j=i+1;j<5;j++)comparisons.push(paired(parsed[i],parsed[j],[inputs[i].name,inputs[j].name]));
  return {schema:"hepta.public-wsp.saved-record-audit.v1",source_commit:"8d09276736034f6874bb40e7019247c9541a5551",input_pins:parsed.map(x=>x.input),ordered_question_identity_sha256:sha256Ascii(identity),arms:parsed.map((p,i)=>({name:inputs[i].name,...summarize(p)})),all_ten_single_generation_comparisons:holmTen(comparisons),live_clustered_comparisons:parsed.slice(0,5).map((p,i)=>({baseline:inputs[i].name,candidate:inputs[5].name,...clusteredDifference(p,parsed[5])})),new_model_forwards:0,new_gradient_steps:0,independent_answer_regrading:false,scope:"Post-hoc audit of public author correctness flags and completion metadata; all comparisons reported; not a new model reproduction, heldout selection, causal mediation estimate or confirmatory inference.",statistical_interpretation:"All10 single-generation comparisons included. Exact McNemar and Holm arithmetic is exploratory; confirmatory interpretation additionally requires paired sampling/exchangeability and no adaptive benchmark reuse. Reused-benchmark mechanical control and composite decoding control are explicitly not a clean causal new-ability test.",completion_interpretation:"All217 base-to-p50c correctness rescues fall in baseline-capped / p50c-finished pairs; no observed breaks. This descriptive post-treatment partition is not a causal mediation proof or proof that no new capability exists."};
}

if (typeof module !== "undefined") module.exports = { audit, sha256Ascii };
