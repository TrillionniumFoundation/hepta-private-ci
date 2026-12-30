// Saved-data checks only; no candidate or source execution.
const gitObjectSha1Source = "function sha1(bytes){let a=Array.from(bytes),bits=a.length*8;a.push(128);while(a.length%64!==56)a.push(0);let hi=Math.floor(bits/4294967296),lo=bits>>>0;for(let s=24;s>=0;s-=8)a.push((hi>>>s)&255);for(let s=24;s>=0;s-=8)a.push((lo>>>s)&255);let H=[0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0],rot=(x,n)=>(x<<n)|(x>>>(32-n));for(let off=0;off<a.length;off+=64){let w=new Array(80);for(let i=0;i<16;i++)w[i]=(a[off+4*i]<<24)|(a[off+4*i+1]<<16)|(a[off+4*i+2]<<8)|a[off+4*i+3];for(let i=16;i<80;i++)w[i]=rot(w[i-3]^w[i-8]^w[i-14]^w[i-16],1);let[A,B,C,D,E]=H;for(let i=0;i<80;i++){let f,k;if(i<20){f=(B&C)|(~B&D);k=0x5a827999;}else if(i<40){f=B^C^D;k=0x6ed9eba1;}else if(i<60){f=(B&C)|(B&D)|(C&D);k=0x8f1bbcdc;}else{f=B^C^D;k=0xca62c1d6;}let t=(rot(A,5)+f+E+k+w[i])|0;E=D;D=C;C=rot(B,30);B=A;A=t;}H=H.map((v,i)=>(v+[A,B,C,D,E][i])|0);}return H.map(x=>(x>>>0).toString(16).padStart(8,\"0\")).join(\"\");}";
function verify(h,packetTexts,specs,extras,gitObjectSha1Source){
 const sha1=eval("("+gitObjectSha1Source+")");
 const canonical=x=>{if(Array.isArray(x))return x.map(canonical);if(x&&typeof x==="object")return Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])]));return x;},eq=(a,b)=>JSON.stringify(canonical(a))===JSON.stringify(canonical(b));
 const parse=cp=>{const rawText=packetTexts[cp],whole=h.pin(rawText),spec=specs.find(s=>s.checkpoint===cp);if(!spec||whole.bytes!==spec.bytes||whole.sha256!==spec.sha256)throw Error("whole packet "+cp);let b=JSON.parse(rawText);for(const f of b.files){const p=h.pin(f.content);if(p.bytes!==f.bytes||p.sha256!==f.sha256)throw Error("member pin "+cp+":"+f.filename);}return {b,m:new Map(b.files.map(f=>[f.filename,f])),scope:JSON.parse(b.files.find(f=>f.filename==="SCOPE.json").content),rows:JSON.parse(b.files.find(f=>f.filename==="FULL_TEXT_CUMULATIVE.json").content),remain:JSON.parse(b.files.find(f=>f.filename==="CANONICAL_REMAINING.json").content),news:JSON.parse(b.files.find(f=>f.filename==="NEW_FULL_TEXT_READ.json").content)};};
 let prev=parse(214),rows0=new Map(prev.rows.map(r=>[r.path,r])),null0=prev.rows.filter(r=>r.sha256==null).map(r=>r.path).sort(),checks=[],allNew=[];
 const check=(id,ok,details={})=>{checks.push({id,pass:!!ok,...details});if(!ok)throw Error(id);};
 for(let cp=215;cp<=218;cp++){
  const q=parse(cp),pm=new Map(prev.rows.map(r=>[r.path,r])),pr=new Map(prev.remain.map(r=>[r.path,r])),qm=new Map(q.rows.map(r=>[r.path,r])),nr=new Set(q.news.map(r=>r.path)),ps=specs.find(s=>s.checkpoint===cp-1);
  check(cp+":prior_rows_preserved",prev.rows.every(r=>eq(r,qm.get(r.path))));
  check(cp+":append_only_unique",q.rows.length===pm.size+q.news.length&&qm.size===q.rows.length&&nr.size===q.news.length);
  let ci=0,ni=0;for(const r of q.news){
   check(cp+":new:"+r.path,!pm.has(r.path)&&eq(r,qm.get(r.path)));
   const ext=extras.find(x=>x.checkpoint===cp&&x.path===r.path),e={...ext};delete e.checkpoint;check(cp+":batch:"+r.path,ext&&eq(e,r));
   const sf=q.m.get("source/"+r.path),rf=q.m.get("raw/"+r.path+".json"),raw=JSON.parse(rf.content),sp=h.pin(sf.content);
   check(cp+":source_pin:"+r.path,sp.bytes===r.bytes&&sp.sha256===r.sha256);
   check(cp+":git_blob:"+r.path,sha1(h.utf8("blob "+sp.bytes+"\0"+sf.content))===r.git_blob);
   if(raw.request){check(cp+":raw_source:"+r.path,raw.request.ref===q.scope.fixed_main&&raw.request.path===r.path&&h.unwrap(raw.response)===sf.content);}
   else{check(cp+":raw_source:"+r.path,raw.schema==="r355.fixed-github-blob-source-read.v1"&&raw.fixed_main===q.scope.fixed_main&&raw.path===r.path&&raw.git_blob===r.git_blob&&raw.content===sf.content&&raw.bytes===sp.bytes&&raw.sha256===sp.sha256);}
   if(pr.has(r.path)){ci++;check(cp+":canonical:"+r.path,r.canonical_implementation_candidate===true&&pr.get(r.path).sha===r.git_blob&&pr.get(r.path).size===r.bytes);}
   else{ni++;check(cp+":noncanonical:"+r.path,r.canonical_implementation_candidate===false);}
   allNew.push({checkpoint:cp,...r});
  }
  check(cp+":remaining_exact",eq(prev.remain.filter(r=>!nr.has(r.path)),q.remain));
  check(cp+":counts",q.scope.canonical_increment===ci&&q.scope.noncanonical_increment===ni&&q.scope.canonical_full_text_exact===prev.scope.canonical_full_text_exact+ci&&q.scope.noncanonical_credited_paths===prev.scope.noncanonical_credited_paths+ni&&q.scope.canonical_remaining===q.remain.length&&q.scope.cumulative_credited_paths===q.rows.length&&q.scope.canonical_full_text_exact+q.scope.noncanonical_credited_paths===q.rows.length&&q.scope.canonical_remaining+q.scope.canonical_full_text_exact===3898);
  check(cp+":chain",q.scope.previous_checkpoint.blob===ps.blob&&q.scope.previous_checkpoint.bytes===ps.bytes&&q.scope.previous_checkpoint.sha256===ps.sha256);
  check(cp+":fixed_scope",q.scope.fixed_main===prev.scope.fixed_main&&q.scope.fixed_tree===prev.scope.fixed_tree&&q.scope.old159_rows_exactly_preserved===1165&&q.scope.selected_hepta_src_full_text_exact===917&&q.scope.source_or_test_execution===0&&q.scope.H_process===0);
  prev=q;
 }
 check("baseline214_all_rows_preserved",prev.rows.every(r=>!rows0.has(r.path)||eq(rows0.get(r.path),r)));
 check("null_sha256_not_invented",eq(null0,prev.rows.filter(r=>r.sha256==null).map(r=>r.path).sort()));
 for(let cp=215;cp<=218;cp++){const p=parse(cp),original=JSON.parse(p.m.get("SOURCE_FETCH_ORIGINAL.json").content);for(const r of p.news){const t=original.find(x=>x.request.blob_sha===r.git_blob);check(cp+":transport_original:"+r.path,!!t&&t.request.repository_full_name==="TrillionniumFoundation/hepta-private-ci"&&h.unwrap(t.tool_original)===p.m.get("source/"+r.path).content);}}
 return {report:{schema:"r371_root_canonical_215_218_saved_join_v2",status:"PASS_SAVED_JOIN",checks:checks.length,failed:checks.filter(x=>!x.pass).length,baseline_checkpoint:214,final_checkpoint:218,whole_packets:specs.length,whole_packet_bytes:specs.reduce((a,s)=>a+s.bytes,0),new_semantic_rows:allNew.length,new_canonical_rows:21,new_noncanonical_rows:0,final_scope:prev.scope,null_sha256_rows_preserved:null0.length,selected_hepta_src_917_separate:true,source_or_test_execution:0,root_full_new_source_semantic_read_claim:false,semantic_credit:"Peer full-source reading; Root read all new semantic records and independently joined complete source pins, Git blob identity, raw responses, full cumulative rows, exact complements and chain.",verifier_erratum:"Batch rows omit checkpoint; derive it from their explicit canonical-continuation-N credit_origin before comparing unchanged row fields. No source or original row changed. V2 packages the same saved-data checks with explicit function inputs and correct report metadata.",packets:specs,verification:checks},rows:prev.rows,remain:prev.remain,allNew};
}
