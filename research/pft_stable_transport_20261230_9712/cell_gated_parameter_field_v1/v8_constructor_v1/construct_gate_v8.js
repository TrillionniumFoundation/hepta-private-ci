/* Source-only. Definitions only: no factory call, numeric execution, clock or I/O. */
function createCellGateConstructorV8() {
  "use strict";
  const EXPECT = Object.freeze({
    affine: {bytes:86463,sha256:"1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316"},
    rules: {bytes:2391,sha256:"4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01"},
    identities: {bytes:14501,sha256:"b90e6a16ac2c2a52c50eedeec90ebf9e0db13ebe2a0cf0ac3dbf71e4b5d956b2"},
    capsule: {bytes:42008,sha256:"77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8"},
    patch: {bytes:1536,sha256:"3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7"}
  });
  const ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  let used = false;
  class Rejection extends Error {
    constructor(code, detail=null) { super(code); this.code=code; this.detail=detail; }
  }
  function need(value, code, detail=null) { if (!value) throw new Rejection(code,detail); }
  function plain(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value) &&
      (Object.getPrototypeOf(value)===Object.prototype || Object.getPrototypeOf(value)===null);
  }
  function keys(value, names) {
    return plain(value) && Object.keys(value).sort().join("|")===names.slice().sort().join("|");
  }
  function utf8(text) {
    need(typeof text==="string" && text.length<=262144,"TEXT_INPUT_CAP");
    const out=[];
    for (const ch of text) {
      const n=ch.codePointAt(0);
      need(!(n>=0xd800 && n<=0xdfff),"UTF8_SURROGATE");
      if (n<128) out.push(n);
      else if(n<2048) out.push(192|(n>>6),128|(n&63));
      else if(n<65536) out.push(224|(n>>12),128|((n>>6)&63),128|(n&63));
      else out.push(240|(n>>18),128|((n>>12)&63),128|((n>>6)&63),128|(n&63));
    }
    need(out.length<=262144,"UTF8_BYTE_CAP");
    return new Uint8Array(out);
  }
  function encode64(raw) {
    let answer="";
    for(let i=0;i<raw.length;i+=3) {
      const a=raw[i], b=i+1<raw.length?raw[i+1]:0, c=i+2<raw.length?raw[i+2]:0;
      const word=(a<<16)|(b<<8)|c;
      answer+=ALPHABET[(word>>>18)&63]+ALPHABET[(word>>>12)&63]+
        (i+1<raw.length?ALPHABET[(word>>>6)&63]:"=")+
        (i+2<raw.length?ALPHABET[word&63]:"=");
    }
    return answer;
  }
  function decode64(text, expectedSize, trace) {
    need(typeof text==="string" && text.length===4*Math.ceil(expectedSize/3) &&
      /^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(text),
      "BASE64_SHAPE");
    trace.base64_decodes_attempted++;
    const out=new Uint8Array(expectedSize); let at=0;
    for(let i=0;i<text.length;i+=4) {
      const a=ALPHABET.indexOf(text[i]),b=ALPHABET.indexOf(text[i+1]);
      const c=text[i+2]==="="?0:ALPHABET.indexOf(text[i+2]);
      const d=text[i+3]==="="?0:ALPHABET.indexOf(text[i+3]);
      const word=(a<<18)|(b<<12)|(c<<6)|d;
      if(at<out.length) out[at++]=(word>>>16)&255;
      if(at<out.length) out[at++]=(word>>>8)&255;
      if(at<out.length) out[at++]=word&255;
    }
    need(at===expectedSize && encode64(out)===text,"CANONICAL_BASE64");
    trace.base64_decodes_returned++;
    trace.base64_bytes_returned+=out.length;
    return out;
  }
  function same(a,b) {
    if(a===b) return true;
    if(Array.isArray(a) && Array.isArray(b))
      return a.length===b.length && a.every((v,i)=>same(v,b[i]));
    if(plain(a) && plain(b)) {
      const ka=Object.keys(a).sort(),kb=Object.keys(b).sort();
      return same(ka,kb) && ka.every(k=>same(a[k],b[k]));
    }
    return false;
  }

function sha256Bytes(raw){need(raw instanceof Uint8Array && raw.length<=262144,"BYTE_HASH_CAP");const b=Array.from(raw),len=b.length,bitlen=len*8;b.push(128);while(b.length%64!==56)b.push(0);const high=Math.floor(bitlen/4294967296),low=bitlen>>>0;for(const x of [high,low])for(let n=24;n>=0;n-=8)b.push((x>>>n)&255);
const K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
const H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19],R=(x,n)=>(x>>>n)|(x<<(32-n));
for(let j=0;j<b.length;j+=64){const w=[];for(let i=0;i<16;i++){const k=j+4*i;w[i]=((b[k]<<24)|(b[k+1]<<16)|(b[k+2]<<8)|b[k+3])>>>0;}for(let i=16;i<64;i++){const s0=R(w[i-15],7)^R(w[i-15],18)^(w[i-15]>>>3),s1=R(w[i-2],17)^R(w[i-2],19)^(w[i-2]>>>10);w[i]=(w[i-16]+s0+w[i-7]+s1)>>>0;}let [a,c,d,e,f,g,h,z]=H;for(let i=0;i<64;i++){const t1=(z+(R(f,6)^R(f,11)^R(f,25))+((f&g)^(~f&h))+K[i]+w[i])>>>0,t2=((R(a,2)^R(a,13)^R(a,22))+((a&c)^(a&d)^(c&d)))>>>0;z=h;h=g;g=f;f=(e+t1)>>>0;e=d;d=c;c=a;a=(t1+t2)>>>0;}for(const [i,x]of [a,c,d,e,f,g,h,z].entries())H[i]=(H[i]+x)>>>0;}return H.map(x=>x.toString(16).padStart(8,"0")).join("");}


  function identity(raw,trace) {
    trace.hashes_attempted++;
    const value={bytes:raw.length,sha256:sha256Bytes(raw)};
    trace.hashes_returned++;trace.bytes_hashed+=raw.length;
    return value;
  }
  function pinnedText(text,expected,trace) {
    need(typeof text==="string" && text.length<=150000,"INPUT_TEXT_CAP");
    const raw=utf8(text), found=identity(raw,trace);
    need(same(found,expected),"FIXED_TEXT_PIN",{expected,observed:found});
    return JSON.parse(text);
  }
  function qop(trace,kind,operation) {
    need(trace.quantization_primitive_attempted<600000,"QUANTIZATION_PRIMITIVE_CAP");
    trace.quantization_primitive_attempted++;
    const value=operation();
    trace.quantization_primitive_returned++;
    trace.quantization_primitive_by_kind[kind]=(trace.quantization_primitive_by_kind[kind]||0)+1;
    return value;
  }
  function arithmetic(trace,kind,operation) {
    need(trace.distance_arithmetic_attempted<300000,"DISTANCE_ARITHMETIC_CAP");
    trace.distance_arithmetic_attempted++;
    const value=operation();
    trace.distance_arithmetic_returned++;
    trace.distance_arithmetic_by_kind[kind]=(trace.distance_arithmetic_by_kind[kind]||0)+1;
    return value;
  }
  function branch(trace,name) {trace.rounding_branches[name]=(trace.rounding_branches[name]||0)+1;}
  function quantize(row,trace) {
    need(row instanceof Uint8Array && row.length===512,"ANCHOR_ROW_LENGTH");
    need(trace.vectors_attempted<76,"VECTOR_CAP");trace.vectors_attempted++;
    const out=[];
    const o=(kind,fn)=>qop(trace,kind,fn);
    for(let i=0;i<128;i++) {
      need(trace.f32_words_attempted<9728,"F32_WORD_CAP");trace.f32_words_attempted++;
      const a=BigInt(row[4*i]),b=BigInt(row[4*i+1]),c=BigInt(row[4*i+2]),d=BigInt(row[4*i+3]);
      trace.byte_to_bigint_conversions+=4;
      const word=o("or",()=>o("or",()=>o("or",()=>a|o("left_shift",()=>b<<8n))|
        o("left_shift",()=>c<<16n))|o("left_shift",()=>d<<24n));
      trace.f32_words_decoded++;
      const mag=o("and",()=>word&0x7fffffffn);
      if(o("compare",()=>mag>=0x7f800000n))
        return {values:null,invalid:{reason:"nonfinite",index:i,raw_word_hex:word.toString(16).padStart(8,"0")}};
      if(o("compare",()=>mag>0x43800000n))
        return {values:null,invalid:{reason:"outside_abs_256",index:i,raw_word_hex:word.toString(16).padStart(8,"0")}};
      const exponent=o("and",()=>o("right_shift",()=>word>>23n)&255n);
      const fraction=o("and",()=>word&0x7fffffn);
      let value;
      if(o("compare",()=>exponent===0n)) {
        value=0n;branch(trace,o("compare",()=>fraction===0n)?"signed_zero":"subnormal_zero");
      } else {
        const m=o("add",()=>8388608n+fraction);
        const shift=o("subtract",()=>exponent-134n);
        if(o("compare",()=>shift>=0n)) {
          need(shift<=1n,"LEFT_SHIFT_BOUND");
          value=o("left_shift",()=>m<<shift);branch(trace,"exact_left_or_zero_shift");
        } else {
          const n=o("negate",()=>-shift);
          if(o("compare",()=>n>=25n)) {
            value=0n;branch(trace,"right_shift_at_least25_zero");
          } else {
            need(n>=1n && n<=24n,"RIGHT_SHIFT_BOUND");
            const quotient=o("right_shift",()=>m>>n);
            const remainder=o("subtract",()=>m-o("left_shift",()=>quotient<<n));
            const half=o("left_shift",()=>1n<<o("subtract",()=>n-1n));
            const above=o("compare",()=>remainder>half);
            const tie=o("compare",()=>remainder===half);
            const odd=o("compare",()=>o("and",()=>quotient&1n)===1n);
            const up=above||(tie&&odd);
            value=up?o("add",()=>quotient+1n):quotient;
            branch(trace,tie?(up?"half_even_up":"half_even_down"):(up?"above_half":"below_half"));
          }
        }
      }
      const negative=o("compare",()=>o("right_shift",()=>word>>31n)===1n);
      if(negative) value=o("negate",()=>-value);
      need(o("compare",()=>value>=-16777216n)&&o("compare",()=>value<=16777216n),"Q_RANGE");
      out.push(value);trace.f32_words_quantized++;
    }
    trace.vectors_quantized++;
    return {values:out,invalid:null};
  }
  function squaredDistance(a,b,trace) {
    need(a.length===128&&b.length===128,"DISTANCE_SHAPE");
    need(trace.distance_pairs_attempted<768,"DISTANCE_PAIR_CAP");trace.distance_pairs_attempted++;
    let total=0n;
    for(let j=0;j<128;j++) {
      need(trace.distance_coordinates_attempted<98304,"DISTANCE_COORDINATE_CAP");
      trace.distance_coordinates_attempted++;
      const delta=arithmetic(trace,"subtract",()=>a[j]-b[j]);
      const square=arithmetic(trace,"multiply",()=>delta*delta);
      total=arithmetic(trace,"add",()=>total+square);
      need(delta>=-33554432n && delta<=33554432n && square<=1125899906842624n &&
           total>=0n && total<=144115188075855872n,"SIGNED64_DISTANCE_BOUND");
      trace.distance_bound_groups_checked++;
      trace.distance_coordinates_completed++;
    }
    trace.distance_pairs_completed++;
    trace.maximum_distance_integer_bits=Math.max(trace.maximum_distance_integer_bits,total.toString(2).length);
    return total;
  }


  function construct(request, trace) {
    need(plain(trace)&&Object.keys(trace).length===0,"EMPTY_TRACE_REQUIRED");
    need(!used,"ONE_CONSTRUCTION_PER_FACTORY");used=true;
    Object.assign(trace,{
      schema:"pft.cell-gate.v8.trace.v1",status:"entered",calls_attempted:1,calls_returned:0,
      hashes_attempted:0,hashes_returned:0,bytes_hashed:0,input_texts_validated:0,
      base64_decodes_attempted:0,base64_decodes_returned:0,base64_bytes_returned:0,
      vectors_attempted:0,vectors_quantized:0,f32_words_attempted:0,f32_words_decoded:0,
      f32_words_quantized:0,byte_to_bigint_conversions:0,
      quantization_primitive_attempted:0,quantization_primitive_returned:0,
      quantization_primitive_by_kind:{},rounding_branches:{},
      distance_pairs_attempted:0,distance_pairs_completed:0,
      distance_coordinates_attempted:0,distance_coordinates_completed:0,
      distance_arithmetic_attempted:0,distance_arithmetic_returned:0,
      distance_arithmetic_by_kind:{},distance_bound_groups_checked:0,
      minimum_comparisons:0,radius_divisions:0,
      maximum_distance_integer_bits:0,serialized_integer_bytes:0,patch_bytes_copied:0,
      model_calls:0,tokenizer_calls:0,solver_calls:0,weight_RNE:0,
      scientific_floating_point_operations:0,new64_input_reads:0,
      cpu_seconds:null,max_rss_bytes:null,native_gated_module_executed:false
    });
    const result={
      schema:"pft.cell-gated-head.v8-construction.v1",status:"entered",completed:false,
      rule_sha256:EXPECT.rules.sha256,input_identities_sha256:EXPECT.identities.sha256,
      original_rule_tree:"04e0551c5d423bba803247ad86900c438d422f8e",
      numeric_body:null,numeric_body_base64:null,anchors:[],distance_rows_decimal:[],
      minimum_distances_decimal:[],nearest_protection_index:[],radii_decimal:[],
      collision_teacher_indices:[],centers_i32_decimal:[],
      input_pins:EXPECT,old_teacher_route_one_by_self_distance:false,
      old_protection_route_zero_by_minimum_separation:false,
      native_gated_module_executed:false,new64_used_for_rule_or_construction:false,
      architecture:"fixed Boolean field selects complete existing W0 or existing W1; no patch summation",
      execution_contract:"standard ECMAScript BigInt; no filesystem/network/process/clock",
      timing:"external Date.now observation only, if supplied by owning Root; not CPU",
      work_scope:"named quantization primitives, exact distance arithmetic, minimum comparisons and radius divisions; SHA/codec/metadata counted separately",
      error:null
    };
    try {
      need(keys(request,["affine_json","patch_base64","rules_json","identities_json"]),"REQUEST_SCHEMA");
      const rules=pinnedText(request.rules_json,EXPECT.rules,trace);trace.input_texts_validated++;
      const ids=pinnedText(request.identities_json,EXPECT.identities,trace);trace.input_texts_validated++;
      const source=pinnedText(request.affine_json,EXPECT.affine,trace);trace.input_texts_validated++;
      need(rules.schema==="pft.cell-gated-head.rule.v1" && rules.dimension===128 &&
        rules.teacher_anchors===12 && rules.development_protection_anchors===64 &&
        rules.scale===65536 && rules.domain_abs_bound===256 && rules.radius_divisor===4 &&
        same(rules.edited_row_ids,[0,2502,4797]),"RULE_VALUES");
      need(ids.schema==="pft.cell-gated-head.input-identities.v1" &&
        source.schema==="pft.exact-affine.actual-reuse-input.v1" &&
        source.source_audit_accepted===true && same(source.head_row_ids,[0,2502,4797]) &&
        same(ids.capsule,EXPECT.capsule) && same(ids.candidate_patch,EXPECT.patch),"FIXED_INPUT_SCHEMA");
      const capsule=source.capsule;
      need(capsule.schema==="pft.kl.exact-lift-reuse-capsule.v1" &&
        same(capsule.data_identity,EXPECT.capsule) &&
        Array.isArray(capsule.segments)&&capsule.segments.length===6 &&
        Array.isArray(ids.segments)&&ids.segments.length===3,"CAPSULE_SCHEMA");
      const data=decode64(capsule.data_base64,42008,trace);
      need(same(identity(data,trace),EXPECT.capsule),"CAPSULE_FULL_SHA");
      const patch=decode64(request.patch_base64,1536,trace);
      need(same(identity(patch,trace),EXPECT.patch),"CANDIDATE_PATCH_SHA");
      const teacher=[],protect=[];
      const wanted=[["teacher_hidden",12,0,6144],["protect_hidden",32,6144,16384],
                    ["parent_new32_hidden",32,25624,16384]];
      for(let segmentIndex=0;segmentIndex<3;segmentIndex++) {
        const [name,count,offset,length]=wanted[segmentIndex],meta=ids.segments[segmentIndex];
        const original=capsule.segments.filter(x=>x.name===name);
        need(meta.name===name && meta.offset===offset && meta.bytes===length &&
          same(meta.array.shape,[count,128]) && meta.array.dtype==="float32" &&
          meta.array.bytes===length && Array.isArray(meta.row_payload_sha256) &&
          meta.row_payload_sha256.length===count && original.length===1 &&
          same(original[0],meta),"SEGMENT_METADATA",{name});
        const raw=data.slice(offset,offset+length), found=identity(raw,trace);
        need(found.bytes===length && found.sha256===meta.array.sha256,"SEGMENT_SHA",{name});
        for(let rowIndex=0;rowIndex<count;rowIndex++) {
          const row=raw.slice(rowIndex*512,(rowIndex+1)*512), observed=identity(row,trace);
          need(observed.sha256===meta.row_payload_sha256[rowIndex],"ANCHOR_ROW_SHA",{name,rowIndex});
          const anchor={role:name,source_row:rowIndex,
            protection_index:segmentIndex===0?null:(segmentIndex===1?rowIndex:32+rowIndex),
            raw_identity:observed,valid:false,invalid:null};
          result.anchors.push(anchor);
          const quantized=quantize(row,trace);
          anchor.invalid=quantized.invalid;anchor.valid=quantized.invalid===null;
          need(anchor.valid,"OLD_ANCHOR_INVALID",{name,rowIndex,invalid:anchor.invalid});
          (segmentIndex===0?teacher:protect).push(quantized.values);
        }
      }
      need(teacher.length===12&&protect.length===64,"ALL_OLD_ANCHORS");
      const minima=[];
      for(let i=0;i<12;i++) {
        const row=[];
        for(let r=0;r<64;r++) row.push(squaredDistance(teacher[i],protect[r],trace));
        let minimum=row[0],nearest=0;
        for(let r=1;r<64;r++) {
          need(trace.minimum_comparisons<756,"MINIMUM_COMPARISON_CAP");trace.minimum_comparisons++;
          if(row[r]<minimum) {minimum=row[r];nearest=r;}
        }
        minima.push(minimum);
        result.distance_rows_decimal.push(row.map(x=>x.toString()));
        result.minimum_distances_decimal.push(minimum.toString());
        result.nearest_protection_index.push(nearest);
        if(minimum===0n) result.collision_teacher_indices.push(i);
      }
      need(result.collision_teacher_indices.length===0,"QUANTIZED_TEACHER_PROTECTION_COLLISION",
           {teacher_indices:result.collision_teacher_indices.slice()});
      const radii=[];
      for(const minimum of minima) {
        need(trace.radius_divisions<12,"RADIUS_DIVISION_CAP");
        trace.radius_divisions++;
        const radius=minimum/4n;
        need(radius>=0n&&radius<=36028797018963968n&&radius<minimum,"RADIUS_VALUE_BOUND");
        radii.push(radius);result.radii_decimal.push(radius.toString());
      }
      const body=new Uint8Array(7776);let at=0;
      function little(value,count) {
        for(let j=0;j<count;j++) {
          body[at++]=Number(value&255n);value>>=8n;trace.serialized_integer_bytes++;
        }
        need(value===0n,"LE_SERIALIZATION_RANGE");
      }
      for(const row of teacher) {
        result.centers_i32_decimal.push(row.map(x=>x.toString()));
        for(const value of row) little(BigInt.asUintN(32,value),4);
      }
      for(const radius of radii) little(radius,8);
      need(at===6240,"BODY_PREFIX_LENGTH");
      body.set(patch,at);at+=patch.length;trace.patch_bytes_copied+=patch.length;
      need(at===7776,"BODY_LENGTH");
      result.numeric_body=identity(body,trace);
      result.numeric_body_base64=encode64(body);
      need(result.numeric_body_base64.length===10368,"BODY_BASE64_LENGTH");
      need(trace.vectors_quantized===76 && trace.f32_words_quantized===9728 &&
        trace.distance_pairs_completed===768 && trace.distance_coordinates_completed===98304 &&
        trace.distance_arithmetic_returned===294912 && trace.minimum_comparisons===756 &&
        trace.radius_divisions===12 && trace.hashes_returned===85 && trace.bytes_hashed===232499 &&
        trace.quantization_primitive_attempted===trace.quantization_primitive_returned &&
        trace.quantization_primitive_returned<=60*9728,"COMPLETE_FIXED_COUNTS");
      result.inherited_native88_evidence=ids.native88_result;
      result.old_teacher_route_one_by_self_distance=true;
      result.old_protection_route_zero_by_minimum_separation=true;
      result.separation_scope="applied exact integer inequalities over all768 computed distances; no repeated76 query calls";
      result.completed=true;result.status="completed";
      trace.status="completed";
    } catch(error) {
      result.completed=false;
      result.status=error instanceof Rejection?"rejected":"failed";
      result.error={type:error instanceof Rejection?"Rejection":"Error",
                    code:error instanceof Rejection?error.code:null,
                    detail:error instanceof Rejection?error.detail:null};
      trace.status=result.status;
    }
    trace.calls_returned=1;
    const output={result,trace};
    const serialized=JSON.stringify(output);
    need(utf8(serialized).length<=262144,"COMPLETE_RESULT_CAP");
    return output;
  }
  return Object.freeze({construct});
}
