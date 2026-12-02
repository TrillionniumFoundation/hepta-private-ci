function utf8Bytes(s){const a=[];for(const ch of s){const c=ch.codePointAt(0);if(c<128)a.push(c);else if(c<2048)a.push(192|(c>>6),128|(c&63));else if(c<65536)a.push(224|(c>>12),128|((c>>6)&63),128|(c&63));else a.push(240|(c>>18),128|((c>>12)&63),128|((c>>6)&63),128|(c&63));}return a;}
function base64Text(s){const a=utf8Bytes(s),t="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";let out="";for(let i=0;i<a.length;i+=3){const b=a[i+1],c=a[i+2],v=(a[i]<<16)|((b??0)<<8)|(c??0);out+=t[(v>>>18)&63]+t[(v>>>12)&63]+(i+1<a.length?t[(v>>>6)&63]:"=")+(i+2<a.length?t[v&63]:"=");}return out;}
function sha256Bytes(bytes) {
 const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 const h=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19],a=Array.from(bytes),bits=BigInt(a.length)*8n;
 a.push(128);while(a.length%64!==56)a.push(0);for(let i=7;i>=0;i--)a.push(Number((bits>>BigInt(i*8))&255n));
 const ro=(v,n)=>(v>>>n)|(v<<(32-n)),w=new Array(64);
 for(let off=0;off<a.length;off+=64){
  for(let t=0;t<16;t++)w[t]=((a[off+4*t]<<24)|(a[off+4*t+1]<<16)|(a[off+4*t+2]<<8)|a[off+4*t+3])>>>0;
  for(let t=16;t<64;t++){const x=w[t-15],y=w[t-2],s0=ro(x,7)^ro(x,18)^(x>>>3),s1=ro(y,17)^ro(y,19)^(y>>>10);w[t]=(w[t-16]+s0+w[t-7]+s1)>>>0;}
  let [aa,b,c,d,e,f,g,hh]=h;
  for(let t=0;t<64;t++){const s1=ro(e,6)^ro(e,11)^ro(e,25),ch=(e&f)^(~e&g),t1=(hh+s1+ch+K[t]+w[t])>>>0,s0=ro(aa,2)^ro(aa,13)^ro(aa,22),maj=(aa&b)^(aa&c)^(b&c),t2=(s0+maj)>>>0;hh=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=aa;aa=(t1+t2)>>>0;}
  const v=[aa,b,c,d,e,f,g,hh];for(let i=0;i<8;i++)h[i]=(h[i]+v[i])>>>0;
 }
 return h.map(x=>x.toString(16).padStart(8,"0")).join("");
}
function exactIntegerJSON(s) {
 // The original raw JSON is archived separately; only metadata comparison uses this view.
 let out="",i=0;
 while(i<s.length){
  const c=s[i];
  if(c==='"'){const begin=i++;while(i<s.length){if(s[i]==="\\"){i+=2;continue;}if(s[i++]==='"')break;}out+=s.slice(begin,i);continue;}
  if(c==="-"||(c>="0"&&c<="9")){const begin=i++;while(i<s.length&&/[0-9eE+.\-]/.test(s[i]))i++;const token=s.slice(begin,i);
   out+=(/^-?[0-9]+$/.test(token)&& (BigInt(token)>9007199254740991n||BigInt(token)<-9007199254740991n))?JSON.stringify(token):token;continue;
  }
  out+=c;i++;
 }
 return JSON.parse(out);
}

function verifyPreflightRecovery(input, inputPin) {
 const startMs=Date.now();
 const require=(ok,message)=>{if(!ok)throw new Error(message);};
 const pin=(raw)=>({bytes:utf8Bytes(raw).length,sha256:sha256Bytes(utf8Bytes(raw))});
 const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
 require(input.schema==="hepta.babyai.final.preflight.recovery_input.v1","input schema");
 require(input.prior_aggregation_job_id==="1a2362741f2-50d7-2e87","original aggregation identity");
 require(input.prior_aggregation_status==="ORIGINAL_ACK_UNKNOWN_RETAINED_REMOTE_DIRECTORY_CURRENTLY_ABSENT_NO_TERMINAL_CLAIM","original uncertainty retained");
 const unknown=exactIntegerJSON(input.original_aggregation_start_raw);
 require(unknown.job.id===input.prior_aggregation_job_id&&unknown.job.host==="rog","unknown original host/job");
 require(unknown.job.launch_state==="launch_unknown"&&unknown.launch.state==="launch_unknown"
         &&unknown.launch.automatic_retry===false&&unknown.launch.status_authoritative===false,"unknown not upgraded");
 const items=input.original_inputs.items;
 require(items.length===3&&equal(items.map(x=>x.name),["collector_fixtures","kernel_probe","resource_fixtures"]),"fixed three preflights");
 const expectedIds=["1a236150f8d-50d7-2d6c","1a2361529e6-50d7-2d6d","1a2361fd98d-50d7-2e02"];
 const rows={},verified=[];
 for(let i=0;i<items.length;i++){
  const item=items[i],files=item.files;
  const start=exactIntegerJSON(files["NATIVE_START.json"]),request=exactIntegerJSON(files["NATIVE_REQUEST.json"]),
        status=exactIntegerJSON(files["NATIVE_STATUS.json"]),launch=exactIntegerJSON(files["NATIVE_LAUNCH.json"]),
        fresh=exactIntegerJSON(input.recovered_original_preflight_status_raw[item.name]);
  const jid=expectedIds[i];
  require(item.job_id===jid&&start.job.host==="rog"&&start.job.id===jid
       &&request.job_id===jid&&status.job_id===jid&&fresh.job_id===jid,"preflight original identities");
  require(start.job.request_digest===request.request_digest&&request.request_digest===request.request_fingerprint
       &&/^[0-9a-f]{64}$/.test(request.request_digest),"authoritative request digest strings");
  require(status.launch_nonce===request.launch_nonce&&fresh.launch_nonce===request.launch_nonce,"original nonce");
  require(equal(start.job.args,request.args)&&start.job.executable===request.executable,"original exact executable/args");
  require(start.launch.ok===true&&start.launch.backend==="systemd"
       &&start.launch.unit===request.unit,"original confirmed systemd ACK");
  require(equal(launch,{backend:"systemd",launcher_pid:null,unit:request.unit}),"on-disk original launch identity");
  require(request.unit==="hepta-runtime-job-"+jid&&request.cpu_quota_percent===100
       &&request.memory_max_bytes===8589934592&&request.timeout_seconds===120,"preflight native limits");
  for(const current of [status,fresh]){
   require(current.state==="succeeded"&&current.exit_code===0,"official terminal success");
   require(["output_complete","output_durable","terminal_publication_confirmed"].every(k=>current[k]===true)
        &&current.timed_out===false&&current.cancelled===false,"official durable terminal");
   for(const stream of ["stdout","stderr"]){
    const raw=files["NATIVE_"+stream.toUpperCase()+".log"],bytes=utf8Bytes(raw).length;
    require(current.log_bytes[stream].stored===bytes&&current.log_bytes[stream].seen===bytes
         &&current.log_truncated[stream]===false&&current.log_synced[stream]===true,"complete raw logs");
   }
  }
  for(const [name,raw] of Object.entries(files)){
   rows[item.name+"/"+name]={...pin(raw),container:"PREFLIGHT_NATIVE_RECOVERY_INPUT.private.json",
       pointer:"original_inputs.items["+i+"].files["+JSON.stringify(name)+"]"};
  }
  rows[item.name+"/RECOVERED_OFFICIAL_STATUS.json"]={...pin(input.recovered_original_preflight_status_raw[item.name]),
       container:"PREFLIGHT_NATIVE_RECOVERY_INPUT.private.json",pointer:"recovered_original_preflight_status_raw."+item.name};
  verified.push({name:item.name,job_id:jid,original_ACK:"confirmed",durable_complete:true,
       current_official_status_reconfirmed:true,request_digest:request.request_digest,launch_nonce:request.launch_nonce});
 }
 const kernel=items[1].files,ri=exactIntegerJSON(kernel["REQUEST_FILE_INFO.json"]),li=exactIntegerJSON(kernel["LAUNCH_FILE_INFO.json"]);
 require(pin(kernel["NATIVE_REQUEST.json"]).sha256===ri.sha256&&pin(kernel["NATIVE_REQUEST.json"]).bytes===ri.size,
         "raw original kernel request exact full hash");
 require(pin(kernel["NATIVE_LAUNCH.json"]).sha256===li.sha256&&pin(kernel["NATIVE_LAUNCH.json"]).bytes===li.size,
         "raw original kernel launch exact full hash");
 const snapshots=[];
 const snapshotExpected={
  "BEFORE.json":{bytes:5833,sha256:"b1dcedf3c7a2fb83595e4ac5037ca517f8ffe50bba847cf5c2f85f21c0e2e9dd"},
  "AFTER.json":{bytes:5835,sha256:"5eb285cc151db34254a7b4a563fb0725cdf995174e322c1e339bbd8c06c58182"}
 };
 for(const name of ["BEFORE.json","AFTER.json"]){
  const raw=input.kernel_snapshot_raw_texts[name],snap=exactIntegerJSON(raw),p=pin(raw);
  require(equal(p,snapshotExpected[name]),"original captured kernel snapshot bytes");
  for(const [kind,info] of [["request",ri],["launch",li]]){
   const meta=snap[kind+"_metadata"],sp=snap[kind+"_pin"];
   require(sp.bytes===info.size&&sp.sha256===info.sha256,"snapshot full file pins");
   require(meta.path===info.path&&meta.uid===info.metadata.uid&&meta.mode===info.mode,"snapshot original native file metadata");
   const version=[meta.device,meta.inode,meta.bytes,meta.mtime_ns,meta.ctime_ns].map(String).join(":");
   require(version===info.version,"nanosecond-exact immutable file_info version");
  }
  require(snap.cpu_quota.quota_microseconds===100000&&snap.cpu_quota.period_microseconds===100000
          &&snap.memory_max_bytes===8589934592,"actual kernel resource limits");
  rows["kernel_probe/"+name]={...p,container:"PREFLIGHT_NATIVE_RECOVERY_INPUT.private.json",pointer:"kernel_snapshot_raw_texts["+JSON.stringify(name)+"]"};
  snapshots.push(p);
 }
 for(const [name,raw] of Object.entries(input.original_inputs.extra)){
  rows["source_staging/"+name]={...pin(raw),container:"PREFLIGHT_NATIVE_RECOVERY_INPUT.private.json",
      pointer:"original_inputs.extra["+JSON.stringify(name)+"]"};
 }
 return {
  schema:"hepta.babyai.final.preflight.native_closure.v1",status:"PREFLIGHT_NATIVE_CHAINS_VERIFIED",
  original_jobs:verified,actual_kernel_original_file_info_versions_verified:true,kernel_before_after:snapshots,
  all_raw_start_text_preserved_without_JSON_u64_roundtrip:true,legacy_numeric_request_fingerprint_not_used_for_authority:true,
  source_v2_staging_original_ACK_remains_UNKNOWN:true,new_model_forwards:0,new_optimizer_steps:0,new_worlds:0,
  files:rows,
  recovery:{
   mechanism:"Deterministic in-conversation metadata verifier followed by official H create-only file publication.",
   original_aggregation_job_id:input.prior_aggregation_job_id,original_aggregation_ACK:"UNKNOWN_RETAINED",
   original_aggregation_replayed:false,original_aggregation_success_or_nonexecution_claimed:false,
   authority_source:"Three original preflight process_status receipts and original request/launch/file_info/kernel snapshots.",
   raw_storage:"Logical files above are exact UTF8 strings in the pinned private recovery input, not claimed to exist as separate files.",
   input_pin:inputPin,metadata_verification_wall_ms:Date.now()-startMs,CPU_seconds:null,
   compute_scope:"Pure metadata parsing/hash/equality only; no model/world or native job is launched.",
   new_final_worlds:0
  }
 };
}
