"use strict";
// Input is a canonical word packet extracted by an independently bounded, pinned reader.
const SEVEN_COLUMN_NAMES=Object.freeze(["initial_baseline","mean600","full_root600","raw_selected600","cv_n1_600","cv_n2_600","same_mu600"]);
function sevenWordInteger(word,w){
  w.tick("word_decodes");w.need(typeof word==="string"&&/^[0-9a-f]{16}$/.test(word),"canonical_f64_word");
  const b=BigInt("0x"+word),e=Number((b>>52n)&2047n),f=b&((1n<<52n)-1n);
  w.tick("integer_ops",6);w.need(e!==2047,"nonfinite_input_word");
  const n=e===0?f:((1n<<52n)+f)<<BigInt(e-1);
  return w.ck((b>>63n)===0n?n:-n,2098);
}
function admitSevenCatalog(payloadText,expected,w){
  w.need(typeof payloadText==="string"&&expected&&["synthetic_qualification","saved_catalog_actual"].includes(expected.mode),"input_mode");
  w.need(payloadText.length<=2097152,"payload_text_cap");
  const planText=JSON.stringify(expected);w.need(planText.length<=65536,"expected_plan_cap");
  const bytes=utf8(payloadText);w.tick("input_bytes",bytes.length+utf8(planText).length);
  w.need(typeof expected.payload_sha256==="string"&&/^[0-9a-f]{64}$/.test(expected.payload_sha256)&&sha256(bytes)===expected.payload_sha256,"payload_sha256");
  const p=JSON.parse(payloadText);
  function keys(o,names){w.need(o&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).sort().join("|")===names.slice().sort().join("|"),"closed_packet_keys");}
  keys(p,["schema","source","columns"]);w.need(p.schema==="hepta.seven-fixed-columns.word-packet.v1","packet_schema");
  w.need(JSON.stringify(p.source)===JSON.stringify(expected.source),"source_identity");
  w.need(p.source.mode===expected.mode,"source_mode");
  if(expected.mode==="saved_catalog_actual"){
    w.need(p.source.evaluation_layer==="continuous_F64_soft_law_saved_tables"&&p.source.dispatcher===null,"saved_layer_only");
    w.need(p.source.eta===5&&p.source.epsilon_numerator===1&&p.source.epsilon_denominator===512
      &&JSON.stringify(p.source.metric_order)===JSON.stringify(["M","negative_quality","pixel","saved_normalized_MAC"]),"fixed_metric_design");
    for(const k of ["epoch_sha256","producer_source_sha256","producer_result_sha256","producer_manifest_sha256"])
      w.need(typeof p.source[k]==="string"&&/^[0-9a-f]{64}$/.test(p.source[k]),"source_pin");
    const h=p.source.original_H;w.need(h&&h.exit_code===0&&h.complete===true&&h.durable===true&&h.terminal_confirmed===true
      &&typeof h.job_id==="string"&&h.job_id.length>0&&h.job_id.length<=100
      &&typeof h.request_digest==="string"&&/^[0-9a-f]{64}$/.test(h.request_digest)
      &&Number.isSafeInteger(h.stdout_bytes)&&h.stdout_bytes>=0&&Number.isSafeInteger(h.stderr_bytes)&&h.stderr_bytes>=0,"closed_original_H");
    w.need(p.source.parameter_bytes_unchanged===true&&p.source.source_bytes_unchanged===true&&p.source.input_bytes_unchanged===true,"closed_source_epoch");
  }
  const P=1078,C=512;
  w.need(Array.isArray(expected.P_ids)&&expected.P_ids.length===P&&new Set(expected.P_ids).size===P
    &&expected.P_ids.every(x=>Number.isSafeInteger(x)&&x>=0&&x<1797),"expected_P_ids");
  w.need(Array.isArray(expected.C_ids)&&expected.C_ids.length===C&&new Set(expected.C_ids).size===C
    &&expected.C_ids.every(x=>Number.isSafeInteger(x)&&x>=0&&x<1797),"expected_C_ids");
  if(expected.mode==="saved_catalog_actual")w.need(expected.C_ids.every((v,i)=>v===expected.P_ids[i])&&expected.P_ids[0]===1059&&expected.P_ids[1]===205,"original_frozen_training_ID_prefix");
  const lookup=new Map(expected.P_ids.map((x,i)=>[x,i])),ci=expected.C_ids.map(x=>{w.need(lookup.has(x),"C_membership");return lookup.get(x);});
  w.tick("id_fields",P+C);
  w.need(Array.isArray(p.columns)&&p.columns.length===7&&Array.isArray(expected.columns)&&expected.columns.length===7,"seven_columns");
  const decoded=[],normResidual=[];
  for(let a=0;a<7;a++){
    const col=p.columns[a],ex=expected.columns[a];
    keys(col,["name","provenance","P","C"]);
    w.need(col.name===SEVEN_COLUMN_NAMES[a]&&ex.name===col.name,"column_order");
    w.need(JSON.stringify(col.provenance)===JSON.stringify(ex.provenance),"column_source_identity");
    if(expected.mode==="saved_catalog_actual"){
      for(const domain of ["P_npz","C_npz"]){const q=col.provenance[domain];w.need(q&&Number.isSafeInteger(q.bytes)&&q.bytes>0&&q.bytes<=2097152
        &&typeof q.sha256==="string"&&/^[0-9a-f]{64}$/.test(q.sha256),"original_archive_pin");}
      const par=col.provenance.parameter_identity,buf=col.provenance.buffers;
      w.need(par&&typeof par==="object"&&!Array.isArray(par)&&Object.keys(par).length===18
        &&Object.values(par).every(v=>typeof v==="string"&&/^[0-9a-f]{64}$/.test(v)),"eighteen_original_parameter_pins");
      w.need(buf&&typeof buf==="object"&&!Array.isArray(buf)&&Object.keys(buf).length===3
        &&Object.values(buf).every(v=>v&&Number.isSafeInteger(v.bytes)&&v.bytes>0&&v.bytes<=2097152
          &&typeof v.sha256==="string"&&/^[0-9a-f]{64}$/.test(v.sha256)),"three_original_buffer_pins");
      if(a>0)w.need(JSON.stringify(buf)===JSON.stringify(p.columns[0].provenance.buffers),"same_coordinate_cost_buffers");
    }
    for(const domain of ["P","C"]){
      const t=col[domain],N=domain==="P"?P:C,ids=domain==="P"?expected.P_ids:expected.C_ids;
      keys(t,["id","metrics_words","raw_MAC_words"]);
      w.need(Array.isArray(t.id)&&t.id.length===N&&Array.isArray(t.metrics_words)&&t.metrics_words.length===4*N
        &&Array.isArray(t.raw_MAC_words)&&t.raw_MAC_words.length===N,"table_shapes");
      for(let i=0;i<N;i++){w.tick("id_fields");w.need(t.id[i]===ids[i],"actual_ID_order");}
      for(const word of [...t.metrics_words,...t.raw_MAC_words]){
        w.tick("word_fields");w.need(typeof word==="string"&&/^[0-9a-f]{16}$/.test(word),"canonical_table_word");
      }
    }
    const values=[],raw=[];let maxAbs=0n,maxIndex=0,signedAtMax=0n;
    for(let i=0;i<P;i++){
      const v=col.P.metrics_words.slice(4*i,4*i+4).map(word=>sevenWordInteger(word,w));
      const c=sevenWordInteger(col.P.raw_MAC_words[i],w);
      w.need(v[0]>0n&&v[1]<=0n&&v[2]>=0n&&v[3]>=0n&&v[3]<=(1n<<1074n)&&c>=0n&&c<=w.mul(18000n,1n<<1074n),"saved_metric_domain");
      values.push(v);raw.push(c);
      const residual=w.sub(c,w.mul(18000n,v[3])),abs=residual<0n?w.neg(residual):residual;
      if(w.cmp(abs,maxAbs)>0){maxAbs=abs;maxIndex=i;signedAtMax=residual;}
    }
    for(let k=0;k<C;k++){
      const i=ci[k];w.need(col.C.raw_MAC_words[k]===col.P.raw_MAC_words[i],"C_raw_byte_copy");
      for(let j=0;j<4;j++)w.need(col.C.metrics_words[4*k+j]===col.P.metrics_words[4*i+j],"C_metric_byte_copy");
    }
    decoded.push({values,raw});normResidual.push({column:col.name,P_index:maxIndex,id:expected.P_ids[maxIndex],
      raw_div_18000_minus_saved_normalized:w.fraction(signedAtMax,w.mul(18000n,1n<<1074n)),
      max_absolute:w.fraction(maxAbs,w.mul(18000n,1n<<1074n))});
  }
  const cost=decoded.map(t=>t.values.reduce((s,row)=>w.add(s,row[0]),0n));
  const A=Array.from({length:4*C},()=>Array(6).fill(0n)),rawRows=Array.from({length:C},()=>Array(6).fill(0n));
  const moments=Array.from({length:C},()=>Array(7).fill(0n));
  for(let a=0;a<7;a++){
    const allM=ci.map(i=>decoded[a].values[i][0]),sumM=allM.reduce(w.add,0n);
    for(let k=0;k<C;k++)moments[k][a]=w.add(w.mul(511n,sumM),w.mul(512n,allM[k]));
    if(a===0)continue;
    for(let j=0;j<4;j++){
      const d=ci.map(i=>w.sub(decoded[a].values[i][j],decoded[0].values[i][j])),sum=d.reduce(w.add,0n);
      for(let k=0;k<C;k++)A[j*C+k][a-1]=w.add(w.mul(511n,sum),w.mul(512n,d[k]));
    }
    const r=ci.map(i=>w.sub(decoded[a].raw[i],decoded[0].raw[i])),sumR=r.reduce(w.add,0n);
    for(let k=0;k<C;k++)rawRows[k][a-1]=w.add(w.mul(511n,sumR),w.mul(512n,r[k]));
  }
  const b=Array(4*C+7).fill(0n);
  for(let j=0;j<6;j++)A.push(Array.from({length:6},(_,k)=>k===j?-1n:0n));
  A.push(Array(6).fill(1n));b[b.length-1]=1n;
  const problem={scope:"saved_float64_catalog",population:P,contexts:C,unit_exponent:1074,C:cost,A,b,raw:rawRows,moments};
  checkSevenProblem(problem,w);
  return {problem,admission:{mode:expected.mode,payload_sha256:expected.payload_sha256,source:p.source,columns:p.columns.map(v=>({name:v.name,provenance:v.provenance})),
    P_ids:expected.P_ids.slice(),C_ids:expected.C_ids.slice(),C_to_P:ci,normalization_residuals:normResidual,
    optimized_constraints:"2048 original saved F64 metric rows; raw MAC separately checked",
    source_admission:"packet byte-equal to separately pinned Root plan; no original NPZ or producer RESULT reread in this JS kernel",
    actual_dispatcher:null,physical_mixture_certified:false,new_model:0,new_AD:0,new_exp:0,new_log:0}};
}
