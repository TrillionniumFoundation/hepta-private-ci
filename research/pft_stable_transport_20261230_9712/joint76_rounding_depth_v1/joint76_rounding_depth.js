// Source-only preparation. No scientific call is made by this declaration.
function createJoint76RoundingDepthV8() {
  "use strict";
  const VERSION="pft.joint76.rounding-depth-budget.v1";
  const LIMITS=Object.freeze({inputCharacters:114596,outputBytes:131072,
    arithmetic:10000,integerBits:2048,hMin:1,hMax:128,fixedDepth:8});
  const PINS={
    bound:{bytes:62901,sha256:"0396517802b6366f467c01267745cde6ace7e22a6ad8268b6a3f8011dd9e27ad"},
    diagnostic:{bytes:51695,sha256:"e1acaaf4e9193d930f92e12e420e7fdd3242e1501168e1b609c7f1f3da8b0269"}
  };
  class InputRejected extends Error {
    constructor(code){super(code);this.name="InputRejected";this.code=code;}
  }
  class BudgetExceeded extends Error {
    constructor(code){super(code);this.name="ArithmeticBudgetExceeded";this.code=code;}
  }
  const must=(ok,code)=>{if(!ok)throw new InputRejected(code);};
  const plain=x=>x!==null&&typeof x==="object"&&!Array.isArray(x)&&Object.getPrototypeOf(x)===Object.prototype;
  const same=(a,b,code)=>must(JSON.stringify(a)===JSON.stringify(b),code);
  const abs=x=>x<0n?-x:x;
  const bits=x=>x===0n?0:abs(x).toString(2).length;
  const hx=x=>x.toString(16);
  function op(t,kind,fn){
    const w=t.arithmetic;w.attempted++;
    if(w.admitted>=LIMITS.arithmetic)throw new BudgetExceeded("ARITHMETIC_CAP");
    w.admitted++;w.by_kind[kind]=(w.by_kind[kind]||0)+1;
    const x=fn();w.returned++;
    if(typeof x!=="bigint"||bits(x)>LIMITS.integerBits)throw new BudgetExceeded("INTEGER_BIT_CAP");
    w.validated++;return x;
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


  function pinnedJSON(raw,pin,label,t){
    must(typeof raw==="string"&&raw.length<=pin.bytes,label+"_TEXT_CAP");
    for(const c of raw){const u=c.codePointAt(0);must(u<0xd800||u>0xdfff,label+"_SURROGATE");}
    const bytes=utf8(raw);t.hash_attempted++;t.hash_bytes_attempted+=bytes.length;
    const digest=sha256Bytes(bytes);t.hash_returned++;t.hash_bytes_returned+=bytes.length;
    must(bytes.length===pin.bytes&&digest===pin.sha256,label+"_IDENTITY");t.hash_validated++;
    t.json_attempted++;const value=JSON.parse(raw);t.json_returned++;
    must(plain(value),label+"_OBJECT");t.json_validated++;return value;
  }
  function hexValue(text,signed,cap,kind,t){
    const count=t.integer_parses[kind];count.attempted++;
    must(typeof text==="string"&&text.length<=Math.ceil(cap/4)+1&&
      (signed?/^-?(0|[1-9a-f][0-9a-f]*)$/:/^(0|[1-9a-f][0-9a-f]*)$/).test(text)&&text!=="-0",
      "CANONICAL_INTEGER_HEX");
    const negative=text[0]==="-",body=negative?text.slice(1):text;
    let value=BigInt("0x"+body);if(negative)value=-value;count.returned++;
    must(bits(value)<=cap&&value.toString(16)===text,"INTEGER_INPUT_BIT_CAP");
    count.validated++;return value;
  }
  function shape(x,code){
    must(Array.isArray(x)&&x.length===3&&x.every(r=>Array.isArray(r)&&r.length===76),code);
  }
  function bindInputs(bound,diagnostic,t){
    must(plain(bound.result)&&plain(bound.trace),"BOUND_ENVELOPE");
    const b=bound.result,w=bound.trace;
    must(b.schema==="pft.joint76.conditional-fp32-dot-bound.v1.result"&&
      b.status==="not_established"&&b.protection_bound_pass_count===0&&b.protection_bound_total===192,
      "LEGACY_STATUS_PRESERVED");
    must(w.schema==="pft.joint76.conditional-fp32-dot-bound.v1.trace"&&w.attempted===1&&
      w.returned===1&&w.validated===1&&w.status==="returned"&&
      w.arithmetic.attempted===118757&&w.arithmetic.returned===118757&&w.arithmetic.validated===118757,
      "LEGACY_COMPLETION");
    must(w.lineage_metadata_validated===true&&w.capsule_metadata_validated===true,"LEGACY_LINEAGE");
    must(b.input_identities.diagnostics.bytes===PINS.diagnostic.bytes&&
      b.input_identities.diagnostics.sha256===PINS.diagnostic.sha256,"DIAGNOSTICS_BINDING");
    must(b.input_identities.candidate.bytes===1536&&
      b.input_identities.candidate.sha256==="3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7"&&
      b.input_identities.affine_input.bytes===86463&&
      b.input_identities.affine_input.sha256==="1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316",
      "FIXED_CANDIDATE_AND_AFFINE");
    must(diagnostic.schema==="pft.joint76.storage-draft-result.v1"&&
      diagnostic.integer_matrix_encoding==="canonical_signed_hex"&&diagnostic.residual_unit_power===-298&&
      diagnostic.dtype==="ieee754-binary32-little-endian","DIAGNOSTIC_CONTRACT");
    same(diagnostic.shape,[3,128],"DIAGNOSTIC_SHAPE");same(diagnostic.head_row_ids,[0,2502,4797],"DIAGNOSTIC_ROWS");
    same(b.shape,[3,76],"BOUND_SHAPE");same(b.head_row_ids,[0,2502,4797],"BOUND_ROWS");
    must(b.column_order==="old protect32, original teacher12, exposed parent32"&&
      diagnostic.column_order===b.column_order&&b.product_sum_unit_power===-298&&
      b.inherited_residual_unit_power===-298,"COMMON_ORDER_AND_UNITS");
    same(b.all_increment_error_denominator,{odd_integer:"131071",power_of_two:298},"LEGACY_DENOMINATOR");
    for(const key of ["parent_abs_product_sums","candidate_abs_product_sums","all_increment_error_numerators",
      "parent_no_overflow_sufficient","candidate_no_overflow_sufficient"])shape(b[key],"LEGACY_MATRIX_SHAPE");
    shape(diagnostic.all_228_residual_numerators,"RESIDUAL_MATRIX_SHAPE");
    must(typeof b.daz_original_input_gate==="boolean"&&
      Number.isSafeInteger(b.original_nonzero_subnormal_count)&&b.original_nonzero_subnormal_count>=0&&
      b.daz_original_input_gate===(b.original_nonzero_subnormal_count===0)&&
      b.original_nonzero_subnormal_count===w.nonzero_subnormal_inputs,"INHERITED_DAZ_GATE");
    let allOverflow=true;
    for(let row=0;row<3;row++)for(let col=0;col<76;col++){
      const p=b.parent_no_overflow_sufficient[row][col],c=b.candidate_no_overflow_sufficient[row][col];
      must(typeof p==="boolean"&&typeof c==="boolean","INHERITED_OVERFLOW_BOOLEAN");
      t.inherited_overflow_boolean_checks+=2;if(!p||!c)allOverflow=false;
    }
    must(allOverflow===b.no_overflow_sufficient_all_456,"INHERITED_OVERFLOW_AGREEMENT");
    t.input_bindings_validated=true;
    return {overflow:allOverflow,noDAZ:b.daz_original_input_gate};
  }

  function check(packet,trace){
    must(plain(trace)&&Object.keys(trace).length===0,"EMPTY_PLAIN_TRACE_REQUIRED");
    const counts=()=>({attempted:0,returned:0,validated:0});
    Object.assign(trace,{schema:VERSION+".trace",attempted:1,returned:0,validated:0,
      status:"entered",phase:"input",hash_attempted:0,hash_returned:0,hash_validated:0,
      hash_bytes_attempted:0,hash_bytes_returned:0,json_attempted:0,json_returned:0,json_validated:0,
      integer_parses:{parent_sum:counts(),candidate_sum:counts(),residual:counts(),legacy_bound:counts()},
      arithmetic:{attempted:0,admitted:0,returned:0,validated:0,by_kind:{}},
      inherited_overflow_boolean_checks:0,legacy_denominator_identity_checks:0,
      legacy_numerator_identity_checks:0,protection_triangle_checks:0,
      euclidean_divisions_attempted:0,euclidean_divisions_returned:0,euclidean_divisions_validated:0,
      negative_remainder_adjustments:0,max_depth_witness_checks:0,successor_witness_checks:0,
      fixed8_direct_checks:0,fixed8_linearised_checks:0,fixed8_budget_agreement_checks:0,
      shared_minimum_comparisons:0,all_increment_bounds_completed:0,
      f32_decodes:0,new_dot_products:0,new_absolute_products:0,residual_recomputations:0,
      rne_calls:0,solver_calls:0,model_calls:0,npz_decodes:0,file_reads:0,
      cpu_seconds:null,peak_rss_bytes:null});
    try{
      must(plain(packet),"PACKET_OBJECT");
      same(Object.keys(packet).sort(),["bound_json","diagnostics_json"],"PACKET_KEYS");
      must(typeof packet.bound_json==="string"&&typeof packet.diagnostics_json==="string"&&
        packet.bound_json.length+packet.diagnostics_json.length<=LIMITS.inputCharacters,"TOTAL_INPUT_CAP");
      const bound=pinnedJSON(packet.bound_json,PINS.bound,"BOUND",trace);
      const diagnostic=pinnedJSON(packet.diagnostics_json,PINS.diagnostic,"DIAGNOSTIC",trace);
      const inherited=bindInputs(bound,diagnostic,trace),b=bound.result;
      trace.phase="depth_budget";
      const U=op(trace,"constant_shift",()=>1n<<24n);
      const T=op(trace,"constant_shift",()=>1n<<298n);
      const etaUnits=op(trace,"constant_shift",()=>1n<<172n);
      const underCoeff=op(trace,"constant_multiply",()=>510n*U);
      const underflow=op(trace,"constant_multiply",()=>underCoeff*etaUnits);
      const c8=op(trace,"constant_subtract",()=>U-8n);
      const c128=op(trace,"constant_subtract",()=>U-128n);
      const den8=op(trace,"constant_multiply",()=>c8*T);
      const den128=op(trace,"constant_multiply",()=>c128*T);
      const oldDen=op(trace,"constant_multiply",()=>131071n*T);
      const scaledOldDen=op(trace,"constant_multiply",()=>128n*oldDen);
      const protectedUnderflow=op(trace,"constant_multiply",()=>2550000n*etaUnits);
      trace.legacy_denominator_identity_checks++;must(den128===scaledOldDen,"H128_DENOMINATOR_IDENTITY");
      const bounds8=[],protectionPass=[],depthBudgets=[],witnesses=[];
      let sharedMinimum=128,passCount=0;
      for(let row=0;row<3;row++){
        const rowBounds=[],rowPass=[],rowDepth=[];
        for(let col=0;col<76;col++){
          const sp=hexValue(b.parent_abs_product_sums[row][col],false,561,"parent_sum",trace);
          const sc=hexValue(b.candidate_abs_product_sums[row][col],false,561,"candidate_sum",trace);
          const signedR=hexValue(diagnostic.all_228_residual_numerators[row][col],true,563,"residual",trace);
          const oldN=hexValue(b.all_increment_error_numerators[row][col],false,581,"legacy_bound",trace);
          const R=abs(signedR);
          const S=op(trace,"combine_absolute_sums",()=>sp+sc);
          const r8=op(trace,"h8_residual_weight",()=>c8*R);
          const s8=op(trace,"h8_sum_weight",()=>8n*S);
          const n8a=op(trace,"h8_add",()=>r8+s8);
          const n8=op(trace,"h8_add",()=>n8a+underflow);
          const r128=op(trace,"h128_residual_weight",()=>c128*R);
          const s128=op(trace,"h128_sum_weight",()=>128n*S);
          const n128a=op(trace,"h128_add",()=>r128+s128);
          const n128=op(trace,"h128_add",()=>n128a+underflow);
          const oldScaled=op(trace,"legacy_numerator_scale",()=>128n*oldN);
          trace.legacy_numerator_identity_checks++;must(n128===oldScaled,"H128_NUMERATOR_IDENTITY");
          rowBounds.push(hx(n8));trace.all_increment_bounds_completed++;
          if(col>=32&&col<44)continue;
          trace.protection_triangle_checks++;must(S>=R,"PROTECTION_ABSOLUTE_SUM_DOMINATES_RESIDUAL");
          const difference=op(trace,"protection_difference",()=>S-R);
          const cScale=op(trace,"protection_c_scale",()=>5000n*difference);
          const C=op(trace,"protection_c_add",()=>cScale+T);
          const rScale=op(trace,"protection_r_scale",()=>5000n*R);
          const aFirst=op(trace,"protection_a_subtract",()=>T-rScale);
          const aInner=op(trace,"protection_a_subtract",()=>aFirst-protectedUnderflow);
          const A=op(trace,"protection_a_scale",()=>U*aInner);
          must(C>0n,"POSITIVE_DEPTH_DENOMINATOR");
          trace.euclidean_divisions_attempted++;
          let q=op(trace,"depth_quotient_trunc",()=>A/C);
          let remainder=op(trace,"depth_remainder_trunc",()=>A%C);
          if(remainder<0n){
            q=op(trace,"euclidean_quotient_adjust",()=>q-1n);
            remainder=op(trace,"euclidean_remainder_adjust",()=>remainder+C);
            trace.negative_remainder_adjustments++;
          }
          trace.euclidean_divisions_returned++;
          const reconstructedProduct=op(trace,"division_witness_multiply",()=>q*C);
          const reconstructed=op(trace,"division_witness_add",()=>reconstructedProduct+remainder);
          must(reconstructed===A&&remainder>=0n&&remainder<C,"EUCLIDEAN_DIVISION_WITNESS");
          trace.euclidean_divisions_validated++;
          const hMax=A<0n||q<1n?0:q>=128n?128:Number(q);
          const maxLHS=op(trace,"max_depth_witness_multiply",()=>BigInt(hMax)*C);
          trace.max_depth_witness_checks++;
          must(hMax===0?C>A:maxLHS<=A,"MAX_DEPTH_FEASIBILITY_WITNESS");
          let nextLHS=null;
          if(hMax<128){
            nextLHS=op(trace,"successor_witness_multiply",()=>BigInt(hMax+1)*C);
            trace.successor_witness_checks++;must(nextLHS>A,"MAX_DEPTH_SUCCESSOR_WITNESS");
          }
          const directLHS=op(trace,"fixed8_direct_threshold",()=>5000n*n8);
          const linearisedLHS=op(trace,"fixed8_linearised_threshold",()=>8n*C);
          trace.fixed8_direct_checks++;const pass8=directLHS<=den8;
          trace.fixed8_linearised_checks++;const linearPass=linearisedLHS<=A;
          trace.fixed8_budget_agreement_checks++;
          must(pass8===linearPass&&pass8===(hMax>=8),"DEPTH8_THREE_WAY_AGREEMENT");
          if(pass8)passCount++;
          trace.shared_minimum_comparisons++;
          if(hMax<sharedMinimum)sharedMinimum=hMax;
          rowPass.push(pass8);rowDepth.push(hMax);
          witnesses.push({row,column:col,A:hx(A),C:hx(C),floor_quotient:hx(q),
            euclidean_remainder:hx(remainder),h_max:hMax});
        }
        bounds8.push(rowBounds);protectionPass.push(rowPass);depthBudgets.push(rowDepth);
      }

      const expectedActions=4980+2*trace.negative_remainder_adjustments+trace.successor_witness_checks;
      must(trace.arithmetic.attempted===expectedActions&&trace.arithmetic.returned===expectedActions&&
        trace.arithmetic.validated===expectedActions&&expectedActions<=5556,"FIXED_ARITHMETIC_ACCOUNTING");
      for(const count of Object.values(trace.integer_parses))
        must(count.attempted===228&&count.returned===228&&count.validated===228,"INTEGER_PARSE_COMPLETION");
      must(trace.legacy_denominator_identity_checks===1&&trace.legacy_numerator_identity_checks===228&&
        trace.all_increment_bounds_completed===228&&trace.protection_triangle_checks===192&&
        trace.euclidean_divisions_validated===192&&trace.max_depth_witness_checks===192&&
        trace.fixed8_direct_checks===192&&trace.fixed8_linearised_checks===192&&
        trace.fixed8_budget_agreement_checks===192&&trace.shared_minimum_comparisons===192&&
        trace.inherited_overflow_boolean_checks===456,"FIXED_DEPTH_WORK_COMPLETION");
      must((passCount===192)===(sharedMinimum>=8),"SHARED_DEPTH8_AGREEMENT");
      const applicability=inherited.overflow&&inherited.noDAZ;
      const sufficient=applicability&&passCount===192;
      const result={
        schema:VERSION+".result",
        status:sufficient?"conditional_depth8_protection_sufficient":"not_established",
        input_identities:JSON.parse(JSON.stringify(PINS)),
        source_bound_tree:"a60c76cd8ebbacca59e17b62a9c145a6ecb97292",
        edited_rows:[0,2502,4797],all_bounds_shape:[3,76],
        column_order:"old protect32, original teacher12, exposed parent32",
        protection_matrix_order:"old protect32 followed by exposed parent32",
        original_residual_and_abs_product_sum_unit_power:-298,
        integer_encoding:"canonical signed lowercase hexadecimal without 0x",
        U_decimal:U.toString(),eta_in_product_units:hx(etaUnits),
        fixed_h:8,
        fixed_h8_denominator:{integer:c8.toString(),power_of_two:298},
        all_228_h8_increment_bound_numerators:bounds8,
        protection_threshold:{numerator:"1",denominator:"5000"},
        h8_protection_pass_matrix:protectionPass,h8_numeric_protection_pass_count:passCount,
        h8_numeric_protection_total:192,
        per_protection_h_max:depthBudgets,
        common_h_max_all_192:sharedMinimum,
        h_max_domain:{positive_integers_min:1,max:128,zero_marker:"no admitted positive depth; not a depth-zero guarantee"},
        quotient_witnesses:witnesses,
        quotient_witness_contract:"A=q*C+remainder, 0<=remainder<C; q=floor(A/C)",
        h128_numerator_scale_identity_count:228,h128_denominator_scale_identity:true,
        legacy_h128_bound_status:b.status,legacy_h128_protection_pass_count:b.protection_bound_pass_count,
        legacy_h128_protection_total:192,legacy_result_rewritten:false,
        inherited_all_456_no_overflow_sufficient:inherited.overflow,
        inherited_original_input_no_DAZ_loss:inherited.noDAZ,
        conditional_fixed_h8_sufficient:sufficient,
        required_external_contract:{
          each_dot_product_term_used_once:true,binary_sum_tree_or_compatible_fma:true,
          maximum_roundings_on_each_original_term_path_at_most_8:true,
          no_more_than_255_additive_rounding_error_nodes_per_dot:true,
          full_precision_binary32_nearest_and_prior_underflow_contract:true,
          same_captured_f32_hidden_for_parent_and_candidate:true,
          logits_compared_as_exact_stored_real_values:true,no_extra_bias_or_arithmetic:true
        },
        balanced_tree_interpretation:"128 separate rounded F32 products plus seven balanced addition levels",
        actual_kernel_depth_verified:false,native_protection_verified:false,
        external_fp32_contract_verified:false,body_or_hidden_equality_proven:false,
        outside_logits_unchanged_proven:false,teacher_argmax_or_margin_proven:false,
        eos_or_generation_proven:false,teacher_margin_transfer_performed:false,
        new_dots:0,f32_decodes:0,residual_recomputations:0,rne_calls:0,
        solver_calls:0,model_calls:0,npz_decodes:0,
        scope:"fixed h=8 conditional head-only roundoff bounds and direct integer depth budgets; no native execution"
      };
      trace.phase="output";trace.status="returned";trace.returned=1;trace.validated=1;
      const envelope={result,trace};
      must(utf8(JSON.stringify(envelope)).length<=LIMITS.outputBytes,"OUTPUT_BYTE_CAP");
      return envelope;
    }catch(error){
      trace.returned=0;trace.validated=0;trace.status="failed";
      trace.error={name:String(error&&error.name||"Error").slice(0,80),
        code:String(error&&error.code||error&&error.name||"Error").slice(0,120)};
      throw error;
    }
  }
  return Object.freeze({version:VERSION,limits:LIMITS,check});
}
