/* B35 independent Git-text metadata adapter. SOURCE ONLY until ROOT approves.
 * Standard SHA_GIT_HELPER.original.js is a separate fixed dependency.
 * No audited source or original author Python verifier is imported/evaluated.
 */
function receiveMetadata(pack) {
 const started=Date.now(),BASE="/workspace/library-files/.scratch/hepta-private-ci-722d298732ac";
 const AUDIT=BASE+"/main_bbe2_remaining_source_audit_v1";
 const BATCH=AUDIT+"/batch_35_provider_catalog_evidence_recovery_9b849";
 const OLD="9b849ab60cb26677831b3fcac409317093e9585e",OLD_TREE="87bc796d1993c52fb13ebd1a45edd7b0cc446af2";
 const CURRENT="dd25ea192c1be82044066706d38d894f74865ee6",CURRENT_TREE="7dbed7e359f00a64af682449c248624fe734c2d7";
 const LIMIT={single:8388608,total:67108864,output:8388608,wall_ms:60000,checks:4000000};
 const FAILURE_LIMIT={wall_ms:5000,bytes:131072,checks:32};
 let CHECKS=0,READ_BYTES=0,PHASE="admission",LAST_CHECK=null,LAST_READ_PATH=null,FAILURE_PUBLICATION_CHECKS=0;
 let ORIGINAL_PINS=0,POSTIMAGE_PINS=0,PIN_CACHE_HITS=0,LINE_REQUESTS=0,LINE_COMPUTATIONS=0;
 const READS=Object.create(null),CACHE=new Map(),LINE_CACHE=new Map(),inputRows=new Map(),used=new Set();
 function statistics(){return {original_pin_computations:ORIGINAL_PINS,independent_postimage_pin_computations:POSTIMAGE_PINS,original_pin_cache_hits:PIN_CACHE_HITS,line_requests:LINE_REQUESTS,line_computations:LINE_COMPUTATIONS};}
 function need(ok,why){CHECKS++;LAST_CHECK=why;if(!ok)throw Error(why);if(CHECKS>LIMIT.checks)throw Error("JS metadata check cap");if(Date.now()-started>LIMIT.wall_ms)throw Error("JS cooperative wall cap; CPU unmeasured");}
 function own(x,k){return x!==null&&typeof x==="object"&&Object.hasOwn(x,k);}
 function same(a,b){if(a===b)return true;if(typeof a==="bigint"&&typeof b==="number")return Number.isInteger(b)&&BigInt(b)===a;if(typeof b==="bigint"&&typeof a==="number")return Number.isInteger(a)&&BigInt(a)===b;
  if(a===null||b===null||typeof a!=="object"||typeof b!=="object"||Array.isArray(a)!==Array.isArray(b))return false;
  const ka=Object.keys(a),kb=Object.keys(b);return ka.length===kb.length&&ka.every(k=>own(b,k)&&same(a[k],b[k]));}
 function dump(x,n=0){if(typeof x==="bigint")return x.toString();if(x===null||typeof x!=="object"){if(typeof x==="number"&&!Number.isFinite(x))throw Error("nonfinite output");return JSON.stringify(x);}
  const sp=" ".repeat(n),sub=" ".repeat(n+2);if(Array.isArray(x))return x.length?"[\n"+x.map(v=>sub+dump(v,n+2)).join(",\n")+"\n"+sp+"]":"[]";
  const ks=Object.keys(x);return ks.length?"{\n"+ks.map(k=>sub+JSON.stringify(k)+": "+dump(x[k],n+2)).join(",\n")+"\n"+sp+"}":"{}";}
 function parseJSON(text){
  need(typeof text==="string","whole JSON text");let p=text.charCodeAt(0)===0xfeff?1:0;
  function ws(){while(p<text.length&&" \t\r\n".includes(text[p]))p++;}
  function string(){const start=p;need(text[p++]==='"',"JSON string");while(p<text.length){const c=text[p++];if(c==='"')return JSON.parse(text.slice(start,p));if(c==="\\"){need(p<text.length,"complete escape");p++;}else if(c.charCodeAt(0)<32)throw Error("JSON control");if((p&4095)===0)need(true,"bounded string scan");}throw Error("unterminated string");}
  function value(depth){need(depth<=128,"bounded nesting");ws();const c=text[p];
   if(c==='"')return string();
   if(c==="{"){p++;ws();const o=Object.create(null);if(text[p]==="}"){p++;return o;}for(;;){ws();need(text[p]==='"',"object key");const k=string();need(!own(o,k),"duplicate JSON key");ws();need(text[p++]===":","colon");o[k]=value(depth+1);ws();if(text[p]==="}"){p++;return o;}need(text[p++]===",","separator");}}
   if(c==="["){p++;ws();const a=[];if(text[p]==="]"){p++;return a;}for(;;){a.push(value(depth+1));ws();if(text[p]==="]"){p++;return a;}need(text[p++]===",","array separator");}}
   for(const [word,v] of [["true",true],["false",false],["null",null]])if(text.startsWith(word,p)){p+=word.length;return v;}
   const re=/-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?/y;re.lastIndex=p;const m=re.exec(text);need(m!==null,"finite JSON token");p=re.lastIndex;const token=m[0];
   if(!/[.eE]/.test(token)){const n=BigInt(token);return n>=-9007199254740991n&&n<=9007199254740991n?Number(n):n;}
   const n=Number(token);need(Number.isFinite(n),"finite number");return n;
  }
  const out=value(0);ws();need(p===text.length,"complete parse");return out;
 }
 function rawRead(path,expected=null,fresh=false){
  LAST_READ_PATH=typeof path==="string"?path:null;
  need(typeof path==="string"&&path.startsWith(BASE+"/")&&!path.split("/").some(x=>x==="."||x===".."),"fixed logical path");
  need(inputRows.has(path),"explicit complete transport input");const row=inputRows.get(path);let text,pin;
  if(CACHE.has(path)&&!fresh){const c=CACHE.get(path);text=c.text;pin=c.pin;PIN_CACHE_HITS++;}
  else{text=fresh?row.postimage_text:row.original_text;need(typeof text==="string","full Git text");const b=utf8(text);READ_BYTES+=b.length;need(b.length<=LIMIT.single&&READ_BYTES<=LIMIT.total,"complete read caps");pin=Object.freeze(pinText(text));if(fresh)POSTIMAGE_PINS++;else{ORIGINAL_PINS++;CACHE.set(path,Object.freeze({text,pin}));}}
  for(const k of ["bytes","sha256","git_blob"])need(pin[k]===row.pin[k],"Git object pin "+k);
  if(expected)for(const k of ["bytes","sha256","git_blob"])if(own(expected,k))need(pin[k]===expected[k],"original pin "+k);
  if(own(READS,path))need(same(READS[path],pin),"one path one identity");READS[path]=pin;used.add(path);return text;
 }
 function data(path,pin=null){return parseJSON(rawRead(path,pin));}
 function unique(rows,key){need(Array.isArray(rows),"list");const m=new Map();for(const row of rows){need(own(row,key)&&!m.has(row[key]),"unique "+key);m.set(row[key],row);}return m;}
 function keys(x){return x instanceof Map?[...x.keys()]:Object.keys(x);}
 function setEq(a,b){const aa=new Set(a),bb=new Set(b);return aa.size===bb.size&&[...aa].every(x=>bb.has(x));}
 function disjoint(a,b){const bb=new Set(b);return [...a].every(x=>!bb.has(x));}
 function within(base,name){need(typeof name==="string"&&name.length&&!name.startsWith("/")&&name.split("/").every(x=>x!==""&&x!=="."&&x!==".."),"relative components");return base+"/"+name;}
 function sum(rows,key){return rows.reduce((a,x)=>a+x[key],0);}
 function lines(s){LINE_REQUESTS++;if(LINE_CACHE.has(s))return LINE_CACHE.get(s);const a=[];let start=0;const re=/\r\n|[\n\v\f\r\x1c-\x1e\u0085\u2028\u2029]/g;let m;while((m=re.exec(s))!==null){const end=m.index+m[0].length;a.push(utf8(s.slice(start,end)));start=end;}if(start<s.length)a.push(utf8(s.slice(start)));LINE_COMPUTATIONS++;LINE_CACHE.set(s,Object.freeze(a));return a;}
 function join(parts){const n=parts.reduce((a,x)=>a+x.length,0),b=new Uint8Array(n);let p=0;for(const x of parts){b.set(x,p);p+=x.length;}return b;}
 function verifySlice(raw,row,label){need(Number.isSafeInteger(row.start_line)&&Number.isSafeInteger(row.end_line)&&1<=row.start_line&&row.start_line<=row.end_line,"slice range "+label);const a=lines(raw);need(row.end_line<=a.length,"slice EOF");const b=join(a.slice(row.start_line-1,row.end_line));need(b.length===row.range_bytes&&sha256(b)===row.range_sha256,"full slice "+label);return b;}
 function verifyPayload(row){return rawRead(within(BATCH,row.file),row);}

 function receive(spec){
  const d=data(BATCH+"/DELIVERY.json",spec.delivery),payloads=d.payload_files,payloadMap=unique(payloads,"file"),rawRows=d.raw_source_files,sourceMap=unique(rawRows,"path");
  need(d.schema==="hepta-full-source-audit-batch35-delivery-v1"&&d.source_commit===OLD&&d.source_tree===OLD_TREE,"fixed B35 delivery");
  need(payloadMap.size===35&&d.payload_count===35&&sourceMap.size===50&&d.raw_source_count===50,"35payload50source");
  for(const row of payloads){verifyPayload(row);need(row.normal_create===true&&row.normal_full_fetch===true&&row.normal_fullfetch===true&&row.full_text_equal===true&&row.local_exact===true,"original author preservation");need(row.created_git_blob===row.git_blob&&row.fetched_git_blob===row.git_blob&&row.returned_bytes===row.bytes&&row.returned_sha256===row.sha256,"original preservation aliases");}
  need(sum(payloads,"bytes")===3170997&&d.payload_total_bytes===3170997,"complete payload bytes");
  need(sum(rawRows,"bytes")===391075&&d.raw_source_total_bytes===391075&&sum(rawRows,"lines")===11073&&d.raw_source_total_lines===11073,"source totals");
  need(same(d.successor,{candidate_fixed:1743,candidate_dd25:1745,root_acceptance_pending:true,whole_repo_complete:false}),"candidate status");
  need(d.baseline.original_snapshot_fixed_formally_accepted===1593&&d.baseline.original_snapshot_dd25_formally_accepted===1595&&d.baseline.latest_root_formal_fixed===1643&&d.baseline.latest_root_formal_dd25===1645,"two historical author snapshots");
  need(d.baseline.pending_predecessor_batch==="B34"&&d.baseline.pending_predecessor_fixed===1693&&d.baseline.pending_predecessor_dd25===1695&&d.baseline.original_pending_observations_preserved===true,"historical B34 pending retained");
  const ext=Object.fromEntries(Object.entries(spec.external_inputs).map(([k,row])=>[k,data(row.path,row)]));
  const whole=ext.complete_old_tree;need(whole.complete===true&&whole.commit===OLD&&whole.root_tree===OLD_TREE,"whole fixed tree");
  const entries=unique(whole.entries,"path"),fixed=new Map([...entries].filter(([,x])=>x.type==="blob"));
  need(fixed.size===12636&&[...entries.values()].filter(x=>x.type==="tree").length===1671,"complete fixed tree cardinalities");
  const prior=ext.prior_fixed_coverage,priorMap=unique(prior.current_reviewed_files,"path"),ddPrior=ext.prior_dd25_coverage,ddMap=unique(ddPrior.current_reviewed_files,"path");
  const priorReview=ext.prior_fixed_review,ddReview=ext.prior_dd25_review;
  need(priorReview.normal===true&&priorReview.cumulative_accepted_paths===1693&&priorReview.previous_accepted_paths===1643&&priorReview.new_accepted_paths===50&&priorReview.independent_receiver_checks===1755117,"B34 formal ROOT acceptance");
  need(priorReview.fixed_commit===OLD&&priorReview.fixed_tree===OLD_TREE&&priorReview.delivery_git_blob===d.baseline.pending_predecessor_delivery_git_blob&&priorReview.delivery_git_blob==="5a9b6b1514995f88dacabd66c847210914a54c31","exact accepted predecessor");
  need(priorReview.accepted_fixed_coverage_git_blob===spec.external_inputs.prior_fixed_coverage.git_blob&&d.baseline.pending_predecessor_coverage_git_blob===spec.external_inputs.prior_fixed_coverage.git_blob,"same frozen full fixed set");
  need(ddReview.normal===true&&ddReview.current_accepted_live_paths===1695&&ddReview.old_fixed_accepted_paths===1693&&ddReview.current_coverage_git_blob===spec.external_inputs.prior_dd25_coverage.git_blob,"B34 formal full DD25 set");
  need(priorMap.size===1693&&prior.current_reviewed_path_count===1693&&ddMap.size===1695&&ddPrior.current_reviewed_path_count===1695,"accepted complete predecessor cardinalities");
  need(prior.source_commit===OLD&&prior.source_tree===OLD_TREE&&ddPrior.source_commit===CURRENT&&ddPrior.source_tree===CURRENT_TREE&&ddReview.source_commit===CURRENT&&ddReview.source_tree===CURRENT_TREE,"predecessor fixed/current trees");
  need(ddPrior.root_review_pending===false&&ddPrior.root_acceptance_batch===34&&ddReview.changed_or_unread_blobs_inherited===false,"no candidate-to-formal shortcut");
  const formal=ext.author_formal_fixed_coverage,formalMap=unique(formal.current_reviewed_files,"path"),formalDD=ext.author_formal_dd25_coverage,formalDDMap=unique(formalDD.current_reviewed_files,"path");
  const formalReview=data(BATCH+"/predecessor/ROOT_REVIEW.json"),formalDDReview=data(BATCH+"/predecessor/ROOT_DD25_TRANSFER_REVIEW.json");
  need(formalMap.size===1593&&formalDDMap.size===1595&&formalReview.normal===true&&formalReview.cumulative_accepted_paths===1593&&formalDDReview.normal===true&&formalDDReview.current_accepted_live_paths===1595,"preserved B32 formal original");
  need([...formalMap].every(([p,r])=>same(priorMap.get(p),r))&&[...formalDDMap].every(([p,r])=>same(ddMap.get(p),r)),"all original B32 rows inherited");
  for(const [p,r] of priorMap)need(fixed.has(p)&&r.git_blob===fixed.get(p).sha&&r.bytes===fixed.get(p).size,"all fixed predecessor byte identities");
  const pending=new Map([...priorMap].filter(([p])=>!formalMap.has(p)));need(pending.size===100&&disjoint(pending.keys(),formalDDMap.keys()),"exact historic pending100");
  const initial=data(BATCH+"/FORMAL_PREDECESSOR.initial.json"),historical=data(BATCH+"/FORMAL_PREDECESSOR.current.json");
  for(const h of [initial,historical])need(h.accepted_fixed_paths===1593&&h.accepted_dd25_paths===1595&&same(h.pending_prior_batches,["B33","B34"])&&h.candidate_prior_fixed===1693&&h.candidate_prior_dd25===1695&&h.prior_delivery_git===priorReview.delivery_git_blob&&h.prior_coverage_git===spec.external_inputs.prior_fixed_coverage.git_blob&&h.root_accepted_prior_review_git===payloadMap.get("predecessor/ROOT_REVIEW.json").git_blob&&h.whole_repo_complete===false,"unaltered original formal snapshot");
  const hi={...initial},hc={...historical};delete hi.local_environment;delete hc.local_environment;need(same(hi,hc),"only original local-environment status changed");
  const update=data(BATCH+"/FORMAL_PREDECESSOR_ROOT_UPDATE.actual.json"),b33=data(BATCH+"/predecessor_b33/ROOT_REVIEW.json"),b33dd=data(BATCH+"/predecessor_b33/ROOT_DD25_TRANSFER_REVIEW.json");
  need(update.original_snapshot.original_payloads_preserved===true&&update.original_snapshot.verification_inputs_preserved===true&&update.original_snapshot.formal_fixed_paths===1593&&update.original_snapshot.formal_dd25_paths===1595,"original snapshot retained by later update");
  need(b33.normal===true&&b33.cumulative_accepted_paths===1643&&b33dd.normal===true&&b33dd.current_accepted_live_paths===1645&&b33dd.old_fixed_accepted_paths===1643,"original later B33 ROOT observations");
  need(update.new_normal_root_acceptance.batch==="B33"&&update.new_normal_root_acceptance.formal_fixed_paths===1643&&update.new_normal_root_acceptance.formal_dd25_paths===1645&&d.baseline.latest_root_fixed_review_git_blob===payloadMap.get("predecessor_b33/ROOT_REVIEW.json").git_blob&&d.baseline.latest_root_dd25_review_git_blob===payloadMap.get("predecessor_b33/ROOT_DD25_TRANSFER_REVIEW.json").git_blob,"update and delivery exact B33 identities");
  for(const r of update.new_normal_root_acceptance.receipts){const p=payloadMap.get(r.file);need(p&&["bytes","sha256","git_blob"].every(k=>p[k]===r[k])&&r.normal_full_fetch===true,"B33 update complete receipt pin");}
  need(update.new_normal_root_acceptance.receipts.length===2&&update.b35_candidate_unchanged.fixed_paths===1743&&update.b35_candidate_unchanged.dd25_paths===1745&&update.b35_candidate_unchanged.root_b35_acceptance===false,"later update creates no coverage");
  need(update.new_normal_root_acceptance.dd25_coverage.git_blob===d.baseline.latest_root_dd25_coverage_git_blob&&ddPrior.prior_coverage_git_blob===d.baseline.latest_root_dd25_coverage_git_blob,"B33 to B34 DD25 lineage");
  const reading=data(BATCH+"/COMPLETE_READ_INPUT.json"),notes=reading.notes,noteMap=unique(notes,"path"),identityMap=unique(data(BATCH+"/SOURCE_IDENTITIES.json"),"path"),scope=data(BATCH+"/FIXED_SCOPE_INPUT.json"),scopeMap=unique(scope.files,"path"),fetchMap=unique(data(BATCH+"/SOURCE_FETCH_LEDGER.actual.json"),"path"),classification=data(BATCH+"/SOURCE_CLASSIFICATION.final.json"),classes=classification.categories;
  need(noteMap.size===50&&[identityMap,sourceMap,scopeMap,fetchMap,classes].every(x=>setEq(noteMap.keys(),keys(x))),"six full50 source sets");
  need(disjoint(noteMap.keys(),priorMap.keys())&&disjoint(noteMap.keys(),ddMap.keys()),"new source credit disjoint");
  need(reading.source_commit===OLD&&scope.source_commit===OLD&&reading.source_tree===OLD_TREE&&scope.source_tree===OLD_TREE,"fixed reading scope");
  need(reading.source_execution===false&&reading.tests_execution===false&&reading.context_full_file_credit===0,"source static scope");
  need(scope.file_count===50&&scope.total_bytes===391075&&scope.previous_paths_after_batch34_candidate===1693&&scope.previous_paths_formally_root_accepted===1593&&same(scope.pending_prior_batches,["B33","B34"])&&scope.hepta_files===27,"original fixed prospective scope");
  const ledger=data(BATCH+"/READ_LEDGER.json"),rejected=data(BATCH+"/REJECTED_DISPLAYS.json");
  need(same(ledger.rows,reading.reads)&&same(ledger.rejected,reading.rejected)&&same(rejected,ledger.rejected),"original read ledger aliases");
  const attempts=ledger.rows,attemptMap=unique(attempts,"id"),accepted=attempts.filter(x=>x.display_complete===true&&x.read_credit===1);
  need(attempts.length===106&&ledger.attempts===106&&accepted.length===104&&ledger.complete===104&&rejected.length===2,"106 attempts104complete2rejected");
  need(ledger.rejected_credit===0&&ledger.complete_replacement_segments===2&&ledger.all_rejected_replaced_completely===true&&setEq(rejected.map(x=>x.id),["b35r031","b35r032"]),"exact zero-credit rejects");
  const plans=data(BATCH+"/RANGE_PLAN.json").concat(data(BATCH+"/RANGE_PLAN_SUPPLEMENT.final.json")),planMap=unique(plans,"planned_id");need(plans.length===106&&setEq(planMap.keys(),attemptMap.keys()),"original plan and two replacement slots");
  const local=data(BATCH+"/LOCAL_SOURCE_RECEPTION.actual.json"),localMap=unique(local.b35_sources,"file");
  need(localMap.size===50&&local.successful_receiver.terminal.exit_code===0&&local.successful_receiver.terminal.chunk_id==="380e88"&&local.original_session_terminal_proven===false&&local.original_session49905.command_resubmitted===false,"normal later local reception retains original UNKNOWN");
  need(local.metadata_transport_preparation.files_written===0&&local.metadata_transport_preparation.explicit_close_before_payload.exit_code===1&&local.source_execution===false&&local.tests_execution===false&&local.b34_frozen_bytes_modified===false,"initial empty transport failure and no source mutation");
  const rawByPath=new Map(),coverageRows=[],counts=Object.create(null),heptaCounts=Object.create(null);
  for(const [path,note] of noteMap){
   const sourcePath=within(BATCH+"/sources",path),raw=rawRead(sourcePath,sourceMap.get(path)),pin=READS[sourcePath],i=identityMap.get(path),f=fetchMap.get(path),s=sourceMap.get(path),q=scopeMap.get(path);rawByPath.set(path,raw);
   need(s.file==="sources/"+path&&note.local_path===sourcePath&&i.local_path===sourcePath&&f.local_path===sourcePath,"original source logical paths");
   for(const k of ["bytes","sha256","git_blob"])need(pin[k]===note[k]&&pin[k]===i[k]&&pin[k]===f[k],"full source identity aliases");
   need(fixed.has(path)&&pin.git_blob===fixed.get(path).sha&&pin.git_blob===q.git_blob&&pin.bytes===fixed.get(path).size&&pin.bytes===q.bytes,"source full tree membership");
   const n=lines(raw).length;need([note.lines,i.lines,s.lines,f.lines].every(x=>x===n)&&Array.from(raw).length===note.characters,"Python Unicode full line and character counts");
   need(note.semantic_read_complete===true&&note.read_credit===1&&note.normal_full_git_fetch===true&&note.local_exact===true&&note.local_materialization_pending===false,"original semantic evidence");
   need(Boolean(note.semantic_summary_zh)&&Boolean(note.product_chain_zh)&&Array.isArray(note.limitations)&&note.limitations.length>0,"substantive semantic fields");
   need(f.read_credit===0&&f.semantic_read_complete===false&&f.normal_full_git_fetch===true&&s.semantic_read_complete===true&&s.read_credit===1&&s.original_local_exact===true&&s.normal_full_git_fetch===true,"fetch no credit and source delivery scope");
   const lr=localMap.get(sourcePath);need(lr&&["bytes","sha256","git_blob"].every(k=>lr[k]===pin[k])&&["exclusive_created","existing_identical"].includes(lr.action),"old local materialization receipt matches complete source");
   const spans=accepted.filter(x=>x.path===path).sort((a,b)=>a.start_line-b.start_line);let cursor=1;for(const row of spans){need(row.start_line===cursor,"contiguous complete source display");cursor=row.end_line+1;}
   const ids=spans.map(x=>x.id),ranges=spans.map(x=>[x.start_line,x.end_line]);need(cursor===n+1&&same(note.read_ids,ids)&&same(s.read_ids,ids)&&same(note.read_ranges,ranges),"whole EOF and exact visible IDs");
   for(const r of note.key_ranges){const [a,b]=r.lines;need(Number.isSafeInteger(a)&&Number.isSafeInteger(b)&&1<=a&&a<=b&&b<=n,"semantic citation range");}
   need(note.class===i.class&&note.class===classes[path]&&note.hepta===path.startsWith("codex-rs/hepta-"),"original classification and Hepta predicate");
   counts[note.class]=(counts[note.class]??0)+1;if(note.hepta)heptaCounts[note.class]=(heptaCounts[note.class]??0)+1;
   coverageRows.push({path,...pin,lines:n,characters:note.characters,read_ids:ids,read_ranges:ranges,author_semantic_read_credit:1,receiver_new_semantic_read_credit:0});
  }
  for(const row of attempts){
   const plan=planMap.get(row.id);need(noteMap.has(row.path),"display belongs to fixed menu");
   for(const k of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])need(same(row[k],plan[k]),"planned full slice");
   need(row.git_blob===noteMap.get(row.path).git_blob&&row.complete_display_pending===false&&row.tool_chunk_id===null&&typeof row.cached_display_id==="string"&&row.cached_display_id.startsWith("b35_cached_display_"),"cached display identity is not an exec chunk");
   verifySlice(rawByPath.get(row.path),row,row.id);
   if(row.display_rejected)need(row.display_complete===false&&row.read_credit===0&&Boolean(row.rejection_reason),"rejected span zero credit");
   else need(row.display_complete===true&&row.read_credit===1,"complete accepted display");
  }
  need(setEq(rejected.map(x=>x.id),attempts.filter(x=>x.read_credit===0).map(x=>x.id)),"all zero-credit attempts retained");
  const replacements=[],declared=unique(d.rejected_replacements,"id");
  for(const row of rejected){
   const original=attemptMap.get(row.id);for(const k of ["id","path","git_blob","start_line","end_line","range_bytes","range_sha256"])need(same(row[k],original[k]),"complete rejected original");
   need(row.read_credit===0&&row.display_complete===false&&Boolean(row.rejection_reason)&&same(row.replaced_by,row.replacement_ids)&&row.replaced_by.length===1,"one-for-one rejected replacement");
   const id=row.replaced_by[0],r=attemptMap.get(id);need(!replacements.includes(id)&&r&&r.display_complete===true&&r.read_credit===1,"one complete replacement");
   for(const k of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])need(same(r[k],row[k]),"replacement exact original bytes");
   need(same(planMap.get(id).replaces,[row.id]),"replacement original plan link");
   need(same(declared.get(row.id),{id:row.id,replaced_by:row.replaced_by}),"delivery reject mapping; zero credit checked on original row");
   replacements.push(id);
  }
  need(setEq(replacements,["b35r105","b35r106"])&&d.accepted_complete_segments===104&&d.rejected_zero_credit_segments===2&&d.complete_replacement_segments===2,"two replacements and delivery segment totals");
  const manifest=data(BATCH+"/FULL_READ_MANIFEST.json");
  need(same(manifest.new_files,notes)&&manifest.source_commit===OLD&&manifest.source_tree===OLD_TREE&&manifest.files===50&&manifest.bytes===391075&&manifest.lines===11073&&manifest.complete_segments===104&&manifest.rejected_segments===2&&manifest.rejected_credit===0&&manifest.complete_replacement_segments===2&&manifest.context_new_credit===0,"whole original read manifest");
  need(sum(notes,"lines")===11073&&sum(notes,"bytes")===391075,"all source byte/line totals");
  need(same(counts,{implementation_candidate:30,test_or_test_support_source:20})&&same(heptaCounts,{implementation_candidate:15,test_or_test_support_source:12}),"30/20 source classes and15/12 Hepta");
  need(classification.source_count===50&&classification.implementation_count===30&&classification.test_or_support_count===20&&classification.full_file_classification_only===true,"classification final totals");
  const context=data(BATCH+"/CONTEXT_INPUT.json"),contextMap=unique(context.sources,"path"),contextDeclared=unique(d.cross_reference_evidence,"path");
  need(contextMap.size===2&&contextDeclared.size===2&&context.reads.length===2&&context.new_full_file_credit===0&&d.cross_reference_source_count===2&&d.cross_reference_complete_display_spans===2&&d.cross_reference_coverage_credit===0,"two limited context displays no extra credit");
  for(const [path,row] of contextMap){
   const x=contextDeclared.get(path);need(x.file===row.file&&row.file==="context_sources/"+path,"context source location");
   const raw=rawRead(within(BATCH,row.file),row);
   need(fixed.has(path)&&row.git_blob===fixed.get(path).sha&&row.bytes===fixed.get(path).size&&["bytes","sha256","git_blob"].every(k=>x[k]===row[k]),"context full byte tree identity");
   need(row.normal_full_git_fetch===true&&row.full_file_coverage_credit===0&&row.complete_context_reread===false&&row.previous_full_file_read===true&&x.new_full_file_credit===0,"limited reread not new full file");
   need(priorMap.has(path)||noteMap.has(path),"context already in predecessor or current full source set");
   const rs=context.reads.filter(v=>v.path===path);need(rs.length===1,"one context span per declared source");
   for(const r of rs){verifySlice(raw,r,r.id);need(r.git_blob===row.git_blob&&r.display_complete===true&&r.complete_display_pending===false&&r.read_credit===1&&r.new_path_credit===0,"context display range only");}
  }
  const coverage=data(BATCH+"/CURRENT_COVERAGE.json"),currentMap=unique(coverage.current_reviewed_files,"path");
  need(currentMap.size===1743&&coverage.current_reviewed_path_count===1743&&setEq(currentMap.keys(),[...priorMap.keys(),...noteMap.keys()]),"complete fixed candidate union");
  need([...priorMap].every(([p,r])=>same(currentMap.get(p),r))&&same(coverage.new_full_read_files,notes),"all inherited rows and new notes unchanged");
  for(const [p,r] of noteMap)need(same(currentMap.get(p),r),"new row is exact original note");
  need(coverage.source_commit===OLD&&coverage.source_tree===OLD_TREE&&coverage.prior_coverage_git_blob===spec.external_inputs.prior_fixed_coverage.git_blob&&coverage.formal_prior_coverage_git_blob===spec.external_inputs.author_formal_fixed_coverage.git_blob&&coverage.prior_root_review_git_blob===payloadMap.get("predecessor/ROOT_REVIEW.json").git_blob,"coverage historical exact pins");
  need(coverage.same_blob_inherited_count===1693&&coverage.formal_inherited_count===1593&&coverage.root_formally_accepted_at_delivery===1593&&coverage.inherited_pending_root_count===100&&same(coverage.inherited_pending_batches,["B33","B34"])&&coverage.new_50_root_review_pending===true,"coverage original pending history unchanged");
  need(coverage.new_full_read_count===50&&coverage.new_full_bytes===391075&&coverage.new_full_lines===11073&&same(coverage.new_class_counts,counts)&&same(coverage.new_hepta_class_counts,heptaCounts),"new coverage totals");
  const remaining={...prior.remaining_repository_class_counts},remainingHepta={...prior.remaining_hepta_class_counts};
  for(const [k,n] of Object.entries(counts)){need(own(remaining,k),"known repository class");remaining[k]-=n;}
  for(const [k,n] of Object.entries(heptaCounts)){need(own(remainingHepta,k),"known Hepta class");remainingHepta[k]-=n;}
  need(same(coverage.remaining_repository_class_counts,remaining)&&same(coverage.remaining_hepta_class_counts,remainingHepta)&&Object.values(remaining).every(x=>Number.isSafeInteger(x)&&x>=0)&&Object.values(remaining).reduce((a,x)=>a+x,0)===12636-1743,"exact remaining full repository and Hepta class totals");
  const proof=data(BATCH+"/DD25_TREE_TRANSITION_PROOF.actual.json"),tr=ext.tree_transition_ROOT_review;
  need(tr.normal===true&&tr.old_commit===OLD&&tr.new_commit===CURRENT&&tr.new_tree===CURRENT_TREE&&tr.independently_reconstructed_old_and_new_trees===8,"normal full tree-transition receiver");
  need(proof.old_commit===OLD&&proof.new_commit===CURRENT&&proof.old_tree===OLD_TREE&&proof.new_tree===CURRENT_TREE&&proof.changed_leaf_blobs===4&&proof.new_or_removed_paths===0,"same complete fixed-to-DD25 transition");
  const changed=new Map();
  for(const level of proof.levels){need(level.entries-level.unchanged_entries===level.changed.length,"tree frontier entries");for(const r of level.changed)if(r.old.type==="blob"){need(!changed.has(r.path),"unique changed leaf");changed.set(r.path,r);}}
  const names=["prompt_delivery.rs","prompt_delivery_tests.rs","prompt_pipeline.rs","prompt_pipeline_tests.rs"].map(x=>"codex-rs/hepta-intelligence/src/"+x);
  need(setEq(changed.keys(),names)&&disjoint(noteMap.keys(),changed.keys())&&disjoint(pending.keys(),changed.keys()),"only four old changed prompt leaves; none blindly transferred");
  for(const [p,r] of changed)need(fixed.has(p)&&r.old.sha===fixed.get(p).sha&&r.old.size===fixed.get(p).size,"old changed leaf identity");
  for(const [p,r] of ddMap){const e=changed.has(p)?changed.get(p).new:fixed.get(p);need(e&&r.git_blob===e.sha,"every accepted DD25 row");if(own(r,"bytes"))need(r.bytes===e.size,"accepted DD25 byte size");}
  const transfer=data(BATCH+"/DD25_SAME_BLOB_TRANSFER.json"),previousTransfer=ext.prior_transfer;
  need(transfer.fixed_commit===OLD&&transfer.fixed_tree===OLD_TREE&&transfer.dd25_commit===CURRENT&&transfer.dd25_tree===CURRENT_TREE,"transfer fixed/current identities");
  need(transfer.accepted_prior_paths===1595&&transfer.pending_prior_same_blob_paths===100&&transfer.candidate_predecessor_paths===1695&&transfer.new_same_blob_paths===50&&transfer.candidate_paths===1745&&transfer.root_acceptance_pending===true,"original DD25 pending counts retained");
  need(transfer.formal_prior_dd25_coverage_git_blob===spec.external_inputs.author_formal_dd25_coverage.git_blob&&transfer.formal_prior_dd25_review_git_blob===payloadMap.get("predecessor/ROOT_DD25_TRANSFER_REVIEW.json").git_blob&&transfer.tree_transition_proof_git_blob===payloadMap.get("DD25_TREE_TRANSITION_PROOF.actual.json").git_blob&&transfer.pending_prior_batch34_transfer_git_blob===spec.external_inputs.prior_transfer.git_blob,"complete original transfer pins");
  need(previousTransfer.fixed_commit===OLD&&previousTransfer.dd25_commit===CURRENT&&previousTransfer.accepted_prior_paths===1595&&previousTransfer.candidate_paths===1695,"B34 original transfer scope");
  const pendingTransfer=unique(transfer.pending_predecessor_paths,"path"),newTransfer=unique(transfer.new_paths,"path");
  const previousPending=unique(previousTransfer.pending_predecessor_paths,"path"),previousNew=unique(previousTransfer.new_paths,"path");
  need(previousPending.size===50&&previousNew.size===50&&disjoint(previousPending.keys(),previousNew.keys())&&setEq(pendingTransfer.keys(),[...previousPending.keys(),...previousNew.keys()]),"all100 original pending paths from B33 and B34");
  need(pendingTransfer.size===100&&newTransfer.size===50&&setEq(pendingTransfer.keys(),pending.keys())&&setEq(newTransfer.keys(),noteMap.keys()),"complete pending and new transfer sets");
  need(disjoint(formalDDMap.keys(),pendingTransfer.keys())&&disjoint(formalDDMap.keys(),newTransfer.keys())&&disjoint(pendingTransfer.keys(),newTransfer.keys()),"no DD25 repeated coverage");
  for(const [p,r] of pending){const e={path:p,git_blob:r.git_blob,bytes:r.bytes};need(same(pendingTransfer.get(p),e)&&same((previousPending.get(p)??previousNew.get(p)),e),"exact original pending transfer row");need(ddMap.has(p)&&ddMap.get(p).git_blob===r.git_blob,"pending row now formally accepted in B34");}
  need(setEq(ddMap.keys(),[...formalDDMap.keys(),...pendingTransfer.keys()]),"complete accepted DD25 predecessor set derived without counts-only shortcut");
  const ddCandidate=new Map(ddMap);
  for(const [p,r] of noteMap){
   const f=fixed.get(p),c=changed.has(p)?changed.get(p).new:f;
   need(f&&c&&!changed.has(p)&&r.git_blob===f.sha&&r.bytes===f.size&&c.sha===f.sha&&c.size===f.size,"new source fixed/DD25 identical tree leaf");
   need(same(newTransfer.get(p),{path:p,git_blob:r.git_blob,bytes:r.bytes,fixed_git_blob:f.sha,dd25_git_blob:c.sha,normal_fixed_tree_identity:true,dd25_same_blob_by_four_path_transition:true}),"exact new seven-field same-blob transfer");
   ddCandidate.set(p,r);
  }
  need(ddCandidate.size===1745&&[...ddMap].every(([p,r])=>same(ddCandidate.get(p),r)),"complete DD25 candidate union");
  need(transfer.changed_prompt_blobs_inherited_as_new===false&&transfer.whole_repository_complete===false&&transfer.project_execution===false,"transfer limits");
  const next=data(BATCH+"/NEXT_SCOPE_PLAN.json"),future=unique(next.files,"path");
  need(future.size===50&&next.file_count===50&&next.total_bytes===418691&&sum([...future.values()],"bytes")===418691&&disjoint(future.keys(),currentMap.keys()),"fixed50 unread native next sources");
  need(next.source_commit===OLD&&next.source_tree===OLD_TREE&&next.source_semantics_unread===true&&next.execution_forbidden===true,"next source identity zero new credit");
  for(const [p,r] of future)need(fixed.has(p)&&r.git_blob===fixed.get(p).sha&&r.bytes===fixed.get(p).size,"next exact fixed tree row; whole menu remains unread");
  for(const name of ["primary_report","primary_coverage","source_identity_manifest","source_read_notes","source_review_matrix","visible_read_ledger","rejected_read_ledger","training_consumer_chain","pure_metadata_validation","metadata_inputs","minimal_fix_design","findings_payload","context_input","next_scope","live_main_transfer"]){const r=d[name],p=payloadMap.get(r.file);need(p&&["bytes","sha256","git_blob"].every(k=>p[k]===r[k]),"delivery exact payload alias");}
  for(const r of [d.baseline.update,d.metadata_execution.program,d.metadata_execution.execution_receipt]){const p=payloadMap.get(r.file);need(p&&["bytes","sha256","git_blob"].every(k=>p[k]===r[k]),"nested exact payload alias");}
  const declaredInputs=data(BATCH+"/VERIFICATION_INPUTS.json");
  need(unique(declaredInputs.files,"file").size===28&&declaredInputs.files.length===28,"original28 verifier input files");
  for(const r of declaredInputs.files){const p=payloadMap.get(r.file);need(p&&["bytes","sha256","git_blob"].every(k=>p[k]===r[k]),"original verifier file pin");}
  for(const [name,role] of [["prior_coverage","prior_fixed_coverage"],["formal_fixed_coverage","author_formal_fixed_coverage"],["formal_dd25_coverage","author_formal_dd25_coverage"],["fixed_tree","complete_old_tree"]])need(["bytes","sha256","git_blob"].every(k=>declaredInputs[name][k]===spec.external_inputs[role][k]),"original verifier external full pin");
  need(declaredInputs.source_location==="sources/"&&declaredInputs.context_location==="context_sources/","original verifier locations");
  const author=data(BATCH+"/METADATA_VALIDATION.actual.json"),execution=data(BATCH+"/METADATA_EXECUTION.actual.json"),declaredExecution=d.metadata_execution;
  need(author.status==="complete"&&author.root_acceptance===false&&author.checks===8453&&declaredExecution.normal===true&&declaredExecution.checks===8453&&declaredExecution.unix_exit_code===0&&declaredExecution.chunk_id==="0de12c"&&declaredExecution.engine==="local Python pure metadata only","original author normal Python metadata receipt only");
  const expected={source_files:50,source_bytes:391075,source_lines:11073,complete_segments:104,rejected_segments:2,rejected_credit:0,replacement_segments:2,context_full_file_credit:0,formal_fixed_paths:1593,formal_dd25_paths:1595,candidate_fixed_paths:1743,candidate_dd25_paths:1745,next_unread_files:50,next_unread_bytes:418691};
  for(const [k,v] of Object.entries(expected))need(author[k]===v,"original author result "+k);
  for(const k of ["repository_code_executed","tests_executed","science_executed","h_called","ref_updated"])need(author[k]===false,"original metadata-only scope");
  need(["bytes","sha256","git_blob"].every(k=>author.verifier[k]===payloadMap.get("verify_metadata.py")[k]),"original verifier full identity");
  need(execution.launch.exit_code===0&&execution.launch.chunk_id==="0de12c"&&execution.actual_readback.exit_code===0&&execution.actual_readback.chunk_id==="bf007a"&&same(parseJSON(execution.launch.output),author),"whole original normal metadata terminal");
  const readback=parseJSON(execution.actual_readback.output);
  need(readback.content===rawRead(BATCH+"/METADATA_VALIDATION.actual.json")&&["bytes","sha256","git_blob"].every(k=>readback[k]===payloadMap.get("METADATA_VALIDATION.actual.json")[k]),"normal actual output whole-byte readback");
  for(const k of ["root_acceptance","project_code_imported_or_executed","tests_executed","science_executed","h_called","refs_written"])need(execution[k]===false,"original execution receipt scope");
  const material=data(BATCH+"/LOCAL_DELIVERY_MATERIALIZATION.actual.json"),materialMap=unique(material.receipts,"file");
  const excluded=new Set(["METADATA_VALIDATION.actual.json","METADATA_EXECUTION.actual.json","LOCAL_DELIVERY_MATERIALIZATION.actual.json"]);
  const materialExpected=new Map(payloads.filter(r=>!excluded.has(r.file)).map(r=>[within(BATCH,r.file),r]));
  for(const r of context.sources)materialExpected.set(within(BATCH,r.file),r);
  need(material.files===34&&materialMap.size===34&&material.bytes===3207717&&material.terminal.exit_code===0&&material.terminal.chunk_id==="fdece9"&&material.launch.session_id===11145,"separate original successful local delivery");
  need(setEq(materialMap.keys(),materialExpected.keys())&&sum([...materialMap.values()],"bytes")===3207717,"exact original32payload2context materialization set");
  for(const [path,r] of materialMap){const p=materialExpected.get(path);need(["bytes","sha256","git_blob"].every(k=>r[k]===p[k])&&["exclusive_created","existing_identical"].includes(r.action),"complete old materialization identity");}
  need(material.project_execution===false&&material.h_called===false,"old data materialization not project execution");
  const refinement=data(BATCH+"/PRE_FREEZE_REFINEMENT.actual.json");
  need(refinement.old_next_menu.frozen===false&&refinement.old_next_menu.delivered===false&&refinement.new_next_menu.files===50&&refinement.new_next_menu.bytes===418691&&refinement.new_next_menu.source_semantics_unread===true&&refinement.source_read_scope_unchanged===true&&refinement.covered_paths_unchanged===true&&refinement.project_execution===false,"preserved pre-freeze next-menu refinement adds no credit");
  need(d.static_product_changes===false,"no production patch applied in B35");
  need(used.size===97&&setEq(used,inputRows.keys()),"complete original97input closure");
  PHASE="postimage-validation";
  for(const [path,pin] of Object.entries(READS))rawRead(path,pin,true);
  need(READ_BYTES===29991776&&ORIGINAL_PINS===97&&POSTIMAGE_PINS===97,"two complete independent14995888-byte passes");
  need(LINE_COMPUTATIONS<=53,"cached Unicode lines for50sources one extra context and two fixtures");
  const result={schema:"hepta.batch35.git-js-independent-metadata-reception.v1",normal:true,checks:CHECKS,
   source_files:50,source_bytes:391075,source_lines:11073,payloads:35,payload_bytes:3170997,
   complete_display_segments:104,rejected_zero_credit_segments:2,complete_replacement_segments:2,
   source_classes:counts,hepta_classes:heptaCounts,context_files:2,context_spans:2,context_new_credit:0,
   author_original_Python_metadata_checks:8453,author_metadata_verifier_reexecuted:false,
   source_semantic_reads_by_receiver:0,source_semantic_credit_origin:"Author full reads and explicit ledger; this receiver verifies complete bytes/ranges/sets.",
   formal_prior_at_original_author_snapshot_fixed:1593,formal_prior_at_original_author_snapshot_dd25:1595,
   later_author_recorded_B33_fixed:1643,later_author_recorded_B33_dd25:1645,
   current_ROOT_accepted_predecessor_fixed:1693,current_ROOT_accepted_predecessor_dd25:1695,
   current_ROOT_fixed_review:spec.external_inputs.prior_fixed_review,current_ROOT_dd25_review:spec.external_inputs.prior_dd25_review,
   verified_candidate_fixed:1743,verified_candidate_dd25:1745,ROOT_final_acceptance_pending:true,whole_repository_complete:false,
   fixed_commit:OLD,fixed_tree:OLD_TREE,mapped_current_commit:CURRENT,mapped_current_tree:CURRENT_TREE,live_branch_tip_queried_here:false,
   DD25_identity_basis:"Complete accepted B34 sets, normal original four-leaf transition, complete original B32 plus100 historical pending rows.",
   next_source_files:50,next_source_bytes:418691,next_batch_B36_not_dispatched:true,
   all_input_postimages_equal:true,project_tests_models_solvers_H_ref_calls:0,
   actual_cpu_seconds:null,this_receiver_Python_executed:false,Python_RLIMIT_enforced:false,
   carrier:"functions V8 pure metadata on two complete immutable Git text fetches",filesystem_stability_or_current_local_file_presence_claimed:false,
   original_unknown_session49905_replayed_or_reclassified:false,original_empty_transport_exit1_preserved:true,
   cooperative_core_wall_ms:Date.now()-started,total_input_bytes_read:READ_BYTES,network_fetches_excluded_from_core_timer:true,cache_statistics:statistics()};
  function cpCompare(a,b){const x=Array.from(a),y=Array.from(b);for(let i=0;i<Math.min(x.length,y.length);i++){const d=x[i].codePointAt(0)-y[i].codePointAt(0);if(d)return d;}return x.length-y.length;}
  const unions={schema:"hepta.batch35.verified-candidate-unions.v1",ROOT_acceptance_pending:true,
   fixed:{commit:OLD,tree:OLD_TREE,rows:[...currentMap.keys()].sort(cpCompare).map(path=>({path,git_blob:currentMap.get(path).git_blob}))},
   dd25:{commit:CURRENT,tree:CURRENT_TREE,rows:[...ddCandidate.keys()].sort(cpCompare).map(path=>({path,git_blob:ddCandidate.get(path).git_blob}))}};
  return {result,unions,coverageRows};
 }

 const outputs=[];
 function put(name,value){
  need(["VERIFIED_UNIONS.json","READ_COVERAGE.json","INPUT_POSTIMAGES.json","RESULT.json","MANIFEST.json","FAILURE.json"].includes(name),"fixed output name");
  const text=dump(value)+"\n",pin=pinText(text);
  need(outputs.reduce((a,x)=>a+x.bytes,0)+pin.bytes<=LIMIT.output,"bounded metadata outputs");
  need(!outputs.some(x=>x.name===name),"one output name");
  outputs.push({name,...pin,text});return {name,...pin};
 }
 try {
  need(pack&&pack.schema==="hepta.batch35.git-js-transport.v1","new JS transport identity");
  need(typeof pack.input_text==="string","whole ROOT-fixed new input");const controlPin=pinText(pack.input_text);
  need(controlPin.sha256===pack.input_sha256,"ROOT-fixed new input");
  const control=parseJSON(pack.input_text);let controlAdmissionBytes=utf8(pack.input_text).length;
  need(control.schema==="hepta.batch35.git-js-independent-input.v1"&&control.execution_authority==="ROOT-only"&&control.source_execution_authorized===false,"metadata-only authority");
  need(same(control.limits,LIMIT)&&same(control.failure_publication_limits,FAILURE_LIMIT)&&control.this_receiver_Python_executed===false,"new60s JS work and separate failure publication");
  for(const [field,pin] of [["adapter_source_text",control.adapter_source],["hash_helper_text",control.hash_helper],["dependency_plan_text",control.dependency_plan]]){
   need(typeof pack[field]==="string"&&same(pinText(pack[field]),{bytes:pin.bytes,sha256:pin.sha256,git_blob:pin.git_blob}),"complete new source/plan admission");
   controlAdmissionBytes+=utf8(pack[field]).length;
  }
  need(control.transport.mode==="reuse-normal-immutable-by-blob-and-fetch-missing-twice"&&control.transport.full_fetches_per_logical_path===2,"explicit whole-object transport contract");
  const plan=parseJSON(pack.dependency_plan_text);
  need(plan.prepared_only===true&&plan.receiver_executed===false&&plan.files===97&&plan.bytes===14995888&&plan.unique_git_objects===96,"fixed97-file metadata plan");
  const planRows=unique(plan.rows,"path");need(planRows.size===97&&sum(plan.rows,"bytes")===14995888,"all exact dependency identities");
  need(Array.isArray(pack.files)&&pack.files.length===97,"all transport slots");
  for(const item of pack.files){
   need(typeof item.path==="string"&&planRows.has(item.path)&&!inputRows.has(item.path),"exact unique transport path");
   const r=planRows.get(item.path);need(same(item.pin,{bytes:r.bytes,sha256:r.sha256,git_blob:r.git_blob}),"complete transport pin");
   need(item.normal_original_full_fetch===true&&item.normal_postimage_full_fetch===true,"two separately completed normal Git reads");
   need(typeof item.original_text==="string"&&typeof item.postimage_text==="string"&&utf8(item.original_text).length<=LIMIT.single&&utf8(item.postimage_text).length<=LIMIT.single,"full bounded transport strings");
   inputRows.set(item.path,Object.freeze({path:item.path,pin:Object.freeze({bytes:r.bytes,sha256:r.sha256,git_blob:r.git_blob}),original_text:item.original_text,postimage_text:item.postimage_text}));
  }
  need(setEq(inputRows.keys(),planRows.keys()),"complete original input map");
  const ts=pack.transport_statistics;
  need(ts&&ts.logical_paths===97&&ts.unique_git_objects===96&&Number.isSafeInteger(ts.new_complete_git_objects)&&ts.new_complete_git_objects>=0&&ts.new_complete_git_objects<=96&&ts.new_dependency_Git_fetches===2*ts.new_complete_git_objects,"transport actual counts");
  need(Number.isSafeInteger(ts.logical_paths_from_existing_cache)&&ts.logical_paths_from_existing_cache>=0&&ts.logical_paths_from_existing_cache<=97&&ts.logical_paths_from_existing_cache+ts.logical_paths_from_new_transport===97,"all logical paths assigned to complete transport");
  PHASE="metadata-functional-fixtures";
  need(sha256(utf8(""))==="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"&&sha256(utf8("abc"))==="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad","standard SHA256 functionality");
  need(pinText("").git_blob==="e69de29bb2d1d6434b8b29ae775ad8c2e48c5391","standard empty Git blob");
  let duplicate=false;try{parseJSON('{"a":1,"a":2}');}catch(e){if(String(e.message)!=="duplicate JSON key")throw e;duplicate=true;}need(duplicate,"duplicate key rejection");
  const exact=parseJSON('{"n":9007199254740993,"s":"\\u00e9\\ud83d\\ude00","x":-0.25}');
  need(exact.n===9007199254740993n&&exact.s==="é😀"&&exact.x===-0.25&&Array.from(exact.s).length===2,"exact JSON integer and Unicode character fixture");
  const lineText="a\r\nb\nc\rd\vE\fF\x1cG\x1dH\x1eI\u0085J\u2028K\u2029L";
  need(lines(lineText).length===12&&lines("").length===0&&same([...join(lines(lineText))],[...utf8(lineText)]),"Python splitlines keepends including Unicode separators");
  PHASE="original-input-and-data-validation";
  need(control.data.delivery.git_blob==="5446d842283356b0a18a9f441814f4aaf06b0c5c","exact author delivery");
  const {result,unions,coverageRows}=receive(control.data);
  need(READ_BYTES+controlAdmissionBytes<=LIMIT.total,"all original and control input bytes within same cap");
  result.control_admission_bytes=controlAdmissionBytes;result.combined_input_bytes_read=READ_BYTES+controlAdmissionBytes;
  result.JS_input=controlPin;result.JS_receiver=control.adapter_source;result.hash_helper=control.hash_helper;
  result.execution_attempt_id=control.execution_attempt_id;result.transport_statistics=ts;
  result.immutable_Git_postimages_not_filesystem_postimages=true;
  PHASE="normal-publication";
  put("VERIFIED_UNIONS.json",unions);put("READ_COVERAGE.json",coverageRows);put("INPUT_POSTIMAGES.json",READS);put("RESULT.json",result);
  put("MANIFEST.json",{schema:"hepta.batch35.git-js-peer-metadata-manifest.v1",normal:true,payloads:outputs.map(({text,...pin})=>pin),payload_bytes:outputs.reduce((a,x)=>a+x.bytes,0),ROOT_acceptance_pending:true,this_receiver_Python_executed:false});
  return {normal:true,publication_complete:true,checks:result.checks,publication_checks:CHECKS,phase:PHASE,cache_statistics:statistics(),outputs,receiver_calls:1,project_science_H_ref_calls:0};
 } catch(error) {
  const failureStarted=Date.now(),failure={schema:"hepta.batch35.git-js-peer-metadata-failure.v1",normal:false,checks:CHECKS,phase:PHASE,last_work_check:LAST_CHECK,last_read_path:LAST_READ_PATH,type:error.name,reason:String(error.message),known_outputs:outputs.map(({text,...pin})=>pin),input_identities_observed:READS,total_original_input_bytes_read:READ_BYTES,
   cache_statistics:statistics(),work_wall_ms:Date.now()-started,failure_publication_limits:FAILURE_LIMIT,this_receiver_Python_executed:false,project_science_H_ref_calls:0,no_original_failure_or_unknown_reclassified:true};
  function failureNeed(ok,why){FAILURE_PUBLICATION_CHECKS++;if(!ok)throw Error(why);if(FAILURE_PUBLICATION_CHECKS>FAILURE_LIMIT.checks)throw Error("failure publication check cap");if(Date.now()-failureStarted>FAILURE_LIMIT.wall_ms)throw Error("failure publication cooperative wall cap");}
  try{
   failureNeed(!outputs.some(x=>x.name==="FAILURE.json"),"one failure output name");
   const text=dump(failure)+"\n",pin=pinText(text);
   failureNeed(pin.bytes<=FAILURE_LIMIT.bytes,"bounded failure detail");
   failureNeed(outputs.reduce((a,x)=>a+x.bytes,0)+pin.bytes<=LIMIT.output,"same total output cap including failure");
   outputs.push({name:"FAILURE.json",...pin,text});
  }catch(publicationError){return {normal:false,publication_complete:false,checks:CHECKS,phase:PHASE,last_work_check:LAST_CHECK,last_read_path:LAST_READ_PATH,cache_statistics:statistics(),reason:String(error.message),publication_error:String(publicationError.message),failure_publication_checks:FAILURE_PUBLICATION_CHECKS,outputs};}
  return {normal:false,publication_complete:true,checks:CHECKS,phase:PHASE,last_work_check:LAST_CHECK,last_read_path:LAST_READ_PATH,cache_statistics:statistics(),reason:String(error.message),failure_publication_checks:FAILURE_PUBLICATION_CHECKS,outputs};
 }
}
