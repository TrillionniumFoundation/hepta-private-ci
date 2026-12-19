// Immutable JSON/header accounting only; no model, AST, import or verifier execution.
function verifyEncoderCountPackage(files, delivery, H) {
  const checks=[];const need=(name,ok,detail=null)=>{if(!ok)throw Error(name);checks.push({name,passed:true,detail});};
  function b64(raw){
    const alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    need("canonical base64 alphabet",typeof raw==="string"&&/^[A-Za-z0-9+/]*={0,2}$/.test(raw)&&raw.length%4===0);
    const out=[];for(let i=0;i<raw.length;i+=4){
      const a=alphabet.indexOf(raw[i]),b=alphabet.indexOf(raw[i+1]),c=raw[i+2]==="="?0:alphabet.indexOf(raw[i+2]),d=raw[i+3]==="="?0:alphabet.indexOf(raw[i+3]);
      const n=(a<<18)|(b<<12)|(c<<6)|d;out.push((n>>>16)&255);
      if(raw[i+2]!=="=")out.push((n>>>8)&255);if(raw[i+3]!=="=")out.push(n&255);
    }
    need("canonical base64 roundtrip",H.base64(out)===raw);return out;
  }
  function uniqueJSON(raw){
    let i=0,objectCount=0,keyCount=0;const ws=()=>{while(i<raw.length&&/\s/.test(raw[i]))i++;};
    function string(){ws();if(raw[i]!=='"')throw Error("JSON string");const start=i++;
      while(i<raw.length){if(raw[i]==="\\"){i+=2;continue;}if(raw[i++]==='"')return JSON.parse(raw.slice(start,i));}throw Error("unterminated string");}
    function value(){ws();const c=raw[i];
      if(c==="{"){i++;objectCount++;const out=Object.create(null),seen=new Set();ws();if(raw[i]==="}"){i++;return out;}
        while(true){const k=string();if(seen.has(k))throw Error("duplicate JSON key "+k);seen.add(k);keyCount++;ws();if(raw[i++]!==":")throw Error("colon");out[k]=value();ws();const s=raw[i++];if(s==="}")return out;if(s!==",")throw Error("object separator");}}
      if(c==="["){i++;const out=[];ws();if(raw[i]==="]"){i++;return out;}while(true){out.push(value());ws();const s=raw[i++];if(s==="]")return out;if(s!==",")throw Error("array separator");}}
      if(c==='"')return string();const m=/^(?:true|false|null|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)/.exec(raw.slice(i));
      if(!m)throw Error("JSON scalar");i+=m[0].length;return JSON.parse(m[0]);
    }
    const data=value();ws();if(i!==raw.length)throw Error("JSON trailing");return {data,objectCount,keyCount};
  }
  for(const item of delivery.files){const got=H.identity(files[item.name]);
    need("full original identity "+item.name,got.git_blob===item.git_blob
      &&(item.bytes===undefined||got.bytes===item.bytes)&&(item.sha256===undefined||got.sha256===item.sha256),got);}
  const headRaw=files["model_header.original.json"],hb=H.utf8(headRaw),first=JSON.parse(files["native/HEADER_LENGTH.original.json"]);
  const initial=b64(first.data_base64);let declared=0n;for(let i=7;i>=0;i--)declared=declared*256n+BigInt(initial[i]);
  need("eight-byte declared header",initial.length===8&&declared===171296n&&H.sha256(initial)===first.chunk_sha256);
  need("length read identity",first.offset===0&&first.next_offset===8&&first.eof===false&&first.size===1488915288);
  let offset=8;const joined=[];
  for(let i=0;i<4;i++){const row=JSON.parse(files["native/HEADER_CHUNK_"+i+".original.json"]),body=b64(row.data_base64);
    need("native header chunk "+i,row.path===first.path&&row.version===first.version&&row.size===first.size
      &&row.offset===offset&&row.next_offset===offset+body.length&&row.eof===false&&H.sha256(body)===row.chunk_sha256);
    offset=row.next_offset;joined.push(...body);}
  need("complete header exact original",joined.length===171296&&offset===171304&&hb.length===joined.length
    &&hb.every((x,i)=>x===joined[i])&&H.sha256(hb)==="e946873673d8849bb96c1c32e0ef01b6608cc2d5c4af56c487b26a4676c34294");
  const parsed=uniqueJSON(headRaw),header=parsed.data,rows=[];
  for(const [name,v]of Object.entries(header)){if(name==="__metadata__")continue;
    if(v.dtype!=="BF16"||!Array.isArray(v.shape)||!v.shape.every(x=>Number.isSafeInteger(x)&&x>=0))throw Error("shape/dtype "+name);
    const numel=v.shape.reduce((a,x)=>a*BigInt(x),1n),[lo,hi]=v.data_offsets;
    if(![lo,hi].every(x=>Number.isSafeInteger(x)&&x>=0)||BigInt(hi)-BigInt(lo)!==2n*numel)throw Error("offset "+name);
    rows.push({name,shape:v.shape,numel:Number(numel),start:lo,end:hi});}
  let position=0;for(const row of rows.slice().sort((a,b)=>a.start-b.start)){if(row.start!==position)throw Error("contiguous "+row.name);position=row.end;}
  const total=rows.reduce((n,r)=>n+BigInt(r.numel),0n);
  need("all 1376 tensor rows valid/unique/contiguous",rows.length===1376&&total===744371992n&&position===1488743984&&8+hb.length+position===first.size,
    {objects:parsed.objectCount,keys:parsed.keyCount,numel:total.toString(),data_bytes:position});
  const scalar=rows.filter(r=>/^language_model\.layers\.[0-9]+\.layer_scalar$/.test(r.name));
  const clips=rows.filter(r=>/^audio_tower\./.test(r.name)&&/\.(input_min|input_max|output_min|output_max)$/.test(r.name));
  const groups=new Map();for(const r of clips){const at=r.name.lastIndexOf("."),prefix=r.name.slice(0,at),suffix=r.name.slice(at+1);
    if(!groups.has(prefix))groups.set(prefix,new Set());groups.get(prefix).add(suffix);}
  need("24 exact text scalar names",scalar.length===24&&scalar.every(r=>r.numel===1&&JSON.stringify(r.shape)==="[1]")
    &&JSON.stringify(scalar.map(r=>Number(r.name.split(".")[2])).sort((a,b)=>a-b))===JSON.stringify(Array.from({length:24},(_,i)=>i)));
  need("120 complete clipping quadruples",clips.length===480&&clips.every(r=>r.numel===1)
    &&groups.size===120&&[...groups.values()].every(s=>[...s].sort().join(",")==="input_max,input_min,output_max,output_min"));
  const families=["feed_forward1.ffw_layer_1","feed_forward1.ffw_layer_2","feed_forward2.ffw_layer_1",
    "feed_forward2.ffw_layer_2","lconv1d.linear_end","lconv1d.linear_start","self_attn.k_proj","self_attn.post","self_attn.q_proj","self_attn.v_proj"];
  for(let layer=0;layer<12;layer++)for(const family of families)
    need("clipping family "+layer+" "+family,groups.has("audio_tower.layers."+layer+"."+family));
  const recon=JSON.parse(files["RECONCILIATION.json"]);
  need("all 504 classified rows exact",JSON.stringify(scalar.concat(clips))===JSON.stringify(recon.classified_buffer_rows));
  need("exact parameter arithmetic",total-504n===744371488n&&total-480n===744371512n
    &&recon.indexed_bf16_elements===Number(total)&&recon.indexed_elements_after_excluding_named_buffers===744371488
    &&recon.layer_scalar_buffers===24&&recon.clip_scalar_buffers===480);
  const config=JSON.parse(files["prior/config.json"]),api=JSON.parse(files["prior/model_api.json"]),result=JSON.parse(files["prior/result.json"]);
  need("config source shape",config.text_config.num_hidden_layers===24&&config.audio_config.num_hidden_layers===12
    &&config.audio_config.use_clipped_linears===true&&config.vision_config.use_clipped_linears===false
    &&config.vision_config.standardize===false);
  need("fixed model/API parameter observation",result.revision===api.sha&&api.sha==="f9972ac22e696a105c482202646979e33e4b5a1e"
    &&result.parameters===744371488&&api.safetensors.total===744371512&&api.safetensors.parameters.BF16===744371512);
  need("worker original identity",H.identity(files["prior/worker.py"]).git_blob===result.source.git
    &&H.identity(files["prior/worker.py"]).sha256===result.source.sha256
    &&files["prior/worker.py"].includes('R["parameters"] = sum(p.numel() for p in model.parameters())'));
  const before=result.assets_before["model.safetensors"],after=result.assets_after["model.safetensors"];
  need("historical complete checkpoint hashes",JSON.stringify(before)===JSON.stringify(after)&&before.bytes===1488915288
    &&before.sha256==="197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79");
  need("historical full load",Object.values(result.loading_info).every(x=>Array.isArray(x)&&x.length===0)
    &&result.forwards===12&&result.encoder_numerical_gate_passed===true);
  const sourcePin=result.transformers_sources["models/embedding_gemma2/modeling_embedding_gemma2.py"];
  need("text defining module historical exact pin",H.identity(files["upstream/modeling_embedding_gemma2.py"]).git_blob===sourcePin.git
    &&H.identity(files["upstream/modeling_embedding_gemma2.py"]).sha256===sourcePin.sha256
    &&files["upstream/modeling_embedding_gemma2.py"].includes("self.layer_scalar = nn.Buffer(torch.ones(1))"));
  for(const suffix of ["input_min","input_max","output_min","output_max"])
    need("clip source Buffer "+suffix,files["upstream/modeling_gemma4.py"].includes("self."+suffix+" = nn.Buffer("));
  need("Buffer semantics and default persistence",files["upstream/torch_parameter.py"].includes("class Buffer(torch.Tensor, metaclass=_BufferMeta):")
    &&files["upstream/torch_parameter.py"].includes("def __new__(cls, data=None, *, persistent=True):")
    &&files["upstream/torch_parameter.py"].includes("A kind of Tensor that should not be considered a model"));
  need("API implementation unclaimed",recon.upstream_api_counting_algorithm_verified===false);
  return {schema:"hepta.encoder-count.independent-peer-data.v1",passed:true,checks,
    counts:{header_bytes:hb.length,tensors:1376,bf16_elements:Number(total),text_layer_buffers:24,
      clip_scalar_buffers:480,registered_parameter_elements:744371488,API_reported_elements:744371512},
    full_weight_rehash_here:false,model_or_candidate_execution:false,H_calls:false,
    upstream_API_algorithm_verified:false,interpretation:"Exact registered-parameter accounting is closed; API inclusion policy remains unverified."};
}
