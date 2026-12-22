async function restoreAndVerifyR27Cold(index){
 const I=new Function(load("standard_integrity_helper"))(),B=new Function(load("binary_codec_helper"))(),get=eval("("+load("get_text_fn")+")"),put=eval("("+load("put_text_fn")+")"),getBin=eval("("+load("R27_GET_PUBLISHED_BINARY_FN")+")");
 const pre="R3_COLD_"+index,row=load("R27_COLD_REMAINING_INDEX").rows.find(r=>r.slot===index);
 const ann=JSON.parse(load(pre+"_XOR_OUTPUT").stdout.text),receipt=load(pre+"_XOR_RECEIPT");
 const tr={request:load(pre+"_XOR_REQUEST_TEXT"),coldNativeRequest:load(pre+"_REQUEST_TEXT"),receipt:load(pre+"_XOR_RECEIPT_TEXT"),receiptExpected:ann.receipt,chunks:receipt.chunks.map(c=>load(pre+"_XOR_CHUNKS")[c.path]),baseMedia:load("R27_COLD_BASE_MEDIA")};
 const restored=eval("("+load("R27_COLD_XOR_RESTORE")+")")(tr,I,load("R26_R3_COLD_DECODER"));
 const files=Object.entries(restored.files).map(([path,f])=>({path,pin:f.pin,...(path.endsWith(".bin")?{base64:B.b64encode(f.raw)}:{text:decodeURIComponent(Array.from(f.raw,b=>"%"+b.toString(16).padStart(2,"0")).join(""))})}));
 store(pre+"_FULL_FILES",files);store(pre+"_XOR_RESTORATION",restored.summary);const rs=JSON.stringify(restored.summary,null,2)+"\n";store(pre+"_XOR_RESTORATION_TEXT",rs);await put(rs);
 const warm=index<4?"R3_PROBE_"+index:"R3_POOL_"+(index-4),warmReceipt=await get(row.warm_ROOT_qualification.git_blob),warmRequest=await get(row.warm_request.git_blob),warmMap=await get(row.warm_actual_map.git_blob);
 store(warm+"_ROOT_RESULT_TEXT",warmReceipt);store(warm+"_REQUEST_TEXT",warmRequest);store(warm+"_ACTUAL_INPUT_MAP_TEXT",warmMap);
 const [current,cohort,audit]=await Promise.all([getBin(row.cold_current),getBin(row.warm_cohort),getBin(row.warm_audit)]);
 const mf=JSON.parse(load(pre+"_MANIFEST_TEXT"));
 const v={request:load(pre+"_REQUEST_TEXT"),originalNativeRequest:warmRequest,warmReceipt,warmCohortBase64:cohort,warmAuditBase64:audit,currentBase64:current,bankBase64:load("R27_COLD_BANK_BASE64"),status:load(pre+"_STATUS_TEXT"),houtput:load(pre+"_OUTPUT_TEXT"),launch:load(pre+"_LAUNCH_TEXT"),outer:load(pre+"_OUTER_TEXT"),manifest:load(pre+"_MANIFEST_TEXT"),outputs:Object.fromEntries(mf.files.map(row=>{const f=files.find(f=>f.path===row.path);if(!f)throw Error("missing whole cold output "+row.path);return[row.path,{base64:f.base64||B.b64encode(I.utf8(f.text))}];}))};
 for(const[k,s]of Object.entries(v))if(k!=="outputs"&&typeof s!=="string")throw Error("missing cold verification input "+k);
 store(pre+"_VERIFICATION_INPUT",v);
 const r=eval("("+load("R26_R3_COLD_ACTUAL_RECEIVER")+")")(v,I,load("R26_R3_COLD_RECEIVER_SOURCES"));const s=JSON.stringify(r,null,2)+"\n";store(pre+"_ROOT_RESULT",r);store(pre+"_ROOT_RESULT_TEXT",s);const p=await put(s);store(pre+"_ROOT_RESULT_PIN",p);
 return {index,pin:p,qualified:r.cold_qualified,checks:r.cold_exact_checks,completedMethods:r.completed_model_methods,allBytes:r.all_cold_original_output_bytes_received_and_verified,media:r.media};
}
