// Source-only preparation; this declaration makes no scientific call.
function createJoint76TeacherTransferV8() {
  "use strict";
  const VERSION = "pft.joint76.conditional-teacher-margin-transfer.v1";
  const ROWS = [0, 2502, 4797];
  const TARGETS = [[2502,4797,0],[4797,2502,0],[2502,2502,0],[4797,4797,0]];
  const LIMITS = Object.freeze({inputCharacters:700000,outputBytes:65536,
    integerBits:1024,unitBits:563,boundBits:581,majorArithmetic:512});
  const PINS = {
    affine:{bytes:86463,sha256:"1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316"},
    old:{bytes:509760,sha256:"6738b18e664cedeba03f5e790290252b7b7285f0a0d25593ec251042203f3f2e"},
    bound:{bytes:62901,sha256:"0396517802b6366f467c01267745cde6ace7e22a6ad8268b6a3f8011dd9e27ad"},
    bound_receipt:{bytes:1247,sha256:"de9c18d6bde4a7e3c21ca0bd6370f350cc861fe522cf377dcf4152d1575b5f51"},
    candidate:{bytes:1536,sha256:"3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7"}
  };
  const OLD_SOURCE = {
    "science/kl_io.py":{bytes:6976,sha256:"9ae8514dd2ccdbc0a9995d9bab302b7a26267689b66df9d0ace1c73955818db2"},
    "science/kl_metrics.py":{bytes:7843,sha256:"8c0042d649f7b30ac35aa09ece2ff56f2738f268b0a89a4d717e3ed5b10de7c3"},
    "science/kl_native.py":{bytes:9432,sha256:"0383478906db08ab9ad05c249c8a4cd08397880cf9b28b7d575d132466b1da86"},
    "science/run_kl_comparison.py":{bytes:24059,sha256:"4a2cf750e27d5e936a5546cb90099619afcdb437be4f5f5a549292641794e46d"}
  };
  class InputRejected extends Error {
    constructor(code) { super(code); this.name="InputRejected"; this.code=code; }
  }
  class BudgetExceeded extends Error {
    constructor(code) { super(code); this.name="ArithmeticBudgetExceeded"; this.code=code; }
  }
  const must=(ok,code)=>{if(!ok)throw new InputRejected(code);};
  const plain=x=>x!==null&&typeof x==="object"&&!Array.isArray(x)&&Object.getPrototypeOf(x)===Object.prototype;
  const same=(a,b,code)=>must(JSON.stringify(a)===JSON.stringify(b),code);
  const abs=x=>x<0n?-x:x;
  const bits=x=>x===0n?0:abs(x).toString(2).length;
  const hx=x=>x.toString(16);
  function identity(x,pin,code) {
    must(plain(x)&&x.bytes===pin.bytes&&x.sha256===pin.sha256,code);
  }
  function op(t,kind,fn) {
    const w=t.arithmetic;w.attempted++;
    if(w.admitted>=LIMITS.majorArithmetic)throw new BudgetExceeded("WORK_CAP");
    w.admitted++;w.by_kind[kind]=(w.by_kind[kind]||0)+1;
    const x=fn();w.returned++;
    if(typeof x!=="bigint"||bits(x)>LIMITS.integerBits)throw new BudgetExceeded("INTEGER_BITS");
    w.validated++;return x;
  }
  function readJSON(raw,pin,label,t) {
    must(typeof raw==="string"&&raw.length<=pin.bytes,label+"_TEXT_CAP");
    for(const c of raw){const u=c.codePointAt(0);must(u<0xd800||u>0xdfff,label+"_SURROGATE");}
    const bytes=utf8(raw);t.hash_attempted++;t.hash_bytes_attempted+=bytes.length;
    const digest=sha256Bytes(bytes);t.hash_returned++;t.hash_bytes_returned+=bytes.length;
    must(bytes.length===pin.bytes&&digest===pin.sha256,label+"_IDENTITY");t.hash_validated++;
    t.json_attempted++;const value=JSON.parse(raw);t.json_returned++;
    must(plain(value),label+"_OBJECT");t.json_validated++;return value;
  }
  function rationalUnits(value,t) {
    t.old_dyadic_attempted++;
    must(plain(value),"OLD_RATIONAL_OBJECT");
    same(Object.keys(value).sort(),["denominator","numerator"],"OLD_RATIONAL_KEYS");
    const ns=value.numerator,ds=value.denominator;
    must(typeof ns==="string"&&ns.length<=172&&/^-?(0|[1-9][0-9]*)$/.test(ns)&&ns!=="-0",
      "OLD_NUMERATOR_DECIMAL");
    must(typeof ds==="string"&&ds.length<=91&&/^[1-9][0-9]*$/.test(ds),"OLD_DENOMINATOR_DECIMAL");
    const n=BigInt(ns),d=BigInt(ds);
    must(bits(n)<=563&&bits(d)<=299&&(d&(d-1n))===0n,"OLD_DYADIC_BIT_OR_POWER");
    must(n===0n?d===1n:d===1n||(abs(n)&1n)===1n,"OLD_DYADIC_CANONICAL");
    const shift=298-(bits(d)-1);
    must(shift>=0&&(n===0n||bits(n)+shift<=563),"OLD_COMMON_UNIT_BIT_CAP");
    const valueU=n<<BigInt(shift);t.old_dyadic_returned++;
    must(bits(valueU)<=563,"OLD_COMMON_UNIT_BITS");t.old_dyadic_validated++;
    return valueU;
  }
  function f64Units(text,t) {
    t.desired_f64_attempted++;
    must(typeof text==="string"&&text.length<=32,"DESIRED_HEX_STRING");
    let value=0n;
    if(text!=="0x0.0p+0"&&text!=="-0x0.0p+0") {
      const m=/^(-?)0x([01])\.([0-9a-f]{13})p([+-](?:0|[1-9][0-9]{0,3}))$/.exec(text);
      must(m!==null&&m[4]!=="-0","CANONICAL_FINITE_F64_HEX");
      const e=Number(m[4]);
      must(Number.isInteger(e)&&e>=-1022&&e<=1023,"F64_EXPONENT");
      let mantissa=BigInt("0x"+m[2]+m[3]);
      must(mantissa!==0n&&(m[2]==="1"||e===-1022),"F64_NORMAL_OR_SUBNORMAL");
      const shift=e+246;
      if(shift>=0) {
        must(bits(mantissa)+shift<=563,"DESIRED_COMMON_UNIT_BIT_CAP");
        value=mantissa<<BigInt(shift);
      } else {
        must(-shift<=53,"DESIRED_NOT_IN_COMMON_GRID");
        const divisor=1n<<BigInt(-shift);
        must(mantissa%divisor===0n,"DESIRED_NOT_IN_COMMON_GRID");
        value=mantissa/divisor;
      }
      if(m[1]==="-")value=-value;
    }
    t.desired_f64_returned++;must(bits(value)<=563,"DESIRED_UNIT_BITS");
    t.desired_f64_validated++;return value;
  }
  function boundNumerator(text,t) {
    t.bound_numerator_attempted++;
    must(typeof text==="string"&&text.length<=146&&/^(0|[1-9a-f][0-9a-f]*)$/.test(text),
      "BOUND_NUMERATOR_HEX");
    const value=BigInt("0x"+text);t.bound_numerator_returned++;
    must(bits(value)<=581&&value.toString(16)===text,"BOUND_NUMERATOR_BITS");
    t.bound_numerator_validated++;return value;
  }
function sha256Bytes(bytes) {
const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
let H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
const n=bytes.length, total=Math.ceil((n+9)/64)*64, a=new Uint8Array(total); a.set(bytes);a[n]=128;
let bits=BigInt(n)*8n;for(let j=0;j<8;j++){a[total-1-j]=Number(bits&255n);bits>>=8n;}
const R=(x,n)=>(x>>>n)|(x<<(32-n));
for(let offset=0;offset<total;offset+=64){const w=new Int32Array(64);for(let i=0;i<16;i++)w[i]=(a[offset+4*i]<<24)|(a[offset+4*i+1]<<16)|(a[offset+4*i+2]<<8)|a[offset+4*i+3];for(let i=16;i<64;i++){const s0=R(w[i-15],7)^R(w[i-15],18)^(w[i-15]>>>3),s1=R(w[i-2],17)^R(w[i-2],19)^(w[i-2]>>>10);w[i]=(w[i-16]+s0+w[i-7]+s1)|0;}let [a0,b,c,d,e,f,g,h]=H;for(let i=0;i<64;i++){const s1=R(e,6)^R(e,11)^R(e,25),ch=(e&f)^((~e)&g),t1=(h+s1+ch+K[i]+w[i])|0,s0=R(a0,2)^R(a0,13)^R(a0,22),maj=(a0&b)^(a0&c)^(b&c),t2=(s0+maj)|0;h=g;g=f;f=e;e=(d+t1)|0;d=c;c=b;b=a0;a0=(t1+t2)|0;}H=H.map((v,i)=>(v+[a0,b,c,d,e,f,g,h][i])|0);}
return H.map(x=>(x>>>0).toString(16).padStart(8,"0")).join("");
}
function utf8(s) { const out=[];for(const ch of s){const c=ch.codePointAt(0);if(c<128)out.push(c);else if(c<2048)out.push(192|(c>>6),128|(c&63));else if(c<65536)out.push(224|(c>>12),128|((c>>6)&63),128|(c&63));else out.push(240|(c>>18),128|((c>>12)&63),128|((c>>6)&63),128|(c&63));}return Uint8Array.from(out);}


  function bindTop(input,old,bound,receipt,t) {
    must(input.schema==="pft.exact-affine.actual-reuse-input.v1","AFFINE_SCHEMA");
    identity(input.source_science_result,PINS.old,"AFFINE_OLD_RESULT_BINDING");
    same(input.head_row_ids,ROWS,"AFFINE_EDITED_ROW_ORDER");
    must(input.dimensions.d===128&&input.dimensions.k===3&&input.dimensions.targets===12,
      "AFFINE_DIMENSIONS");
    same(input.wanted_delta_f64,old.construction.wanted_delta_f64,"FROZEN_DESIRED_DELTA");
    must(Array.isArray(input.wanted_delta_f64)&&input.wanted_delta_f64.length===12&&
      input.wanted_delta_f64.every(x=>Array.isArray(x)&&x.length===3),"DESIRED_SHAPE");
    must(old.schema==="pft.pythia-kl-comparison-result.v1"&&old.completed===true&&
      old.status==="completed_passed"&&old.all_new_model_stages_completed===true,"OLD_SCIENCE_COMPLETION");
    same(old.source_before,old.source_after,"OLD_SCIENCE_SOURCE_UNCHANGED");
    for(const key of Object.keys(OLD_SOURCE))
      identity(old.source_before[key],OLD_SOURCE[key],"OLD_PRODUCER_SOURCE");
    must(old.scientific_gates.teacher_native_margin===true&&
      old.scientific_gates.free_exact_four_sequences_including_eos===true,"OLD_TEACHER_FREE_GATES");
    must(old.head_parameter_key==="lm_head.weight","OLD_HEAD_KEY");
    must(plain(bound)&&plain(bound.result)&&plain(bound.trace),"BOUND_ENVELOPE");
    const b=bound.result,w=bound.trace;
    must(b.schema==="pft.joint76.conditional-fp32-dot-bound.v1.result"&&
      (b.status==="conditional_sufficient_bounds_established"||b.status==="not_established"),"BOUND_SCHEMA_STATUS");
    must(w.schema==="pft.joint76.conditional-fp32-dot-bound.v1.trace"&&
      w.attempted===1&&w.returned===1&&w.validated===1&&w.status==="returned","BOUND_RETURNED");
    must(w.arithmetic.attempted===118757&&w.arithmetic.returned===118757&&
      w.arithmetic.validated===118757&&w.f32_validated===10496&&
      w.inherited_residuals_validated===228&&w.rne_calls===0&&w.solver_calls===0&&w.model_calls===0,
      "BOUND_FINISHED_WORK");
    must(w.lineage_metadata_validated===true&&w.capsule_metadata_validated===true,"BOUND_LINEAGE_GATES");
    identity(b.input_identities.affine_input,PINS.affine,"BOUND_AFFINE_BINDING");
    identity(b.input_identities.candidate,PINS.candidate,"BOUND_JOINT_CANDIDATE");
    same(b.head_row_ids,ROWS,"BOUND_ROW_ORDER");same(b.shape,[3,76],"BOUND_SHAPE");
    must(b.feature_dimension===128&&b.column_order==="old protect32, original teacher12, exposed parent32",
      "BOUND_COLUMN_ORDER");
    same(b.all_increment_error_denominator,{odd_integer:"131071",power_of_two:298},"BOUND_DENOMINATOR");
    must(b.inherited_residual_unit_power===-298&&
      b.numerator_encoding==="canonical nonnegative lower-case hexadecimal, no 0x prefix","BOUND_UNITS");
    for(const key of ["all_increment_error_numerators","parent_no_overflow_sufficient","candidate_no_overflow_sufficient"])
      must(Array.isArray(b[key])&&b[key].length===3&&b[key].every(x=>Array.isArray(x)&&x.length===76),
        "BOUND_MATRIX_SHAPE");
    must(typeof b.daz_original_input_gate==="boolean"&&
      Number.isSafeInteger(b.original_nonzero_subnormal_count)&&b.original_nonzero_subnormal_count>=0,
      "BOUND_DAZ_GATE_TYPE");
    must(b.daz_original_input_gate===(b.original_nonzero_subnormal_count===0)&&
      b.original_nonzero_subnormal_count===w.nonzero_subnormal_inputs,"BOUND_DAZ_GATE_AGREEMENT");
    must(receipt.schema==="pft.joint76.conditional-fp32-dot-invocation.v1"&&receipt.state==="returned"&&
      receipt.automatic_retry===false&&receipt.compile_attempted===1&&receipt.compile_returned===1&&
      receipt.factory_attempted===1&&receipt.factory_returned===1&&
      receipt.core_attempted===1&&receipt.core_returned===1&&receipt.output_cap_passed===true,
      "BOUND_INVOCATION");
    must(receipt.source_tree==="e021588464251f709ecc317f355f6e5aac762e8c"&&
      receipt.source_blob==="4bef680ca868f69c25fc4fa6ce6838fcee026287"&&receipt.source_bytes===27766&&
      receipt.source_sha256==="b00f99e0fc8da4a56aa3d1614153918bebdc377f7ccb964c3d99d08d7b090ae6",
      "BOUND_SOURCE_BINDING");
    must(receipt.result_bytes===PINS.bound.bytes&&receipt.result_sha256===PINS.bound.sha256&&
      receipt.scientific_status===b.status,"BOUND_RESULT_RECEIPT");
    t.source_and_input_bindings_validated=true;
  }
  function bindChains(input,old,t) {
    must(Array.isArray(old.forward_records)&&old.forward_records.length===152,"OLD_FORWARD_CATALOG");
    const catalog=new Map();
    for(let i=0;i<152;i++) {
      const r=old.forward_records[i];
      must(plain(r)&&r.call_id===i+1,"OLD_FORWARD_CALL_ORDER");
      catalog.set(r.call_id,r);t.forward_metadata_catalog_entries++;
    }
    must(Array.isArray(old.kl_teacher)&&old.kl_teacher.length===12&&
      Array.isArray(old.kl_free)&&old.kl_free.length===4,"TEACHER_FREE_COUNT");
    must(Array.isArray(input.constraint_order)&&input.constraint_order.length===44&&
      Array.isArray(input.capsule.teacher_call_ids)&&input.capsule.teacher_call_ids.length===12,"AFFINE_TEACHER_METADATA");
    const teacherSegment=input.capsule.segments.find(s=>s.name==="teacher_hidden");
    must(teacherSegment&&teacherSegment.offset===0&&teacherSegment.bytes===6144&&
      Array.isArray(teacherSegment.row_payload_sha256)&&teacherSegment.row_payload_sha256.length===12,
      "AFFINE_TEACHER_SEGMENT");
    const records=[];
    for(let g=0;g<4;g++) {
      const chain=old.kl_free[g],id="target_0"+(g+1);
      must(chain.id===id&&chain.exact_sequence_including_eos===true&&
        chain.stopped_on_eos===true&&chain.other_early_stop_conditions_used===false&&
        chain.generation_cap===3&&chain.forward_calls===3&&
        Array.isArray(chain.steps)&&chain.steps.length===3,"OLD_FREE_CHAIN");
      same(chain.target_ids,TARGETS[g],"FIXED_TARGET_SEQUENCE");
      same(chain.generated_ids,TARGETS[g],"OLD_GENERATED_SEQUENCE");
      let prompt=null;
      for(let step=0;step<3;step++) {
        const i=3*g+step,label=id+"_step_"+step,target=TARGETS[g][step];
        const teacher=old.kl_teacher[i],free=chain.steps[step];
        const tf=catalog.get(65+i),ff=catalog.get(109+i),a=input.constraint_order[32+i];
        must(teacher.id===label&&teacher.call_id===65+i&&free.call_id===109+i&&
          free.step===step&&free.matched_target_prefix_before_step===true,"TEACHER_FREE_CALLS");
        for(const pair of [[tf,"kl_teacher"],[ff,"kl_free"]]) {
          const r=pair[0];
          must(r.stage===pair[1]&&r.label===label&&r.finite===true&&
            r.invocation_attempted===true&&r.returned===true&&r.validated===true&&
            r.expected_hidden_compared===true,"OLD_CAPTURE_COMPLETION");
          must(Array.isArray(r.input_ids)&&r.input_ids.length>0&&r.input_ids.length<=64&&
            r.input_ids.every(x=>Number.isSafeInteger(x)&&x>=0&&x<50304)&&
            r.input_length===r.input_ids.length,"OLD_INPUT_IDS");
          same(r.nonnull_cache_fields,{cache:false,past_key_values:false},"OLD_NO_CACHE_STATE");
          must(/^[0-9a-f]{64}$/.test(r.hidden_sha256)&&/^[0-9a-f]{64}$/.test(r.logits_sha256),
            "OLD_ROW_HASH_FORMAT");
          t.selected_forward_metadata_records++;
        }
        same(tf.input_ids,ff.input_ids,"TEACHER_FREE_INPUT_MATCH");
        must(tf.hidden_sha256===ff.hidden_sha256&&tf.logits_sha256===ff.logits_sha256,
          "TEACHER_FREE_CAPTURE_HASH_MATCH");
        must(a.role==="kl_teacher"&&a.index_within_role===i&&a.call_id===65+i&&
          a.label===label&&a.hidden_sha256===tf.hidden_sha256&&
          teacherSegment.row_payload_sha256[i]===tf.hidden_sha256&&
          input.capsule.teacher_call_ids[i]===65+i,"AFFINE_TEACHER_CONTEXT");
        same(a.input_ids,tf.input_ids,"AFFINE_TEACHER_INPUT_MATCH");

        if(step===0) {
          prompt=tf.input_ids.slice();
          must(!prompt.includes(0),"PROMPT_HAS_EOS");
        }
        same(tf.input_ids,prompt.concat(TARGETS[g].slice(0,step)),"AUTOREGRESSIVE_PREFIX_CHAIN");
        must(free.input_length===tf.input_length,"FREE_INPUT_LENGTH");
        const m=teacher.native_margin,q=teacher.target_logits_change;
        must(m.target===target&&m.argmax===target&&m.margin_at_least_one===true&&
          m.compressed_margin_exactly_matches===true,"OLD_FULL_VOCAB_MARGIN_RECORD");
        for(const key of ["target","argmax","competitor","margin_at_least_one",
          "compressed_margin_exactly_matches","margin_exact"])
          same(free[key],m[key],"TEACHER_FREE_MARGIN_METADATA");
        must(Array.isArray(q.edited_differences_exact)&&q.edited_differences_exact.length===3&&
          q.non_edited_bit_identity==="fixed full raw outside SHA matched"&&
          q.protection_gate_applies===false&&/^[0-9a-f]{64}$/.test(q.before_logits_sha256)&&
          /^[0-9a-f]{64}$/.test(q.outside_sha256),"OLD_DELTA_SCOPE");
        t.teacher_prefix_bindings++;t.teacher_metadata_positions+=tf.input_length;
        t.free_metadata_positions+=ff.input_length;
        records.push({index:i,chain:g,step,target,label,teacher,tf,ff,prompt:prompt.slice()});
      }
    }
    must(t.teacher_prefix_bindings===12&&t.selected_forward_metadata_records===24&&
      t.teacher_metadata_positions===120&&t.free_metadata_positions===120,"PREFIX_BINDING_COMPLETION");
    return records;
  }
  function check(packet,trace) {
    must(plain(trace)&&Object.keys(trace).length===0,"EMPTY_PLAIN_TRACE_REQUIRED");
    Object.assign(trace,{
      schema:VERSION+".trace",attempted:1,returned:0,validated:0,status:"entered",phase:"input",
      hash_attempted:0,hash_returned:0,hash_validated:0,hash_bytes_attempted:0,hash_bytes_returned:0,
      json_attempted:0,json_returned:0,json_validated:0,
      desired_f64_attempted:0,desired_f64_returned:0,desired_f64_validated:0,
      old_dyadic_attempted:0,old_dyadic_returned:0,old_dyadic_validated:0,
      bound_numerator_attempted:0,bound_numerator_returned:0,bound_numerator_validated:0,
      forward_metadata_catalog_entries:0,selected_forward_metadata_records:0,teacher_prefix_bindings:0,
      teacher_metadata_positions:0,free_metadata_positions:0,
      inherited_teacher_overflow_boolean_checks:0,edited_competitor_max_comparisons:0,
      old_unit_margin_comparisons:0,positive_margin_comparisons:0,new_unit_margin_comparisons:0,
      arithmetic:{attempted:0,admitted:0,returned:0,validated:0,by_kind:{}},
      base64_decodes:0,f32_decodes:0,new_dots:0,old_margin_recomputations:0,rne_calls:0,
      solver_calls:0,model_calls:0,npz_decodes:0,file_reads:0,cpu_seconds:null,peak_rss_bytes:null
    });
    try {
      must(plain(packet),"PACKET_OBJECT");
      const keys=["affine_input_json","bound_json","bound_receipt_json","old_results_json"];
      same(Object.keys(packet).sort(),keys,"PACKET_KEYS");
      let total=0;for(const k of keys){must(typeof packet[k]==="string","PACKET_STRING_FIELDS");total+=packet[k].length;}
      must(total<=LIMITS.inputCharacters,"TOTAL_INPUT_CHARACTER_CAP");
      const input=readJSON(packet.affine_input_json,PINS.affine,"AFFINE",trace);
      const old=readJSON(packet.old_results_json,PINS.old,"OLD_RESULTS",trace);
      const bound=readJSON(packet.bound_json,PINS.bound,"BOUND",trace);
      const receipt=readJSON(packet.bound_receipt_json,PINS.bound_receipt,"BOUND_RECEIPT",trace);
      bindTop(input,old,bound,receipt,trace);
      const records=bindChains(input,old,trace);
      trace.phase="exact_teacher_transfer";
      const scale=op(trace,"constant_shift",()=>1n<<298n);
      const denominator=op(trace,"constant_multiply",()=>131071n*scale);
      const outputs=[];
      const chainPass=[true,true,true,true],chainUnit=[true,true,true,true];
      let numericPositive=0,numericUnit=0,conditionalPositive=0,conditionalUnit=0;
      for(const rec of records) {
        const i=rec.index,targetIndex=ROWS.indexOf(rec.target),col=32+i;
        must(targetIndex>=0,"TARGET_IN_EDITED_ROWS");
        const desired=[],oldDelta=[],rawBounds=[],cValues=[];
        let relevantOverflow=true;
        for(let row=0;row<3;row++) {
          const d=f64Units(input.wanted_delta_f64[i][row],trace);
          const q=rationalUnits(rec.teacher.target_logits_change.edited_differences_exact[row],trace);
          const n=boundNumerator(bound.result.all_increment_error_numerators[row][col],trace);
          const ps=bound.result.parent_no_overflow_sufficient[row][col];
          const cs=bound.result.candidate_no_overflow_sufficient[row][col];
          must(typeof ps==="boolean"&&typeof cs==="boolean","TEACHER_OVERFLOW_BOOLEAN");
          trace.inherited_teacher_overflow_boolean_checks+=2;
          if(!ps||!cs)relevantOverflow=false;
          const difference=op(trace,"desired_minus_old_native",()=>d-q);
          const mismatch=op(trace,"absolute_mismatch_weight",()=>131071n*abs(difference));
          const c=op(trace,"old_to_new_bound_add",()=>n+mismatch);
          desired.push(hx(d));oldDelta.push(hx(q));rawBounds.push(hx(n));cValues.push(c);
        }
        const margin=rationalUnits(rec.teacher.native_margin.margin_exact,trace);
        trace.old_unit_margin_comparisons++;must(margin>=scale,"OLD_EXACT_UNIT_MARGIN");
        let competitorMax=0n;
        for(let row=0;row<3;row++) if(row!==targetIndex) {
          trace.edited_competitor_max_comparisons++;
          if(cValues[row]>competitorMax)competitorMax=cValues[row];
        }
        const mScaled=op(trace,"margin_scale",()=>131071n*margin);
        const afterTarget=op(trace,"margin_subtract",()=>mScaled-cValues[targetIndex]);
        const lower=op(trace,"margin_subtract",()=>afterTarget-competitorMax);
        trace.positive_margin_comparisons++;const positive=lower>0n;
        trace.new_unit_margin_comparisons++;const unit=lower>=denominator;
        const applicable=relevantOverflow&&bound.result.daz_original_input_gate===true;
        if(positive)numericPositive++;if(unit)numericUnit++;
        if(positive&&applicable)conditionalPositive++;else chainPass[rec.chain]=false;
        if(unit&&applicable)conditionalUnit++;else chainUnit[rec.chain]=false;
        outputs.push({
          index:i,id:rec.label,chain:rec.chain,step:rec.step,target_token:rec.target,
          target_row_index:targetIndex,teacher_call_id:65+i,old_free_call_id:109+i,
          input_ids:rec.tf.input_ids.slice(),hidden_sha256:rec.tf.hidden_sha256,
          old_teacher_logits_sha256:rec.tf.logits_sha256,
          old_parent_logits_sha256:rec.teacher.target_logits_change.before_logits_sha256,
          old_outside_logits_sha256:rec.teacher.target_logits_change.outside_sha256,
          desired_units:desired,old_native_delta_units:oldDelta,
          inherited_bound_numerators:rawBounds,old_to_new_error_numerators:cValues.map(hx),
          old_margin_units:hx(margin),maximum_edited_competitor_error_numerator:hx(competitorMax),
          new_margin_lower_numerator:hx(lower),
          relevant_teacher_dot_conditions:applicable,numeric_lower_strictly_positive:positive,
          numeric_lower_at_least_one:unit,conditional_raw_argmax_sufficient:positive&&applicable,
          conditional_unit_margin_sufficient:unit&&applicable
        });
      }

      must(trace.desired_f64_validated===36&&trace.old_dyadic_validated===48&&
        trace.bound_numerator_validated===36&&trace.inherited_teacher_overflow_boolean_checks===72&&
        trace.edited_competitor_max_comparisons===24&&trace.old_unit_margin_comparisons===12&&
        trace.positive_margin_comparisons===12&&trace.new_unit_margin_comparisons===12&&
        trace.arithmetic.attempted===146&&trace.arithmetic.returned===146&&
        trace.arithmetic.validated===146,"FIXED_TRANSFER_WORK_COMPLETION");
      const allGreedy=conditionalPositive===12,allUnit=conditionalUnit===12;
      const result={
        schema:VERSION+".result",
        status:allGreedy?"conditional_four_sequence_transfer_sufficient":"not_established",
        input_identities:JSON.parse(JSON.stringify(PINS)),
        units_power:-298,denominator:{odd_integer:"131071",power_of_two:298},
        integer_encoding:"canonical signed lowercase hexadecimal without 0x",
        edited_rows:ROWS.slice(),eos_token:0,teacher_prefix_count:12,
        old_forward_metadata_scope:"24 selected completed records out of sealed 152-call catalog; no replay",
        basic_bound_status:bound.result.status,
        basic_protection_bound_pass_count:bound.result.protection_bound_pass_count,
        basic_protection_bound_total:192,
        basic_protection_gate_used_to_accept_teacher:false,
        numeric_positive_margin_count:numericPositive,
        numeric_unit_margin_count:numericUnit,
        conditional_argmax_sufficient_count:conditionalPositive,
        conditional_unit_margin_sufficient_count:conditionalUnit,
        conditional_four_sequences_including_eos:allGreedy,
        conditional_original_teacher_unit_margin:allUnit,
        chains:TARGETS.map((tokens,g)=>({
          id:"target_0"+(g+1),target_ids:tokens.slice(),generation_cap:3,
          conditional_sequence_including_eos:chainPass[g],
          conditional_all_unit_margins:chainUnit[g]
        })),
        prefixes:outputs,
        required_external_conditions:{
          old_delta_parent_anchor_is_the_parent_native_output_covered_by_bound:true,
          same_captured_f32_hidden_at_each_corresponding_prefix:true,
          basic_fp32_tree_precision_underflow_and_no_bias_contract:true,
          all_unedited_native_scores_identical_to_old_kl_on_same_hidden_and_graph:true,
          same_prompt_ids_and_corresponding_cache_state:true,
          greedy_uses_these_raw_scores_without_new_processors_or_sampling:true,
          three_steps_complete_without_resource_or_other_stop_failure:true,
          eos_id_zero_and_same_stop_rule:true
        },
        external_execution_conditions_verified_here:false,
        new_native_generation_executed:false,new_native_teacher_execution_completed:false,
        actual_original_scientific_gates_verified:false,
        no_statement_of_new_native_protection:true,
        no_statement_of_global_or_unseen_prefix_behavior:true,
        computation_scope:"exact arithmetic transfer of sealed pointwise bounds and old metadata only",
        new_dot_calls:0,f32_decodes:0,rne_calls:0,solver_calls:0,forward_calls:0,npz_decodes:0
      };
      trace.phase="output";trace.status="returned";trace.returned=1;trace.validated=1;
      const envelope={result,trace};
      must(utf8(JSON.stringify(envelope)).length<=LIMITS.outputBytes,"OUTPUT_BYTE_CAP");
      return envelope;
    } catch(error) {
      trace.returned=0;trace.validated=0;trace.status="failed";
      trace.error={name:String(error&&error.name||"Error").slice(0,80),
        code:String(error&&error.code||error&&error.name||"Error").slice(0,120)};
      throw error;
    }
  }
  return Object.freeze({version:VERSION,limits:LIMITS,check});
}
