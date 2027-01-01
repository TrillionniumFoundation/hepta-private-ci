"use strict";
/* One finite V8 Householder construction on the already frozen joint76 data.
   No reference values enter construct(). No model/NPZ/old solver is invoked. */
function runFixedJoint76V8(inputRaw, referenceHex) {
  const utf8=function utf8(s){return new Uint8Array((encodeURIComponent(s).match(/%[0-9A-F]{2}|[^%]/g)||[]).map(x=>x[0]==="%"?parseInt(x.slice(1),16):x.charCodeAt(0)));};
  const digest=function sha256(bytes){const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2],H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19],n=bytes.length,p=new Uint8Array(Math.ceil((n+9)/64)*64);p.set(bytes);p[n]=128;const bits=n*8;for(let j=0;j<8;j++)p[p.length-1-j]=Math.floor(bits/2**(8*j))&255;const rr=(x,k)=>(x>>>k)|(x<<(32-k));for(let off=0;off<p.length;off+=64){const w=new Uint32Array(64);for(let j=0;j<16;j++)w[j]=((p[off+j*4]<<24)|(p[off+j*4+1]<<16)|(p[off+j*4+2]<<8)|p[off+j*4+3])>>>0;for(let j=16;j<64;j++){const x=w[j-15],y=w[j-2];w[j]=(w[j-16]+(rr(x,7)^rr(x,18)^(x>>>3))+w[j-7]+(rr(y,17)^rr(y,19)^(y>>>10)))>>>0;}let[a,b,c,d,e,f,g,h]=H;for(let j=0;j<64;j++){const t1=(h+(rr(e,6)^rr(e,11)^rr(e,25))+((e&f)^(~e&g))+K[j]+w[j])>>>0,t2=((rr(a,2)^rr(a,13)^rr(a,22))+((a&b)^(a&c)^(b&c)))>>>0;h=g;g=f;f=e;e=(d+t1)>>>0;d=c;c=b;b=a;a=(t1+t2)>>>0;}for(const[j,x]of [a,b,c,d,e,f,g,h].entries())H[j]=(H[j]+x)>>>0;}return H.map(x=>x.toString(16).padStart(8,"0")).join("");};
  const decode64=function b64bytes(s){const a="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/",out=[];let v=0,n=0;for(const c of s){if(c==="=")break;const k=a.indexOf(c);if(k<0)continue;v=(v<<6)|k;n+=6;if(n>=8){n-=8;out.push((v>>n)&255);}}return new Uint8Array(out);};
  const MAX_OPS=4000000, M=128, N=76, P=3;
  const C={arithmetic_attempted:0,arithmetic_returned:0,arithmetic_validated:0,
    add:0,subtract:0,multiply:0,divide:0,sqrt:0,
    qr_attempted:0,qr_returned:0,qr_validated:0,householder_steps:0,
    triangular_attempted:0,triangular_returned:0,triangular_validated:0,
    q_action_attempted:0,q_action_returned:0,q_action_validated:0,
    feature_parent_f32_decoded:0,target_f64_decoded:0,
    f32_cast_attempted_words:0,f32_cast_returned_words:0,f32_cast_validated_words:0,
    residual_attempted:0,residual_returned:0,residual_validated:0,reference_bytes_compared:0};
  const report={schema:"pft.joint76.v8-householder-observation.v1",status:"started",
    counts:C,errors:[],model_calls:0,checkpoint_reads:0,npz_decodes:0,old_solver_calls:0,
    scipy_calls:0,automatic_retry:false,candidate_installed:false,
    source_preparation_and_publication_cost_excluded:true,
    cpu_seconds:null,peak_rss_bytes:null,whole_process_cost_available:false};
  const begin=Date.now();
  function need(x,msg){if(!x)throw new Error(msg);}
  function calc(kind,a,b){
    C.arithmetic_attempted++; need(C.arithmetic_attempted<=MAX_OPS,"ARITHMETIC_CAP");
    let x;
    if(kind==="add")x=a+b;
    else if(kind==="subtract")x=a-b;
    else if(kind==="multiply")x=a*b;
    else if(kind==="divide")x=a/b;
    else {need(kind==="sqrt","ARITHMETIC_KIND");x=Math.sqrt(a);}
    C[kind]++;C.arithmetic_returned++;
    need(Number.isFinite(x),"NONFINITE_"+kind);C.arithmetic_validated++;
    return x;
  }
  const add=(a,b)=>calc("add",a,b), sub=(a,b)=>calc("subtract",a,b),
        mul=(a,b)=>calc("multiply",a,b),div=(a,b)=>calc("divide",a,b),
        sqrt=a=>calc("sqrt",a,0);
  function toHex(bytes){let s="";for(const b of bytes)s+=b.toString(16).padStart(2,"0");return s;}
  function fromHex(s){
    need(typeof s==="string"&&s.length===3072&&/^[0-9a-f]+$/.test(s),"REFERENCE_HEX");
    const b=new Uint8Array(1536);for(let i=0;i<b.length;i++)b[i]=parseInt(s.slice(2*i,2*i+2),16);return b;
  }
  function pin(b,size,hash,label){need(b.length===size&&digest(b)===hash,label+"_PIN");}
  function target(token){
    need(typeof token==="string","TARGET_STRING");
    const z=/^(-?)0x1\.([0-9a-f]{13})p([+-][0-9]+)$/.exec(token);
    need(z!==null,"FIXED_NORMAL_F64_HEX");
    const e=Number(z[3]);need(Number.isInteger(e)&&e>=-1022&&e<=1023,"TARGET_EXPONENT");
    const bits=(z[1]?1n<<63n:0n)|(BigInt(e+1023)<<52n)|BigInt("0x"+z[2]);
    const buffer=new ArrayBuffer(8),v=new DataView(buffer);
    v.setBigUint64(0,bits,true);const x=v.getFloat64(0,true);
    need(Number.isFinite(x),"TARGET_FINITE");C.target_f64_decoded++;return x;
  }
  function construct(raw){
    need(typeof raw==="string"&&raw.length===86463,"INPUT_EXTENT");
    pin(utf8(raw),86463,"1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316","INPUT");
    const obj=JSON.parse(raw);
    need(JSON.stringify(obj.head_row_ids)==="[0,2502,4797]","ROW_ORDER");
    const capsule=decode64(obj.capsule.data_base64);
    pin(capsule,42008,"77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8","CAPSULE");
    const specs=[
      ["teacher",0,6144,12,"5c4183279a4df4f13f449d1e202399f5cbff43d64f18139329504d93ebacb4b0"],
      ["protect",6144,16384,32,"669d88a76032fd23471b7ea5ed0054ca3cb741ec128b9808a25c91acb9916f5b"],
      ["parent",22528,1536,3,"c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab"],
      ["new32",25624,16384,32,"24f1ffcdce6daf99d3c94b57573291faffe6754e0b139f2f74e17e0838ed85a9"]];
    const arrays={};
    for(const[name,offset,size,rows,hash]of specs){
      const b=capsule.slice(offset,offset+size);pin(b,size,hash,name);
      const a=new Float64Array(rows*M),v=new DataView(b.buffer,b.byteOffset,b.byteLength);
      for(let i=0;i<a.length;i++){const x=v.getFloat32(4*i,true);need(Number.isFinite(x),"F32_INPUT_FINITE");a[i]=x;C.feature_parent_f32_decoded++;}
      arrays[name]=a;
    }
    need(Array.isArray(obj.wanted_delta_f64)&&obj.wanted_delta_f64.length===12&&
      obj.wanted_delta_f64.every(a=>Array.isArray(a)&&a.length===3),"TARGET_SHAPE");
    const x=new Float64Array(M*N),b=new Float64Array(P*N),permutation=Array.from({length:N},(_,i)=>i);
    const order=[...Array.from({length:32},(_,i)=>["protect",i]),
                 ...Array.from({length:12},(_,i)=>["teacher",i]),
                 ...Array.from({length:32},(_,i)=>["new32",i])];
    for(let j=0;j<N;j++)for(let i=0;i<M;i++)x[i*N+j]=arrays[order[j][0]][order[j][1]*M+i];
    for(let i=0;i<12;i++)for(let p=0;p<P;p++)b[p*N+32+i]=target(obj.wanted_delta_f64[i][p]);
    const r=x.slice(),reflectors=[];
    C.qr_attempted++;
    for(let k=0;k<N;k++){
      let best=-1,pivot=k;
      for(let j=k;j<N;j++){
        let norm2=0;for(let i=k;i<M;i++)norm2=add(norm2,mul(r[i*N+j],r[i*N+j]));
        if(norm2>best){best=norm2;pivot=j;}
      }
      need(best>0,"NUMERIC_ZERO_PIVOT");
      if(pivot!==k){
        for(let i=0;i<M;i++){const t=r[i*N+k];r[i*N+k]=r[i*N+pivot];r[i*N+pivot]=t;}
        const t=permutation[k];permutation[k]=permutation[pivot];permutation[pivot]=t;
      }
      const length=sqrt(best),alpha=r[k*N+k],beta=alpha>=0?-length:length;
      const v0=sub(alpha,beta),tau=div(sub(beta,alpha),beta),v=new Float64Array(M-k);
      need(v0!==0&&tau>0,"HOUSEHOLDER_DOMAIN");v[0]=1;
      for(let i=k+1;i<M;i++)v[i-k]=div(r[i*N+k],v0);
      for(let j=k+1;j<N;j++){
        let dot=r[k*N+j];for(let i=k+1;i<M;i++)dot=add(dot,mul(v[i-k],r[i*N+j]));
        const scale=mul(tau,dot);r[k*N+j]=sub(r[k*N+j],scale);
        for(let i=k+1;i<M;i++)r[i*N+j]=sub(r[i*N+j],mul(v[i-k],scale));
      }
      r[k*N+k]=beta;for(let i=k+1;i<M;i++)r[i*N+k]=0;
      reflectors.push({k,v,tau});C.householder_steps++;
    }
    C.qr_returned++;
    need(new Set(permutation).size===N&&reflectors.length===N,"QR_STRUCTURE");
    C.qr_validated++;
    C.triangular_attempted++;
    const y=new Float64Array(M*P);
    for(let p=0;p<P;p++)for(let i=0;i<N;i++){
      let rhs=b[p*N+permutation[i]];
      for(let j=0;j<i;j++)rhs=sub(rhs,mul(r[j*N+i],y[j*P+p]));
      need(r[i*N+i]!==0,"TRIANGULAR_DIAGONAL");y[i*P+p]=div(rhs,r[i*N+i]);
    }
    C.triangular_returned++;need(y.every(Number.isFinite),"TRIANGULAR_FINITE");C.triangular_validated++;
    C.q_action_attempted++;
    for(let k=N-1;k>=0;k--){
      const{v,tau}=reflectors[k];
      for(let p=0;p<P;p++){
        let dot=y[k*P+p];for(let i=k+1;i<M;i++)dot=add(dot,mul(v[i-k],y[i*P+p]));
        const scale=mul(tau,dot);y[k*P+p]=sub(y[k*P+p],scale);
        for(let i=k+1;i<M;i++)y[i*P+p]=sub(y[i*P+p],mul(v[i-k],scale));
      }
    }
    C.q_action_returned++;need(y.every(Number.isFinite),"Q_ACTION_FINITE");C.q_action_validated++;
    const delta=new Float64Array(P*M),absolute=new Float64Array(P*M);
    const raw32=new Uint8Array(1536),raw64=new Uint8Array(3072);
    const d32=new DataView(raw32.buffer),d64=new DataView(raw64.buffer);
    let energy=0;
    for(let p=0;p<P;p++)for(let i=0;i<M;i++){
      const j=p*M+i;delta[j]=y[i*P+p];absolute[j]=add(arrays.parent[j],delta[j]);
      energy=add(energy,mul(delta[j],delta[j]));
      d64.setFloat64(8*j,absolute[j],true);
      C.f32_cast_attempted_words++;d32.setFloat32(4*j,absolute[j],true);C.f32_cast_returned_words++;
      need(Number.isFinite(d32.getFloat32(4*j,true)),"F32_CANDIDATE_FINITE");C.f32_cast_validated_words++;
    }
    energy=div(energy,2);
    C.residual_attempted++;
    const residuals=[];let maxResidual=0;
    for(let p=0;p<P;p++)for(let j=0;j<N;j++){
      let dot=0;for(let i=0;i<M;i++)dot=add(dot,mul(delta[p*M+i],x[i*N+j]));
      const e=sub(dot,b[p*N+j]);residuals.push(e);maxResidual=Math.max(maxResidual,Math.abs(e));
    }
    C.residual_returned++;need(residuals.length===228&&residuals.every(Number.isFinite),"RESIDUAL_FINITE");C.residual_validated++;
    const diagonals=Array.from({length:N},(_,i)=>Math.abs(r[i*N+i]));
    return {raw32,raw64,permutation,residuals,maxResidual,energy,diagonals};
  }
  try{
    // Reference admission precedes construction, but bytes never enter construct().
    const reference=fromHex(referenceHex);
    pin(reference,1536,"3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7","REFERENCE");
    const answer=construct(inputRaw);
    const differences=[];
    for(let i=0;i<384;i++){
      let different=false;for(let j=0;j<4;j++){C.reference_bytes_compared++;if(answer.raw32[4*i+j]!==reference[4*i+j])different=true;}
      if(different)differences.push(i);
    }
    const equal=differences.length===0;
    report.status=equal?"completed_equal_reference":"completed_different_reference";
    report.observations={identical_to_exact_rne_reference:equal,different_word_count:differences.length,
      different_word_indices:differences,pivot_order:answer.permutation,
      floating_residuals_row_major:answer.residuals,floating_residual_max_abs:answer.maxResidual,
      floating_half_energy:answer.energy,absolute_triangular_diagonals:answer.diagonals,
      diagonal_ratio_is_not_condition_number:div(Math.max(...answer.diagonals),Math.min(...answer.diagonals)),
      stored_contract_reuse_by_byte_identity:equal,native_validation:false,
      fresh_holdout:false,mathematical_new_exact_solve:false};
    report.artifacts={
      "HOUSEHOLDER_ROWS_F32_LE.private.bin":{bytes:1536,sha256:digest(answer.raw32),hex:toHex(answer.raw32)},
      "HOUSEHOLDER_ROWS_F64_LE.private.bin":{bytes:3072,sha256:digest(answer.raw64),hex:toHex(answer.raw64)}};
  }catch(e){report.status="failed";report.errors.push({type:e.name,message:String(e.message)});}
  report.observed_entry_elapsed_ms=Date.now()-begin;
  report.elapsed_scope="Date.now wall difference inside this single V8 entry; no process CPU/RSS, no strict monotonic clock, serialization and tool overhead excluded";
  report.operation_cap=MAX_OPS;
  report.count_scope="Explicit binary64 scalar arithmetic only; excludes control, indexing, memory, hashes, encoding, integer/BigInt parsing and builtin internals";
  return report;
}
