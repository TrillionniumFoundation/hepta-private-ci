function prepareGate140ByteInputs(raw, shaText, shaBytes) {
  "use strict";
  const C={input_text_hashes:0,base64_decodes:0,decoded_bytes:0,byte_hashes:0,row_slices:0,original_row_sha_checks:0,center_i32_decodes:0,center_bias_adds:0,center_u64_writes:0,radius_u64_decodes:0,radius_byte_copies:0,new64_u32_reencodes:0,raw_query_bytes:0,workload_cases:0,quantizer_calls:0,distance_or_route_computations:0,model_calls:0,npz_reads:0};
  const need=(x,c)=>{if(!x){const e=new Error(c);e.partial_counts={...C};throw e;}};
  const pins={
    affine:["1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316",86463],
    new64:["ef04ccb5591c9b0f78fcb48127303a2dca0f210b251604b0bd643fac3a66c6cd",197278],
    rules:["4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01",2391],
    construction:["e0fc386041e637dd8dd4b6f6ec034a8e4a6d4ff0297873141713150c226273f6",94744],
    earlyinput:["a86783e2d2107255f064f655742cdceb8f666301cb058343a837cc72ef1f6896",437129]
  };
  for(const [k,[hash,size]] of Object.entries(pins)){
    need(typeof raw[k]==="string"&&unescape(encodeURIComponent(raw[k])).length===size,"TEXT_BYTES_"+k);
    C.input_text_hashes++;need(shaText(raw[k])===hash,"TEXT_SHA_"+k);
  }
  const A=JSON.parse(raw.affine),N=JSON.parse(raw.new64),RULE=JSON.parse(raw.rules);
  const O=JSON.parse(raw.construction),E=JSON.parse(raw.earlyinput),G=O.output.result;
  need(O.attempts===1&&O.thrown===null&&G.completed===true,"ORIGINAL_CONSTRUCTION");
  need(RULE.dimension===128&&RULE.teacher_anchors===12&&RULE.scale===65536&&RULE.domain_abs_bound===256,"RULE");
  need(RULE.body_format.total_bytes===7776&&RULE.body_format.centers_i32_le.offset===0&&RULE.body_format.centers_i32_le.bytes===6144&&RULE.body_format.radii_u64_le.offset===6144&&RULE.body_format.radii_u64_le.bytes===96&&RULE.body_format.patch_f32_le.offset===6240&&RULE.body_format.patch_f32_le.bytes===1536,"BODY_LAYOUT");
  const alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  function decode64(s,allowWhitespace){
    need(typeof s==="string"&&s.length<=131072,"BASE64_SIZE");
    if(allowWhitespace)s=s.replace(/[\r\n]/g,"");
    need(/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(s),"BASE64_CANONICAL");
    const a=[];C.base64_decodes++;
    for(let i=0;i<s.length;i+=4){
      const v0=alphabet.indexOf(s[i]),v1=alphabet.indexOf(s[i+1]);
      const p2=s[i+2]==="=",p3=s[i+3]==="=";
      const v2=p2?0:alphabet.indexOf(s[i+2]),v3=p3?0:alphabet.indexOf(s[i+3]);
      need(!p2||(v1&15)===0,"BASE64_PAD2");need(p2||!p3||(v2&3)===0,"BASE64_PAD1");
      const w=v0*262144+v1*4096+v2*64+v3;
      a.push((w>>>16)&255);if(!p2)a.push((w>>>8)&255);if(!p3)a.push(w&255);
    }
    C.decoded_bytes+=a.length;return a;
  }
  function hash(b){C.byte_hashes++;return shaBytes(b);}
  function sameId(b,id,code){need(id&&id.bytes===b.length&&id.sha256===hash(b),code);}
  function hex(b){return b.map(x=>x.toString(16).padStart(2,"0")).join("");}
  function uintLE(b,o,n){let v=0n;for(let i=n-1;i>=0;i--)v=(v<<8n)+BigInt(b[o+i]);return v;}
  function put64(b,o,v){need(0n<=v&&v<(1n<<64n),"U64");for(let i=0;i<8;i++){b[o+i]=Number(v&255n);v>>=8n;}}
  const old=decode64(A.capsule.data_base64,false),fresh=decode64(N.parent_hidden_base64,false),body=decode64(raw.body_base64,true);
  sameId(old,A.capsule.data_identity,"OLD_CAPSULE");need(old.length===42008&&A.capsule.data_identity.sha256==="77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8","OLD_CAPSULE_PIN");
  sameId(fresh,N.parent_hidden_identity,"NEW64_CAPSULE");need(fresh.length===32768&&N.parent_hidden_identity.sha256==="989b2ad15f71bb45c96cbba3733e0495936811d71e84fffbbb18b794da0d7596","NEW64_PIN");
  sameId(body,G.numeric_body,"BODY_ID");need(body.length===7776&&G.numeric_body.sha256==="61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744","BODY_PIN");
  need(raw.body_base64.replace(/[\r\n]/g,"")===G.numeric_body_base64,"BODY_DUPLICATE_BYTES");
  need(E.schema==="pft.gate-fixed-order-early-exit-input.v1"&&E.body_sha256===G.numeric_body.sha256&&E.rule_sha256===G.rule_sha256&&G.rule_sha256===pins.rules[0]&&E.center_order==="ascending-original"&&E.coordinate_order==="ascending-original","EARLY_SOURCE");
  need(E.rows.length===140&&G.anchors.length===76&&G.centers_i32_decimal.length===12&&G.radii_decimal.length===12&&N.prefixes.length===64&&N.parent_hidden_row_sha256.length===64,"ROWS");
  need(N.gate_body_identity.bytes===7776&&N.gate_body_identity.sha256===G.numeric_body.sha256&&N.hidden_dtype==="<f4"&&JSON.stringify(N.hidden_shape)==="[64,128]"&&N.parent_candidate_hidden_bitwise_equal===true&&N.rule_changed===false&&N.candidate_changed===false,"NEW64_LINEAGE");
  sameId(body.slice(6240),G.input_pins.patch,"BODY_PATCH");need(N.candidate_rows.sha256===G.input_pins.patch.sha256&&N.candidate_rows.bytes===1536,"PATCH_LINEAGE");
  const pack=new Array(12384).fill(0);
  for(let j=0;j<12;j++){
    need(G.centers_i32_decimal[j].length===128&&E.centers[j].length===128,"CENTER_SHAPE");
    for(let i=0;i<128;i++){
      const w=Number(uintLE(body,(128*j+i)*4,4));C.center_i32_decodes++;
      const q=w>=2147483648?w-4294967296:w;need(-16777216<=q&&q<=16777216,"CENTER_DOMAIN");
      need(String(q)===String(G.centers_i32_decimal[j][i])&&String(q)===String(E.centers[j][i]),"CENTER_SOURCE");
      C.center_bias_adds++;put64(pack,(128*j+i)*8,BigInt(q+16777216));C.center_u64_writes++;
    }
    const r=uintLE(body,6144+j*8,8);C.radius_u64_decodes++;
    need(r<=(1n<<55n)&&String(r)===String(G.radii_decimal[j])&&String(r)===String(E.radii_squared[j]),"RADIUS_SOURCE");
    for(let k=0;k<8;k++){pack[12288+j*8+k]=body[6144+j*8+k];C.radius_byte_copies++;}
  }
  const bodySha=hash(pack),bodyHex=hex(pack),rows=[];
  const specs=[["teacher_hidden",0,6144,12],["protect_hidden",6144,16384,32],["parent_new32_hidden",25624,16384,32]];
  let oldIndex=0;
  for(const[name,offset,size,count]of specs){
    const found=A.capsule.segments.filter(s=>s.name===name);need(found.length===1,"SEGMENT_UNIQUE");
    const s=found[0];need(s.offset===offset&&s.bytes===size&&s.array.bytes===size&&s.array.dtype==="float32"&&JSON.stringify(s.array.shape)===JSON.stringify([count,128])&&s.row_payload_sha256.length===count,"SEGMENT_SHAPE");
    sameId(old.slice(offset,offset+size),s.array,"SEGMENT_ID");
    for(let i=0;i<count;i++){
      const b=old.slice(offset+i*512,offset+(i+1)*512);C.row_slices++;
      const h=hash(b),a=G.anchors[oldIndex],e=E.rows[oldIndex];
      need(a.role===name&&a.source_row===i&&a.valid===true&&a.invalid===null&&a.raw_identity.bytes===512&&a.raw_identity.sha256===h&&s.row_payload_sha256[i]===h,"OLD_ROW_BINDING");C.original_row_sha_checks+=2;
      need(e.id==="old_"+String(oldIndex).padStart(2,"0")&&e.cohort===(oldIndex<12?"teacher":"old_protection")&&e.expected_route===(oldIndex<12?1:0),"OLD_EXPECTED");
      rows.push({case_index:oldIndex,id:e.id,cohort:e.cohort,source_segment:name,source_row:i,source_offset:offset+i*512,bytes:512,sha256:h,raw_hex:hex(b),expected_route:e.expected_route});C.raw_query_bytes+=512;oldIndex++;
    }
  }
  for(let i=0;i<64;i++){
    const b=fresh.slice(i*512,(i+1)*512);C.row_slices++;
    const h=hash(b),e=E.rows[76+i];
    need(h===N.parent_hidden_row_sha256[i]&&e.id===N.prefixes[i].id&&e.cohort==="exposed_retention64"&&e.expected_route===0&&e.raw_u32_le_words.length===128,"NEW_ROW_BINDING");C.original_row_sha_checks++;
    for(let k=0;k<128;k++){
      const w=e.raw_u32_le_words[k];need(Number.isInteger(w)&&w>=0&&w<=4294967295,"RAW_U32");
      need(b[4*k]===(w&255)&&b[4*k+1]===((w>>>8)&255)&&b[4*k+2]===((w>>>16)&255)&&b[4*k+3]===(w>>>24),"NEW64_SOURCE_WORD");C.new64_u32_reencodes++;
    }
    rows.push({case_index:76+i,id:e.id,cohort:e.cohort,source_segment:"parent_hidden",source_row:i,source_offset:i*512,bytes:512,sha256:h,raw_hex:hex(b),expected_route:e.expected_route});C.raw_query_bytes+=512;
  }
  need(rows.length===140&&oldIndex===76&&C.center_u64_writes===1536&&C.radius_byte_copies===96&&C.new64_u32_reencodes===8192,"COMPLETE_WIRE");
  const workload={schema:"hepta.hia.agent.workload.v2",foreign_buffer_exports:[{function:"q16_distance_gate12x128",max_buffer_bytes:12384}],cases:rows.map(r=>{C.workload_cases++;return{function:"q16_distance_gate12x128",arguments:[{bytes_hex:r.raw_hex},{bytes_hex:bodyHex}],expected:{status:"returned",values:[r.expected_route],buffers:[{argument:0,kind:"readbuf",byte_length:512,sha256:r.sha256},{argument:1,kind:"readbuf",byte_length:12384,sha256:bodySha}]}};}),warmup_iterations:0,repetitions:1};
  const manifest={schema:"pft.hia-q16-gate140.byte-binding.v1",body_source:G.numeric_body,body_pack:{bytes:pack.length,sha256:bodySha},rule_sha256:G.rule_sha256,old_capsule:A.capsule.data_identity,new64_hidden:N.parent_hidden_identity,candidate_rows:G.input_pins.patch,rows:rows.map(({raw_hex,...r})=>r),counts:{...C},scope:"Only original raw-byte extraction, endian re-encoding, fixed integer wire-domain validation, byte identity and copied expected route binding. No Q16 quantization, radius fit, distance query, model or NPZ decode."};
  return{body_pack:pack,workload,manifest};
}
