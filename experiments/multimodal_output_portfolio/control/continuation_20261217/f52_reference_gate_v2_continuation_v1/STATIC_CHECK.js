function utf8(s){const a=[];for(const ch of s){let n=ch.codePointAt(0);if(n>=0xD800&&n<=0xDFFF)n=0xFFFD;if(n<128)a.push(n);else if(n<2048)a.push(192|(n>>6),128|(n&63));else if(n<65536)a.push(224|(n>>12),128|((n>>6)&63),128|(n&63));else a.push(240|(n>>18),128|((n>>12)&63),128|((n>>6)&63),128|(n&63));}return new Uint8Array(a);}
function padded(a){const n=Math.ceil((a.length+9)/64)*64,r=new Uint8Array(n);r.set(a);r[a.length]=128;const hi=Math.floor(a.length/0x20000000),lo=(a.length*8)>>>0;for(let j=0;j<4;j++){r[n-8+j]=(hi>>>(24-8*j))&255;r[n-4+j]=(lo>>>(24-8*j))&255;}return r;}
function hexwords(a){return a.map(x=>(x>>>0).toString(16).padStart(8,"0")).join("");}
function sha1(a){const d=padded(a),h=[0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0],w=new Uint32Array(80),rol=(x,n)=>(x<<n)|(x>>>(32-n));for(let p=0;p<d.length;p+=64){for(let i=0;i<16;i++){let q=p+4*i;w[i]=(d[q]<<24)|(d[q+1]<<16)|(d[q+2]<<8)|d[q+3];}for(let i=16;i<80;i++)w[i]=rol(w[i-3]^w[i-8]^w[i-14]^w[i-16],1);let [a,b,c,e,f]=h;for(let i=0;i<80;i++){let u,k;if(i<20){u=(b&c)|(~b&e);k=0x5a827999;}else if(i<40){u=b^c^e;k=0x6ed9eba1;}else if(i<60){u=(b&c)|(b&e)|(c&e);k=0x8f1bbcdc;}else{u=b^c^e;k=0xca62c1d6;}const t=(rol(a,5)+u+f+k+w[i])>>>0;f=e;e=c;c=rol(b,30)>>>0;b=a;a=t;}h[0]=(h[0]+a)>>>0;h[1]=(h[1]+b)>>>0;h[2]=(h[2]+c)>>>0;h[3]=(h[3]+e)>>>0;h[4]=(h[4]+f)>>>0;}return hexwords(h);}
function sha256(a){const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2],h=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19],d=padded(a),w=new Uint32Array(64),rr=(x,n)=>(x>>>n)|(x<<(32-n));for(let p=0;p<d.length;p+=64){for(let i=0;i<16;i++){let q=p+4*i;w[i]=(d[q]<<24)|(d[q+1]<<16)|(d[q+2]<<8)|d[q+3];}for(let i=16;i<64;i++){const x=w[i-15],y=w[i-2];w[i]=(w[i-16]+(rr(x,7)^rr(x,18)^(x>>>3))+w[i-7]+(rr(y,17)^rr(y,19)^(y>>>10)))>>>0;}let [a,b,c,e,f,g,j,k]=h;for(let i=0;i<64;i++){const t1=(k+(rr(f,6)^rr(f,11)^rr(f,25))+((f&g)^(~f&j))+K[i]+w[i])>>>0,t2=((rr(a,2)^rr(a,13)^rr(a,22))+((a&b)^(a&c)^(b&c)))>>>0;k=j;j=g;g=f;f=(e+t1)>>>0;e=c;c=b;b=a;a=(t1+t2)>>>0;}const v=[a,b,c,e,f,g,j,k];for(let i=0;i<8;i++)h[i]=(h[i]+v[i])>>>0;}return hexwords(h);}
function pinText(s){const a=utf8(s),head=utf8("blob "+a.length+"\0"),both=new Uint8Array(head.length+a.length);both.set(head);both.set(a,head.length);return {bytes:a.length,sha256:sha256(a),git_blob:sha1(both)};}

function unified(oldText,newText,path){
 if(!oldText.endsWith("\n")||!newText.endsWith("\n"))throw Error("LF inputs");
 const a=oldText.slice(0,-1).split("\n"),b=newText.slice(0,-1).split("\n");
 const m=a.length,n=b.length,D=Array.from({length:m+1},()=>new Uint32Array(n+1));
 for(let i=m-1;i>=0;i--)for(let j=n-1;j>=0;j--)D[i][j]=a[i]===b[j]?D[i+1][j+1]+1:Math.max(D[i+1][j],D[i][j+1]);
 const ops=[];let i=0,j=0;
 while(i<m||j<n){if(i<m&&j<n&&a[i]===b[j]){ops.push([" ",a[i]]);i++;j++;}
 else if(j<n&&(i===m||D[i][j+1]>=D[i+1][j])){ops.push(["+",b[j++]]);}
 else ops.push(["-",a[i++]]);}
 const ranges=[];
 for(let q=0;q<ops.length;q++)if(ops[q][0]!==" "){
  const l=Math.max(0,q-3),r=Math.min(ops.length,q+4);
  if(ranges.length&&l<=ranges[ranges.length-1][1])ranges[ranges.length-1][1]=r;else ranges.push([l,r]);
 }
 let text="diff --git a/"+path+" b/"+path+"\n--- a/"+path+"\n+++ b/"+path+"\n";
 let plus=0,minus=0;
 for(const [l,r]of ranges){
  let ao=1,bo=1,ac=0,bc=0;
  for(let q=0;q<l;q++){if(ops[q][0]!=="+")ao++;if(ops[q][0]!=="-")bo++;}
  for(let q=l;q<r;q++){if(ops[q][0]!=="+")ac++;if(ops[q][0]!=="-")bc++;if(ops[q][0]==="+")plus++;if(ops[q][0]==="-")minus++;}
  text+="@@ -"+ao+","+ac+" +"+bo+","+bc+" @@\n";
  for(let q=l;q<r;q++)text+=ops[q][0]+ops[q][1]+"\n";
 }
 return {text,hunks:ranges.length,added:plus,deleted:minus};
}
function applyOne(oldText,patch,reverse=false){
 const old=oldText.slice(0,-1).split("\n"),p=patch.split("\n"),out=[];let pos=0,k=3,hunks=0,added=0,deleted=0;
 while(k<p.length&&p[k]!==""){
  const h=/^@@ -(\d+),(\d+) \+(\d+),(\d+) @@$/.exec(p[k++]);if(!h)throw Error("hunk header");
  const oldStart=Number(h[reverse?3:1])-1,oldCount=Number(h[reverse?4:2]),newCount=Number(h[reverse?2:4]);
  if(oldStart<pos)throw Error("overlap");out.push(...old.slice(pos,oldStart));pos=oldStart;
  let a=0,b=0;
  while(k<p.length&&!p[k].startsWith("@@ ")&&p[k]!==""){
   const line=p[k++],sign=reverse?(line[0]==="+"?"-":line[0]==="-"?"+":line[0]):line[0],v=line.slice(1);
   if(![" ","+","-"].includes(sign))throw Error("line kind");
   if(sign!=="+"){if(old[pos++]!==v)throw Error("context mismatch");a++;}
   if(sign!=="-"){out.push(v);b++;}
   if(sign==="+")added++;if(sign==="-")deleted++;
  }
  if(a!==oldCount||b!==newCount)throw Error("hunk counts");hunks++;
 }
 out.push(...old.slice(pos));return {text:out.join("\n")+"\n",hunks,added,deleted};
}
function verify(p,H,F){
 let checks=0;
 const need=(v,s)=>{checks++;if(!v)throw Error(s);};
 const same=(a,b,s)=>need(JSON.stringify(a)===JSON.stringify(b),s);
 const pin=(t,r,s)=>{const q=H(t);for(const k of ["bytes","sha256","git_blob"])need(q[k]===r[k],s+" "+k);};
 for(const n of Object.keys(p.pins))pin(p[n],p.pins[n],n);
 const o=JSON.parse(p.oldInput),i=JSON.parse(p.input),oq=JSON.parse(p.oldRequest),q=JSON.parse(p.request);
 const r=JSON.parse(p.repairResult),f=JSON.parse(p.failure),e=JSON.parse(p.exit),w=JSON.parse(p.witness);
 same(i.commands.slice(1),o.commands.slice(1),"all six unchanged command objects");
 same(i.commands[0],{id:"bazel_lock_update",argv:["/home/qian-qi/.cargo/bin/just","bazel-lock-update"]},"original Bazel recipe");
 same(f.records.map(x=>[x.id,x.exit_code]),[["fmt",0],["check",101]],"actual old gate prefix");
 need(f.normal===false&&f.exit_code===1&&f.reference_tests_expected===19&&f.project_deadline_retry_selection_unchanged===true,"old failed result");
 for(let k=0;k<2;k++){const a=f.postimages[k],b=i.production[k];same(b.path,o.production[k].path,"same production path");need(a.path.endsWith("/repo/"+b.path),"actual source path");same([a.bytes,a.sha256],[b.bytes,b.sha256],"actual formatted pin");same(f.records[0].postimages[k],a,"fmt post");same(f.records[1].postimages[k],a,"check post");}
 const ri=JSON.parse(p.input);ri.schema=o.schema;ri.production=o.production;ri.context_pins=o.context_pins;ri.commands=o.commands;
 for(const k of ["prior_gate","module_before","lock_repair","continuation"])delete ri[k];
 same(ri,o,"full INPUT reverse");
 need(i.context_pins.length===o.context_pins.length,"context count");
 for(let k=0;k<o.context_pins.length;k++){const a=o.context_pins[k],b=i.context_pins[k];same(a.path,b.path,"context order");if(a.path==="qualification/hnmf-reference/Cargo.lock")pin(p.lockNew,b,"new lock");else same(a,b,"unchanged context");}
 same(i.config,o.config,"projected config");same(i.stage,o.stage,"stage");same(i.stage_terminal,o.stage_terminal,"stage terminal");
 same(i.module_before,r.module_before,"MODULE before");same(i.module_before,r.module_after,"repair MODULE unchanged");
 need(r.normal===true&&r.exit_code===0&&r.project_tests_executed===0,"actual lock maintenance");
 need(r.old_packages===24&&r.new_packages===45&&r.added_identities.length===21&&r.existing_identities_retained===true&&r.removed_identities.length===0,"24 plus21");
 const lp=i.context_pins.find(x=>x.path==="qualification/hnmf-reference/Cargo.lock");same([r.new_lock.bytes,r.new_lock.sha256],[lp.bytes,lp.sha256],"lock binding");
 same(i.lock_repair.terminal.raw_text,p.exit,"full native terminal text");same(i.lock_repair.witness.raw_text,p.witness,"full witness text");pin(i.lock_repair.terminal.raw_text,i.lock_repair.terminal,"embedded terminal");pin(i.lock_repair.witness.raw_text,i.lock_repair.witness,"embedded witness");
 need(e.job_id===i.lock_repair.job_id&&e.launch_nonce===i.lock_repair.launch_nonce&&e.exit_code===0&&e.cancelled===false&&e.timed_out===false&&e.output_complete===true&&e.output_durable===true,"normal native terminal");
 same(w,{exit_sha256:i.lock_repair.terminal.sha256,job_id:e.job_id,launch_nonce:e.launch_nonce,terminal_publication_protocol:1},"witness binding");
 same(q.args.slice(0,3),oq.args.slice(0,3),"flags");need(q.args.length===4&&q.args[3]===p.source,"source args[3]");same(JSON.parse(q.stdin),i,"exact stdin");need(H(q.stdin).bytes<131073,"stdin limit");
 const rq=JSON.parse(p.request);rq.args=oq.args;rq.stdin=oq.stdin;rq.idempotency_key=oq.idempotency_key;same(rq,oq,"full request reverse");need(q.idempotency_key==="hepta-ndu-f52-original-reference-gates-v2","new key");same(q.env,oq.env,"env");
 same([q.cpu_quota_percent,q.memory_max_bytes,q.nice,q.timeout_seconds],[400,4294967296,15,1200],"original resources");
 for(const n of ["check","fix","clippy","full_reference_tests"])need(i.commands.find(x=>x.id===n).argv.includes("--locked"),n+" locked");
 need(i.commands.find(x=>x.id==="full_reference_tests").argv.includes("--test-threads=4"),"threads4");
 for(const s of [
  'out=task/"gate_v2"','out.mkdir(exist_ok=False)','check(module,expected_module)',
  'required={x["path"] for x in spec["production"]}|{"qualification/hnmf-reference/Cargo.lock"}',
  'assert required<=observed and observed<=required|{".audit_tmp/f52-gate-v2/nextest.toml","MODULE.bazel.lock"},observed',
  'check(out/"MODULE.before.bazel.lock",spec["module_before"])',
  'module_history=module_change();module_current=module_history["source_after"]',
  'if name!="fix":assert after==before,"unexpected source change by "+name',
  'timeout=max(1,1170-(time.monotonic()-started))','normal=False;final_error=',
  '"project_deadline_retry_selection_unchanged":True,"reference_tests_expected":19'
 ])need(p.source.includes(s),"control "+s.slice(0,60));
 need(p.source.indexOf("records.append(rec)")<p.source.indexOf('  if name=="bazel_lock_update":\n   module_history='),"record actual exit before MODULE/state");
 const names=[...p.source.matchAll(/^def (\w+)\(/gm)].map(x=>x[1]);same(names,["pin","check","embedded","git","state","module_copy","module_change"],"function names");
 for(const n of names)need(!new RegExp("^"+n+"\\s*=","m").test(p.source),"no simple module overwrite "+n);
 for(const d of p.deltas){need(F(p[d.old],d.patch,false).text===p[d.current],"forward "+d.path);need(F(p[d.current],d.patch,true).text===p[d.old],"reverse "+d.path);}
 need(p.lockReview.normal===true&&p.lockReview.checks===950&&p.lockReview.all_45_reachable===true,"lock graph metadata");need(p.formatReview.normal===true&&p.formatReview.checks===120,"format metadata");
 return {schema:"f52-v2-control-binding-static-v1",normal:true,checks,source:H(p.source),input:H(p.input),request:H(p.request),source_lines:p.source.split("\n").length-1,commands:i.commands,prior_lock_config_metadata_checks:950,prior_format_metadata_checks:120,python_ast_import_compile_execution:0,project_execution:0,h_execution:0,ref_mutation:0,future_gate_pass:null,scope:"Pure text, JSON, hashes and forward/reverse diffs. Manual full-source control review supplements these predicates; not a parser, Python execution or compiler proof."};
}
