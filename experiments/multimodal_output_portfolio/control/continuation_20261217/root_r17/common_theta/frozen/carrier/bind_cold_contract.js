
function utf8(s){
 const a=[];for(const c of s){let v=c.codePointAt(0);if(v>=0xd800&&v<=0xdfff)v=0xfffd;
 if(v<0x80)a.push(v);else if(v<0x800)a.push(0xc0|(v>>6),0x80|(v&63));else if(v<0x10000)a.push(0xe0|(v>>12),0x80|((v>>6)&63),0x80|(v&63));else a.push(0xf0|(v>>18),0x80|((v>>12)&63),0x80|((v>>6)&63),0x80|(v&63));}
 return new Uint8Array(a);
}
function padded(a){const n=a.length,m=Math.ceil((n+9)/64)*64,b=new Uint8Array(m);b.set(a);b[n]=128;const hi=Math.floor(n/536870912),lo=(n*8)>>>0;for(let i=0;i<4;i++){b[m-8+i]=(hi>>>(24-8*i))&255;b[m-4+i]=(lo>>>(24-8*i))&255;}return b;}
function hexWords(a){return Array.from(a,v=>(v>>>0).toString(16).padStart(8,"0")).join("");}
function sha256(a){
 const b=padded(a),K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
 const H=new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]),w=new Uint32Array(64),r=(x,n)=>(x>>>n)|(x<<(32-n));
 for(let pos=0;pos<b.length;pos+=64){
  for(let i=0;i<16;i++){const j=pos+4*i;w[i]=(b[j]<<24)|(b[j+1]<<16)|(b[j+2]<<8)|b[j+3];}
  for(let i=16;i<64;i++){const u=w[i-15],v=w[i-2];w[i]=(w[i-16]+(r(u,7)^r(u,18)^(u>>>3))+w[i-7]+(r(v,17)^r(v,19)^(v>>>10)))>>>0;}
  let [a,c,d,e,f,g,h,j]=H;
  for(let i=0;i<64;i++){const t1=(j+(r(f,6)^r(f,11)^r(f,25))+((f&g)^((~f)&h))+K[i]+w[i])>>>0,t2=((r(a,2)^r(a,13)^r(a,22))+((a&c)^(a&d)^(c&d)))>>>0;j=h;h=g;g=f;f=(e+t1)>>>0;e=d;d=c;c=a;a=(t1+t2)>>>0;}
  const v=[a,c,d,e,f,g,h,j];for(let i=0;i<8;i++)H[i]=(H[i]+v[i])>>>0;
 }
 return hexWords(H);
}
function sha1(a){
 const b=padded(a),H=new Uint32Array([0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0]),w=new Uint32Array(80),rol=(x,n)=>(x<<n)|(x>>>(32-n));
 for(let pos=0;pos<b.length;pos+=64){
  for(let i=0;i<16;i++){const j=pos+4*i;w[i]=(b[j]<<24)|(b[j+1]<<16)|(b[j+2]<<8)|b[j+3];}
  for(let i=16;i<80;i++)w[i]=rol(w[i-3]^w[i-8]^w[i-14]^w[i-16],1);
  let [a,c,d,e,f]=H;
  for(let i=0;i<80;i++){let fn,k;if(i<20){fn=(c&d)|((~c)&e);k=0x5a827999;}else if(i<40){fn=c^d^e;k=0x6ed9eba1;}else if(i<60){fn=(c&d)|(c&e)|(d&e);k=0x8f1bbcdc;}else{fn=c^d^e;k=0xca62c1d6;}const t=(rol(a,5)+fn+f+k+w[i])>>>0;f=e;e=d;d=rol(c,30);c=a;a=t;}
  const v=[a,c,d,e,f];for(let i=0;i<5;i++)H[i]=(H[i]+v[i])>>>0;
 }
 return hexWords(H);
}
function pinText(s){const b=utf8(s),pre=utf8("blob "+b.length+"\0"),obj=new Uint8Array(pre.length+b.length);obj.set(pre);obj.set(b,pre.length);return{bytes:b.length,sha256:sha256(b),git_blob:sha1(obj)};}

// ROOT metadata only; original full native evidence is mandatory.
// No file I/O, model import, solver call, process launch, or Git-ref operation.
const BIND_PINS = {"cold_template":"ac36c997705b12c21a40653b0730175c937681811dc15164c1ab2ed886c567a3","warm_input":"31ab4cb2aff3930330a7e06c01a6463b7594d0d0560631782f1444e6ee1115e7","cold_process":"6e467cc540b1bc069d63312eecdc70fc743ca02de31f074eb8ae89fb40c08f40","bootstrap":"739647e141474e3f0a2893d30f65c8c3f523f92213ef1614107a757a1fdc9322"};
function bindColdContract(templateText, processTemplateText, warmRun, originals, freshNonce) {
  function need(ok, why) { if (!ok) throw new Error(why); }
  function exact(text, record, label) {
    need(typeof text==="string" && record && typeof record.path==="string" &&
         record.path.startsWith("/") && !record.path.split("/").includes(".."), "complete "+label+" path");
    const actual=pinText(text);
    need(actual.bytes===record.bytes && actual.sha256===record.sha256 &&
         (!record.git_blob || actual.git_blob===record.git_blob), "whole "+label+" pin");
    return JSON.parse(text);
  }
  need(pinText(templateText).sha256===BIND_PINS.cold_template &&
       pinText(processTemplateText).sha256===BIND_PINS.cold_process, "original complete cold templates");
  need(/^[0-9a-f]{32}$/.test(freshNonce), "fresh ROOT contract nonce");
  need(Object.keys(warmRun).sort().join("|")===
       ["output_root","input","result","manifest","native_terminal","native_job_id","native_launch_nonce"].sort().join("|"),
       "only the fixed original warm-run fields");
  const spec=JSON.parse(templateText), contract=JSON.parse(processTemplateText);
  need(spec.phase==="cold" && spec.warm_run===null && contract.dispatchable===false,
       "unbound original cold request");
  const input=exact(originals.input,warmRun.input,"warm INPUT");
  const result=exact(originals.result,warmRun.result,"warm RESULT");
  const manifest=exact(originals.manifest,warmRun.manifest,"warm MANIFEST");
  const terminal=exact(originals.native_terminal,warmRun.native_terminal,"warm native terminal");
  need(pinText(originals.input).sha256===BIND_PINS.warm_input &&
       input.phase==="warm" && input.output_root===warmRun.output_root, "original frozen warm task");
  need(result.status==="complete" && result.exit_code===0 &&
       result.input_sha256===BIND_PINS.warm_input && manifest.functional_complete===true &&
       manifest.original_exit_code===0, "complete original warm scientific result");
  const r=result.result;
  need(r.status==="complete" && r.seed_sha256===spec.seed_checkpoint.sha256 &&
       r.exact_work.native_VJP===0 && r.exact_work.forward_graphs===0 &&
       r.exact_work.inherited_terminal_VJP===72 && r.exact_work.consumed_terminal_vectors===51 &&
       r.exact_work.LP_calls===2 && r.exact_work.analytic_resource_zero_controls===1 &&
       r.exact_work.warm_trees===72 &&
       r.candidates.length===9 && r.selection===null, "entire fixed warm menu before cold");
  need(typeof warmRun.native_job_id==="string" && warmRun.native_job_id.length>0 &&
       typeof warmRun.native_launch_nonce==="string" && warmRun.native_launch_nonce.length>0 &&
       terminal.job_id===warmRun.native_job_id && terminal.launch_nonce===warmRun.native_launch_nonce &&
       terminal.exit_code===0 && terminal.timed_out===false && terminal.cancelled===false &&
       terminal.output_complete===true && terminal.output_durable===true &&
       terminal.terminal_publication_protocol===1, "original native completion");
  for(const name of ["stdout","stderr"])
    need(terminal.log_synced[name]===true && terminal.log_truncated[name]===false &&
         terminal.log_errors[name]===null, "whole original "+name+" log");
  need(Object.keys(input.sources).sort().join("|")===Object.keys(spec.sources).sort().join("|") &&
       Object.keys(spec.sources).length===21, "same complete source closure");
  for(const [name,pin] of Object.entries(spec.sources))
    need(input.sources[name].bytes===pin.bytes && input.sources[name].sha256===pin.sha256,
         "same source "+name);
  need(manifest.result.bytes===warmRun.result.bytes && manifest.result.sha256===warmRun.result.sha256,
       "result is the original manifest member");
  need(input.schema==="terminal-common-theta-three-arm-execution.v1" &&
       spec.schema===input.schema && result.schema===input.schema+".result" &&
       manifest.schema===input.schema+".manifest", "current terminal-family schemas only");
  need(new Set(manifest.files.map(x=>x.name)).size===manifest.files.length,
       "unique original warm manifest entries");
  for(const role of Object.keys(spec.terminal_evidence.files)){
    const a=input.terminal_evidence.files[role], b=spec.terminal_evidence.files[role];
    need(a && a.bytes===b.bytes && a.sha256===b.sha256, "same terminal evidence "+role);
  }
  need(warmRun.input.path===input.task_root+"/INPUT.json" &&
       warmRun.result.path===warmRun.output_root+"/RESULT.json" &&
       warmRun.manifest.path===warmRun.output_root+"/MANIFEST.json" &&
       warmRun.native_terminal.path===spec.task_root+"/inputs/WARM_NATIVE_TERMINAL.json",
       "closed existing warm originals and new private terminal receipt");
  spec.warm_run=JSON.parse(JSON.stringify(warmRun));
  const inputText=JSON.stringify(spec,null,2)+"\n", inputPin=pinText(inputText);
  const request=JSON.parse(JSON.stringify(contract.request_template));
  need(pinText(request.args[3]).sha256===BIND_PINS.bootstrap &&
       request.args[4]===spec.task_root, "original ROOT bootstrap");
  request.args[5]=String(inputPin.bytes);
  request.args[6]=inputPin.sha256;
  request.args[7]=freshNonce;
  delete contract.request_template;
  delete contract.why_not_yet;
  contract.dispatchable=true;
  contract.dispatchable_after_prerequisites=true;
  contract.input=inputPin;
  contract.contract_nonce=freshNonce;
  contract.request=request;
  contract.serialized_request_bytes=pinText(JSON.stringify(request)).bytes;
  contract.late_binding_only="warm_run";
  contract.original_warm_evidence=warmRun;
  contract.native_stage_still_required=true;
  const processText=JSON.stringify(contract,null,2)+"\n";
  const binding={
    schema:"terminal-common-theta-cold-input-binding.v1",root:spec.task_root,
    template_pin:pinText(templateText),warm_input_sha256:BIND_PINS.warm_input,
    scientific_dispatches:0,source_mutations:0,
    files:[
      {name:"INPUT.json",content:inputText,...inputPin},
      {name:"inputs/WARM_NATIVE_TERMINAL.json",content:originals.native_terminal,
       ...pinText(originals.native_terminal)}
    ]
  };
  const bindingText=JSON.stringify(binding)+"\n";
  need(pinText(bindingText).bytes<=262144,"bounded two-file cold metadata binding");
  return {input_text:inputText,input_pin:inputPin,process_text:processText,
          process_pin:pinText(processText),binding_bundle_text:bindingText,
          binding_bundle_pin:pinText(bindingText),scientific_dispatches:0,source_mutations:0};
}
