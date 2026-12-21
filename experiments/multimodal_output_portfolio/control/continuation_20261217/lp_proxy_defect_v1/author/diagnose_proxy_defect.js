function diagnoseProxyDefect(bundle) {
  "use strict";
  const started = Date.now();
  const CAPS = {
    wall_ms: 20000, checks: 2000000, report_file_bytes: 2097152,
    total_input_bytes: 8388608, source_bytes: 65536, spec_bytes: 65536,
    rational_products: 84672, integer_products: 3000000, gcd_steps: 100000000,
    input_integer_bits: 8192, result_integer_bits: 65536, intermediate_integer_bits: 131072
  };
  const LAWS = ["continuous_q", "fine64_q", "legacy_hamilton16"];
  const LABELS = ["lambda_1", "lambda_1_2", "lambda_1_4"];
  const STEPS = [["1","1"],["1","2"],["1","4"]];
  const ROLES = ["result","manifest","rational","model","structure"];
  const REPORT_NAMES = {result:"RESULT.json", manifest:"MANIFEST.json",
    rational:"RATIONAL_AND_QUALITY.json", model:"REPRESENTED_MODEL.json",
    structure:"STRUCTURE_AND_DECISION.json"};
  const work = {
    checks:0, input_texts:0, input_bytes:0, archive_records:0, quality_values:0,
    probability_law_positions:0, present_probability_laws:0, coordinates:0,
    available_coordinates:0, prediction_products:0, leaf_products:0,
    TV_bound_products:0, rational_products:0, integer_products:0, gcd_steps:0,
    rational_additions:0, rational_comparisons:0, rational_normalizations:0,
    aggregate_memberships:0, aggregate_groups:0
  };
  let progress = {stage:"input"};
  let spec = null;
  const inputPins = {};
  function tick() {
    if (Date.now()-started > CAPS.wall_ms) throw new Error("fixed wall limit");
    if (work.checks > CAPS.checks || work.integer_products > CAPS.integer_products
      || work.gcd_steps > CAPS.gcd_steps) throw new Error("fixed exact arithmetic cap");
  }
  function need(ok, why) {
    work.checks++;
    if (!ok) throw new Error(why);
    tick();
  }
  function equal(a,b) { return canonical(a) === canonical(b); }
  function canonical(x) {
    if (x === null || typeof x === "string" || typeof x === "boolean") return JSON.stringify(x);
    if (typeof x === "number") {
      if (!Number.isFinite(x)) throw new Error("nonfinite metadata number");
      return JSON.stringify(x);
    }
    if (Array.isArray(x)) return "["+x.map(canonical).join(",")+"]";
    if (typeof x === "object" && Object.getPrototypeOf(x) === Object.prototype) {
      return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canonical(x[k])).join(",")+"}";
    }
    throw new Error("unsupported canonical value");
  }
  function bits(x) { return (x < 0n ? -x : x).toString(2).length; }
  function integerProduct(a,b) {
    work.integer_products++;
    need(bits(a)+bits(b) <= CAPS.intermediate_integer_bits+1, "bounded integer product operands");
    const x=a*b;
    need(bits(x) <= CAPS.intermediate_integer_bits, "bounded integer product");
    return x;
  }
  function gcd(a,b) {
    if(a<0n)a=-a;
    if(b<0n)b=-b;
    while(b!==0n) {
      const t=a%b; a=b; b=t;
      work.gcd_steps++;
      if((work.gcd_steps & 1023)===0)tick();
    }
    return a;
  }
  const Z={n:0n,d:1n}, O={n:1n,d:1n};
  function R(n,d) {
    work.rational_normalizations++;
    need(d!==0n, "nonzero denominator");
    if(d<0n){n=-n;d=-d;}
    if(n===0n)return Z;
    const g=gcd(n,d); n/=g;d/=g;
    need(bits(n)<=CAPS.result_integer_bits && bits(d)<=CAPS.result_integer_bits,
      "bounded reduced rational");
    return {n,d};
  }
  function pair(x) { return [x.n.toString(),x.d.toString()]; }
  function parseRat(x) {
    need(Array.isArray(x)&&x.length===2&&x.every(v=>typeof v==="string"&&v.length>0&&v.length<=2500),
      "bounded rational pair text");
    need(/^-?(0|[1-9][0-9]*)$/.test(x[0])&&/^[1-9][0-9]*$/.test(x[1]),
      "integer rational grammar");
    const n=BigInt(x[0]),d=BigInt(x[1]);
    need(n.toString()===x[0]&&d.toString()===x[1]
      &&bits(n)<=CAPS.input_integer_bits&&bits(d)<=CAPS.input_integer_bits,
      "canonical bounded input integers");
    const r=R(n,d);
    need(equal(pair(r),x),"input rational already reduced");
    return r;
  }
  function add(a,b) {
    work.rational_additions++;
    if(a.n===0n)return b;
    if(b.n===0n)return a;
    const g=gcd(a.d,b.d),ad=a.d/g,bd=b.d/g;
    return R(integerProduct(a.n,bd)+integerProduct(b.n,ad),integerProduct(ad,b.d));
  }
  function neg(a) { return a.n===0n?Z:{n:-a.n,d:a.d}; }
  function sub(a,b) { return add(a,neg(b)); }
  function cmp(a,b) {
    work.rational_comparisons++;
    if(a.d===b.d)return a.n<b.n?-1:a.n>b.n?1:0;
    const x=integerProduct(a.n,b.d),y=integerProduct(b.n,a.d);
    return x<y?-1:x>y?1:0;
  }
  function abs(a) { return a.n<0n?neg(a):a; }
  function max(a,b) { return cmp(a,b)>=0?a:b; }
  function min(a,b) { return cmp(a,b)<=0?a:b; }
  function product(a,b,kind) {
    work[kind]++;work.rational_products++;
    need(work.rational_products<=CAPS.rational_products,"fixed counted rational products");
    if(a.n===0n||b.n===0n)return Z;
    const g1=gcd(a.n,b.d),g2=gcd(b.n,a.d);
    return R(integerProduct(a.n/g1,b.n/g2),integerProduct(a.d/g2,b.d/g1));
  }
  function readText(text,pin,label,cap) {
    need(typeof text==="string"&&text.length>0&&text.length<=cap,"bounded complete "+label);
    const identity=metadataDigest(text);
    need(identity.bytes<=cap&&equal(identity,pin),"full bytes/SHA/Git identity of "+label);
    work.input_texts++;work.input_bytes+=identity.bytes;
    need(work.input_bytes<=CAPS.total_input_bytes,"complete input byte total");
    inputPins[label]=identity;
    return text;
  }
  function parseJSON(text,label) {
    const value=JSON.parse(text);
    need(value!==null&&typeof value==="object"&&!Array.isArray(value),"JSON object "+label);
    return value;
  }
  function identity(row) {
    return {archive_name:row.archive_name,archive_bytes:row.archive_bytes,
      archive_sha256:row.archive_sha256,checkpoint_sha256:row.checkpoint_sha256,video_id:row.video_id};
  }
  function normalizeRows(report) {
    const records=report.complete_leaf_inputs, expected=spec.archive_identities;
    need(Array.isArray(records)&&records.length===32&&Array.isArray(expected)&&expected.length===32,
      "four complete eight-context physical catalogs");
    const out={};
    for(let ordinal=0;ordinal<32;ordinal++){
      progress={stage:"leaf_admission",ordinal};
      const record=records[ordinal], id=expected[ordinal], group=Math.floor(ordinal/8),c=ordinal%8;
      const label=["baseline",...LABELS][group],key=label+":"+c;
      need(equal(identity(record),id),"exact archive metadata identity");
      need(record.archive_name==="trees/"+label+"/train/"+String(c).padStart(2,"0")+".zip"
        &&record.leaf_order==="original physical catalog indices0..72"
        &&record.media_quality_independently_redecoded===true,"canonical physical leaf order");
      need(Array.isArray(record.leaf_quality)&&record.leaf_quality.length===73
        &&record.leaf_quality.every(x=>Array.isArray(x)&&x.length===4),"73 by 4 original qualities");
      const q=record.leaf_quality.map(row=>row.map(value=>{
        const x=parseRat(value);need(cmp(x,Z)>=0&&cmp(x,O)<=0,"quality range");
        work.quality_values++;return x;
      }));
      need(equal(Object.keys(record.leaf_probabilities).sort(),[...LAWS].sort()),"three law positions");
      const p={};
      for(const law of LAWS){
        work.probability_law_positions++;
        const raw=record.leaf_probabilities[law];
        if(raw===null){p[law]=null;continue;}
        need(Array.isArray(raw)&&raw.length===73,"73 probabilities or explicit null");
        p[law]=raw.map(parseRat);
        let total=Z;
        for(const value of p[law]){
          need(cmp(value,Z)>=0,"nonnegative probability");total=add(total,value);
        }
        need(cmp(total,O)===0,"exact law normalization");
        work.present_probability_laws++;
      }
      work.archive_records++;out[key]={q,p,identity:id};
    }
    return out;
  }

  const EXPECTED_ARCHIVE_TABLE_SHA="8c57e47d5651b2aefd44d297fbc6b2e4c41a9f3839c1223eb47ca577b0af0094";
  function metadataDigest(textValue) {
  const bytes=[];
  for (const ch of textValue) {const x=ch.codePointAt(0); if(x<128)bytes.push(x);else if(x<2048)bytes.push(192|(x>>6),128|(x&63));else if(x<65536)bytes.push(224|(x>>12),128|((x>>6)&63),128|(x&63));else bytes.push(240|(x>>18),128|((x>>12)&63),128|((x>>6)&63),128|(x&63));}
  function pad(a){const n=a.length;const b=a.slice();b.push(128);while(b.length%64!==56)b.push(0);const high=Math.floor(n/536870912),low=(n*8)>>>0;for(let k=3;k>=0;k--)b.push((high>>>(8*k))&255);for(let k=3;k>=0;k--)b.push((low>>>(8*k))&255);return b;}
  const hex=a=>a.map(v=>(v>>>0).toString(16).padStart(8,"0")).join("");
  const rotr=(x,n)=>(x>>>n)|(x<<(32-n));
  function sha256(a) {const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];const b=pad(a);for(let pos=0;pos<b.length;pos+=64){const w=new Array(64);for(let i=0;i<16;i++)w[i]=(b[pos+4*i]<<24)|(b[pos+4*i+1]<<16)|(b[pos+4*i+2]<<8)|b[pos+4*i+3];for(let i=16;i<64;i++){const s0=rotr(w[i-15],7)^rotr(w[i-15],18)^(w[i-15]>>>3),s1=rotr(w[i-2],17)^rotr(w[i-2],19)^(w[i-2]>>>10);w[i]=(w[i-16]+s0+w[i-7]+s1)|0;}let [aa,bb,cc,dd,ee,ff,gg,hh]=H;for(let i=0;i<64;i++){const s1=rotr(ee,6)^rotr(ee,11)^rotr(ee,25),ch=(ee&ff)^(~ee&gg),t1=(hh+s1+ch+K[i]+w[i])|0,s0=rotr(aa,2)^rotr(aa,13)^rotr(aa,22),maj=(aa&bb)^(aa&cc)^(bb&cc),t2=(s0+maj)|0;hh=gg;gg=ff;ff=ee;ee=(dd+t1)|0;dd=cc;cc=bb;bb=aa;aa=(t1+t2)|0;}[aa,bb,cc,dd,ee,ff,gg,hh].forEach((v,i)=>H[i]=(H[i]+v)|0);}return hex(H);}
  function sha1(a){const H=[0x67452301,0xefcdab89,0x98badcfe,0x10325476,0xc3d2e1f0];const b=pad(a);const rol=(x,n)=>(x<<n)|(x>>>(32-n));for(let p=0;p<b.length;p+=64){const w=new Array(80);for(let i=0;i<16;i++)w[i]=(b[p+4*i]<<24)|(b[p+4*i+1]<<16)|(b[p+4*i+2]<<8)|b[p+4*i+3];for(let i=16;i<80;i++)w[i]=rol(w[i-3]^w[i-8]^w[i-14]^w[i-16],1);let [a0,b0,c0,d0,e0]=H;for(let i=0;i<80;i++){let f,k;if(i<20){f=(b0&c0)|(~b0&d0);k=0x5a827999;}else if(i<40){f=b0^c0^d0;k=0x6ed9eba1;}else if(i<60){f=(b0&c0)|(b0&d0)|(c0&d0);k=0x8f1bbcdc;}else{f=b0^c0^d0;k=0xca62c1d6;}const t=(rol(a0,5)+f+e0+k+w[i])|0;e0=d0;d0=c0;c0=rol(b0,30);b0=a0;a0=t;}[a0,b0,c0,d0,e0].forEach((v,i)=>H[i]=(H[i]+v)|0);}return hex(H);}
  const header=Array.from("blob "+bytes.length+"\0",x=>x.charCodeAt(0));
  return {bytes:bytes.length,sha256:sha256(bytes),git_blob:sha1(header.concat(bytes))};
}
  try {
    need(bundle!==null&&typeof bundle==="object","explicit complete bundle");
    need(bundle.source_text===diagnoseProxyDefect.toString()+"\n","executed function equals frozen full source text");
    const specText=readText(bundle.spec_text,bundle.spec_pin,"SPEC",CAPS.spec_bytes);
    spec=parseJSON(specText,"SPEC");
    need(spec.schema==="LP-proxy-defect-JS-input.v1"
      &&spec.binding_state==="complete_normal_receiver_pins","actual normal data binding");
    readText(bundle.source_text,spec.source,"SOURCE",CAPS.source_bytes);
    need(equal(spec.work_caps,CAPS),"unchanged full arithmetic and wall caps");
    need(spec.receiver.job_id==="1a296dd0645-d253-242a"
      &&spec.receiver.input_sha256==="813e225b146bd3770d16863cafbbd21c3e6a4d23a43523edc7db218be6633f06"
      &&spec.receiver.source_sha256==="37869e21f814a2bc882f5e3bc63c490dca48dea51c189d00539f7986624d28cc",
      "fixed independent receiver origin and scientific identities");
    need(equal(Object.keys(bundle.texts).sort(),[...ROLES].sort())
      &&equal(Object.keys(spec.report_pins).sort(),[...ROLES].sort()),"five whole report texts only");
    need(equal(spec.report_pins.result,{
      bytes:8118,sha256:"f460009b52ee14e91fd655a6f8d166f8edb7455294ae52ddcc072ecbac540584",
      git_blob:"a2a2cc676c17d0f6633b4b89b9b1f1df3fbc73d3"})
      &&equal(spec.report_pins.manifest,{
      bytes:1164,sha256:"1f24c746cca57cd7a506eb0434fedae58c47e08672f6339509c11c7392d6a7a4",
      git_blob:"041794afba938efc23762ce1f8abef8e5d176ff5"}),"actual normal result and manifest pins");
    need(metadataDigest(canonical(spec.archive_identities)).sha256===EXPECTED_ARCHIVE_TABLE_SHA,
      "unchanged 32-archive metadata table");
    need(equal(spec.fixed_menu,{
      contexts:8,candidate_labels:LABELS,lambda_pairs:STEPS,laws:LAWS,modalities:[0,1,2,3],
      physical_leaves:73,archive_records:32,quality_values:9344,probability_law_positions:96,
      coordinate_positions:288,prediction_products:288,leaf_products_per_available_coordinate:292,
      TV_products_per_available_coordinate:1,maximum_rational_products:84672,
      law_mode_groups:36,law_context_groups:72,law_groups:9,aggregate_memberships:864,
      new_candidate_or_selection_calls:0,cross_term_computed_separately:false
    }),"full fixed diagnostic menu");
    const data={};
    for(const role of ROLES){
      data[role]=parseJSON(readText(bundle.texts[role],spec.report_pins[role],
        REPORT_NAMES[role],CAPS.report_file_bytes),role);
    }
    const result=data.result,manifest=data.manifest,report=data.rational,
      model=data.model,structure=data.structure;
    need(result.schema==="phase-I-LP-coefficient-three-endpoint-independent-data-reception.v1"
      &&result.normal===true&&manifest.schema==="bounded-LP-coefficient-data-reception-publication.v1"
      &&manifest.normal===true&&manifest.publication_complete===true,"normal independent result/manifest");
    need(result.input_sha256===spec.receiver.input_sha256&&manifest.input_sha256===result.input_sha256
      &&result.receiver_source.sha256===spec.receiver.source_sha256
      &&result.original_manifest.sha256==="48a8687df16bcca4fecc4283240de9ccb3d1abc2d4a63e47936b01f0bae30d3a"
      &&result.original_manifest.bytes===7759,"same original 59-file endpoint experiment");
    need(Array.isArray(manifest.files)&&manifest.files.length===8
      &&new Set(manifest.files.map(x=>x.name)).size===8,"eight original independent payloads");
    const files=Object.fromEntries(manifest.files.map(x=>[x.name,x]));
    const details=Object.fromEntries(result.complete_detail_reports.map(x=>[x.name,x]));
    for(const role of ["result","rational","model","structure"]){
      const pin=spec.report_pins[role],name=REPORT_NAMES[role];
      need(equal(files[name],{name,bytes:pin.bytes,sha256:pin.sha256}),"consumed report manifest pin");
      if(role!=="result")need(equal(details[name],files[name]),"result binds consumed detail");
    }
    need(report.schema==="LP-coefficient-restoration-full-rational-reception.v1"
      &&report.normal===true&&report.all96_positions_per_endpoint_retained===true,
      "normal complete original quality and leaf report");
    need(model.schema==="LP-endpoint-independent-saved-model-primal-reception.v1"
      &&model.normal===true&&model.stored_A_assumed_as_received_data_not_recomputed_from_VJP===true,
      "saved A primal reception scope");
    need(structure.schema==="LP-coefficient-restoration-structure-and-selection-reception.v1"
      &&structure.normal===true&&structure.scientific_gates_are_separate_from_algorithm_cell_status===true,
      "actual structure and decision scope");
    for(const k of ["restoration_status","selected_restoration_label","thetaF_label"])
      need(result[k]===structure.training_decision[k],"original decision unchanged");
    const leaves=normalizeRows(report),baseline=report.baseline_quality,classes=report.classifications;
    need(baseline.quality_anchor_is_original_theta0===true
      &&baseline.target_is_original_kappa_not_max_with_baseline===true
      &&baseline.nonregression_is_reported_diagnostic_only===true
      &&Array.isArray(baseline.rows)&&baseline.rows.length===96,"original anchor and floors");
    need(Array.isArray(classes)&&classes.length===3,"three original endpoint classifications");
    const mc=model.exact_model_check;
    need(mc.schema==="LP-candidate-independent-original-unit-primal-check.v1"
      &&mc.quality_positions===96&&mc.rational_multiply_terms===4608
      &&Array.isArray(mc.quality_changes_exact)&&mc.quality_changes_exact.length===96,
      "all independently received represented model increments");
    const increments=mc.quality_changes_exact.map(parseRat),oldRows=[];
    let t0=Z,required=Z;
    for(let i=0;i<96;i++){
      const old=baseline.rows[i],law=LAWS[Math.floor(i/32)],c=Math.floor((i%32)/4),m=i%4;
      need(old.law===law&&old.context===c&&old.modality===m&&old.available===true,
        "complete fixed original baseline positions");
      const k=parseRat(old.kappa),q=parseRat(old.quality),d=sub(k,q);
      need(cmp(k,Z)>=0&&cmp(k,O)<=0&&equal(old.quality,old.q0)&&equal(old.target,old.kappa),
        "actual baseline and original kappa");
      oldRows.push({k,q,d});t0=max(t0,d);required=max(required,sub(d,increments[i]));
    }
    need(equal(pair(t0),mc.t0_exact_rhs)&&equal(pair(required),mc.t_required_exact_rhs),
      "original model residual relink without A/VJP recomputation");
    const aggregateDefs=[],aggregateMap={};
    function newGroup(kind,label,law,coordinate,expected){
      const key=kind+":"+label+":"+law+":"+String(coordinate);
      const g={key,kind,label,law,coordinate,expected,members:0,available:0,unavailable:[],
        sums:{actual_change:Z,media_term:Z,probability_term:Z,prediction_error:Z,linear_prediction:Z},
        all_prediction:Z,kappa_pass:0,model_pass_actual_fail:0,min_error:null,max_error:null};
      aggregateDefs.push(g);aggregateMap[key]=g;
    }
    for(const label of LABELS)for(const law of LAWS){
      for(let m=0;m<4;m++)newGroup("law_mode",label,law,m,8);
      for(let c=0;c<8;c++)newGroup("law_context",label,law,c,4);
      newGroup("law",label,law,"all",32);
    }
    function addGroups(id,prediction,values){
      for(const [kind,coord] of [["law_mode",id.modality],["law_context",id.context],["law","all"]]){
        const g=aggregateMap[kind+":"+id.label+":"+id.law+":"+String(coord)];
        work.aggregate_memberships++;g.members++;g.all_prediction=add(g.all_prediction,prediction);
        if(values===null){g.unavailable.push(id);continue;}
        g.available++;
        for(const key of Object.keys(g.sums))g.sums[key]=add(g.sums[key],values[key]);
        if(values.actual_kappa_pass)g.kappa_pass++;
        if(values.model_pass_but_actual_fail)g.model_pass_actual_fail++;
        g.min_error=g.min_error===null?values.prediction_error:min(g.min_error,values.prediction_error);
        g.max_error=g.max_error===null?values.prediction_error:max(g.max_error,values.prediction_error);
      }
    }
    const rows=[],unavailable=[],negativeLists=Object.fromEntries([
      "negative_actual_change","negative_media_term","negative_probability_term",
      "negative_prediction_error","model_pass_but_actual_fail","actual_kappa_fail"
    ].map(k=>[k,[]]));

    for(let index=0;index<3;index++){
      const label=LABELS[index],classification=classes[index],step=parseRat(STEPS[index]);
      need(classification.index===index&&Array.isArray(classification.rows)&&classification.rows.length===96
        &&equal(Object.keys(classification.law_available).sort(),[...LAWS].sort())
        &&Object.values(classification.law_available).every(x=>typeof x==="boolean")
        &&classification.baseline_nonregression_is_diagnostic_only===true
        &&classification.heldout_or_NDU_used_for_restoration_selection===false,
        "all original endpoint rows with diagnostic-only nonregression");
      for(let i=0;i<96;i++){
        const law=LAWS[Math.floor(i/32)],c=Math.floor((i%32)/4),m=i%4;
        const id={label,lambda:STEPS[index],law,context:c,modality:m}, row=classification.rows[i];
        progress={stage:"coordinate",ordinal:rows.length,identity:id};
        need(row.law===law&&row.context===c&&row.modality===m&&typeof row.available==="boolean"
          &&row.available===classification.law_available[law],"fixed coordinate and whole-law availability");
        const start=leaves["baseline:"+c],end=leaves[label+":"+c],old=oldRows[i];
        need(classification.checkpoint_sha256===end.identity.checkpoint_sha256,
          "same actual endpoint checkpoint throughout cohort");
        work.coordinates++;
        const prediction=product(step,increments[i],"prediction_products");
        const modelMargin=sub(add(old.q,prediction),old.k);
        const item={...id,available:row.available,baseline_archive:start.identity,candidate_archive:end.identity,
          original_kappa:pair(old.k),saved_model_full_change:pair(increments[i]),
          linear_prediction:pair(prediction),linear_predicted_margin:pair(modelMargin)};
        if(!row.available){
          Object.assign(item,{baseline_quality:pair(old.q),actual_quality:null,actual_change:null,
            media_term:null,probability_term:null,prediction_error:null,TV:null,
            probability_TV_bound:null,actual_kappa_pass:null,
            reason:"whole cohort law unavailable in normal independent receiver"});
          rows.push(item);unavailable.push(id);addGroups(id,prediction,null);continue;
        }
        const p0=start.p[law],p1=end.p[law];
        need(p0!==null&&p1!==null,"available law has full baseline and endpoint probabilities");
        let q0=Z,q1=Z,M=Z,P=Z,tv=Z,lo=start.q[0][m],hi=lo;
        for(let k=0;k<73;k++){
          const x0=start.q[k][m],x1=end.q[k][m],dq=sub(x1,x0),dp=sub(p1[k],p0[k]);
          q0=add(q0,product(p0[k],x0,"leaf_products"));
          q1=add(q1,product(p1[k],x1,"leaf_products"));
          M=add(M,product(p1[k],dq,"leaf_products"));
          P=add(P,product(dp,x0,"leaf_products"));
          tv=add(tv,abs(dp));lo=min(lo,x0);hi=max(hi,x0);
        }
        tv=R(tv.n,integerProduct(tv.d,2n));
        const span=sub(hi,lo),bound=product(span,tv,"TV_bound_products"),delta=sub(q1,q0),
          error=sub(delta,prediction),margin=sub(q1,old.k),actualPass=cmp(margin,Z)>=0,
          modelPassActualFail=cmp(modelMargin,Z)>=0&&!actualPass;
        need(cmp(q0,old.q)===0&&equal(pair(q0),row.baseline_quality)&&equal(pair(q1),row.actual_quality)
          &&equal(row.original_kappa,pair(old.k))&&equal(row.quality_target,row.original_kappa),
          "all original received qualities equal complete physical leaf expectations");
        need(cmp(delta,add(M,P))===0&&cmp(tv,Z)>=0&&cmp(tv,O)<=0&&cmp(abs(P),bound)<=0
          &&cmp(sub(old.k,q1),sub(sub(old.d,prediction),error))===0,
          "two-term identity, TV bound and linear-error identity");
        need(row.original_kappa_pass===actualPass&&equal(row.original_kappa_margin,pair(margin))
          &&equal(row.baseline_nonregression_margin,pair(delta))
          &&row.baseline_nonregression_pass===(cmp(delta,Z)>=0)
          &&equal(row.deficit,pair(max(Z,neg(margin)))),"original classification signs and deficits unchanged");
        work.available_coordinates++;
        Object.assign(item,{baseline_quality:pair(q0),actual_quality:pair(q1),actual_change:pair(delta),
          media_term:pair(M),probability_term:pair(P),prediction_error:pair(error),TV:pair(tv),
          original_quality_range:pair(span),probability_TV_bound:pair(bound),
          actual_kappa_pass:actualPass,actual_kappa_margin:pair(margin),
          model_pass_but_actual_fail:modelPassActualFail});
        for(const [name,condition] of [
          ["negative_actual_change",cmp(delta,Z)<0],["negative_media_term",cmp(M,Z)<0],
          ["negative_probability_term",cmp(P,Z)<0],["negative_prediction_error",cmp(error,Z)<0],
          ["model_pass_but_actual_fail",modelPassActualFail],["actual_kappa_fail",!actualPass]
        ])if(condition)negativeLists[name].push(id);
        addGroups(id,prediction,{actual_change:delta,media_term:M,probability_term:P,
          prediction_error:error,linear_prediction:prediction,actual_kappa_pass:actualPass,
          model_pass_but_actual_fail:modelPassActualFail});
        rows.push(item);
      }
    }
    const available=work.available_coordinates;
    need(work.archive_records===32&&work.quality_values===9344&&work.probability_law_positions===96
      &&work.coordinates===288&&work.prediction_products===288
      &&work.leaf_products===292*available&&work.TV_bound_products===available
      &&work.rational_products===293*available+288
      &&rows.length===288&&unavailable.length+available===288
      &&work.aggregate_memberships===864&&aggregateDefs.length===117,
      "complete fixed coordinate, product and descriptive-group menu");
    need(work.input_texts===7,"complete source, SPEC and five original report texts");
    const aggregates=aggregateDefs.map(g=>{
      need(g.members===g.expected&&g.available+g.unavailable.length===g.expected,
        "complete fixed descriptive group membership");
      const sums=Object.fromEntries(Object.entries(g.sums).map(([k,v])=>[k,pair(v)]));
      work.aggregate_groups++;
      return {kind:g.kind,label:g.label,law:g.law,
        ...(g.kind==="law_mode"?{modality:g.coordinate}:g.kind==="law_context"?{context:g.coordinate}:{}),
        expected_positions:g.expected,available_positions:g.available,
        complete:g.available===g.expected,unavailable_positions:g.unavailable,
        complete_group_sums:g.available===g.expected?sums:null,
        available_only_sums:sums,all_position_prediction_sum:pair(g.all_prediction),
        available_kappa_pass_count:g.kappa_pass,available_model_pass_actual_fail_count:g.model_pass_actual_fail,
        minimum_available_prediction_error:g.min_error===null?null:pair(g.min_error),
        maximum_available_prediction_error:g.max_error===null?null:pair(g.max_error),
        sums_are_descriptive_not_a_new_objective:true};
    });
    const regimes={};
    for(const label of LABELS){
      const x=structure.structures[label];
      regimes[label]=Object.fromEntries([
        "algorithm_cell_status","algorithm_partition_status","legacy_cell_unchanged",
        "whole_cohort_public_partition_unchanged","scientific_gates_independent_of_cell_status"
      ].map(k=>[k,x[k]]));
    }
    tick();
    const output={
      schema:"ROOT-fixed-288-LP-proxy-defect-exact-diagnostic.v1",normal:true,
      source_pin:spec.source,spec_pin:bundle.spec_pin,consumed_input_pins:inputPins,
      receiver_origin:spec.receiver,
      decomposition_convention:{
        media_term:"M=sum p_new*(q_new-q_old)",
        probability_term:"P=sum (p_new-p_old)*q_old",
        identity:"DeltaQ=M+P",
        prediction_error:"R=DeltaQ-lambda*(saved represented A*c)",
        cross_term_assignment:"sum (p_new-p_old)*(q_new-q_old) belongs entirely to M, since M=sum p_old*Deltaq+cross_term",
        cross_term_separately_computed:false,
        public_partition_is_not_an_additional_DeltaQ_term:true
      },
      rows,negative_and_failure_coordinate_lists:negativeLists,unavailable_positions:unavailable,
      descriptive_aggregates:aggregates,
      original_structure_observations:regimes,
      original_decision_preserved:structure.training_decision,
      original_historical_comparison_preserved:structure.prior_partial_reference_and_history,
      original_summary:{
        restoration_status:result.restoration_status,selected_label:result.selected_restoration_label,
        thetaF_label:result.thetaF_label,
        historically_retained_progress_origin:result.historically_retained_progress_origin,
        historically_retained_label:result.historically_retained_label
      },
      original_model_elasticity_relinked:pair(required),original_model_t0_relinked:pair(t0),
      work:{...work},wall_ms:Date.now()-started,wall_ms_excludes_final_output_serialization_and_hash:true,caps:CAPS,
      scope:{
        model_VJP_codec_solver_or_NDU_inverse_calls:0,new_candidates_or_selection_calls:0,
        heldout_used:false,source_VJP_norm_Gram_direction_reproved:false,
        raw_media_redecoded_here:false,raw_head_tensors_reconstructed:false,
        saved_A_recomputed:false,weak_dual_reproved:false,
        unique_feedback_quantization_curvature_attribution:false,
        original_scientific_gates_changed:false,descriptive_sums_are_not_a_new_objective:true,
        external_process_status_observed_here:false,
        original_normal_receiver_status_and_full_nine_file_transport_remain_ROOT_receipt_scope:true,
        CPU_seconds_or_OS_memory_limit_measured_here:false,
        only_in_script_wall_arithmetic_and_input_size_caps_enforced:true
      }
    };
    need(typeof output.original_historical_comparison_preserved==="object"&&work.aggregate_groups===117,
      "complete historical comparison and descriptive groups retained");
    output.work={...work};output.wall_ms=Date.now()-started;
    const outputText=canonical(output)+"\n";
    const outputPin=metadataDigest(outputText);
    if(outputPin.bytes>4194304)throw new Error("bounded complete diagnostic output");
    tick();
    return {normal:true,result:output,result_text:outputText,result_pin:outputPin};
  } catch(error) {
    const failure={schema:"ROOT-fixed-288-LP-proxy-defect-failure.v1",normal:false,
      error_type:error&&error.name?error.name:"Error",error:String(error),progress,
      work:{...work},wall_ms:Date.now()-started,caps:CAPS,verified_input_pins:inputPins,
      original_science_and_receiver_not_reclassified:true,
      no_new_candidate_or_selection:true,new_model_VJP_codec_solver_calls:0};
    const text=canonical(failure)+"\n";
    return {normal:false,failure,failure_text:text,failure_pin:metadataDigest(text)};
  }
}
