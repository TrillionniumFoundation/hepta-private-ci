function sha256(text){
 const bytes=[];
 for(const c of text){const n=c.codePointAt(0);if(n<128)bytes.push(n);else if(n<2048)bytes.push(192|(n>>6),128|(n&63));else if(n<65536)bytes.push(224|(n>>12),128|((n>>6)&63),128|(n&63));else bytes.push(240|(n>>18),128|((n>>12)&63),128|((n>>6)&63),128|(n&63));}
 const length=bytes.length,bits=length*8;
 bytes.push(128);while(bytes.length%64!==56)bytes.push(0);
 for(const word of [Math.floor(bits/4294967296),bits>>>0])for(let k=3;k>=0;k--)bytes.push((word>>>(8*k))&255);
 const constants="428a2f98 71374491 b5c0fbcf e9b5dba5 3956c25b 59f111f1 923f82a4 ab1c5ed5 d807aa98 12835b01 243185be 550c7dc3 72be5d74 80deb1fe 9bdc06a7 c19bf174 e49b69c1 efbe4786 0fc19dc6 240ca1cc 2de92c6f 4a7484aa 5cb0a9dc 76f988da 983e5152 a831c66d b00327c8 bf597fc7 c6e00bf3 d5a79147 06ca6351 14292967 27b70a85 2e1b2138 4d2c6dfc 53380d13 650a7354 766a0abb 81c2c92e 92722c85 a2bfe8a1 a81a664b c24b8b70 c76c51a3 d192e819 d6990624 f40e3585 106aa070 19a4c116 1e376c08 2748774c 34b0bcb5 391c0cb3 4ed8aa4a 5b9cca4f 682e6ff3 748f82ee 78a5636f 84c87814 8cc70208 90befffa a4506ceb bef9a3f7 c67178f2".split(" ").map(s=>parseInt(s,16));
 const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19],rot=(x,n)=>(x>>>n)|(x<<(32-n));
 for(let off=0;off<bytes.length;off+=64){const w=new Array(64);for(let i=0;i<16;i++)w[i]=((bytes[off+4*i]<<24)|(bytes[off+4*i+1]<<16)|(bytes[off+4*i+2]<<8)|bytes[off+4*i+3])>>>0;for(let i=16;i<64;i++){const a=w[i-15],b=w[i-2];w[i]=(w[i-16]+(rot(a,7)^rot(a,18)^(a>>>3))+w[i-7]+(rot(b,17)^rot(b,19)^(b>>>10)))>>>0;}
 let [a,b,c,d,e,f,g,h]=H;
 for(let i=0;i<64;i++){const t1=(h+(rot(e,6)^rot(e,11)^rot(e,25))+((e&f)^(~e&g))+constants[i]+w[i])>>>0,t2=((rot(a,2)^rot(a,13)^rot(a,22))+((a&b)^(a&c)^(b&c)))>>>0;h=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=a;a=(t1+t2)>>>0;}
 const values=[a,b,c,d,e,f,g,h];for(let i=0;i<8;i++)H[i]=(H[i]+values[i])>>>0;}
 return {bytes:length,hex:H.map(x=>x.toString(16).padStart(8,"0")).join("")};
}

function reviewNativePair(evidence){
 const checks=[],require=(ok,label)=>{if(!ok)throw Error(label);checks.push(label);};
 const canonical=o=>Array.isArray(o)?o.map(canonical):(o&&typeof o==="object"?Object.fromEntries(Object.keys(o).sort().map(k=>[k,canonical(o[k])])):o);
 const same=(a,b)=>JSON.stringify(canonical(a))===JSON.stringify(canonical(b));
 const original=r=>{const h=sha256(r.text);require(r.eof===true,"complete original file");require(h.bytes===r.size,"original byte length");require(h.hex===r.sha256,"original SHA256");};
 original(evidence.original_execution_result);
 const result=JSON.parse(evidence.original_execution_result.text);
 for(const f of evidence.original_logs)original(f);
 const logs=Object.fromEntries(evidence.original_logs.map(r=>[r.path.split("/").pop(),r]));
 require(result.passed===true&&result.sources_unchanged===true,"original result and unchanged source");
 for(const c of result.commands){require(c.exit_code===0,"command exit "+c.name);for(const s of["stdout","stderr"])require(c[s+"_sha256"]===logs[c.name+"."+s].sha256,"command log binding "+c.name+" "+s);}
 const m=result.measurement;
 require(m.binary_before.sha256===m.binary_after.sha256&&m.binary_before.sha256===result.binary_sha256,"same binary before and after");
 require(same(m.cases.map(c=>c.input.feature_width),[1,4,16,32,64]),"five fixed widths");
 const summary=[];
 for(const c of m.cases){
  const width=c.input.feature_width,raw=logs[c.input.path+".stdout.jsonl"].text.trim().split("\n").map(JSON.parse);
  require(same(raw.slice(0,-1),c.measurements)&&same(raw.at(-1),c.summary),"raw result equality "+width);
  require(same(c.measurements.map(r=>r.algorithm),Array(3).fill(["exact_congruence","characteristic_polynomial"]).flat()),"three alternating pairs "+width);
  require(c.measurements.every(r=>r.rank===c.input.expected_rank),"rank "+width);
  const medians={};for(const a of["exact_congruence","characteristic_polynomial"])medians[a]=c.measurements.filter(r=>r.algorithm===a).map(r=>r.core_elapsed_seconds).sort((x,y)=>x-y)[1];
  require(same(medians,c.median_core_seconds),"recomputed medians "+width);
  const ratio=medians.exact_congruence/medians.characteristic_polynomial;
  require(ratio===c.congruence_over_charpoly_median_ratio,"recomputed ratio "+width);
  require(c.summary.canonical_congruence_witness_bytes===c.input.canonical_witness_bytes&&c.summary.charpoly_transmitted_witness_bytes===0,"witness fields "+width);
  summary.push({feature_width:width,gram_width:width+1,median_core_seconds:medians,old_over_new_ratio:ratio,old_witness_bytes:c.input.canonical_witness_bytes});
 }
 require(result.source_files.find(x=>x.path==="head_exact_psd_math.rs").git_blob_sha1==="c460c15121d43a168fc4c73981e818bcf4d3a5ea","old core source");
 require(result.source_files.find(x=>x.path==="head_charpoly_psd_math.rs").git_blob_sha1==="dd343547dc2564a23413f39519bcff7e5442150c","new pre-format core source");
 return{schema:"hepta.pft.native-paired-independent-readback.v1",passed:true,checks_passed:checks.length,checks,summary,binary_sha256:result.binary_sha256,scope:"Independent readback of original execution result and 16 original logs, using exact bytes/SHA256, raw result equality and recomputed medians. No new native execution or whole training speedup inferred."};
}

export { sha256, reviewNativePair };
