function verifyPrefixOriginals(delivery, texts) {
  const checks=[];
  function need(ok,label){checks.push({label,passed:!!ok});if(!ok)throw Error(label);}
  function bytes(s){let n=0;for(const c of s){const v=c.codePointAt(0);n+=v<128?1:v<2048?2:v<65536?3:4;}return n;}
  function decode64(s){
    need(/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(s),"canonical base64 syntax");
    const alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/", out=[];
    for(let i=0;i<s.length;i+=4){const a=alphabet.indexOf(s[i]),b=alphabet.indexOf(s[i+1]),c=s[i+2]==="="?0:alphabet.indexOf(s[i+2]),d=s[i+3]==="="?0:alphabet.indexOf(s[i+3]);out.push(String.fromCharCode((a<<2)|(b>>4)));if(s[i+2]!=="=")out.push(String.fromCharCode(((b&15)<<4)|(c>>2)));if(s[i+3]!=="=")out.push(String.fromCharCode(((c&3)<<6)|d));}return out.join("");
  }
  need(texts.length===delivery.files.length&&texts.length===21,"all 21 original bodies retrieved by fixed Git id");
  for(let i=0;i<texts.length;i++)need(bytes(texts[i])===delivery.files[i].bytes,"full UTF8 byte count:"+delivery.files[i].path);
  const small=JSON.parse(texts[20]);
  need(small.files.length===14&&small.truncated===false&&small.atomic_snapshot===false,"14 full independent small-file observations");
  for(let i=0;i<14;i++){
    const row=small.files.find(x=>x.path===delivery.files[i].remote.path),e=delivery.files[i];
    need(!!row,"small original path:"+i);
    need(row.text===texts[i],"exact received original bytes:"+i);
    need(row.eof===true&&row.size===e.bytes&&row.sha256===e.sha256&&row.version===e.remote.version,"normal read identity and EOF:"+i);
  }
  let binary="",offset=0;
  for(const i of [15,16,18,19]){
    const row=JSON.parse(texts[i]),part=decode64(row.data_base64);
    need(row.offset===offset&&row.version===delivery.plan_transport.version&&row.size===210097,"pinned plan offset/version:"+i);
    need(part.length===row.next_offset-row.offset,"plan chunk actual decoded length:"+i);
    offset=row.next_offset;binary+=part;
    need(row.eof===(offset===210097),"plan EOF:"+i);
  }
  const utf8=decodeURIComponent([...binary].map(c=>"%"+c.charCodeAt(0).toString(16).padStart(2,"0")).join(""));
  need(offset===210097&&utf8===texts[14],"complete remote plan bytes equal fixed original");
  const rec=JSON.parse(texts[3]),plan=JSON.parse(texts[14]);
  need(rec.prefixes_verified===true&&rec.exit_code===0&&rec.prefixes.length===10,"actual prefix success");
  need(rec.network_requests===0&&!rec.model_loaded&&!rec.encoder_accepted&&!rec.immutable_lease,"scope remains full disk observation only");
  need(rec.prefixes.reduce((s,r)=>s+r.read_bytes,0)===1077242946,"actual 10 prefix bytes");
  for(let i=0;i<10;i++){
    const row=JSON.parse(texts[4+i]),v=rec.prefixes[i],p=plan.prefixes[i];
    need(row.id===v.id&&row.id===p.id&&row.source_path===p.source_path,"prefix exact planned path:"+i);
    need(row.verified===true&&row.read_bytes===p.bytes&&row.observed_read_sha256===p.expected_sha256&&(p.expected_md5===null||row.observed_read_md5===p.expected_md5),"prefix expected complete identity:"+i);
    need(JSON.stringify(row)===JSON.stringify(v),"standalone prefix record matches receipt values:"+i);
  }
  return {schema:"hepta.prefix-full-originals.root-readonly-check.v1",passed:true,check_count:checks.length,checks,
    normal_transport_originals_preserved:true,independent_crypto_recalculation:false,
    comparison_scope:"Full Git body bytes, decoded plan and original normal-H file text. Original raw JSON strings preserved; parsed 64-bit stat values are not republished or independently authenticated.",
    actual_payloads_downloaded_to_Git:false,candidate_AST_import_execution:false,scientific_or_RNG_execution:false};
}
const result = verifyPrefixOriginals(delivery, texts);
