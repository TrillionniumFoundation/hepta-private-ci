"use strict";
// Consumes the extractor's already verified raw output; no ZIP, filesystem or float math.
function packSevenExtracted(raw,indexText,expected){
  const work={index_bytes:0,payload_bytes:0,segments:0,hash_bytes:0,first_error:null};
  function need(ok,code){if(!ok){if(work.first_error===null)work.first_error=code;const e=Error(code);e.extraction_work=work;throw e;}}
  function pinned(bytes,p){
    need(p&&Number.isSafeInteger(p.bytes)&&p.bytes===bytes.byteLength
      &&typeof p.sha256==="string"&&/^[0-9a-f]{64}$/.test(p.sha256),"fixed_output_pin");
    work.hash_bytes+=bytes.byteLength;need(work.hash_bytes<=2117056,"extract_adapter_hash_cap");
    need(sha256(bytes)===p.sha256,"output_SHA256");return p;
  }
  try{
    need(raw instanceof Uint8Array&&raw.byteLength===534240,"fixed_raw_payload_bytes");
    need(typeof indexText==="string"&&indexText.length<=1048576&&expected,"fixed_offset_text");
    const ib=utf8(indexText);need(ib.byteLength<=1048576,"offset_byte_cap");
    work.index_bytes=ib.byteLength;work.payload_bytes=raw.byteLength;
    pinned(ib,expected.offsets);pinned(raw,expected.payload);
    const index=JSON.parse(indexText);
    need(index.schema==="hepta.seven-policy.raw-offsets.v1"
      &&index.physical_dispatcher===null&&index.actual_LP_solution===null,"saved_extraction_scope");
    need(index.payload.bytes===expected.payload.bytes&&index.payload.sha256===expected.payload.sha256,"raw_index_join");
    need(Array.isArray(index.all_members)&&index.all_members.length===112
      &&index.all_members.every(x=>x.complete===true&&x.CRC_actual===x.CRC_expected),"all112_member_receipts");
    need(Array.isArray(index.segments)&&index.segments.length===42,"fixed42_segments");
    const decoded=[];let at=0;
    for(const name of SEVEN_COLUMN_NAMES){
      const row={name};
      for(const domain of ["P","C"]){
        const n=domain==="P"?1078:512,table={};
        for(const [member,width] of [["id",1],["metrics",4],["macs",1]]){
          const item=index.segments[work.segments++],size=n*width*8;
          need(item.column===name&&item.domain===domain&&item.member===member
            &&Number.isSafeInteger(item.offset)&&item.offset===at&&item.bytes===size,"contiguous_segment_identity");
          const bytes=raw.subarray(at,at+size);pinned(bytes,item);table[member]=bytes;at+=size;
        }
        row[domain]=table;
      }
      decoded.push(row);
    }
    need(at===534240&&work.segments===42,"complete_raw_consumption");
    const packet=packSevenDecodedTables(decoded,index.packet_plan);
    return {packet,plan:{...index.packet_plan,payload_sha256:packet.sha256},work,
      scope:"Pinned raw-output adapter only. Root separately authenticates extraction RESULT/MANIFEST/H; no actual dispatcher or optimality claim."};
  }catch(error){if(work.first_error===null)work.first_error=error?.message||"Error";error.extraction_work=work;throw error;}
}
