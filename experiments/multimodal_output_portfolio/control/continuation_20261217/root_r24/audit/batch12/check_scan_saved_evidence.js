function parseFrozenLiteral(text) {
 if (typeof text !== "string" || text.length > 200000) throw Error("literal size");
 let pos=0,nodes=0;
 const ws=()=>{while(pos<text.length&&/\s/.test(text[pos]))pos++;};
 function string(){
  const quote=text[pos++];let out="";
  while(pos<text.length){
   let c=text[pos++];if(c===quote)return out;
   if(c==="\n"||c==="\r")throw Error("literal newline");
   if(c!=="\\"){out+=c;continue;}
   if(pos>=text.length)throw Error("truncated escape");
   c=text[pos++];
   const short={"\\":"\\","'":"'",'"':'"',n:"\n",r:"\r",t:"\t",b:"\b",f:"\f",v:"\v",a:"\x07"};
   if(Object.hasOwn(short,c)){out+=short[c];continue;}
   const width=c==="x"?2:c==="u"?4:c==="U"?8:0;
   if(!width)throw Error("unsupported escape");
   const h=text.slice(pos,pos+width);if(h.length!==width||!/^[0-9a-fA-F]+$/.test(h))throw Error("hex escape");
   pos+=width;const cp=parseInt(h,16);if(cp>0x10ffff)throw Error("code point");out+=String.fromCodePoint(cp);
  }
  throw Error("unterminated literal string");
 }
 function value(depth){
  if(depth>32||++nodes>100000)throw Error("literal structure bound");ws();
  const c=text[pos];
  if(c==="'"||c==='"')return string();
  if(c==="["||c==="{"){
   pos++;const array=c==="[",end=array?"]":"}",out=array?[]:Object.create(null);ws();
   if(text[pos]===end){pos++;return out;}
   for(;;){
    if(array)out.push(value(depth+1));
    else{
     ws();if(text[pos]!=="'"&&text[pos]!=='"')throw Error("nonstring key");
     const key=string();ws();if(text[pos++]!==":")throw Error("colon");
     if(Object.hasOwn(out,key))throw Error("duplicate key");out[key]=value(depth+1);
    }
    ws();const sep=text[pos++];if(sep===end)return out;if(sep!==",")throw Error("separator");ws();
    if(text[pos]===end){pos++;return out;}
   }
  }
  for(const [token,result]of[["True",true],["False",false],["None",null]])if(text.startsWith(token,pos)){pos+=token.length;return result;}
  const m=/^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/.exec(text.slice(pos));
  if(!m)throw Error("unsupported literal value");
  pos+=m[0].length;const n=Number(m[0]);
  if(!Number.isFinite(n)||(!/[.eE]/.test(m[0])&&!Number.isSafeInteger(n)))throw Error("unrepresented number");
  return n;
 }
 const result=value(0);ws();if(pos!==text.length)throw Error("literal trailing content");return result;
}
function canonicalJson(value) {
 if(value===null||typeof value!=="object")return JSON.stringify(value);
 if(Array.isArray(value))return "["+value.map(canonicalJson).join(",")+"]";
 return "{"+Object.keys(value).sort().map(k=>JSON.stringify(k)+":"+canonicalJson(value[k])).join(",")+"}";
}

function rationalTools(){
 const abs=x=>x<0n?-x:x;
 function gcd(a,b){a=abs(a);b=abs(b);while(b){let z=a%b;a=b;b=z;}return a;}
 function F(a,b=1n){a=BigInt(a);b=BigInt(b);if(b<0n){a=-a;b=-b;}if(!b)throw Error("zero denominator");let g=gcd(a,b);return[a/g,b/g];}
 const add=(a,b)=>F(a[0]*b[1]+b[0]*a[1],a[1]*b[1]);
 const sub=(a,b)=>F(a[0]*b[1]-b[0]*a[1],a[1]*b[1]);
 const mul=(a,b)=>F(a[0]*b[0],a[1]*b[1]);
 const div=(a,b)=>F(a[0]*b[1],a[1]*b[0]);
 const square=a=>mul(a,a);
 const eq=(a,b)=>a[0]*b[1]===b[0]*a[1];
 const le=(a,b)=>a[0]*b[1]<=b[0]*a[1];
 const sum=xs=>xs.reduce(add,F(0));
 const pair=x=>x.map(String),value=x=>Number(x[0])/Number(x[1]);
 function words(hex){
  if(typeof hex!=="string"||hex.length%8||!/^[0-9a-f]+$/.test(hex))throw Error("whole F32 hex");
  const bytes=Uint8Array.from(hex.match(/../g).map(x=>parseInt(x,16))),dv=new DataView(bytes.buffer);
  const vals=[],exact=[];
  for(let i=0;i<bytes.length;i+=4){
   const word=dv.getUint32(i,true),v=dv.getFloat32(i,true),exponent=(word>>>23)&255;
   if(!Number.isFinite(v))throw Error("nonfinite F32");
   let m=BigInt(word&8388607),power=exponent===0?-149:exponent-127-23;
   if(exponent!==0)m+=1n<<23n;if(word>>>31)m=-m;
   exact.push(power<0?F(m,1n<<BigInt(-power)):F(m<<BigInt(power)));vals.push(v);
  }
  return{vals,exact};
 }
 return{F,add,sub,mul,div,square,eq,le,sum,pair,value,words};
}

const SCAN_INPUTS = [
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/CPU_GRID_INTERRUPTION.json",
    "relative_path": "CPU_GRID_INTERRUPTION.json",
    "bytes": 2283,
    "sha256": "859145f3d8edd29d70bfdc3386e3062a7bede58abfade090c277f560ce2bfcf7",
    "git_blob": "1dde736df957ba330d4c267e4506234bca8d5975",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/DENORMAL_DIAGNOSTIC.json",
    "relative_path": "DENORMAL_DIAGNOSTIC.json",
    "bytes": 1163,
    "sha256": "7b88a0b97d28c4286a3a39b49d134599c97ff928c45beb88e82a23c2213383b0",
    "git_blob": "432f466bfa92ff00ecf45ea05f844bbe64aad36c",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/EDIT_GEOMETRY.json",
    "relative_path": "EDIT_GEOMETRY.json",
    "bytes": 1300,
    "sha256": "de57a45213a95f20f3fd68bda3b362d777939bd0586924d87f51febc1f5edb28",
    "git_blob": "2b4e128c55c53b5b8f231cace748690476ee2a68",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/FINAL_COMPARISON.json",
    "relative_path": "FINAL_COMPARISON.json",
    "bytes": 13328,
    "sha256": "e5c218485edf44f57629e0e26aa0f5a87c106705f8256492db55cd35a5b36d33",
    "git_blob": "9b86a8ffa422bc5862f0d87117b6f3300cc6d797",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/freeze_reduced_cpu_protocol.py",
    "relative_path": "freeze_reduced_cpu_protocol.py",
    "bytes": 6352,
    "sha256": "2e1e643ff284eaca6bb148192d600ddf6f1a7b06ef58ecbc96f1f34df0f0906f",
    "git_blob": "8132fae66dc788dd2148fd2f6e41c8b0935c312a",
    "newly_reviewed": false
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/FROZEN_CPU_PROTOCOL.json",
    "relative_path": "FROZEN_CPU_PROTOCOL.json",
    "bytes": 6568,
    "sha256": "bd595242a84c608113d3436f7f3f5429674e60c6d1d214886b79ed8653f1d47a",
    "git_blob": "88b63a2f9ebe92c01e6f589d6866b7de8209d0c3",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/FROZEN_PROTOCOL.json",
    "relative_path": "FROZEN_PROTOCOL.json",
    "bytes": 5734,
    "sha256": "612b6835d513f1cd2189e8917274075bed918a1d039eddabb5fe5fb780efb405",
    "git_blob": "30367e8b6dd793bd93a36930da96aaa1e450ee54",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/FROZEN_REDUCED_CPU_PROTOCOL.json",
    "relative_path": "FROZEN_REDUCED_CPU_PROTOCOL.json",
    "bytes": 8401,
    "sha256": "1e885d98ec687e9e7a8d0ea87eab0eacd9e7469ad1cbd609e62b8f7e4296bbab",
    "git_blob": "82749b50c8f0a18b293a196a66ed01a56aa9f92d",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/parallel_readout/INTERRUPTION.json",
    "relative_path": "parallel_readout/INTERRUPTION.json",
    "bytes": 750,
    "sha256": "2ff4fccc8c53e7fdefd2b6e1588d1b982fd9b523d96333c70e2b162359643772",
    "git_blob": "4766bb488d3208c41ba5eea677a1f0c0e9ce88b6",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/parallel_readout/PROGRESS.json",
    "relative_path": "parallel_readout/PROGRESS.json",
    "bytes": 155,
    "sha256": "2d8b7055e2ce2b2d4a0ceef36c903b4b8632844fe6404b76f2fa0918c18b48fa",
    "git_blob": "aa437b446891cd1ec30329602574fa513948ca68",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/parallel_readout/PROTOCOL.json",
    "relative_path": "parallel_readout/PROTOCOL.json",
    "bytes": 958,
    "sha256": "7419094cbbbfb3e2e893a926dcd59941b29a62da65b611ff69c177ec6a5aa9eb",
    "git_blob": "7cc695eb6fc2f82213afa6444b286bb1bba548c9",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/README.zh-CN.md",
    "relative_path": "README.zh-CN.md",
    "bytes": 13073,
    "sha256": "4bb6d161201451d3a38a750f6d7c3c25093ce123c417e91afe51bf0042e80b9a",
    "git_blob": "93b986ce02d0e982bc195b34c054f86c0516a2ea",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/reduced_cpu_body.py",
    "relative_path": "reduced_cpu_body.py",
    "bytes": 20838,
    "sha256": "bb3c49945b99bb2e553febc0f8c54488dad7798ab739f039e829d5e24ed654e0",
    "git_blob": "c4954354fcc63b1741dc6b88e1573189a078e64b",
    "newly_reviewed": false
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/RESOURCE_FAILURES.json",
    "relative_path": "RESOURCE_FAILURES.json",
    "bytes": 1526,
    "sha256": "3bf35db416ad78e3e7a0a42488c07e6960797a3baa7894902e75a5a3ed7c7655",
    "git_blob": "1e3aabecb44581166ce0f80bbf5062ffcd39b719",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/run_reduced_scan_bp_cpu.py",
    "relative_path": "run_reduced_scan_bp_cpu.py",
    "bytes": 107117,
    "sha256": "52bb8c8742010faf9a93cfa6db7339a97abc019f7165b564384760deeaa7de7b",
    "git_blob": "e7582e97b738672cb58b6570e1f0fcac1423f4b2",
    "newly_reviewed": false
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/same257_readout/FORWARD_LEDGER.jsonl",
    "relative_path": "same257_readout/FORWARD_LEDGER.jsonl",
    "bytes": 8270,
    "sha256": "9a4c369d94d5f1bdac814dba677281f2376154cf3874569274d8ae1a26bbe83e",
    "git_blob": "6ff65a1c558a46eced68de3f49a43e732894df45",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/same257_readout/PATCH.json",
    "relative_path": "same257_readout/PATCH.json",
    "bytes": 8319,
    "sha256": "53fccfb909da1930c745a12c797c958f1161e61d0d4e25fe749f20a803ef998c",
    "git_blob": "2e730209fb38c4ce9721a0f562cffb5e8ebdba58",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/same257_readout/PROCESS_RECEIPT.json",
    "relative_path": "same257_readout/PROCESS_RECEIPT.json",
    "bytes": 702,
    "sha256": "3fb94be9cbeb6de9b7db0cc7e3a5faf4919764520991dc17dd43ec3e6f692ece",
    "git_blob": "2fd68dc284510b94ed6a66b0af7a1a9db16ed4a8",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/same257_readout/PROTOCOL.json",
    "relative_path": "same257_readout/PROTOCOL.json",
    "bytes": 1469,
    "sha256": "146fefcaa3c4276be97f9d7736a42cd043736c55f8012fc4365edb2f1432f5a8",
    "git_blob": "f086a26f865649dc53b49ee58087b8f1b074a172",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/same257_readout/readout.py",
    "relative_path": "same257_readout/readout.py",
    "bytes": 6762,
    "sha256": "44612a06ed87ae8004beefd16f22d7018733d55562e357918477abe580989593",
    "git_blob": "ffca024ebdca66d96011dbfe2fa7d51c2091b075",
    "newly_reviewed": false
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/same257_readout/RECONSTRUCTION.json",
    "relative_path": "same257_readout/RECONSTRUCTION.json",
    "bytes": 1261,
    "sha256": "d30fbaa5ec0241e79312da3be1aa889b7aaf6f79553b7e08f1bfb7f6e68b2643",
    "git_blob": "f456bf7394d66ed1779a92bf45baaa5d8d9eeea9",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/same257_readout/RESULT.json",
    "relative_path": "same257_readout/RESULT.json",
    "bytes": 3055,
    "sha256": "ac7dd78c3a2bfe20f68e706d716d93c41336ca719c2d1c166288c986910ec749",
    "git_blob": "70bbe1140486425698b5bcbda1283be1d2a9a1be",
    "newly_reviewed": false
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/SAVED_CANDIDATE_VERIFICATION.json",
    "relative_path": "SAVED_CANDIDATE_VERIFICATION.json",
    "bytes": 8338,
    "sha256": "8bfa5ee5d0d88d205e1fe22f76e12cf65c949916d1a1ad2cfff282eb5ece1439",
    "git_blob": "f2bd6bdad692ca5088b3a35fdea058648e1c119c",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/TRAIN_SELECTION_LIMITATION.md",
    "relative_path": "TRAIN_SELECTION_LIMITATION.md",
    "bytes": 1277,
    "sha256": "dd1c137db20eb8e0b11f431ad5a9b2c6b203f866200d3f95f796366303f2d5ee",
    "git_blob": "10ba730ee8210c10c155b382ec7488604b3293fe",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/BASE_QUALIFICATION.json",
    "relative_path": "training_evidence/BASE_QUALIFICATION.json",
    "bytes": 749,
    "sha256": "9690fb4a257f6f3fbadfa747d06aeda724a240b5e149ae2b387e2758f30b5e6b",
    "git_blob": "b21de3a3409c7d27e929941c085242ea1849497a",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/candidates/same257_lr0_step10.json",
    "relative_path": "training_evidence/candidates/same257_lr0_step10.json",
    "bytes": 839,
    "sha256": "a7132d2d7f2fcee4986aa97a8b2dadafafff6cafd448657add1a637432df0d44",
    "git_blob": "38b227859bec84a88af5d7dc26b9223b388c1ad6",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/candidates/same257_lr1_step10.json",
    "relative_path": "training_evidence/candidates/same257_lr1_step10.json",
    "bytes": 839,
    "sha256": "55f854b7067145e8adee9a849f4b4a48191bd3d1f82a4f9fafa9002e6b442c40",
    "git_blob": "b955b789e6ad297b69819db599664830c87e6748",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/candidates/seq_grad_emb_head_lr0_step10.json",
    "relative_path": "training_evidence/candidates/seq_grad_emb_head_lr0_step10.json",
    "bytes": 712,
    "sha256": "227dcc46b302af28d04c6f1c71de632b07fb44bb80b5cb837c8107f6d3eccbdd",
    "git_blob": "ea41adfcb3197c374b66e14e3461726993b944dd",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/candidates/seq_grad_emb_head_lr1_step10.json",
    "relative_path": "training_evidence/candidates/seq_grad_emb_head_lr1_step10.json",
    "bytes": 712,
    "sha256": "967acbfe3bac6c53ca2f88c03c4d40c19823b8bd438c27f2b3863c94899cfff9",
    "git_blob": "9dc5b34b1fab484c81d254676c5d1f728605335c",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/candidates/seq_grad_full_lr0_step10.json",
    "relative_path": "training_evidence/candidates/seq_grad_full_lr0_step10.json",
    "bytes": 8951,
    "sha256": "9faf251b7634273c4865e4dd5031b4c9739d287956c18f64199a5631b26ab917",
    "git_blob": "c33ecfb4d9cd8b814ea0b1fc5836e90051263efb",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/candidates/seq_grad_full_lr1_step10.json",
    "relative_path": "training_evidence/candidates/seq_grad_full_lr1_step10.json",
    "bytes": 8951,
    "sha256": "16515b5ab24b93fff50654a651f6a71e4f2da7704fdefcee9412c5d788598283",
    "git_blob": "85541e0023c5e9d0d82bfc2773bf6ec0d59dffb8",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/candidates/seq_grad_new_row_lr0_step10.json",
    "relative_path": "training_evidence/candidates/seq_grad_new_row_lr0_step10.json",
    "bytes": 519,
    "sha256": "cbfb324567c5e5a627378667fcf39173d62e262cefe39dbe39eba5888eaf1f8d",
    "git_blob": "f948b38f813c63dcd2b1ccb8ddde59b21150c602",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/candidates/seq_grad_new_row_lr1_step10.json",
    "relative_path": "training_evidence/candidates/seq_grad_new_row_lr1_step10.json",
    "bytes": 519,
    "sha256": "4913f816300d7530407cde157a682e4eaca292786a0b60af0303ad223a590ecc",
    "git_blob": "9e9033a7bc3705708a9183af74cfdb3869b37a01",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/EVIDENCE_MANIFEST.json",
    "relative_path": "training_evidence/EVIDENCE_MANIFEST.json",
    "bytes": 6205,
    "sha256": "54a2d3e5667870050d6c6ba66c4b24bf0504e54341ca0b815b0d29ab5b799b1e",
    "git_blob": "2db92e39102e1c145f91d5ebdd1339ab478ed4c5",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/families/same257.json",
    "relative_path": "training_evidence/families/same257.json",
    "bytes": 1451,
    "sha256": "e943ce0779464f257cae2a019ce6f30b1dfdeb15c2029e94d5219f6b3bcb5118",
    "git_blob": "685bc7b9385d062a6c5e438b9613e658a56db4f5",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/families/seq_grad_emb_head.json",
    "relative_path": "training_evidence/families/seq_grad_emb_head.json",
    "bytes": 1384,
    "sha256": "f9514c83117aa54fb82f690789f4d527d00f4c9f7c833a74f3bfd1921216b929",
    "git_blob": "770db43375a41c53032c9df786635dcde0f85b84",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/families/seq_grad_full.json",
    "relative_path": "training_evidence/families/seq_grad_full.json",
    "bytes": 1375,
    "sha256": "824bd9092dee17ddddc424499740e6d47abdec3feb4ca211c62c4b305c1b75c1",
    "git_blob": "9ea39e19cb78da5e7664961bead4592b823b7812",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/families/seq_grad_new_row.json",
    "relative_path": "training_evidence/families/seq_grad_new_row.json",
    "bytes": 1379,
    "sha256": "b5fb838cdd9c5332fb674f4b2eeaabf2ec6ed00a9ea13ed3142c6b4c7b1ba13a",
    "git_blob": "30c6352e0e976c393d4d57a68059dab8acd933e3",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/LIVE_PROGRESS.json",
    "relative_path": "training_evidence/LIVE_PROGRESS.json",
    "bytes": 2200,
    "sha256": "8c735320b8ff7a4195588dbad6b91bb0b32d7f833ecfa52752a9721b0851c18c",
    "git_blob": "c28b5d169de1b19a29c1372a04eadead4dc00067",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/PROTOCOL.json",
    "relative_path": "training_evidence/PROTOCOL.json",
    "bytes": 8401,
    "sha256": "1e885d98ec687e9e7a8d0ea87eab0eacd9e7469ad1cbd609e62b8f7e4296bbab",
    "git_blob": "82749b50c8f0a18b293a196a66ed01a56aa9f92d",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/RUN_RESULT.json",
    "relative_path": "training_evidence/RUN_RESULT.json",
    "bytes": 4278,
    "sha256": "36c5b250a592b3f4fb40543e2cdfc51d6d4e432d962f3e6ef2f147ac187f99c5",
    "git_blob": "2deb02f899609f4a9d31d4a2150de1328e1522ad",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/RUNTIME.json",
    "relative_path": "training_evidence/RUNTIME.json",
    "bytes": 499,
    "sha256": "f0029fae5aebbf09e762bfccbc11d294c5a24519e835be6465f7777af6b21291",
    "git_blob": "05612355a7e317bbadc4f57e9d380261de616611",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/SELECTION_FROZEN.json",
    "relative_path": "training_evidence/SELECTION_FROZEN.json",
    "bytes": 6826,
    "sha256": "7eb42e1f3f0dc5335e4fe7b2cea54070abee5911e3f3fa3a9d0c9b5ce5656878",
    "git_blob": "d904119c84039c309e7d51d94d71c012fa5de90f",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/SOURCE_IDENTITY.json",
    "relative_path": "training_evidence/SOURCE_IDENTITY.json",
    "bytes": 76933,
    "sha256": "1744b32aaf674249472687642e9a28342b483328dc0712266cb956fe580c7eee",
    "git_blob": "bf213e1790d7868017d4d6f23ff667379b1e3121",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/SPLIT_IDENTITY.json",
    "relative_path": "training_evidence/SPLIT_IDENTITY.json",
    "bytes": 1941,
    "sha256": "3fe93a1558b6c4cf542a474fadcb261d80991eb42c1b09bd68824d0d23f05db1",
    "git_blob": "ffd1036a7187d4b3ea164579c185400ea48e1c8a",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/trajectories/same257_lr0.json",
    "relative_path": "training_evidence/trajectories/same257_lr0.json",
    "bytes": 3709,
    "sha256": "185b17268bfa8a55aa51f57ed960be0b558ff26289ce2ca0ef32e367c3c27ff5",
    "git_blob": "0c924388ec4f00b53105101c880158348b50f40e",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/trajectories/same257_lr1.json",
    "relative_path": "training_evidence/trajectories/same257_lr1.json",
    "bytes": 4025,
    "sha256": "85641e63b41d7ff59374d9202c665ab3318046901bf6cf28cac1a1d66fba793e",
    "git_blob": "c824cbfdd93b4612da0aa1b472412bcc421f0273",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/trajectories/seq_grad_emb_head_lr0.json",
    "relative_path": "training_evidence/trajectories/seq_grad_emb_head_lr0.json",
    "bytes": 2324,
    "sha256": "951e41ddaf01ad28283fdfeff491eb7ec866f2484bb1cfb685c896eae6367ff5",
    "git_blob": "a8436c25cfba876910231ecc28b998f0140061a5",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/trajectories/seq_grad_emb_head_lr1.json",
    "relative_path": "training_evidence/trajectories/seq_grad_emb_head_lr1.json",
    "bytes": 2677,
    "sha256": "53b661afaba55d0a0373d789382ab14640b44c999774bf279a551a750b57f002",
    "git_blob": "f1fe6436ac87f2021343b1e79062827b7dfaf49e",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/trajectories/seq_grad_full_lr0.json",
    "relative_path": "training_evidence/trajectories/seq_grad_full_lr0.json",
    "bytes": 1621,
    "sha256": "d26e3818e4f419eb4977cf889bf172b5ac2e12eb4038a3b9cc6830cdb4370e56",
    "git_blob": "bde529bbb56ca77c61433b9d7951d719255f0917",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/trajectories/seq_grad_full_lr1.json",
    "relative_path": "training_evidence/trajectories/seq_grad_full_lr1.json",
    "bytes": 1965,
    "sha256": "a24c724847d6eede47723d941982cf0a11d1bfad2791133200fddbde9eff6506",
    "git_blob": "76b1dfc75f96b612dc02ab999293b496dded69d4",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/trajectories/seq_grad_new_row_lr0.json",
    "relative_path": "training_evidence/trajectories/seq_grad_new_row_lr0.json",
    "bytes": 3029,
    "sha256": "79aaa9c6e79f105bac49399d6a446b61b3b161a638ed4102c703d66e1ed713ae",
    "git_blob": "a3e855bd1ef7c2ed118c95ba0f4394c90f09dc8a",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/trajectories/seq_grad_new_row_lr1.json",
    "relative_path": "training_evidence/trajectories/seq_grad_new_row_lr1.json",
    "bytes": 3384,
    "sha256": "3e196a53fde059b92195e7cec9679f8f9554f90c3c243d376aeff998c0943809",
    "git_blob": "6c69a6608970300ead436715ff1ae35d99a5c410",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_evidence/WSP_FIXED_PATCH.json",
    "relative_path": "training_evidence/WSP_FIXED_PATCH.json",
    "bytes": 23642,
    "sha256": "726d113006767f543c7519e50464ab8826e37b1eb3d45c3d9a79c167f97bb013",
    "git_blob": "309b6bba8ade7ccbdb792efa1d177387e21140f0",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_process/PROCESS_RECEIPT.json",
    "relative_path": "training_process/PROCESS_RECEIPT.json",
    "bytes": 969,
    "sha256": "24f34315be75d8bb00d9282b4c9402b5a1222851318ac618debfb23037738825",
    "git_blob": "f1191101762b521cbadbc3c7b6a43bbd967b6d6f",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/training_process/stdout.log",
    "relative_path": "training_process/stdout.log",
    "bytes": 1603,
    "sha256": "d00df4e9b2692fe68e86b084a530605d1e46348562720fe4f00397d229a9d17b",
    "git_blob": "1c02649840382a8448ebd1f4f6b3cb8c7f2f1fdf",
    "newly_reviewed": true
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/upstream/weightcode/baselines/fit/scanrefs.py",
    "relative_path": "upstream/weightcode/baselines/fit/scanrefs.py",
    "bytes": 42017,
    "sha256": "19e2f853584bdd97fba671d64165d9f367a6a81f5c0ee628c5578e8f133340e8",
    "git_blob": "ffdba0601512317c752447783af2c406c51ecc59",
    "newly_reviewed": false,
    "current_review_scope": "SCAN specification, method_spec, scan_generator, run_config and run_reference; other branches not counted as new review"
  },
  {
    "path": "research/wsp_scan_backprop_comparison_20261221_a467/upstream/weightcode/baselines/fit/seqgrad.py",
    "relative_path": "upstream/weightcode/baselines/fit/seqgrad.py",
    "bytes": 15834,
    "sha256": "c4ad6004e580c2dd59b4c2834a91a480f2449b5b4c7ad2867fc4e93245f50bc4",
    "git_blob": "b10356ea66ca4a5a1cc49a8dcc8224431c9f42c3",
    "newly_reviewed": false
  }
];

function checkScanTrainingSavedEvidence(blobs,I) {
 let checks=0;const ok=(c,msg)=>{checks++;if(!c)throw Error(msg);};
 const same=(a,b,msg)=>ok(canonicalJson(a)===canonicalJson(b),msg);
 const near=(a,b,msg)=>ok(Number.isFinite(a)&&Number.isFinite(b)&&Math.abs(a-b)<=1e-12*Math.max(1,Math.abs(a),Math.abs(b)),msg);
 const raw=Object.create(null),J=Object.create(null);
 for(const row of SCAN_INPUTS){
  const s=blobs[row.git_blob];ok(typeof s==="string","missing "+row.path);
  const pin=I.pinText(s);same(pin,{bytes:row.bytes,sha256:row.sha256,git_blob:row.git_blob},"raw identity "+row.path);
  raw[row.relative_path]=s;
  if(row.relative_path.endsWith(".json"))J[row.relative_path]=JSON.parse(s);
 }
 ok(SCAN_INPUTS.length===58,"58 pinned inputs");ok(SCAN_INPUTS.filter(x=>x.newly_reviewed).length===51,"51 new research record paths");
 const parsedTests=[
  ["{'x': [True, False, None, -1, 2.5e-4], 'y': 'a\\n\\x62\\u0063'}",{x:[true,false,null,-1,0.00025],y:"a\nbc"}],
  ["{'__proto__': 2, 'quoted': 'a\\'b', 'u': '\\U0001f642'}",JSON.parse('{"__proto__":2,"quoted":"a\\u0027b","u":"🙂"}')],
  ["[0, -0.0, {'a': 1},]",[0,-0,{a:1}]]
 ];
 for(const[t,e]of parsedTests)same(parseFrozenLiteral(t),e,"safe literal accepted fixture");
 for(const t of ["__import__('os').system('x')","{'x':1,'x':2}","9007199254740993","1e999","[1] trailing","{'x': 'unterminated}","{'x': '\\q'}"]){
  let rejected=false;try{parseFrozenLiteral(t);}catch{rejected=true;}ok(rejected,"safe literal rejects unsupported input");
 }
 const lines=raw["run_reduced_scan_bp_cpu.py"].split("\n"),embedded=Object.create(null);
 for(const[i,key]of["FROZEN","SOURCE_MANIFEST","WSP_PATCH"].entries()){
  ok(lines[i].startsWith(key+" = "),"embedded assignment "+key);
  embedded[key]=parseFrozenLiteral(lines[i].slice(key.length+3));
 }
 same(embedded.FROZEN,J["FROZEN_REDUCED_CPU_PROTOCOL.json"],"driver embeds frozen protocol");
 same(J["FROZEN_REDUCED_CPU_PROTOCOL.json"],J["training_evidence/PROTOCOL.json"],"same actual protocol saved");
 same(embedded.WSP_PATCH,J["training_evidence/WSP_FIXED_PATCH.json"],"embedded WSP exact object notwithstanding JSON serialization");
 ok(lines.slice(3).join("\n")===raw["reduced_cpu_body.py"],"entire standalone body equals actual reduced body");
 const frozen=embedded.FROZEN,src=J["training_evidence/SOURCE_IDENTITY.json"];
 same(src.files,embedded.SOURCE_MANIFEST.files,"558 metadata entries equal driver embedded source catalog");
 same(src.commit,embedded.SOURCE_MANIFEST.commit,"source commit");same(src.repository,embedded.SOURCE_MANIFEST.repository,"source repository");
 ok(src.verified_files===558&&src.files.length===558,"saved source verification count, not new 558-file audit");
 const seen=new Set();for(const r of src.files){
  ok(typeof r.path==="string"&&!seen.has(r.path)&&!r.path.startsWith("/")&&!r.path.split("/").includes(".."),"source catalog relative unique path");seen.add(r.path);
  ok(/^[0-9a-f]{40}$/.test(r.sha)&&Number.isSafeInteger(r.size)&&r.size>=0,"source catalog identity");
 }
 const process=J["training_process/PROCESS_RECEIPT.json"];
 ok(process.source_sha256===I.pinText(raw["run_reduced_scan_bp_cpu.py"]).sha256,"actual receipt binds entire frozen driver");
 const body=raw["reduced_cpu_body.py"],adam=raw["upstream/weightcode/baselines/fit/seqgrad.py"],scan=raw["upstream/weightcode/baselines/fit/scanrefs.py"],readoutSource=raw["same257_readout/readout.py"];
 for(const needle of [
  'SG.adam_checkpoints(base, x_t, y_t, trainable=trainable, lr=lr,',
  'SG.trainable_and_masks(method, base, S.TOKEN_ID["jump"])',
  'SG._check_frozen_entries(base, child, trainable, masks)',
  'if (loss, changed, grid_index) < (best["training_ce"], best["changed_coordinates"], best["grid_index"]):',
  'COUNTS["backward_started"] += 1','COUNTS["backward_completed"] += 1',
  'COUNTS["optimizer_steps_started"] += 1','COUNTS["optimizer_steps_completed"] += 1',
  'record_forward("numpy_forward_attempts", len(x))','record_forward("numpy_forwards", len(x))',
  'torch.set_flush_denormal(False)','torch.set_flush_denormal(True)'
 ])ok(body.includes(needle),"actual reduced source "+needle);
 ok(body.indexOf('selection_pin = save("SELECTION_FROZEN.json", selection)')<body.indexOf('built = S.build_condition_splits('),"selection saved before split construction in fitter");
 for(const needle of ['token_loss(model, x, y).backward()','optimizer.step()','grad.mul_(mask)','weight_decay=0.0, foreach=False','model.eval()'])ok(adam.includes(needle),"actual Adam source "+needle);
 ok(scan.includes("with the\n  rel-Frob limit lifted no checkpoint is rescaled.")&&scan.includes('if limits.max_rel_frob is not None:'),"SCAN-specific norm boundary; do not import seqops norm restriction");
 ok(scan.includes('require_valid_candidate=True,')&&scan.includes('scan=True)')&&scan.includes('generate=scan_generator(instance, method, run_seed, fit_set, device)'),"official SCAN full wrapper differs from independent driver");
 const full=J["FROZEN_PROTOCOL.json"],cpu=J["FROZEN_CPU_PROTOCOL.json"];
 for(const p of [full,cpu,frozen]){
  same(p.learning_rates,[0.001,0.01],"frozen learning rates");ok(p.families.length===4,"four families");
  const candidates=p.families.length*p.learning_rates.length*p.step_checkpoints.length;
  const steps=p.families.length*p.learning_rates.length*Math.max(...p.step_checkpoints);
  ok(p.planned_candidate_snapshots===candidates&&p.planned_training_steps===steps,"planned candidate/update arithmetic");
 }
 ok(full.planned_training_steps===2400&&cpu.planned_training_steps===2400&&frozen.planned_training_steps===80,"plans distinguished");
 same(full.step_checkpoints,[10,30,100,300],"full checkpoints");same(frozen.step_checkpoints,[10],"reduced checkpoints");
 ok(frozen.planned_complete_torch_forward_calls===2+8*(10+1),"planned torch 90");
 ok(frozen.planned_complete_numpy_forward_calls===2+6*(Math.ceil(2568/256)+Math.ceil(1000/256)),"planned NumPy 92 not actual");
 ok(frozen.planned_complete_numpy_forward_rows===130+6*3568,"planned NumPy 21538 not actual");
 ok(frozen.parent_protocol_sha256===I.pinText(raw["FROZEN_PROTOCOL.json"]).sha256,"cloud protocol pin");
 ok(frozen.parent_cpu_protocol_sha256===I.pinText(raw["FROZEN_CPU_PROTOCOL.json"]).sha256,"CPU protocol pin");
 const sel=J["training_evidence/SELECTION_FROZEN.json"],qual=J["training_evidence/BASE_QUALIFICATION.json"];
 ok(qual.fit_rows===65&&qual.base_training_ce===5.234509714568958e-9,"actual fixed experience CE and rows");
 ok(qual.parity.parity_max_abs_logit_diff<=qual.parity.parity_bound,"retained parity inequality, not rerun");
 ok(qual.parent_params_sha256===frozen.parent_params_sha256&&qual.experience_sha256===frozen.experience_sha256,"parent and evidence binding");
 ok(sel.candidates.length===8&&sel.all_family_selections_frozen_before_test_construction===true&&sel.test_labels_used_for_fitting_or_selection===false,"fitter selection boundary");
 ok(sel.selector===frozen.selector,"frozen selector text");
 const base={name:"base",training_ce:qual.base_training_ce,changed_coordinates:0,grid_index:-1,steps:0,lr:null,child_params_sha256:frozen.parent_params_sha256};
 const tuple=c=>[c.training_ce,c.changed_coordinates,c.grid_index];
 const less=(a,b)=>{const x=tuple(a),y=tuple(b);for(let i=0;i<3;i++)if(x[i]!==y[i])return x[i]<y[i];return false;};
 const winners={},candidateSummaries=[],candidateFiles=new Map(),allFamilyCandidates=[];
 let running={
  backward_completed:0,backward_started:0,numpy_forward_attempts:{evidence_verification_and_parity:{calls:2,rows:130}},
  numpy_forwards:{evidence_verification_and_parity:{calls:2,rows:130}},optimizer_steps_completed:0,optimizer_steps_started:0,
  torch_forward_attempts:{evidence_verification_and_parity:{calls:2,rows:130}},torch_forwards:{evidence_verification_and_parity:{calls:2,rows:130}}
 };
 const originalBase=canonicalJson(base),trajectoryRows=[];
 for(const family of frozen.families){
  const f=J["training_evidence/families/"+family.name+".json"];
  ok(f.base_candidate_training_ce===base.training_ce&&f.test_arrays_constructed===false&&f.selector===sel.selector,"family evidence "+family.name);
  const candidates=sel.candidates.filter(c=>c.family===family.name);same(f.candidates,candidates,"family retains exact candidate rows");ok(candidates.length===2,"two per family");
  let best=base,totalTrajectoryWall=0;
  for(const [i,c]of candidates.entries()){
   ok(c.lr===frozen.learning_rates[i]&&c.steps===10&&c.grid_index===i,"fixed candidate identity");
   ok(c.official_support===family.official&&c.permitted_coordinates===family.permitted_coordinates,"candidate support identity");
   ok(Number.isFinite(c.training_ce)&&c.training_ce>=0&&Number.isSafeInteger(c.changed_coordinates)&&c.changed_coordinates>0&&c.changed_coordinates<=c.permitted_coordinates,"finite loss and support");
   const a=J["training_evidence/candidates/"+c.name+".json"];candidateFiles.set(c.name,a);
   ok(a.parent_params_sha256===frozen.parent_params_sha256&&a.child_params_sha256===c.child_params_sha256&&a.exact_restoration===true,"saved candidate metadata identity");
   ok(a.tensors.reduce((n,t)=>n+t.changed,0)===c.changed_coordinates,"candidate changed coordinate sum");
   ok(a.tensors.length===(family.name==="seq_grad_full"?70:family.name==="seq_grad_new_row"?1:3),"candidate tensor count");
   const names=new Set();for(const t of a.tensors){
    ok(!names.has(t.name)&&Number.isSafeInteger(t.changed)&&t.changed>0,"distinct changed tensor");names.add(t.name);
    ok(t.mode===(family.name==="seq_grad_full"||family.name==="seq_grad_emb_head"?"dense_values":"sparse_values"),"retained artifact representation");
   }
   const tr=J["training_evidence/trajectories/"+family.name+"_lr"+i+".json"];
   ok(tr.family===family.name&&tr.lr===c.lr&&tr.steps===10&&tr.cpu_seconds>=0&&tr.wall_seconds>=0,"trajectory identity");
   same(tr.counts_before,running,"exact trajectory incoming counter state");
   const next=JSON.parse(JSON.stringify(running)),phase="train/"+family.name+"/lr"+i;
   for(const k of ["backward_completed","backward_started","optimizer_steps_completed","optimizer_steps_started"])next[k]+=10;
   next.torch_forward_attempts[phase]={calls:11,rows:11*65};next.torch_forwards[phase]={calls:11,rows:11*65};
   same(tr.counts_after,next,"exact trajectory outgoing counter state");
   running=next;totalTrajectoryWall+=tr.wall_seconds;
   trajectoryRows.push({family:family.name,lr:c.lr,updates:10,backwards:10,forwards:11,rows:715,wall_seconds:tr.wall_seconds,cpu_seconds:tr.cpu_seconds});
   if(less(c,best))best=c;
   candidateSummaries.push({...c,artifact_npz_record_only:a.npz});
  }
  ok(totalTrajectoryWall<=f.wall_seconds+1e-9,"family encloses both trajectory times");
  same(f.selected,best,"recomputed family lexicographic argmin");same(sel.selected[family.name],best,"recomputed frozen argmin");
  winners[family.name]=best;allFamilyCandidates.push(...candidates);
 }
 ok(canonicalJson(base)===originalBase,"base unchanged during arithmetic checker");same(allFamilyCandidates,sel.candidates,"all eight candidates retained in order");
 same(sel.counts,running,"complete 80-update counter chain");
 ok(Object.values(running.torch_forwards).reduce((n,v)=>n+v.calls,0)===90&&Object.values(running.torch_forwards).reduce((n,v)=>n+v.rows,0)===5850,"90/5850 recorded total Torch work");
 for(const family of frozen.families.filter(x=>x.official))same(winners[family.name],base,"official support selected exact unchanged base");
 ok(winners.same257.grid_index===1&&winners.same257.name==="same257_lr1_step10","extra support selected lr .01");
 ok(sel.candidates.find(c=>c.name==="seq_grad_new_row_lr0_step10").training_ce===base.training_ce,"same CE new-row candidate loses zero-change tie");
 const manifest=J["training_evidence/EVIDENCE_MANIFEST.json"],manifestSeen=new Set(),binaryMetadata=[];
 let manifestTextCount=0;
 for(const entry of manifest.files){
  ok(!manifestSeen.has(entry.path),"unique retained manifest path");manifestSeen.add(entry.path);
  const path="training_evidence/"+entry.path,s=raw[path];
  if(s!==undefined){const p=I.pinText(s);ok(p.bytes===entry.bytes&&p.sha256===entry.sha256,"entire manifest text binding "+entry.path);manifestTextCount++;}
  else{
   ok(/^candidates\/[a-z0-9_]+\.npz$/.test(entry.path),"only the eight unavailable NPZ excluded from current bytes");
   const c=entry.path.slice("candidates/".length,-4),a=candidateFiles.get(c);ok(!!a,"known candidate NPZ");
   same(a.npz,{bytes:entry.bytes,sha256:entry.sha256},"NPZ metadata agrees; bytes not reread");binaryMetadata.push({...entry,checked_as:"metadata only; no current binary reconstruction"});
  }
 }
 ok(binaryMetadata.length===8&&manifestTextCount===29,"29 full retained manifest texts and eight external NPZ records");
 const saved=J["SAVED_CANDIDATE_VERIFICATION.json"];
 ok(saved.completed===true&&saved.candidate_count===8&&saved.model_forwards===0&&saved.backward_calls===0&&saved.optimizer_steps===0,"earlier saved-candidate audit scope");
 for(const [i,c]of sel.candidates.entries()){
  const row=saved.candidates[i],extra={...c,archive_sha256:candidateFiles.get(c.name).npz.sha256,serialized_values_restored_exactly:true};
  same(row,extra,"earlier restoration report metadata agrees");
 }
 same(saved.same257_selected,winners.same257,"earlier selected candidate");ok(saved.same257_full_test_quality==="unmeasured"&&saved.rejected_candidate_test_quality==="unmeasured","preserve historical pre-readout scope");
 const split=J["training_evidence/SPLIT_IDENTITY.json"],selectionPin=I.pinText(raw["training_evidence/SELECTION_FROZEN.json"]);
 same(split.selection_file,{bytes:selectionPin.bytes,sha256:selectionPin.sha256},"split file binds already frozen selection");
 ok(split.sealed_new_rows===2568&&split.sealed_old_rows===1000&&split.strict_unseen_inputs_claimed===false,"fixed retrospective split scope");
 ok(split.historical_sealed_content_sha256===frozen.historical_sealed_content_sha256,"test identity");
 ok(split.original_split_record.n_train_rows===11670&&split.original_split_record.n_train_distinct_commands===10204&&split.original_split_record.n_primitive_rows_in_train===1467,"saved pretraining split counts; no pretrain rerun");
 const run=J["training_evidence/RUN_RESULT.json"],live=J["training_evidence/LIVE_PROGRESS.json"];
 const expectedRun=JSON.parse(JSON.stringify(running));expectedRun.numpy_forward_attempts["final_score/base"]={calls:1,rows:256};
 same(run.counts,expectedRun,"one attempted incomplete final base batch preserved");same(live.counts,expectedRun,"last durable progress agrees");
 ok(run.completed===false&&run.exception_type==="TimeoutError"&&run.last_phase==="final_score/base"&&run.error==="frozen computation wall signal","actual fit program remains failed on final score");
 ok(live.phase===run.last_phase&&live.wall_seconds<=run.wall_seconds_before_archive&&run.wall_seconds_before_archive<=process.wall_seconds,"progress / inner / outer elapsed order");
 ok(process.returncode===1&&process.force_stopped===false&&process.sent_graceful_budget_alarm===true,"supervisor failure preserved");
 ok(process.original_event_total_wall_seconds<=frozen.end_to_end_wall_budget_seconds&&process.wall_seconds<=process.remaining_original_wall_budget_seconds,"original full event cap and remaining cap");
 ok(process.max_rss_kib===run.max_rss_kib&&run.cpu_seconds_before_archive<=process.cpu_user_seconds+process.cpu_system_seconds,"actual CPU scope and RSS record");
 const stdout=raw["training_process/stdout.log"].trim().split("\n").map(JSON.parse);
 ok(stdout.length===5,"four families plus final record");
 for(let i=0;i<4;i++){ok(stdout[i].event==="family_frozen"&&stdout[i].family===frozen.families[i].name,"stdout family order");same(stdout[i].selected,winners[stdout[i].family],"stdout selection");}
 ok(stdout[4].event==="finished"&&stdout[4].completed===false&&stdout[4].last_phase==="final_score/base","stdout failed whole program preserved");
 const interruption=J["CPU_GRID_INTERRUPTION.json"],resource=J["RESOURCE_FAILURES.json"],parallel=J["parallel_readout/PROGRESS.json"],parallelStop=J["parallel_readout/INTERRUPTION.json"],parallelProtocol=J["parallel_readout/PROTOCOL.json"];
 for(const k of["partial_backward_calls","partial_forward_calls","partial_optimizer_steps","exact_process_cpu_seconds"])ok(interruption[k]===null,"original partial count remains unknown "+k);
 ok(interruption.completed_grid_candidates_persisted===0&&interruption.control_exit_code===130&&interruption.test_arrays_constructed_by_this_run===false,"first interrupted full-grid scope");
 same(interruption.qualified_parent_and_experience,qual,"original and reduced parent qualification match");
 ok(interruption.original_protocol_sha256===I.pinText(raw["FROZEN_CPU_PROTOCOL.json"]).sha256&&frozen.resource_amendment.original_grid_failure_record_sha256===I.pinText(raw["CPU_GRID_INTERRUPTION.json"]).sha256,"resource reduction binds original failure");
 ok(resource.colab_plan_failures.length===2,"two recorded plan refusals");
 for(const r of resource.colab_plan_failures)ok(r.training_dispatched===false&&r.existing_runtime_adopted===false&&r.ready===false&&r.blockers.includes("EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING"),"preserved refusal; no runtime adopted");
 same(parallelStop.last_durable_progress,parallel,"parallel durable record");
 ok(parallel.counts.attempts-parallel.counts.completed===1&&parallel.counts.attempt_rows-parallel.counts.completed_rows===256,"one parallel unknown in-flight batch");
 ok(parallelStop.full_process_cpu_seconds===null&&parallelStop.in_flight_call_final_status==="unknown"&&parallelStop.new_candidate_score_completed===false,"parallel interruption scope");
 ok(parallelProtocol.fit_protocol_sha256===I.pinText(raw["FROZEN_REDUCED_CPU_PROTOCOL.json"]).sha256&&parallelProtocol.fit_source_sha256===process.source_sha256&&parallelProtocol.test_scores_not_used_to_modify_fit===true,"separate readout binds immutable fitter; not same all-family gate");
 const diagnostic=J["DENORMAL_DIAGNOSTIC.json"],runtime=J["training_evidence/RUNTIME.json"];
 ok(diagnostic.backward_calls===2&&diagnostic.model_forward_calls===2&&diagnostic.forward_rows===130&&diagnostic.optimizer_steps===0&&diagnostic.test_arrays_read===false,"diagnostic remains separate from training count");
 ok(diagnostic.rows.length===2&&diagnostic.rows[0].flush_denormal===false&&diagnostic.rows[1].flush_denormal===true,"two numerical modes");
 ok(diagnostic.rows.every(r=>r.loss===base.training_ce)&&diagnostic.gradient_arrays_differ===true&&diagnostic.max_abs_gradient_difference>0,"same scalar CE does not establish equal gradients");
 ok(runtime.torch_training_flush_denormal===true&&runtime.numpy_scoring_flush_denormal===false&&runtime.cpu_threads===2&&runtime.torch==="2.9.1+cpu"&&runtime.numpy==="2.3.5","actual recorded training numerical mode");
 const rp=J["same257_readout/PROTOCOL.json"],rr=J["same257_readout/RESULT.json"],recon=J["same257_readout/RECONSTRUCTION.json"],rproc=J["same257_readout/PROCESS_RECEIPT.json"];
 ok(rp.parent_params_sha256===frozen.parent_params_sha256&&rp.child_params_sha256===winners.same257.child_params_sha256,"new readout frozen parent/child identity");
 ok(rp.patch_sha256===I.pinText(raw["same257_readout/PATCH.json"]).sha256&&rp.selection_already_frozen_sha256===selectionPin.sha256,"readout exact patch and frozen selection");
 ok(rproc.source_sha256===I.pinText(readoutSource).sha256,"readout complete actual source pin");
 ok(rp.test_content_sha256===split.historical_sealed_content_sha256&&rp.parameter_selection===false&&rp.test_score_used_for_selection===false&&rp.training_steps===0&&rp.gradient_calls===0,"readout no post-score selector or fit");
 ok(rr.completed===true&&rr.no_new_parameters_fitted===true&&rr.no_parameter_selection===true&&rr.child_params_sha256===rp.child_params_sha256&&rr.test_content_sha256===rp.test_content_sha256,"completed retained fixed child readout");
 ok(recon.parent_params_sha256===rp.parent_params_sha256&&recon.child_params_sha256===rp.child_params_sha256&&recon.base_cache_sha256===rp.base_predictions_sha256&&recon.source_files_verified===558&&recon.changed_words===257,"retained reconstruction report bindings");
 for(const k of Object.keys(recon.counts_before_forward))ok(recon.counts_before_forward[k]===0,"zero pre-forward counters");
 const ledger=raw["same257_readout/FORWARD_LEDGER.jsonl"].trim().split("\n").map(JSON.parse),batchRows=[...Array(10).fill(256),8,...Array(3).fill(256),232];
 ok(ledger.length===30&&batchRows.length===15&&batchRows.reduce((a,b)=>a+b,0)===3568,"readout complete physical batch structure");
 const counts={forward_attempts:0,forward_completed:0,rows_attempted:0,rows_completed:0,gradient_calls:0,optimizer_steps:0,base_forward_calls:0};
 let lastWall=0,lastCpu=0;
 for(const[i,event]of ledger.entries()){
  const n=batchRows[Math.floor(i/2)],kind=i%2?"complete":"begin";
  ok(event.event===kind&&event.rows===n,"ordered begin/complete batch");
  if(kind==="begin"){counts.forward_attempts++;counts.rows_attempted+=n;}else{counts.forward_completed++;counts.rows_completed+=n;}
  same(event.counts,counts,"all per-event counters independently reconstructed");
  ok(event.wall_seconds>=lastWall&&event.cpu_seconds>=lastCpu,"monotonic recorded elapsed");
  lastWall=event.wall_seconds;lastCpu=event.cpu_seconds;
 }
 same(rr.counts,counts,"15 complete calls/3568 rows no extra training/base inference");
 ok(rr.wall_seconds>=lastWall&&rproc.wall_seconds>=rr.wall_seconds&&rr.cpu_seconds>=lastCpu&&rproc.cpu_user_seconds+rproc.cpu_system_seconds>=rr.cpu_seconds,"readout accounting scope order");
 ok(rproc.returncode===0&&rproc.forced_stop===false&&rproc.graceful_budget_alarm===false&&rproc.wall_seconds<rp.wall_seconds_cap&&rproc.cpu_user_seconds+rproc.cpu_system_seconds<rp.CPU_seconds_cap,"bounded readout actual success record");
 ok(readoutSource.includes("only the frozen child may run a new forward")&&readoutSource.includes("base_pred=cache")&&readoutSource.includes("assert COUNTS['forward_completed']==15 and COUNTS['rows_completed']==3568"),"actual readout API enforcement");
 const patch=J["same257_readout/PATCH.json"],wsp=J["training_evidence/WSP_FIXED_PATCH.json"];
 const R=rationalTools(),{F,add,sub,mul,div,square,eq,le,sum,pair,value,words}=R,abs=x=>x[0]<0n?F(-x[0],x[1]):x;
 ok(wsp.base_params_sha256===rp.parent_params_sha256&&patch.parent_params_sha256===rp.parent_params_sha256&&wsp.child_params_sha256===frozen.published_wsp_child_params_sha256&&patch.child_params_sha256===rp.child_params_sha256,"paired sparse geometry model metadata");
 ok(wsp.n_changed===257&&patch.changed_words===257&&wsp.changed_tensors.length===3&&patch.tensors.length===3,"paired geometry dimensions");
 const rows=[],allW=[],allB=[];let totalWords=0;
 for(const bp of [...patch.tensors].sort((a,b)=>a.name.localeCompare(b.name))){
  const direct=wsp.changed_tensors.find(t=>t.name===bp.name);ok(!!direct,"same tensor present");
  same(bp.indices,direct.indices,"exact same support");same(bp.shape,direct.shape,"same tensor shape");ok(bp.before_hex===direct.before_hex,"same entire old coordinate bytes");
  ok(bp.dtype==="<f4"&&direct.dtype==="float32","F32 little-endian schema");
  const b=words(bp.before_hex),a=words(bp.after_hex),w=words(direct.after_hex);
  ok(b.exact.length===bp.indices.length&&a.exact.length===bp.indices.length&&w.exact.length===bp.indices.length,"all complete F32 words");
  const shapeSize=bp.shape.reduce((x,y)=>x*y,1),support=new Set(bp.indices);ok(support.size===bp.indices.length&&bp.indices.every(x=>Number.isSafeInteger(x)&&x>=0&&x<shapeSize),"unique in-range coordinates");
  const dw=[],db=[];
  for(let i=0;i<bp.indices.length;i++){
   ok(bp.before_hex.slice(i*8,i*8+8)!==bp.after_hex.slice(i*8,i*8+8)&&direct.before_hex.slice(i*8,i*8+8)!==direct.after_hex.slice(i*8,i*8+8),"both words changed");
   ok(b.vals[i]===direct.before_values[i]&&w.vals[i]===direct.after_values[i],"WSP redundant JSON values match exact encoded F32");
   dw.push(sub(w.exact[i],b.exact[i]));db.push(sub(a.exact[i],b.exact[i]));
  }
  const w2=sum(dw.map(square)),b2=sum(db.map(square)),dot=sum(dw.map((x,i)=>mul(x,db[i]))),maxW=dw.map(abs).reduce((a,b)=>le(a,b)?b:a,F(0)),maxB=db.map(abs).reduce((a,b)=>le(a,b)?b:a,F(0));
  const rec={tensor:bp.name,coordinates:bp.indices.length,wsp_squared_l2_exact:pair(w2),bp_squared_l2_exact:pair(b2),dot_exact:pair(dot),wsp_max_abs_exact:pair(maxW),bp_max_abs_exact:pair(maxB),wsp_l2_approx:Math.sqrt(value(w2)),bp_l2_approx:Math.sqrt(value(b2))};
  rows.push(rec);allW.push(...dw);allB.push(...db);totalWords+=bp.indices.length;
  const savedRow=J["EDIT_GEOMETRY.json"].per_tensor.find(t=>t.tensor===bp.name);
  ok(savedRow.coordinates===rec.coordinates,"saved tensor geometry dimensions");
  near(rec.wsp_l2_approx,savedRow.published_direct_l2,"saved WSP l2");near(rec.bp_l2_approx,savedRow.bp_same257_l2,"saved BP l2");
  near(value(maxW),savedRow.published_direct_max_abs,"saved WSP max");near(value(maxB),savedRow.bp_same257_max_abs,"saved BP max");
 }
 ok(totalWords===257,"257 independently decoded paired coordinates");
 const w2=sum(allW.map(square)),b2=sum(allB.map(square)),dot=sum(allW.map((v,i)=>mul(v,allB[i]))),ratio=Math.sqrt(value(div(w2,b2))),cosine=value(dot)/Math.sqrt(value(mul(w2,b2)));
 ok(dot[0]<0n,"exact total edit inner product negative");
 ok(!le(w2,mul(F(10000),b2)),"exact norm ratio strictly exceeds 100");
 const savedGeo=J["EDIT_GEOMETRY.json"];
 near(Math.sqrt(value(w2)),savedGeo.direct_l2,"saved total direct norm");near(Math.sqrt(value(b2)),savedGeo.bp_l2,"saved total BP norm");near(cosine,savedGeo.delta_cosine,"saved total cosine");
 ok(savedGeo.matched_edit_magnitude===false&&savedGeo.same_coordinate_set===true&&savedGeo.model_forwards===0&&savedGeo.gradient_calls===0,"geometry scope");
 const geometry={coordinates:totalWords,tensors:rows,wsp_squared_l2_exact:pair(w2),bp_squared_l2_exact:pair(b2),dot_exact:pair(dot),cosine_approx:cosine,norm_ratio_approx:ratio,exact_negative_dot:true,exact_norm_ratio_gt_100:true};
 const final=J["FINAL_COMPARISON.json"];
 same(final.training_process_counts,run.counts,"final retained counts");
 same(final.training_process_receipt,process,"final process receipt");
 same(final.same257_live_readout,rr,"whole later readout embedded into final report");
 same(final.official_selected_procedures,saved.official_selected_procedures,"selected base-cache reuse reports match");
 same(final.parallel_inference_last_durable_counts,parallel.counts,"final parallel partial counts");
 same(final.model_identity,{direct:frozen.published_wsp_child_params_sha256,parent:rp.parent_params_sha256,same257:rp.child_params_sha256},"final model identities");
 ok(final.known_completed_training_updates===80&&final.known_completed_training_backwards===80&&final.training_candidates_completed===8,"final actual completed lower bound");
 for(const k of["all_training_methods_impossible_claimed","equal_information_or_edit_norm_comparison_claimed","full_official_grid_reproduced","original_CLI_reproduced","strict_unseen_test_inputs_claimed","test_labels_used_for_fit_or_selection"])ok(final[k]===false,"final scope "+k);
 for(const name of frozen.families.filter(x=>x.official).map(x=>x.name)){
  const r=final.official_selected_procedures[name];same(r.selected,winners[name],"base winner exact identity");
  ok(r.new_full_test_model_forward_claimed===false&&r.reused_prior_exact_model_and_test_identity===true,"no three new full base reruns");
  same(r.readout,recon.base_reference,"same-model cached base score");
 }
 const q=rr.readout,d=final.published_direct_wsp_readout;
 ok(q.new.n===2568&&q.old.n===1000&&q.new.em_child===0&&q.new.fixed===0&&q.new.broken===0,"same257 new exact-match remains zero");
 near(q.old.em_child,996/1000,"same257 old 996/1000");ok(q.old.fixed===0&&q.old.broken===0,"same257 old unchanged");
 near(d.new.em_child,2563/2568,"reported prior WSP new 2563/2568");near(d.old.em_child,996/1000,"reported prior WSP old 996/1000");
 ok(d.new.fixed===2563&&d.new.broken===0&&d.new.n===2568,"prior WSP fixed count");
 near(d.gain_points,100*2563/2568,"prior WSP gain arithmetic");
 for(const [name,r]of Object.entries(d.new_by_construction)){near(r.delta,(r.fixed-r.broken)/r.n,"prior WSP subgroup count arithmetic "+name);near(r.em_child-r.em_base,r.delta,"prior subgroup EM delta "+name);}
 for(const [name,r]of Object.entries(q.new_by_construction))ok(r.fixed===0&&r.broken===0&&r.delta===0&&r.em_child===0,"same257 subgroup exact matches "+name);
 ok(q.new.token_acc_child<q.new.token_acc_base,"retained token metric also declined");
 return{
  schema:"r24-scan-training-saved-evidence-check-v1",checks,passed:true,input_paths:SCAN_INPUTS.length,input_bytes:SCAN_INPUTS.reduce((n,r)=>n+r.bytes,0),new_research_record_paths:51,
  source_metadata_rows_compared:558,manifest_texts_full_hash_checked:manifestTextCount,unretrieved_candidate_binaries:binaryMetadata,
  embedded_protocol_and_wsp_objects_equal_saved:true,standalone_body_equal:true,
  frozen_selection_recomputed:winners,candidate_records:candidateSummaries,trajectory_counter_chain:trajectoryRows,
  completed_recorded_updates:80,completed_recorded_backwards:80,recorded_torch_calls:90,recorded_torch_rows:5850,
  whole_training_program_completed:false,incomplete_final_base_attempts:1,incomplete_final_base_rows:256,
  previous_partial_training_counts:"unknown",parallel_final_inflight:"unknown",retained_readout_counts:counts,
  training_cpu_outer_seconds:process.cpu_user_seconds+process.cpu_system_seconds,training_wall_outer_seconds:process.wall_seconds,readout_cpu_outer_seconds:rproc.cpu_user_seconds+rproc.cpu_system_seconds,readout_wall_outer_seconds:rproc.wall_seconds,
  geometry,reported_scores:{same257_new:[0,2568],same257_old:[996,1000],prior_wsp_new:[2563,2568],prior_wsp_old:[996,1000]},
  no_new_python_or_model_execution:true,no_current_npz_restore_or_prediction_recompute:true,
  limitations:["Frozen retrospective SCAN archive, not Hepta NDU or multimodal training.","Same support is not equal norm or equal information; exact norm ratio exceeds100 and dot is negative.","Official SCAN rel-Frob limit is lifted; seqops-specific checkpoint norm scaling is not a missing SCAN step.","Full source manifest equality is metadata verification, not558 newly audited source files.","Earlier NPZ restoration and prediction results are retained evidence, not recomputed binaries or inference.","Seven unselected candidates still lack complete test readout; full dev-selected grid and rule-augmented supervision remain open.","Original interrupted partial work remains unknown; completed80 does not mean total campaign80.","Construction subgroup masks overlap and are not summed as a partition.","Protocol WSP raw hash differs from sorted saved JSON; the exact frozen driver contains an object identical to the saved patch. Original input raw serialization is not newly retrieved."]
 };
}
