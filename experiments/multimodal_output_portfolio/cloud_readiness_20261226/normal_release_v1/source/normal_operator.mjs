/*
 * Normal operator entry, one CAS mutation at most per invocation.
 * Execute this exact source in functions.exec after storing the root-bound
 * INPUT under cloud_release_operator_v1/input. No provider is invoked.
 * SOURCE-only until complete publication, offline26 PASS and root deployment.
 */
const OPERATOR_ROOT = "/home/qian-qi/work/ndu-cloud-readiness-release-29c21622-20261226-v1";
const OPERATOR_SOURCE = OPERATOR_ROOT + "/source";
const INPUT = load("cloud_release_operator_v1/input");
const sha256 = (function hashUtf8(value) {
  const raw=value, bytes=Array.from(raw,c=>c.charCodeAt(0));
  const n=bytes.length, bits=n*8;
  bytes.push(128); while(bytes.length%64!==56)bytes.push(0);
  const hi=Math.floor(bits/4294967296),lo=bits>>>0;
  for(let j=3;j>=0;j--)bytes.push((hi>>>(j*8))&255);
  for(let j=3;j>=0;j--)bytes.push((lo>>>(j*8))&255);
  const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
  const rr=(a,k)=>(a>>>k)|(a<<(32-k));
  for(let off=0;off<bytes.length;off+=64){
    const w=new Array(64);
    for(let i=0;i<16;i++){const p=off+4*i;w[i]=((bytes[p]<<24)|(bytes[p+1]<<16)|(bytes[p+2]<<8)|bytes[p+3])>>>0;}
    for(let i=16;i<64;i++){const a=w[i-15],b=w[i-2];const s0=rr(a,7)^rr(a,18)^(a>>>3),s1=rr(b,17)^rr(b,19)^(b>>>10);w[i]=(w[i-16]+s0+w[i-7]+s1)>>>0;}
    let [a,b,c,d,e,f,g,h]=H;
    for(let i=0;i<64;i++){const s1=rr(e,6)^rr(e,11)^rr(e,25),ch=(e&f)^(~e&g),t1=(h+s1+ch+K[i]+w[i])>>>0,s0=rr(a,2)^rr(a,13)^rr(a,22),maj=(a&b)^(a&c)^(b&c),t2=(s0+maj)>>>0;h=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=a;a=(t1+t2)>>>0;}
    const v=[a,b,c,d,e,f,g,h];for(let i=0;i<8;i++)H[i]=(H[i]+v[i])>>>0;
  }
  return H.map(x=>x.toString(16).padStart(8,"0")).join("");
});
const decode64 = (function decodeBase64(s){
 const abc="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
 if(typeof s!=="string"||s.length%4||!/^[A-Za-z0-9+/]*={0,2}$/.test(s))throw Error("Invalid base64");
 let out="";
 for(let i=0;i<s.length;i+=4){
  const a=abc.indexOf(s[i]),b=abc.indexOf(s[i+1]),c=s[i+2]==="="?0:abc.indexOf(s[i+2]),d=s[i+3]==="="?0:abc.indexOf(s[i+3]);
  out+=String.fromCharCode((a<<2)|(b>>4));
  if(s[i+2]!=="=")out+=String.fromCharCode(((b&15)<<4)|(c>>2));
  if(s[i+3]!=="=")out+=String.fromCharCode(((c&3)<<6)|d);
 } return out;
});
function binary(text) { return unescape(encodeURIComponent(text)); }
function utf8(raw) { return decodeURIComponent(escape(raw)); }
function encode64(raw) {
  const abc="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  let out="";
  for(let i=0;i<raw.length;i+=3) {
    const a=raw.charCodeAt(i), hasb=i+1<raw.length, hasc=i+2<raw.length;
    const b=hasb?raw.charCodeAt(i+1):0,c=hasc?raw.charCodeAt(i+2):0;
    out+=abc[a>>>2]+abc[((a&3)<<4)|(b>>>4)]+(hasb?abc[((b&15)<<2)|(c>>>6)]:"=")+(hasc?abc[c&63]:"=");
  }
  return out;
}
function need(ok,message) { if(!ok) throw new Error(message); }
function hex(value) { return typeof value==="string"&&/^[0-9a-f]{64}$/.test(value); }
function object(raw) { return JSON.parse(utf8(raw)); }
function toolPayload(result) {
  need(result&&result.isError!==true&&Array.isArray(result.content)&&result.content.length===1&&result.content[0].type==="text",
       "Complete successful original tool text required");
  return JSON.parse(result.content[0].text);
}
let calls=0, liveWriteAttempted=false, lastWriteReturned=false, seq=0;
let namespace, journal;
async function call(name,args) {
  need(++calls<=48,"Fixed per-step normal control call cap");
  const k=namespace+"/call_"+String(++seq).padStart(3,"0");
  store(k+"/request",{tool:name,arguments:args});
  try {
    const response=await tools[name](args);
    // Raw MCP text, including any large integers inside the original JSON
    // string, remains untouched. No parse precedes this retention.
    store(k+"/original",response);
    return response;
  } catch(error) {
    store(k+"/transport_unknown",{type:error?.name||"Error",message:String(error)});
    throw error;
  }
}
async function readFile(path,expected,max=1048576) {
  let offset=0,version=null,size=null,raw="",responses=[];
  while(true) {
    const args={host:"rog",path,offset,limit:65536};
    if(version!==null)args.expected_version=version;
    const original=await call("mcp__codex_apps__h_binary_read",args);
    responses.push(original);
    const value=toolPayload(original), part=decode64(value.data_base64);
    need(value.path===path&&value.offset===offset&&Number.isSafeInteger(value.size)&&value.size>=0&&value.size<=max,
         "Bounded exact original file read required");
    need(value.next_offset===offset+part.length&&value.chunk_sha256===sha256(part),
         "Chunk offset or SHA mismatch");
    if(version===null){version=value.version;size=value.size;}
    need(typeof version==="string"&&value.version===version&&value.size===size,"Pinned file version changed");
    raw+=part;offset=value.next_offset;
    need(offset<=size,"Read beyond exact file");
    if(value.eof===true){need(offset===size,"EOF before full file");break;}
    need(part.length>0&&offset<size,"No progress in bounded read");
  }
  if(expected!==null)need(sha256(raw)===expected,"Root-bound full file SHA mismatch");
  return {path,version,size,sha256:sha256(raw),raw,responses};
}
async function saveNew(name,value) {
  const raw=binary(JSON.stringify(value,null,2)+"\n"), path=journal+"/"+name;
  need(raw.length<=1048576,"Operator artifact byte cap");
  const args={host:"rog",path,expected_version:"absent",data_base64:encode64(raw)};
  const original=await call("mcp__codex_apps__h_binary_write",args);
  need(original&&original.isError!==true,"Operator artifact publication refused");
  const readback=await readFile(path,sha256(raw));
  need(readback.raw===raw,"Operator artifact full readback mismatch");
  return {path,bytes:raw.length,sha256:sha256(raw),version:readback.version};
}
async function bindings() {
  need(INPUT&&["apply","observe"].includes(INPUT.action)&&["activate","restore"].includes(INPUT.mode)
       &&Number.isInteger(INPUT.step)&&INPUT.step>=0&&INPUT.step<3,"Fixed operator action/mode/step");
  for(const key of ["source_manifest_sha256","module_sha256","source_publication_sha256",
                   "candidate_result_sha256","published_result_sha256","qualification_controls_sha256"])
    need(hex(INPUT[key]),"Explicit root-bound "+key);
  const sm=await readFile(OPERATOR_SOURCE+"/SOURCE_MANIFEST.json",INPUT.source_manifest_sha256);
  const manifest=object(sm.raw);
  need(manifest.schema==="cloud-readiness-release.source.v1","Release source schema");
  const moduleRows=manifest.files.filter(r=>r.path==="normal_operator.mjs");
  need(moduleRows.length===1&&moduleRows[0].sha256===INPUT.module_sha256,"Exact operator module binding");
  const sourcePublication=object((await readFile(OPERATOR_ROOT+"/ROOT_ACTUAL_SOURCE_PUBLICATION.json",INPUT.source_publication_sha256)).raw);
  need(sourcePublication.schema==="cloud-readiness-release.actual-publication.v1"
       &&sourcePublication.source_manifest_sha256===INPUT.source_manifest_sha256,
       "Actual new source publication binding");
  const candidate=object((await readFile(OPERATOR_ROOT+"/candidate/RESULT.json",INPUT.candidate_result_sha256)).raw);
  const published=object((await readFile(OPERATOR_ROOT+"/published_release_v1/RESULT.json",INPUT.published_result_sha256)).raw);
  need(candidate.schema==="cloud-readiness-release.candidate.v1"&&candidate.passed===true
       &&published.schema==="cloud-readiness-release.publication.v1"&&published.passed===true,
       "Actual staging and canonical publication required");
  for(const r of [candidate,published]) {
    need(r.source_admission?.source_manifest_sha256===INPUT.source_manifest_sha256
         &&r.source_publication?.sha256===INPUT.source_publication_sha256
         &&r.qualification?.passed===true
         &&r.qualification.controls_sha256===INPUT.qualification_controls_sha256,
         "Same actual source and offline26 gate required");
  }
  need(published.candidate_result_sha256===INPUT.candidate_result_sha256
       &&published.activation_images_sha256===candidate.activation_images_sha256
       &&published.live_wrapper_or_route_writes===0&&published.provider_calls===0,
       "Same immutable canonical image publication");
  const images=object((await readFile(OPERATOR_ROOT+"/candidate/ACTIVATION_IMAGES.private.json",candidate.activation_images_sha256)).raw);
  need(images.schema==="cloud-readiness-release.activation-images.v1"
       &&images.source_admission?.source_manifest_sha256===INPUT.source_manifest_sha256
       &&images.qualification_controls_sha256===INPUT.qualification_controls_sha256,
       "Exact activation images and qualification binding");
  const order=["colab_map","kaggle_wrapper","compute_wrapper"];
  const paths={
    colab_map:"/home/qian-qi/.config/hepta-colab/release-map.json",
    kaggle_wrapper:"/home/qian-qi/.local/bin/hepta-kaggle-account",
    compute_wrapper:"/home/qian-qi/.local/bin/hepta-compute"
  };
  need(JSON.stringify(images.install_order)===JSON.stringify(order)
       &&JSON.stringify(images.restore_order)===JSON.stringify([...order].reverse())
       &&Array.isArray(images.images)&&images.images.length===3,"Exact three normal routing changes");
  for(const row of images.images) {
    need(paths[row.label]===row.path,"No other production path may be changed");
    for(const kind of ["before","after"]) {
      const value=row[kind],raw=decode64(value.base64);
      need(Number.isSafeInteger(value.bytes)&&value.bytes===raw.length&&raw.length<=1048576
           &&hex(value.sha256)&&sha256(raw)===value.sha256,"Complete exact image bytes");
    }
  }
  need(new Set(images.images.map(r=>r.label)).size===3,"Unique image identities");
  const labels=INPUT.mode==="activate"?order:[...order].reverse(),label=labels[INPUT.step];
  const image=images.images.find(r=>r.label===label);
  const initial=object((await readFile(OPERATOR_ROOT+"/operator_"+INPUT.mode+"_v1/INITIAL_STATE.json",null,16384)).raw);
  need(initial.schema==="cloud-readiness-release.operator-state.v1"&&initial.mode===INPUT.mode
       &&initial.source_manifest_sha256===INPUT.source_manifest_sha256
       &&initial.activation_images_sha256===candidate.activation_images_sha256
       &&initial.phase==="ready"&&initial.pending===null
       &&Array.isArray(initial.steps)&&initial.steps.length===0,"Original empty operator state");
  return {image,images_sha256:candidate.activation_images_sha256,source_commit:sourcePublication.commit,
          label,labels};
}
function decisionIdentity(value,b,step) {
  return value.schema==="cloud-readiness-release.operator-decision.v1"
    &&value.mode===INPUT.mode&&value.step===step
    &&value.source_manifest_sha256===INPUT.source_manifest_sha256
    &&value.activation_images_sha256===b.images_sha256
    &&value.published_result_sha256===INPUT.published_result_sha256
    &&["applied_known","already_original"].includes(value.state)
    &&value.full_target_readback===true;
}
async function main() {
  need(INPUT&&["activate","restore"].includes(INPUT.mode)&&Number.isInteger(INPUT.step),
       "Root-bound fixed step input required");
  namespace="cloud_release_operator_v1/"+INPUT.mode+"/"+INPUT.step;
  journal=OPERATOR_ROOT+"/operator_"+INPUT.mode+"_v1";
  if(INPUT.action==="apply") {
    need(!load(namespace+"/started"),"Original step already invoked; observe it, do not retry");
    store(namespace+"/started",INPUT);
  }
  const b=await bindings(), stem="step_"+INPUT.step+"_"+b.label;
  if(INPUT.action==="observe") {
    const intent=await readFile(journal+"/"+stem+".INTENT.json",INPUT.intent_sha256||null);
    const iv=object(intent.raw);
    need(iv.schema==="cloud-readiness-release.operator-intent.v1"
         &&iv.mode===INPUT.mode&&iv.step===INPUT.step&&iv.path===b.image.path
         &&iv.source_manifest_sha256===INPUT.source_manifest_sha256,
         "Observe only original durable intent");
    const observed=await readFile(b.image.path,null);
    const state=observed.sha256===b.image.before.sha256?"original_bytes":
      observed.sha256===b.image.after.sha256?"candidate_bytes":"third_party_or_unrecognized_bytes";
    const report={schema:"cloud-readiness-release.unknown-observation.v1",state,
      path:b.image.path,version:observed.version,bytes:observed.size,sha256:observed.sha256,
      original_intent_sha256:intent.sha256,mutation_retried:false,
      original_call_terminal_known:false,automatic_successor_permitted:false};
    store(namespace+"/observation",report);
    text(report);
    return;
  }
  if(INPUT.step>0) {
    need(hex(INPUT.previous_decision_sha256),"Original predecessor decision hash required");
    const priorName="step_"+(INPUT.step-1)+"_"+b.labels[INPUT.step-1]+".DECISION.json";
    const previous=object((await readFile(journal+"/"+priorName,INPUT.previous_decision_sha256)).raw);
    need(decisionIdentity(previous,b,INPUT.step-1),"Known complete preceding operator step required");
  } else need(INPUT.previous_decision_sha256==null,"No invented first predecessor");
  const observed=await readFile(b.image.path,null);
  let skip=false;
  if(INPUT.mode==="activate") {
    need(observed.sha256===b.image.before.sha256&&observed.raw===decode64(b.image.before.base64),
         "Current production file differs from frozen parent; no replacement");
  } else {
    if(observed.sha256===b.image.before.sha256&&observed.raw===decode64(b.image.before.base64))skip=true;
    else {
      need(observed.sha256===b.image.after.sha256&&observed.raw===decode64(b.image.after.base64),
           "Restore only our exact candidate; third-party file remains untouched");
      const installStep=2-INPUT.step;
      need(hex(INPUT.activation_decision_sha256),"Known original installation decision required for restoration");
      const installed=object((await readFile(OPERATOR_ROOT+"/operator_activate_v1/step_"+installStep+"_"+b.label+".DECISION.json",
                                            INPUT.activation_decision_sha256)).raw);
      need(installed.schema==="cloud-readiness-release.operator-decision.v1"
           &&installed.mode==="activate"&&installed.step===installStep&&installed.state==="applied_known"
           &&installed.source_manifest_sha256===INPUT.source_manifest_sha256
           &&installed.activation_images_sha256===b.images_sha256
           &&installed.full_target_readback===true,
           "Unknown original mutation cannot be silently restored or retried");
    }
  }
  const desired=INPUT.mode==="activate"?b.image.after:b.image.before;
  const request=skip?null:{host:"rog",path:b.image.path,expected_version:observed.version,data_base64:desired.base64};
  const intent={schema:"cloud-readiness-release.operator-intent.v1",mode:INPUT.mode,step:INPUT.step,
    label:b.label,path:b.image.path,source_manifest_sha256:INPUT.source_manifest_sha256,
    source_commit:b.source_commit,activation_images_sha256:b.images_sha256,
    published_result_sha256:INPUT.published_result_sha256,observed_version:observed.version,
    observed_sha256:observed.sha256,desired_sha256:desired.sha256,skip,
    original_observation:observed.responses,request};
  // Exclusive durable intent is mandatory before any production write.
  await saveNew(stem+".INTENT.json",intent);
  let writeOriginal=null;
  if(!skip) {
    liveWriteAttempted=true;
    store(namespace+"/live_request",request);
    writeOriginal=await call("mcp__codex_apps__h_binary_write",request);
    lastWriteReturned=true;
    store(namespace+"/live_original",writeOriginal);
    await saveNew(stem+".WRITE.original.json",writeOriginal);
    need(writeOriginal&&writeOriginal.isError!==true,"Normal write returned an error; stop and inspect the original effect");
  }
  const after=await readFile(b.image.path,desired.sha256);
  need(after.raw===decode64(desired.base64),"Full exact desired production file readback");
  await saveNew(stem+".READBACK.original.json",{responses:after.responses,
              path:after.path,version:after.version,bytes:after.size,sha256:after.sha256});
  const decision={schema:"cloud-readiness-release.operator-decision.v1",
    mode:INPUT.mode,step:INPUT.step,label:b.label,path:b.image.path,
    source_manifest_sha256:INPUT.source_manifest_sha256,activation_images_sha256:b.images_sha256,
    published_result_sha256:INPUT.published_result_sha256,
    state:skip?"already_original":"applied_known",full_target_readback:true,
    target_version:after.version,target_sha256:after.sha256,
    live_mutations_attempted:skip?0:1,provider_calls:0,
    atomicity_scope:"one normal file CAS; not a three-file transaction"};
  const saved=await saveNew(stem+".DECISION.json",decision);
  store(namespace+"/decision",{decision,saved});
  text({decision,receipt:saved});
}
try { await main(); }
catch(error) {
  const failure={schema:"cloud-readiness-release.operator-failure.v1",
    type:error?.name||"Error",message:String(error),live_write_attempted:liveWriteAttempted,
    live_call_return_observed:lastWriteReturned,normal_calls:calls,
    retry_issued:false,automatic_successor_permitted:false};
  if(namespace)store(namespace+"/failure",failure);
  text(failure);
  // Once any normal transport is unknown, do not create another production
  // mutation or attempt to infer cancellation from an old target version.
  throw error;
}
