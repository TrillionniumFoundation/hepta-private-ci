"use strict";
// Adapter from an existing bounded NPZ reader's raw selected payloads; no ZIP/file reads.
function packSevenDecodedTables(decoded,plan){
  const work={input_arrays:0,input_bytes:0,id_words:0,value_words:0,sha256_payload_bytes:0,sha256_packet_bytes:0,first_error:null,payload_pins:[]};
  function need(ok,code){if(!ok){if(work.first_error===null)work.first_error={code};const e=Error(code);e.code=code;e.packet_work=work;throw e;}}
  try{
  need(Array.isArray(decoded)&&decoded.length===7&&plan&&Array.isArray(plan.columns)&&plan.columns.length===7,"packet_seven_columns");
  const columns=[];
  for(let a=0;a<7;a++){
    need(decoded[a]&&plan.columns[a],"packet_column_object");
    const column={name:SEVEN_COLUMN_NAMES[a],provenance:plan.columns[a].provenance};
    need(decoded[a].name===column.name&&plan.columns[a].name===column.name,"packet_column_order");
    for(const domain of ["P","C"]){
      const N=domain==="P"?1078:512,input=decoded[a][domain],out={id:[],metrics_words:[],raw_MAC_words:[]};
      need(input&&Object.keys(input).sort().join("|")==="id|macs|metrics","packet_three_consumed_members");
      for(const [name,width] of [["id",1],["metrics",4],["macs",1]]){
        const bytes=input[name];need(bytes instanceof Uint8Array&&bytes.byteLength===8*N*width,"packet_typed_payload_shape");
        work.input_arrays++;work.input_bytes+=bytes.byteLength;need(work.input_arrays<=42&&work.input_bytes<=534240,"packet_decode_cap");
        work.sha256_payload_bytes+=bytes.byteLength;work.payload_pins.push({column:column.name,domain,member:name,bytes:bytes.byteLength,sha256:sha256(bytes)});
        const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
        for(let i=0;i<N*width;i++){
          if(name==="id"){work.id_words++;const n=view.getBigInt64(8*i,true);need(n>=0n&&n<=1796n,"packet_actual_ID_domain");out.id.push(Number(n));}
          else{work.value_words++;const word=view.getBigUint64(8*i,true).toString(16).padStart(16,"0");(name==="metrics"?out.metrics_words:out.raw_MAC_words).push(word);}
        }
      }
      column[domain]=out;
    }
    columns.push(column);
  }
  need(work.id_words===11130&&work.value_words===55650&&work.input_bytes===534240,"packet_complete_work");
  const text=JSON.stringify({schema:"hepta.seven-fixed-columns.word-packet.v1",source:plan.source,columns});
  need(text.length<=2097152,"packet_text_cap");
  const packetBytes=utf8(text);work.sha256_packet_bytes=packetBytes.length;need(packetBytes.length<=2097152,"packet_byte_cap");
  return {text,sha256:sha256(packetBytes),work,scope:"selected raw payload conversion only; original NPZ/RESULT/H admission belongs to the independently pinned source plan"};
  }catch(error){if(work.first_error===null)work.first_error={code:error?.code||error?.name||"Error",message:String(error?.message||error)};error.packet_work=work;throw error;}
}
