/* B36 independent Git-text metadata adapter. SOURCE ONLY until ROOT approves.
 * Standard SHA_GIT_HELPER.original.js is a separate fixed dependency.
 * No audited source or original author JS verifier is imported/evaluated.
 */
function receiveMetadata(pack) {
 const started=Date.now(),BASE="/workspace/library-files/.scratch/hepta-private-ci-722d298732ac";
 const AUDIT=BASE+"/main_bbe2_remaining_source_audit_v1";
 const BATCH=AUDIT+"/batch_36_native_neuron_checkpoint_ndu_consumers_9b849";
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
 function lines(s){LINE_REQUESTS++;if(LINE_CACHE.has(s))return LINE_CACHE.get(s).bytes;const parts=s.match(/[^\n]*\n|[^\n]+$/g)||[],a=parts.map(x=>utf8(x));LINE_COMPUTATIONS++;LINE_CACHE.set(s,Object.freeze({strings:Object.freeze(parts),bytes:Object.freeze(a)}));return a;}
 function lineStrings(s){lines(s);return LINE_CACHE.get(s).strings;}
 function join(parts){const n=parts.reduce((a,x)=>a+x.length,0),b=new Uint8Array(n);let p=0;for(const x of parts){b.set(x,p);p+=x.length;}return b;}
 function verifySlice(raw,row,label){need(Number.isSafeInteger(row.start_line)&&Number.isSafeInteger(row.end_line)&&1<=row.start_line&&row.start_line<=row.end_line,"slice range "+label);const a=lines(raw);need(row.end_line<=a.length,"slice EOF");const b=join(a.slice(row.start_line-1,row.end_line));need(b.length===row.range_bytes&&sha256(b)===row.range_sha256,"full slice "+label);return b;}
 function verifyPayload(row){return rawRead(within(BATCH,row.file),row);}

 function receive(spec){
  const d=data(BATCH+"/DELIVERY.json",spec.delivery),payloads=d.payload_files,payloadMap=unique(payloads,"file"),sourceMap=unique(d.raw_source_files,"path");
  need(d.schema==="hepta-batch36-full-source-review-delivery-recovery-v2"&&d.source_commit===OLD&&d.source_tree===OLD_TREE,"fixed B36 recovery delivery");
  need(payloadMap.size===34&&d.payload_count===34&&sourceMap.size===50&&d.raw_source_count===50,"34 payload and50 source identities");
  for(const p of payloads){
   verifyPayload(p);
   need(p.normal_full_fetch===true&&p.normal_fullfetch===true&&p.full_text_equal===true&&p.local_exact===false&&p.local_materialization_pending===true,"original Git preservation without invented local files");
   need(p.returned_bytes===p.bytes&&p.returned_sha256===p.sha256,"complete original return aliases");
   if(p.normal_create===true)need(p.created_git_blob===p.git_blob&&p.fetched_git_blob===p.git_blob,"normal new immutable creation");
   else need(p.normal_create===false&&p.reused_existing_blob===true,"explicit existing immutable original");
  }
  need(sum(payloads,"bytes")===3303828&&d.payload_total_bytes===3303828,"all original34 payload bytes");
  need(sum([...sourceMap.values()],"bytes")===418691&&d.raw_source_total_bytes===418691&&sum([...sourceMap.values()],"lines")===11125&&d.raw_source_total_lines===11125,"50 source totals");
  need(same(d.successor,{fixed_candidate_count:1793,dd25_candidate_count:1795,new_unique_source_paths:50,root_review_pending:true,whole_repository_complete:false}),"original candidate status");
  need(d.baseline.formal_fixed_count===1643&&d.baseline.formal_dd25_count===1645&&d.baseline.candidate_predecessor_count===1743&&d.baseline.inherited_pending_count===100&&same(d.baseline.inherited_pending_batches,["B34","B35"]),"unchanged historical formal and pending distinction");
  const ext=Object.fromEntries(Object.entries(spec.external_inputs).map(([k,r])=>[k,data(r.path,r)]));
  const tree=ext.complete_old_tree;need(tree.complete===true&&tree.commit===OLD&&tree.root_tree===OLD_TREE,"complete fixed source tree");
  const entries=unique(tree.entries,"path"),fixed=new Map([...entries].filter(([,x])=>x.type==="blob"));
  need(fixed.size===12636&&[...entries.values()].filter(x=>x.type==="tree").length===1671,"full fixed tree populations");
  const prior=ext.prior_fixed_coverage,priorMap=unique(prior.current_reviewed_files,"path"),ddPrior=ext.prior_dd25_coverage,ddMap=unique(ddPrior.current_reviewed_files,"path");
  const priorReview=ext.prior_fixed_review,ddReview=ext.prior_dd25_review,priorResult=ext.prior_receiver_result,b35=ext.prior_delivery;
  need(priorReview.normal===true&&priorReview.cumulative_accepted_paths===1743&&priorReview.previous_accepted_paths===1693&&priorReview.new_accepted_paths===50,"actual B35 ROOT formal acceptance required");
  need(priorReview.fixed_commit===OLD&&priorReview.fixed_tree===OLD_TREE&&priorReview.delivery_git_blob==="5446d842283356b0a18a9f441814f4aaf06b0c5c"&&priorReview.delivery_git_blob===d.baseline.candidate_predecessor_delivery_git_blob,"exact B35 delivery accepted");
  need(priorReview.accepted_fixed_coverage_git_blob===spec.external_inputs.prior_fixed_coverage.git_blob&&d.baseline.candidate_predecessor_coverage_git_blob===spec.external_inputs.prior_fixed_coverage.git_blob,"same complete frozen B35 fixed set");
  need(priorResult.schema==="hepta.batch35.git-js-independent-metadata-reception.v1"&&priorResult.normal===true&&priorResult.all_input_postimages_equal===true&&priorResult.project_tests_models_solvers_H_ref_calls===0,"actual normal B35 independent receiver result");
  need(priorResult.verified_candidate_fixed===1743&&priorResult.verified_candidate_dd25===1745&&priorResult.current_ROOT_accepted_predecessor_fixed===1693&&priorResult.current_ROOT_accepted_predecessor_dd25===1695,"B35 actual complete predecessor and candidate counts");
  need(priorResult.JS_receiver.git_blob==="a31adff14f401e5454782ad7bb2c7adf2e22ffff"&&priorResult.JS_input.git_blob==="077245dc7a28cc8cc2ffec85fee9d33aa6214bcc"&&priorResult.execution_attempt_id==="batch35-git-js-independent-reception-v2","actual B35 v2 fixed independent source and INPUT");
  need(priorReview.independent_receiver_result_git_blob===spec.external_inputs.prior_receiver_result.git_blob&&priorReview.independent_receiver_source_git_blob===priorResult.JS_receiver.git_blob&&priorReview.independent_receiver_input_git_blob===priorResult.JS_input.git_blob&&priorReview.independent_execution_attempt_id===priorResult.execution_attempt_id,"ROOT formal receipt binds exact actual B35 v2 result and execution");
  need(Number.isSafeInteger(priorResult.checks)&&priorResult.checks>0&&priorReview.independent_receiver_checks===priorResult.checks,"ROOT receipt refers to actual B35 check count");
  need(ddReview.normal===true&&ddReview.current_accepted_live_paths===1745&&ddReview.old_fixed_accepted_paths===1743&&ddReview.current_coverage_git_blob===spec.external_inputs.prior_dd25_coverage.git_blob,"actual full accepted B35 DD25 set");
  need(priorMap.size===1743&&prior.current_reviewed_path_count===1743&&ddMap.size===1745&&ddPrior.current_reviewed_path_count===1745,"complete accepted predecessor populations");
  need(prior.source_commit===OLD&&prior.source_tree===OLD_TREE&&ddPrior.source_commit===CURRENT&&ddPrior.source_tree===CURRENT_TREE&&ddReview.source_commit===CURRENT&&ddReview.source_tree===CURRENT_TREE,"fixed DD25 snapshot, not newer main");
  need(ddPrior.root_review_pending===false&&ddPrior.root_acceptance_batch===35&&ddReview.changed_or_unread_blobs_inherited===false,"explicit B35 formal transfer");
  need(b35.schema==="hepta-full-source-audit-batch35-delivery-v1"&&b35.source_commit===OLD&&b35.source_tree===OLD_TREE&&b35.primary_coverage.git_blob===spec.external_inputs.prior_fixed_coverage.git_blob,"complete accepted B35 author delivery link");
  const formal=ext.author_formal_fixed_coverage,formalMap=unique(formal.current_reviewed_files,"path"),formalDD=ext.author_formal_dd25_coverage,formalDDMap=unique(formalDD.current_reviewed_files,"path"),formalReview=ext.author_formal_fixed_review,formalDDReview=ext.author_formal_dd25_review;
  need(formalMap.size===1643&&formalDDMap.size===1645&&formalReview.normal===true&&formalReview.cumulative_accepted_paths===1643&&formalDDReview.normal===true&&formalDDReview.current_accepted_live_paths===1645,"preserved original B33 formal snapshot");
  need(d.baseline.formal_ROOT_review_git_blob===spec.external_inputs.author_formal_fixed_review.git_blob&&d.baseline.formal_fixed_coverage_git_blob===spec.external_inputs.author_formal_fixed_coverage.git_blob&&d.baseline.formal_dd25_coverage_git_blob===spec.external_inputs.author_formal_dd25_coverage.git_blob,"exact original B33 receipt and sets");
  for(const [p,r]of formalMap)need(same(priorMap.get(p),r),"all B33 fixed records remain exact in B35");
  for(const [p,r]of formalDDMap)need(same(ddMap.get(p),r),"all B33 DD25 records remain exact in B35");
  for(const [p,r]of priorMap)need(fixed.has(p)&&r.git_blob===fixed.get(p).sha&&r.bytes===fixed.get(p).size,"complete accepted fixed predecessor identities");
  const pending=new Map([...priorMap].filter(([p])=>!formalMap.has(p)));need(pending.size===100&&disjoint(pending.keys(),formalDDMap.keys()),"exact original pending B34/B35 set now accepted");
  const scope=data(BATCH+"/FIXED_SCOPE_INPUT.json"),scopeMap=unique(scope.files,"path"),snapshot=data(BATCH+"/RECOVERY_PROGRESS_06.json");
  const noteDoc=data(BATCH+"/SOURCE_READ_NOTES.json"),notes=noteDoc.files,noteMap=unique(notes,"path"),originalNotes=unique(snapshot.notes,"path");
  const manifests=data(BATCH+"/SOURCE_IDENTITY_MANIFEST.json"),manifestMap=unique(manifests.files,"path");
  const fetchMap=unique(data(BATCH+"/RECOVERY_SOURCE_FETCH_LEDGER.actual.json"),"path"),refetch=data(BATCH+"/RECOVERY_SOURCE_REFETCH_03.actual.json"),refetchMap=unique(refetch.source_only_normal_fetches,"path");
  need([noteMap,originalNotes,manifestMap,scopeMap,fetchMap,refetchMap].every(x=>x.size===50&&setEq(x.keys(),sourceMap.keys())),"seven exact50-source maps");
  need(disjoint(noteMap.keys(),priorMap.keys())&&disjoint(noteMap.keys(),ddMap.keys()),"new50 paths not counted before");
  need(scope.source_commit===OLD&&scope.source_tree===OLD_TREE&&scope.file_count===50&&scope.total_bytes===418691&&scope.hepta_files===0&&scope.source_semantics_unread===true&&scope.execution_forbidden===true,"original prospective scope remains unchanged");
  need(scope.previous_paths_after_batch35_candidate===1743&&scope.previous_paths_formally_root_accepted===1593&&same(scope.pending_prior_batches,["B33","B34","B35"]),"original early prospective pending history retained");
  need(snapshot.part===6&&snapshot.schema==="hepta-batch36-new-evidence-recovery-progress-v2"&&payloadMap.get("RECOVERY_PROGRESS_06.json").git_blob==="1093d86d8715834d7019dd2f220771013e491edd","canonical new full-read snapshot");
  need(snapshot.scope_git_blob===payloadMap.get("FIXED_SCOPE_INPUT.json").git_blob&&snapshot.plan_git_blob===payloadMap.get("RANGE_PLAN.recovery_v2.json").git_blob&&snapshot.project_execution===false&&snapshot.root_acceptance===false,"canonical snapshot bindings and original scope");
  need(noteDoc.source_commit===OLD&&noteDoc.source_tree===OLD_TREE&&noteDoc.full_read_files===50&&noteDoc.bytes===418691&&noteDoc.lines===11125&&noteDoc.old_unfrozen_report_counted_again===false&&noteDoc.project_execution===false,"whole note document scope");
  need(manifests.source_commit===OLD&&manifests.source_tree===OLD_TREE&&manifests.file_count===50&&manifests.total_bytes===418691&&manifests.total_lines===11125&&manifests.source_fetch_is_not_semantic_credit===true,"whole source identity manifest");
  need(refetch.semantic_snapshot_git_blob===payloadMap.get("RECOVERY_PROGRESS_06.json").git_blob&&refetch.new_semantic_credit===0&&refetch.all_exact===true,"transport recovery adds no reading credit");
  const ledger=data(BATCH+"/COMPLETE_READ_LEDGER.json"),rejected=data(BATCH+"/REJECTED_READ_LEDGER.json"),initialPlan=data(BATCH+"/RANGE_PLAN.recovery_v2.json"),supplement=data(BATCH+"/RANGE_PLAN.supplement.json");
  need(same(ledger.rows,snapshot.reads)&&same(rejected.rows,snapshot.rejected)&&same(supplement.new_planned_ranges,snapshot.supplemental_ranges),"complete canonical read/reject/replacement ledger identity");
  need(initialPlan.length===102&&supplement.new_planned_ranges.length===2&&supplement.initial_plan_git_blob===payloadMap.get("RANGE_PLAN.recovery_v2.json").git_blob&&supplement.old_lost_ledger_not_reconstructed===true,"original102 plans plus2 new exact replacements");
  const plans=initialPlan.concat(supplement.new_planned_ranges),planMap=unique(plans,"planned_id"),attempts=ledger.rows,attemptMap=unique(attempts,"id"),accepted=attempts.filter(x=>x.display_complete===true&&x.read_credit===1);
  need(attempts.length===104&&planMap.size===104&&setEq(attemptMap.keys(),planMap.keys())&&accepted.length===102&&rejected.rows.length===2,"104 attempts102 complete2 zero-credit rejects");
  need(ledger.evidence_identity==="recovery_v2"&&ledger.initial_plan_git_blob===payloadMap.get("RANGE_PLAN.recovery_v2.json").git_blob&&ledger.accepted_complete_segments===102&&ledger.rejected_zero_credit_segments===2&&ledger.complete_replacement_segments===2&&ledger.unique_source_paths===50&&ledger.source_bytes_once===418691&&ledger.source_lines_once===11125&&ledger.old_lost_receipts_not_reconstructed===true,"ledger exact counters and history");
  const rawByPath=new Map(),coverageRows=[],counts=Object.create(null);
  for(const [path,n]of noteMap){
   const sourcePath=within(BATCH+"/sources",path),s=sourceMap.get(path),raw=rawRead(sourcePath,s),pin=READS[sourcePath],m=manifestMap.get(path),f=fetchMap.get(path),rf=refetchMap.get(path),q=scopeMap.get(path),o=originalNotes.get(path);rawByPath.set(path,raw);
   need(s.file==="sources/"+path&&s.local_path===sourcePath&&n.local_path===sourcePath&&m.local_path===sourcePath,"original source logical paths");
   for(const r of [n,m,f,rf])for(const k of ["bytes","sha256","git_blob"])need(r[k]===pin[k],"whole50 source identity alias");
   need(fixed.has(path)&&fixed.get(path).sha===pin.git_blob&&fixed.get(path).size===pin.bytes&&q.git_blob===pin.git_blob&&q.bytes===pin.bytes,"source identity belongs to complete fixed tree and menu");
   const nlines=lines(raw).length;need([n.lines,m.lines,s.lines,f.lines,rf.lines,o.lines].every(x=>x===nlines)&&Array.from(raw).length===n.characters&&n.characters===m.characters&&n.characters===f.characters&&n.characters===rf.characters,"LF-only whole lines and Unicode codepoint count");
   need(s.local_exact===false&&s.local_materialization_pending===true&&s.normal_full_fetch===true&&s.full_text_equal===true&&s.read_credit===1&&s.semantic_read_complete===true,"original source delivery scope without local claim");
   need(n.local_exact===false&&n.local_materialization_pending===true&&m.local_exact===false&&m.local_materialization_pending===true&&n.normal_full_git_fetch===true&&m.normal_full_git_fetch===true&&m.full_source_read_complete===true,"complete note/identity source scope");
   need(f.read_credit===0&&f.new_semantic_credit===0&&f.normal_full_git_fetch===true&&f.recovery_fetch===true&&f.local_exact===false&&rf.new_semantic_credit===0&&rf.normal_full_git_fetch===true&&rf.normal_readback_equal===true&&rf.local_exact===false&&rf.recovered_from_frozen_semantic_snapshot===snapshotIdentity(),"two byte refetch histories add zero semantic credit");
   const restored={...o,ordinary_gaps_zh:[o.ordinary_gaps_zh],limitations:[o.limitations],local_path:sourcePath,local_materialization_pending:true};
   need(typeof o.ordinary_gaps_zh==="string"&&typeof o.limitations==="string"&&same(n,restored),"entire semantic note preserved except explicit list wrapping and local metadata");
   need(n.semantic_read_complete===true&&n.read_credit===1&&n.previous_unfrozen_report_not_extra_credit===true&&n.evidence_origin==="recovery_v2_new_visible_full_source","one new visible reading credit");
   need(Boolean(n.semantic_summary_zh)&&Boolean(n.product_chain_zh)&&n.limitations.length>0&&n.hepta===false&&m.hepta===false&&!path.startsWith("codex-rs/hepta-"),"substantive note and zero Hepta paths");
   need(n.class===m.class&&n.class===s.class,"source class aliases including explicit pending");
   const spans=accepted.filter(x=>x.path===path).sort((a,b)=>a.start_line-b.start_line);let cursor=1;
   for(const r of spans){need(r.start_line===cursor,"contiguous accepted full display");cursor=r.end_line+1;}
   const ids=spans.map(x=>x.id),ranges=spans.map(x=>[x.start_line,x.end_line]);
   need(cursor===nlines+1&&same(n.read_ids,ids)&&same(m.read_ids,ids)&&same(n.read_ranges,ranges)&&same(m.read_ranges,ranges),"complete source EOF with exact accepted IDs");
   for(const r of n.key_ranges){const [a,b]=r.lines;need(Number.isSafeInteger(a)&&Number.isSafeInteger(b)&&1<=a&&a<=b&&b<=nlines,"semantic citation within full source");}
   counts[n.class]=(counts[n.class]??0)+1;
   coverageRows.push({path,...pin,lines:nlines,characters:n.characters,read_ids:ids,read_ranges:ranges,class:n.class,author_semantic_read_credit:1,receiver_new_semantic_read_credit:0});
  }
  function snapshotIdentity(){return "1093d86d8715834d7019dd2f220771013e491edd";}
  for(const r of attempts){
   const p=planMap.get(r.id);need(noteMap.has(r.path)&&r.id===r.planned_id,"display belongs to fixed menu and plan");
   for(const k of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])need(same(r[k],p[k]),"whole planned display identity");
   need(r.git_blob===noteMap.get(r.path).git_blob&&r.evidence_origin==="new_normal_display_after_cache_loss"&&r.complete_display_pending===false&&r.coverage_path_counted_once===true,"original explicit recovery display identity");
   verifySlice(rawByPath.get(r.path),r,r.id);
   if(r.read_credit===0)need(r.display_complete===false&&typeof r.reason==="string"&&r.reason.includes("truncated"),"real truncated display retains zero credit");
   else need(r.read_credit===1&&r.display_complete===true,"accepted complete display");
  }
  need(setEq(rejected.rows.map(x=>x.id),["b36v2r057","b36v2r058"])&&setEq(rejected.rows.map(x=>x.id),attempts.filter(x=>x.read_credit===0).map(x=>x.id)),"all exact zero-credit rejected attempts");
  const replacementIds=[],declared=unique(d.rejected_replacements,"rejected");
  for(const r of rejected.rows){
   need(same(r,attemptMap.get(r.id))&&r.read_credit===0&&r.display_complete===false&&r.replacement_ids.length===1,"whole rejected original retained");
   const id=r.replacement_ids[0],n=attemptMap.get(id),p=planMap.get(id);
   need(!replacementIds.includes(id)&&n&&n.read_credit===1&&n.display_complete===true&&n.replaces===r.id&&p.replaces===r.id,"one complete exact replacement");
   for(const k of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])need(same(n[k],r[k]),"replacement preserves complete original range");
   need(same(declared.get(r.id),{rejected:r.id,replacement:id}),"delivery exact rejection mapping");
   replacementIds.push(id);
  }
  need(setEq(replacementIds,["b36v2r103","b36v2r104"])&&rejected.count===2&&rejected.replacement_count===2&&rejected.all_rejected_read_credit===0&&setEq(rejected.accepted_replacement_ids,replacementIds),"two exact replacement receipts");
  need(d.accepted_complete_segments===102&&d.rejected_zero_credit_segments===2&&d.complete_replacement_segments===2&&sum(notes,"bytes")===418691&&sum(notes,"lines")===11125,"whole source display and source totals");
  need(same(counts,{implementation_candidate:43,test_or_test_support_source:5,classification_pending_original_contract:2}),"43 implementation5 tests2 unallocated classes");
  const cov=data(BATCH+"/CURRENT_COVERAGE.json"),currentMap=unique(cov.current_reviewed_files,"path"),cls=data(BATCH+"/CLASSIFICATION_PENDING.json");
  need(currentMap.size===1793&&cov.current_reviewed_path_count===1793&&setEq(currentMap.keys(),[...priorMap.keys(),...noteMap.keys()]),"complete prior1743 plus50 fixed union");
  for(const [p,r]of priorMap)need(same(currentMap.get(p),r),"every prior full record preserved");
  for(const [p,r]of noteMap)need(!own(r,"scope")&&same(currentMap.get(p),{...r,scope:"new_full_semantic_source_read_recovery_v2_same_fixed_tree"}),"every new full row preserves its canonical note and exact recovery scope");
  need(same(cov.new_full_read_files,notes)&&cov.source_commit===OLD&&cov.source_tree===OLD_TREE&&cov.prior_coverage_git_blob===spec.external_inputs.prior_fixed_coverage.git_blob,"whole new-note alias and exact prior identity");
  need(cov.formal_prior_coverage_git_blob===spec.external_inputs.author_formal_fixed_coverage.git_blob&&cov.prior_root_review_git_blob===spec.external_inputs.author_formal_fixed_review.git_blob,"unchanged original formal coverage pins");
  need(cov.same_blob_inherited_count===1743&&cov.formal_inherited_count===1643&&cov.root_formally_accepted_at_delivery===1643&&cov.inherited_pending_root_count===100&&same(cov.inherited_pending_batches,["B34","B35"])&&cov.new_50_root_review_pending===true,"original pending history does not masquerade as acceptance");
  need(cov.new_full_read_count===50&&cov.new_full_bytes===418691&&cov.new_full_lines===11125&&same(cov.new_class_counts,counts)&&same(cov.new_hepta_class_counts,{implementation_candidate:0,test_or_test_support_source:0}),"new coverage totals and no Hepta increment");
  const remaining={...prior.remaining_repository_class_counts};remaining.implementation_candidate-=43;remaining.test_or_test_support_source-=5;
  need(same(cov.remaining_repository_class_counts_partial,remaining)&&same(cls.remaining_class_counts_after_only_48_known_decrements,remaining)&&Object.values(remaining).every(x=>Number.isSafeInteger(x)&&x>=0)&&Object.values(remaining).reduce((a,x)=>a+x,0)===10845,"only48 classified decrements, not fabricated exact classes");
  need(cov.remaining_repository_unique_paths===10843&&cls.exact_remaining_unique_paths===10843&&12636-currentMap.size===10843&&cov.unallocated_class_decrements===2&&cls.further_unallocated_class_decrements===2&&cls.sum_after_known_decrements===10845,"exact unique paths distinct from partial class sum");
  need(cov.exact_per_class_remaining===false&&cls.claim_exact_per_class_remaining===false&&cls.unresolved_classification_count===2,"explicit unresolved classification");
  const pendingClasses=unique(cls.unresolved_paths,"path");
  need(setEq(pendingClasses.keys(),["qa/ndu-grounded-generation/capability_gate.py","qa/ndu-grounded-generation/cohort_firewall.py"]),"exact two pending QA sources");
  for(const [p,r]of pendingClasses)need(noteMap.get(p).class==="classification_pending_original_contract"&&r.git_blob===noteMap.get(p).git_blob&&r.full_source_semantic_credit===1&&r.original_classifier_contract_available===false,"full source credit without invented classification");
  need(same(cls.new_known_class_counts,{implementation_candidate:43,test_or_test_support_source:5})&&cls.new_hepta_paths===0&&cls.prior_candidate_path_count===1743&&cls.new_full_paths===50&&cls.current_candidate_path_count===1793&&cls.whole_repo_blob_count===12636,"classification receipt complete counters");
  need(same(cov.remaining_hepta_class_counts,prior.remaining_hepta_class_counts)&&same(cov.hepta_directory_counts,prior.hepta_directory_counts)&&same(cls.remaining_hepta_class_counts,prior.remaining_hepta_class_counts),"all Hepta count metadata unchanged");
  const proof=ext.tree_transition_proof,tr=ext.tree_transition_ROOT_review;
  need(tr.normal===true&&tr.old_commit===OLD&&tr.new_commit===CURRENT&&tr.new_tree===CURRENT_TREE&&tr.independently_reconstructed_old_and_new_trees===8,"normal full tree-transition receipt");
  need(proof.old_commit===OLD&&proof.new_commit===CURRENT&&proof.old_tree===OLD_TREE&&proof.new_tree===CURRENT_TREE&&proof.changed_leaf_blobs===4&&proof.new_or_removed_paths===0,"exact fixed-to-DD25 transition");
  const changed=new Map();
  for(const level of proof.levels){need(level.entries-level.unchanged_entries===level.changed.length,"tree frontier entries");for(const r of level.changed)if(r.old.type==="blob"){need(!changed.has(r.path),"unique changed leaf");changed.set(r.path,r);}}
  const changedNames=["prompt_delivery.rs","prompt_delivery_tests.rs","prompt_pipeline.rs","prompt_pipeline_tests.rs"].map(x=>"codex-rs/hepta-intelligence/src/"+x);
  need(setEq(changed.keys(),changedNames)&&disjoint(noteMap.keys(),changed.keys())&&disjoint(pending.keys(),changed.keys()),"only original four prompt changes, no blind transfer");
  for(const [p,r]of changed)need(fixed.has(p)&&r.old.sha===fixed.get(p).sha&&r.old.size===fixed.get(p).size,"old changed leaf byte identity");
  for(const [p,r]of ddMap){const e=changed.has(p)?changed.get(p).new:fixed.get(p);need(e&&r.git_blob===e.sha,"every complete accepted DD25 identity");if(own(r,"bytes"))need(r.bytes===e.size,"every accepted DD25 size");}
  const transfer=data(BATCH+"/DD25_TRANSFER_CANDIDATE.json"),transfers=unique(transfer.new_same_blob_candidates,"path");
  need(transfer.source_commit===CURRENT&&transfer.source_tree===CURRENT_TREE&&transfer.fixed_commit===OLD&&transfer.fixed_tree===OLD_TREE,"original transfer fixed and DD25 identities");
  need(transfer.formal_dd25_prior_coverage_git_blob===spec.external_inputs.author_formal_dd25_coverage.git_blob&&transfer.tree_transition_proof_git_blob===spec.external_inputs.tree_transition_proof.git_blob,"original transfer full-set and tree proof pins");
  need(transfer.formal_dd25_prior_paths===1645&&transfer.candidate_transfer_count===150&&transfers.size===150&&transfer.new_B36_count===50&&transfer.inherited_pending_B34_B35_count===100&&transfer.candidate_reviewed_path_count===1795&&transfer.root_formally_accepted_at_delivery===1645&&transfer.root_acceptance_pending===true,"original150 candidate transfer history retained");
  need(setEq(transfers.keys(),[...pending.keys(),...noteMap.keys()])&&disjoint(transfers.keys(),formalDDMap.keys())&&setEq(ddMap.keys(),[...formalDDMap.keys(),...pending.keys()]),"complete original pending100 and new50 transfer sets");
  const changedRows=unique(transfer.changed_paths,"path");need(setEq(changedRows.keys(),changed.keys()),"whole four changed paths recorded");
  for(const [p,r]of changed)need(same(changedRows.get(p),{path:p,old_git_blob:r.old.sha,new_git_blob:r.new.sha}),"changed paths retain old and new blobs");
  for(const [p,r]of transfers){const n=currentMap.get(p);need(n&&same(r,{path:p,git_blob:n.git_blob,bytes:n.bytes})&&!changed.has(p),"every original150 same-blob candidate");}
  for(const [p,r]of pending)need(ddMap.has(p)&&ddMap.get(p).git_blob===r.git_blob&&ddMap.get(p).bytes===r.bytes,"original pending100 now formally accepted by B35");
  const ddCandidate=new Map(ddMap);for(const [p,r]of noteMap)ddCandidate.set(p,r);
  need(ddCandidate.size===1795&&[...ddMap].every(([p,r])=>same(ddCandidate.get(p),r)),"complete accepted1745 plus50 DD25 union");
  need(transfer.whole_repository_audit_complete===false&&cov.whole_repository_audit_complete===false&&cov.repository_code_executed===false&&cov.tests_executed===false&&cov.ref_updated===false,"coverage is metadata candidate only");
  const recovery=data(BATCH+"/RECOVERY_STATUS.json");
  need(recovery.first_cache_loss.old_ledger_reconstructed===false&&recovery.first_cache_loss.parent_authorized_new_identity_full_reads===true,"lost unfrozen evidence not forged");
  need(same(recovery.first_cache_loss.old_complete_source_report,{files:50,bytes:418691,lines:11125,complete_segments:102,rejected_zero_credit_segments:4,source:"surviving conversation only; original ledger and notes were not frozen"}),"earlier4 rejects retained as history, not new evidence");
  const nr=recovery.new_visible_full_reads;
  need(nr.identity==="recovery_v2"&&nr.full_sources===50&&nr.source_bytes===418691&&nr.source_lines===11125&&nr.accepted_complete_segments===102&&nr.rejected_zero_credit_segments===2&&nr.complete_replacements===2&&nr.source_paths_counted_once===true,"new visible recovery counts");
  for(const k of ["git_blob","bytes","sha256"])need(nr["canonical_snapshot_"+k]===payloadMap.get("RECOVERY_PROGRESS_06.json")[k],"full canonical snapshot receipt pin");
  need(recovery.second_cache_loss.all_functions_store_empty_observed===true&&recovery.second_cache_loss.last_durable_snapshot_recovered_by_normal_full_git_fetch===true&&recovery.second_cache_loss.unfrozen_11_metadata_drafts_lost===true&&recovery.second_cache_loss.normal_delivery_report_coverage_postimage_next_pins_existed_before_second_loss===false&&recovery.second_cache_loss.source_semantics_not_reread===true&&recovery.second_cache_loss.transport_only_source_refetches===50&&recovery.second_cache_loss.new_source_credit_from_refetch===0,"second cache loss recovery adds no credit");
  need(recovery.local_status.bounded_metadata_command_failed_before_process_creation===true&&recovery.local_status.repeated_local_probe===false&&recovery.local_status.local_materialization_by_this_recovery===false&&typeof recovery.local_status.error==="string","original local pre-creation failure retained");
  need(same(recovery.root_formal_at_freeze,{fixed:1643,dd25:1645})&&setEq(recovery.classification_pending_paths,pendingClasses.keys()),"historical formal scope and classification preserved");
  for(const k of ["project_execution","tests_execution","h_called","ref_updated"])need(recovery[k]===false,"original recovery execution scope");
  const patchDoc=data(BATCH+"/PATCH_IDENTITIES.json");
  need(patchDoc.source_commit===OLD&&patchDoc.source_tree===OLD_TREE&&patchDoc.changes.length===2&&patchDoc.patch_applied===false&&patchDoc.project_source_executed===false&&patchDoc.root_review_pending===true&&same(patchDoc.changes,d.static_product_changes),"two original static maintenance postimages");
  for(const x of patchDoc.changes)need(x.applied===false&&x.compiled===false&&x.tested===false,"original proposal not an execution receipt");
  const patchText=rawRead(BATCH+"/MINIMAL_FIX.patch"),patch=lineStrings(patchText).map(x=>{need(x.endsWith("\n"),"complete LF-terminated patch line");return x.slice(0,-1);});
  let at=0,hunks=0;
  while(at<patch.length){
   const h=/^diff --git a\/(.+) b\/(.+)$/.exec(patch[at++]);need(h&&h[1]===h[2]&&rawByPath.has(h[1]),"two-file ordinary patch header");
   const path=h[1];need(patch[at++]==="--- a/"+path&&patch[at++]==="+++ b/"+path,"patch exact path headers");
   const range=/^@@ -(\d+),(\d+) \+(\d+),(\d+) @@$/.exec(patch[at++]);need(range,"explicit patch hunk");
   const original=lineStrings(rawByPath.get(path)).map(x=>{need(x.endsWith("\n"),"whole LF-terminated preimage line");return x.slice(0,-1);});
   const begin=Number(range[1])-1;need(Number.isSafeInteger(begin)&&begin>=0&&Number(range[3])-1===begin,"exact hunk beginning");
   let cursor=begin,oldCount=0,newCount=0;const output=original.slice(0,begin);
   while(at<patch.length&&!patch[at].startsWith("diff --git ")){
    const row=patch[at++],kind=row.slice(0,1),body=row.slice(1);need(kind===" "||kind==="-"||kind==="+","ordinary context/delete/add only");
    if(kind!=="+"){need(original[cursor]===body,"exact full hunk preimage");cursor++;oldCount++;}
    if(kind!=="-"){output.push(body);newCount++;}
   }
   need(oldCount===Number(range[2])&&newCount===Number(range[4]),"exact hunk old/new lengths");
   output.push(...original.slice(cursor));const post=output.join("\n")+"\n",p=payloadMap.get("proposed/"+path),meta=patchDoc.changes.find(x=>x.path===path);
   need(p&&rawRead(within(BATCH,p.file),p)===post,"whole independently reconstructed postimage text");
   need(meta&&["bytes","sha256","git_blob"].every(k=>meta.preimage[k]===sourceMap.get(path)[k]&&meta.postimage[k]===p[k]),"postimage mapping preserves exact source identities");
   hunks++;
  }
  need(hunks===2,"exactly two original minimal hunks");
  const corePath="tools/hcsn/identified_content_r13_20261101/native/core.rs",mainPath="tools/hcsn/learned_native_r19_20261102/main.rs";
  need(rawRead(BATCH+"/proposed/"+corePath)===rawByPath.get(corePath).replace("    if (mass - 1.0).abs() > MASS_TOLERANCE {","    if !mass.is_finite() || (mass - 1.0).abs() > MASS_TOLERANCE {"),"only finite aggregate probability guard");
  need(rawRead(BATCH+"/proposed/"+mainPath)===rawByPath.get(mainPath).replace("        let p: Vec<_> = line.split_whitespace().collect();\n","        let p: Vec<_> = line.split_whitespace().collect();\n        ensure(!p.is_empty(), \"empty tape record\")?;\n"),"only empty-record ordinary Result guard");
  const applicable=[...fixed.values()].filter(x=>x.path.endsWith("AGENTS.md")&&[corePath,mainPath].some(p=>x.path==="AGENTS.md"||p.startsWith(x.path.slice(0,-"AGENTS.md".length))));
  need(applicable.length===1&&applicable[0].path==="AGENTS.md"&&applicable[0].sha===payloadMap.get("CONTEXT/AGENTS.md").git_blob&&applicable[0].size===payloadMap.get("CONTEXT/AGENTS.md").bytes,"exact root AGENTS scope by complete fixed tree");
  need(d.static_product_changes_applied===false&&d.project_test_execution===false,"author frozen static scope is not rewritten by later ROOT work");
  const next=data(BATCH+"/NEXT_SCOPE_PLAN.json"),future=unique(next.files,"path");
  need(future.size===50&&next.file_count===50&&next.total_bytes===378993&&sum([...future.values()],"bytes")===378993&&disjoint(future.keys(),currentMap.keys()),"next complete50 paths remain unread by this batch");
  need(next.source_commit===OLD&&next.source_tree===OLD_TREE&&next.source_semantics_unread===true&&next.execution_forbidden===true&&next.hepta_files===0&&next.previous_paths_after_batch36_candidate===1793&&next.previous_paths_formally_root_accepted===1643&&same(next.pending_prior_batches,["B34","B35","B36"]),"original next-menu context and historical pending state");
  for(const [p,r]of future)need(fixed.has(p)&&fixed.get(p).sha===r.git_blob&&fixed.get(p).size===r.bytes&&!p.startsWith("codex-rs/hepta-"),"next menu exact fixed tree identities, no new semantic credit");
  need(d.next_scope_count===50&&d.next_scope_bytes===378993&&d.next_scope_hepta_files===0&&d.next_scope_semantics_unread===true,"delivery next-menu aliases");
  for(const name of ["primary_report","primary_coverage","source_identity_manifest","source_read_notes","source_review_matrix","visible_read_ledger","rejected_read_ledger","semantic_evidence_snapshot","recovery_status","training_consumer_chain","pure_metadata_validation","metadata_verifier","metadata_input_contract","minimal_fix_design","minimal_fix_patch","gate_plan","findings_payload","context_input","next_scope","live_main_transfer","classification_pending"]){
   const r=d[name],p=payloadMap.get(r.file);need(p&&["bytes","sha256","git_blob"].every(k=>p[k]===r[k]),"complete delivery payload alias "+name);
  }
  const mi=data(BATCH+"/METADATA_INPUTS.json");
  need(mi.schema==="hepta-batch36-author-pure-metadata-inputs-v1"&&mi.source_execution===false&&mi.root_acceptance===false&&mi.local_files_materialized===false,"original author JS metadata input scope");
  const packageRows=unique(mi.package_documents,"file"),withoutInput=new Map(payloads.filter(x=>!["METADATA_INPUTS.json","METADATA_VALIDATION.actual.json","PAYLOAD_INDEX.before_delivery.json"].includes(x.file)).map(x=>[x.file,x]));
  need(packageRows.size===31&&setEq(packageRows.keys(),withoutInput.keys()),"all original31 author metadata documents");
  for(const [name,r]of packageRows){const p=payloadMap.get(name);need(["bytes","sha256","git_blob"].every(k=>r[k]===p[k]),"every original author document pin");}
  const originalSourceRows=unique(mi.source_files,"path");need(originalSourceRows.size===50&&setEq(originalSourceRows.keys(),sourceMap.keys()),"all original50 author metadata sources");
  for(const [path,r]of originalSourceRows)need(["bytes","sha256","git_blob","lines"].every(k=>r[k]===sourceMap.get(path)[k]),"original author source identity");
  need(same(mi.external_inputs,d.metadata_inputs),"complete original metadata external input aliases");
  const miExt=unique(mi.external_inputs,"key"),roleToFile={hash_helper:"METADATA_HASH_HELPER.js",scope:"FIXED_SCOPE_INPUT.json",progress_6:"RECOVERY_PROGRESS_06.json",range_plan:"RANGE_PLAN.recovery_v2.json",root_agents:"CONTEXT/AGENTS.md"};
  const roleToExternal={fixed_tree:"complete_old_tree",prior_coverage:"prior_fixed_coverage",formal_fixed_coverage:"author_formal_fixed_coverage",formal_root_review:"author_formal_fixed_review",formal_dd25_coverage:"author_formal_dd25_coverage",dd25_tree_proof:"tree_transition_proof",b35_delivery:"prior_delivery"};
  need(miExt.size===12&&setEq(miExt.keys(),[...Object.keys(roleToFile),...Object.keys(roleToExternal)]),"exact original12 external metadata dependencies");
  for(const [key,r]of miExt){const p=own(roleToFile,key)?payloadMap.get(roleToFile[key]):spec.external_inputs[roleToExternal[key]];need(p&&["bytes","sha256","git_blob"].every(k=>r[k]===p[k]),"original external dependency full identity");}
  need(mi.verifier.file==="VERIFY_METADATA.js"&&["bytes","sha256","git_blob"].every(k=>mi.verifier[k]===payloadMap.get("VERIFY_METADATA.js")[k])&&mi.integrity_helper.file==="METADATA_HASH_HELPER.js"&&mi.integrity_helper.git_blob===payloadMap.get("METADATA_HASH_HELPER.js").git_blob,"original verifier and integrity helper kept inert");
  const author=data(BATCH+"/METADATA_VALIDATION.actual.json"),ex=d.metadata_execution;
  need(author.schema==="hepta-batch36-author-pure-metadata-validation-v1"&&author.passed===true&&author.checks===31715&&ex.normal_functions_exec_v8===true&&ex.passed===true&&ex.checks===31715&&ex.project_or_science_execution===false&&ex.ROOT_acceptance===false&&ex.local_exec_receipt_claimed===false,"original author normal31715 JS metadata result, not rerun");
  const authorExpected={source_files:50,source_bytes:418691,source_lines:11125,accepted_complete_segments:102,rejected_zero_credit_segments:2,complete_replacements:2,formal_fixed_paths:1643,fixed_candidate_paths:1793,formal_dd25_paths:1645,dd25_candidate_paths:1795,unresolved_classification_count:2,next_files:50,next_bytes:378993,patch_hunks:2,postimages:2};
  for(const [k,v]of Object.entries(authorExpected))need(author[k]===v,"original author result "+k);
  need(author.metadata_only===true&&author.semantic_judgment_automatically_proven===false&&author.root_acceptance===false&&author.source_or_science_execution===false&&author.tests_executed===false&&author.h_called===false&&author.refs_updated===false&&author.local_files_materialized===false,"author actual result scope retained");
  need(author.verifier_git_blob===payloadMap.get("VERIFY_METADATA.js").git_blob&&author.input_contract_git_blob===payloadMap.get("METADATA_INPUTS.json").git_blob,"original author result points to complete actual source and input");
  const pi=data(BATCH+"/PAYLOAD_INDEX.before_delivery.json"),indexRows=unique(pi.payloads,"file"),beforeIndex=new Map(payloads.filter(x=>x.file!=="PAYLOAD_INDEX.before_delivery.json").map(x=>[x.file,x]));
  need(indexRows.size===33&&setEq(indexRows.keys(),beforeIndex.keys())&&pi.payload_count_before_index===33&&pi.payload_bytes_before_index===3290925&&sum(pi.payloads,"bytes")===3290925,"complete33-file pre-delivery index");
  for(const [name,r]of indexRows){const p=payloadMap.get(name);need(["bytes","sha256","git_blob"].every(k=>r[k]===p[k])&&r.normal_full_fetch===true&&r.full_text_equal===true&&r.local_exact===false,"original indexed payload preserved");}
  need(pi.source_semantic_snapshot_git_blob===snapshotIdentity()&&pi.local_materialization_pending===true&&pi.root_acceptance===false&&pi.no_ref_mutation===true,"index snapshot and preservation boundaries");
  need(d.cross_reference_source_count===0&&d.cross_reference_coverage_credit===0&&d.scope.source_credit_once===true&&d.scope.source_code_execution===false&&d.scope.AST_or_import_of_project_source===false&&d.scope.scientific_computation===false&&d.scope.models_or_H===false&&d.scope.tests===false&&d.scope.ref_updates===false,"no extra cross-source or execution credit");
  need(used.size===98&&setEq(used,inputRows.keys()),"complete original98-input closure");
  PHASE="postimage-validation";
  for(const [path,pin]of Object.entries(READS))rawRead(path,pin,true);
  const onePassBytes=sum([...inputRows.values()].map(x=>x.pin),"bytes");
  need(READ_BYTES===2*onePassBytes&&ORIGINAL_PINS===98&&POSTIMAGE_PINS===98,"two complete independently hashed original passes");
  need(LINE_COMPUTATIONS<=53,"once-per-text LF split cache for50sources patch and2fixtures");
  const result={schema:"hepta.batch36.git-js-independent-metadata-reception.v1",normal:true,checks:CHECKS,
   source_files:50,source_bytes:418691,source_lines:11125,payloads:34,payload_bytes:3303828,
   complete_display_segments:102,rejected_zero_credit_segments:2,complete_replacement_segments:2,
   source_classes:counts,new_hepta_paths:0,unresolved_classification_count:2,remaining_unique_paths:10843,remaining_class_counts_partial:remaining,remaining_class_total_partial:10845,unallocated_class_decrements:2,exact_remaining_classes_claimed:false,
   context_source_files:0,context_new_credit:0,author_original_JS_metadata_checks:31715,author_metadata_verifier_reexecuted:false,
   source_semantic_reads_by_receiver:0,source_semantic_credit_origin:"Canonical author recovery_v2 full displays; complete source byte/range/set verification adds no new semantic read.",
   formal_prior_at_original_author_snapshot_fixed:1643,formal_prior_at_original_author_snapshot_dd25:1645,
   current_ROOT_accepted_predecessor_fixed:1743,current_ROOT_accepted_predecessor_dd25:1745,
   current_ROOT_fixed_review:spec.external_inputs.prior_fixed_review,current_ROOT_dd25_review:spec.external_inputs.prior_dd25_review,current_ROOT_receiver_result:spec.external_inputs.prior_receiver_result,
   verified_candidate_fixed:1793,verified_candidate_dd25:1795,ROOT_final_acceptance_pending:true,whole_repository_complete:false,
   fixed_commit:OLD,fixed_tree:OLD_TREE,mapped_current_commit:CURRENT,mapped_current_tree:CURRENT_TREE,live_branch_tip_queried_here:false,
   DD25_identity_basis:"Complete accepted B35 sets, original accepted four-leaf tree transition, complete B33 plus100 historical pending rows and50 new unchanged paths. Newer main is outside this contract.",
   next_source_files:50,next_source_bytes:378993,next_batch_B37_not_dispatched:true,original_static_patch_hunks:2,original_static_postimages:2,patch_applied_by_receiver:false,
   all_input_postimages_equal:true,project_tests_models_solvers_H_ref_calls:0,
   actual_cpu_seconds:null,this_receiver_Python_executed:false,Python_RLIMIT_enforced:false,
   carrier:"functions V8 pure metadata on two complete immutable Git text fetches",filesystem_stability_or_current_local_file_presence_claimed:false,
   lost_unfrozen_original_ledger_reconstructed:false,canonical_recovery_snapshot:snapshotIdentity(),old4reject_history_not_new_ledger_credit:true,original_local_precreation_failure_preserved:true,
   cooperative_core_wall_ms:Date.now()-started,total_input_bytes_read:READ_BYTES,network_fetches_excluded_from_core_timer:true,cache_statistics:statistics()};
  function cpCompare(a,b){const x=Array.from(a),y=Array.from(b);for(let i=0;i<Math.min(x.length,y.length);i++){const d=x[i].codePointAt(0)-y[i].codePointAt(0);if(d)return d;}return x.length-y.length;}
  const unions={schema:"hepta.batch36.verified-candidate-unions.v1",ROOT_acceptance_pending:true,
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
  need(pack&&pack.schema==="hepta.batch36.git-js-transport.v1","new JS transport identity");
  need(typeof pack.input_text==="string","whole ROOT-fixed new input");const controlPin=pinText(pack.input_text);
  need(controlPin.sha256===pack.input_sha256,"ROOT-fixed new input");
  const control=parseJSON(pack.input_text);let controlAdmissionBytes=utf8(pack.input_text).length;
  need(control.schema==="hepta.batch36.git-js-independent-input.v1"&&control.execution_authority==="ROOT-only"&&control.source_execution_authorized===false&&control.binding_state==="CONCRETE_B35_FORMAL_ACCEPTANCE_BOUND","metadata-only authority");
  need(same(control.limits,LIMIT)&&same(control.failure_publication_limits,FAILURE_LIMIT)&&control.this_receiver_Python_executed===false,"new60s JS work and separate failure publication");
  for(const [field,pin] of [["adapter_source_text",control.adapter_source],["hash_helper_text",control.hash_helper],["dependency_plan_text",control.dependency_plan]]){
   need(typeof pack[field]==="string"&&same(pinText(pack[field]),{bytes:pin.bytes,sha256:pin.sha256,git_blob:pin.git_blob}),"complete new source/plan admission");
   controlAdmissionBytes+=utf8(pack[field]).length;
  }
  need(control.transport.mode==="reuse-normal-immutable-by-blob-and-fetch-missing-twice"&&control.transport.full_fetches_per_logical_path===2,"explicit whole-object transport contract");
  const plan=parseJSON(pack.dependency_plan_text);
  need(plan.prepared_only===true&&plan.receiver_executed===false&&plan.files===98&&Number.isSafeInteger(plan.bytes)&&plan.bytes>0&&plan.bytes<=LIMIT.total/2&&Number.isSafeInteger(plan.unique_git_objects)&&plan.unique_git_objects>0&&plan.unique_git_objects<=98&&control.transport.dependency_logical_paths===98&&control.transport.one_pass_original_bytes===plan.bytes&&control.transport.two_pass_original_bytes===2*plan.bytes,"fixed98-file metadata plan");
  const planRows=unique(plan.rows,"path");need(planRows.size===98&&sum(plan.rows,"bytes")===plan.bytes&&new Set(plan.rows.map(x=>x.git_blob)).size===plan.unique_git_objects,"all exact dependency identities");
  need(Array.isArray(pack.files)&&pack.files.length===98,"all transport slots");
  for(const item of pack.files){
   need(typeof item.path==="string"&&planRows.has(item.path)&&!inputRows.has(item.path),"exact unique transport path");
   const r=planRows.get(item.path);need(same(item.pin,{bytes:r.bytes,sha256:r.sha256,git_blob:r.git_blob}),"complete transport pin");
   need(item.normal_original_full_fetch===true&&item.normal_postimage_full_fetch===true,"two separately completed normal Git reads");
   need(typeof item.original_text==="string"&&typeof item.postimage_text==="string"&&utf8(item.original_text).length<=LIMIT.single&&utf8(item.postimage_text).length<=LIMIT.single,"full bounded transport strings");
   inputRows.set(item.path,Object.freeze({path:item.path,pin:Object.freeze({bytes:r.bytes,sha256:r.sha256,git_blob:r.git_blob}),original_text:item.original_text,postimage_text:item.postimage_text}));
  }
  need(setEq(inputRows.keys(),planRows.keys()),"complete original input map");
  const ts=pack.transport_statistics;
  need(ts&&ts.logical_paths===98&&ts.unique_git_objects===plan.unique_git_objects&&Number.isSafeInteger(ts.new_complete_git_objects)&&ts.new_complete_git_objects>=0&&ts.new_complete_git_objects<=plan.unique_git_objects&&ts.new_dependency_Git_fetches===2*ts.new_complete_git_objects,"transport actual counts");
  need(Number.isSafeInteger(ts.logical_paths_from_existing_cache)&&ts.logical_paths_from_existing_cache>=0&&ts.logical_paths_from_existing_cache<=98&&ts.logical_paths_from_existing_cache+ts.logical_paths_from_new_transport===98,"all logical paths assigned to complete transport");
  PHASE="metadata-functional-fixtures";
  need(sha256(utf8(""))==="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"&&sha256(utf8("abc"))==="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad","standard SHA256 functionality");
  need(pinText("").git_blob==="e69de29bb2d1d6434b8b29ae775ad8c2e48c5391","standard empty Git blob");
  let duplicate=false;try{parseJSON('{"a":1,"a":2}');}catch(e){if(String(e.message)!=="duplicate JSON key")throw e;duplicate=true;}need(duplicate,"duplicate key rejection");
  const exact=parseJSON('{"n":9007199254740993,"s":"\\u00e9\\ud83d\\ude00","x":-0.25}');
  need(exact.n===9007199254740993n&&exact.s==="é😀"&&exact.x===-0.25&&Array.from(exact.s).length===2,"exact JSON integer and Unicode character fixture");
  const lineText="a\r\nb\nc\rd\u2028E";
  need(lines(lineText).length===3&&lines("").length===0&&same([...join(lines(lineText))],[...utf8(lineText)]),"exact author LF-only splitting preserves CR and Unicode separators as data");
  PHASE="original-input-and-data-validation";
  need(control.data.delivery.git_blob==="04ac888b769057528cc64beddce047a22c2b54cf","exact author delivery");
  const {result,unions,coverageRows}=receive(control.data);
  need(READ_BYTES+controlAdmissionBytes<=LIMIT.total,"all original and control input bytes within same cap");
  result.control_admission_bytes=controlAdmissionBytes;result.combined_input_bytes_read=READ_BYTES+controlAdmissionBytes;
  result.JS_input=controlPin;result.JS_receiver=control.adapter_source;result.hash_helper=control.hash_helper;
  result.execution_attempt_id=control.execution_attempt_id;result.transport_statistics=ts;
  result.immutable_Git_postimages_not_filesystem_postimages=true;
  PHASE="normal-publication";
  put("VERIFIED_UNIONS.json",unions);put("READ_COVERAGE.json",coverageRows);put("INPUT_POSTIMAGES.json",READS);put("RESULT.json",result);
  put("MANIFEST.json",{schema:"hepta.batch36.git-js-peer-metadata-manifest.v1",normal:true,payloads:outputs.map(({text,...pin})=>pin),payload_bytes:outputs.reduce((a,x)=>a+x.bytes,0),ROOT_acceptance_pending:true,this_receiver_Python_executed:false});
  return {normal:true,publication_complete:true,checks:result.checks,publication_checks:CHECKS,phase:PHASE,cache_statistics:statistics(),outputs,receiver_calls:1,project_science_H_ref_calls:0};
 } catch(error) {
  const failureStarted=Date.now(),failure={schema:"hepta.batch36.git-js-peer-metadata-failure.v1",normal:false,checks:CHECKS,phase:PHASE,last_work_check:LAST_CHECK,last_read_path:LAST_READ_PATH,type:error.name,reason:String(error.message),known_outputs:outputs.map(({text,...pin})=>pin),input_identities_observed:READS,total_original_input_bytes_read:READ_BYTES,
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
