/* B34 v3 independent Git-text metadata adapter. SOURCE ONLY until ROOT approves.
 * Standard SHA_GIT_HELPER.original.js is a separate fixed dependency.
 * No audited source or original Python receiver is imported/evaluated.
 */
function receiveMetadata(pack) {
 const started=Date.now(),BASE="/workspace/library-files/.scratch/hepta-private-ci-722d298732ac";
 const PEER=BASE+"/batch34_independent_reception_peer_v1",AUDIT=BASE+"/main_bbe2_remaining_source_audit_v1";
 const BATCH=AUDIT+"/batch_34_provider_model_context_consumers_9b849";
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
 function lines(s){LINE_REQUESTS++;if(LINE_CACHE.has(s))return LINE_CACHE.get(s);const b=utf8(s),a=[];let start=0;for(let i=0;i<b.length;i++)if(b[i]===10||b[i]===13){if(b[i]===13&&i+1<b.length&&b[i+1]===10)i++;a.push(b.slice(start,i+1));start=i+1;}if(start<b.length)a.push(b.slice(start));LINE_COMPUTATIONS++;LINE_CACHE.set(s,Object.freeze(a));return a;}
 function join(parts){const n=parts.reduce((a,x)=>a+x.length,0),b=new Uint8Array(n);let p=0;for(const x of parts){b.set(x,p);p+=x.length;}return b;}
 function verifySlice(raw,row,label){need(Number.isSafeInteger(row.start_line)&&Number.isSafeInteger(row.end_line)&&1<=row.start_line&&row.start_line<=row.end_line,"slice range "+label);const a=lines(raw);need(row.end_line<=a.length,"slice EOF");const b=join(a.slice(row.start_line-1,row.end_line));need(b.length===row.range_bytes&&sha256(b)===row.range_sha256,"full slice "+label);return b;}
 function verifyPayload(row){return rawRead(within(BATCH,row.file),row);}

 function receive(spec){
  const d=data(BATCH+"/DELIVERY.json",spec.delivery),payloads=d.payload_files,payloadMap=unique(payloads,"file"),rawRows=d.raw_source_files,sourceMap=unique(rawRows,"path");
  need(d.source_commit===OLD&&d.source_tree===OLD_TREE,"fixed source identity");
  need(d.baseline.fixed_formally_accepted===1593&&d.baseline.dd25_formally_accepted===1595,"frozen formal counts");
  need(d.baseline.pending_predecessor_fixed===1643&&d.baseline.pending_predecessor_dd25===1645&&d.baseline.pending_predecessor_batch==="B33","historical pending");
  need(same(d.successor,{candidate_fixed:1693,candidate_dd25:1695,root_acceptance_pending:true,whole_repo_complete:false}),"candidate only");
  need(payloadMap.size===32&&d.payload_count===32&&sourceMap.size===50,"payload/source sets");
  for(const row of payloads){verifyPayload(row);need(row.normal_create===true&&row.normal_full_fetch===true&&row.normal_fullfetch===true&&row.full_text_equal===true&&row.local_exact===false,"original frozen receipt");}
  need(sum(payloads,"bytes")===3169462&&d.payload_total_bytes===3169462,"payload bytes");
  need(sum(rawRows,"bytes")===873201&&d.raw_source_total_bytes===873201&&sum(rawRows,"lines")===24146&&d.raw_source_total_lines===24146,"source totals");
  const ext=Object.fromEntries(Object.entries(spec.external_inputs).map(([k,row])=>[k,data(row.path,row)]));
  const whole=ext.complete_old_tree;need(whole.complete===true&&whole.commit===OLD&&whole.root_tree===OLD_TREE,"whole fixed tree");
  const entries=unique(whole.entries,"path"),fixed=new Map([...entries].filter(([,x])=>x.type==="blob"));need(fixed.size===12636,"all old blobs");
  const prior=ext.prior_fixed_coverage,priorMap=unique(prior.current_reviewed_files,"path"),ddPrior=ext.prior_dd25_coverage,ddMap=unique(ddPrior.current_reviewed_files,"path");
  const priorReview=ext.prior_fixed_review,ddReview=ext.prior_dd25_review;
  need(priorReview.normal===true&&priorReview.cumulative_accepted_paths===1643&&priorReview.independent_receiver_checks===176271,"B33 formal ROOT");
  need(ddReview.normal===true&&ddReview.current_accepted_live_paths===1645&&ddReview.old_fixed_accepted_paths===1643,"B33 DD25 ROOT");
  need(priorReview.delivery_git_blob===d.baseline.pending_predecessor_delivery_git_blob&&priorReview.delivery_git_blob==="e75666042223888aba7793faa121160fcdda8aa7","exact predecessor");
  need(priorMap.size===1643&&prior.current_reviewed_path_count===1643&&ddMap.size===1645&&ddPrior.current_reviewed_path_count===1645,"accepted full sets");
  need(prior.source_commit===OLD&&prior.source_tree===OLD_TREE&&ddPrior.source_commit===CURRENT&&ddPrior.source_tree===CURRENT_TREE&&ddReview.source_commit===CURRENT&&ddReview.source_tree===CURRENT_TREE,"accepted trees");
  const formal=ext.author_formal_fixed_coverage,formalMap=unique(formal.current_reviewed_files,"path"),formalDD=ext.author_formal_dd25_coverage,formalDDMap=unique(formalDD.current_reviewed_files,"path"),formalReview=ext.author_formal_fixed_review,formalDDReview=ext.author_formal_dd25_review;
  need(formalMap.size===1593&&formalDDMap.size===1595&&formalReview.normal===true&&formalReview.cumulative_accepted_paths===1593&&formalDDReview.normal===true&&formalDDReview.current_accepted_live_paths===1595,"historical B32 formal");
  need(same(data(BATCH+"/predecessor/ROOT_REVIEW.json"),formalReview)&&same(data(BATCH+"/predecessor/ROOT_DD25_TRANSFER_REVIEW.json"),formalDDReview),"copied B32 receipts");
  need([...formalMap].every(([p,r])=>same(priorMap.get(p),r))&&[...formalDDMap].every(([p,r])=>same(ddMap.get(p),r)),"whole B32 inheritance");
  for(const [p,r] of priorMap){need(fixed.has(p)&&r.git_blob===fixed.get(p).sha,"prior blob");if(own(r,"bytes"))need(r.bytes===fixed.get(p).size,"prior size");}
  const pending=new Map([...priorMap].filter(([p])=>!formalMap.has(p)));need(pending.size===50&&disjoint(pending.keys(),formalDDMap.keys()),"exact pending50");
  const h=data(BATCH+"/FORMAL_PREDECESSOR.initial.json");
  need(h.accepted_fixed_paths===1593&&h.accepted_dd25_paths===1595&&h.pending_prior_batch==="B33"&&h.candidate_prior_fixed===1643&&h.candidate_prior_dd25===1645&&h.whole_repo_complete===false,"preserved pending snapshot");
  need(h.prior_coverage_git===spec.external_inputs.prior_fixed_coverage.git_blob&&h.root_accepted_prior_review_git===spec.external_inputs.author_formal_fixed_review.git_blob&&d.baseline.pending_predecessor_coverage_git_blob===spec.external_inputs.prior_fixed_coverage.git_blob,"predecessor identities");

  const reading=data(BATCH+"/COMPLETE_READ_INPUT.json"),notes=reading.notes,noteMap=unique(notes,"path"),identityMap=unique(data(BATCH+"/SOURCE_IDENTITIES.json"),"path"),scope=data(BATCH+"/FIXED_SCOPE_INPUT.json"),scopeMap=unique(scope.files,"path"),fetchMap=unique(data(BATCH+"/SOURCE_FETCH_LEDGER.actual.json"),"path"),classification=data(BATCH+"/SOURCE_CLASSIFICATION.final.json"),classes=classification.categories;
  need(noteMap.size===50&&identityMap.size===50&&[identityMap,sourceMap,scopeMap,fetchMap,classes].every(x=>setEq(noteMap.keys(),keys(x))),"six exact source sets");
  need(disjoint(noteMap.keys(),priorMap.keys())&&disjoint(noteMap.keys(),ddMap.keys()),"no repeated credit");
  need(reading.source_commit===OLD&&scope.source_commit===OLD&&reading.source_tree===OLD_TREE&&scope.source_tree===OLD_TREE,"scope identity");
  need(reading.source_execution===false&&reading.tests_execution===false&&reading.context_full_file_credit===0,"author static scope");
  need(scope.file_count===50&&scope.total_bytes===873201&&scope.previous_paths_after_batch33_candidate===1643&&scope.previous_paths_formally_root_accepted===1593,"prospective queue");
  const ledger=data(BATCH+"/READ_LEDGER.json");need(same(ledger.rows,reading.reads)&&same(ledger.rejected,reading.rejected),"canonical ledger");
  const attempts=ledger.rows,attemptMap=unique(attempts,"id"),accepted=attempts.filter(x=>x.read_credit===1),rejected=ledger.rejected;
  need(attempts.length===204&&ledger.attempts===204&&accepted.length===199&&ledger.complete===199,"204attempt199complete");
  need(rejected.length===5&&ledger.rejected_credit===0&&ledger.all_rejected_replaced_completely===true,"five rejections");
  const rd=data(BATCH+"/REJECTED_DISPLAYS.json");need(same(rd.rows,rejected)&&rd.read_credit===0&&rd.replacements_required_and_completed===true,"rejected originals");
  const supplement=data(BATCH+"/RANGE_PLAN_SUPPLEMENT.final.json"),plans=data(BATCH+"/RANGE_PLAN.json").concat(supplement.replacements),planMap=unique(plans,"planned_id");
  need(plans.length===204&&setEq(planMap.keys(),attemptMap.keys()),"planned full read set");
  need(supplement.original_plan_unchanged===true&&supplement.rejected_credit===0&&setEq(supplement.original_rejected_ids,rejected.map(x=>x.id)),"replacement scope");
  const rawByPath=new Map(),coverageRows=[];
  for(const [path,note] of noteMap){
   const sourcePath=within(BATCH+"/sources",path),raw=rawRead(sourcePath,sourceMap.get(path)),pin=READS[sourcePath],i=identityMap.get(path),f=fetchMap.get(path),s=sourceMap.get(path),q=scopeMap.get(path);rawByPath.set(path,raw);
   need(s.file==="sources/"+path&&note.local_path===sourcePath&&i.local_path===sourcePath&&f.local_path===sourcePath,"source logical location");
   for(const k of ["bytes","sha256","git_blob"])need(pin[k]===note[k]&&pin[k]===i[k]&&pin[k]===f[k],"shared source identity");
   need(fixed.has(path)&&pin.git_blob===fixed.get(path).sha&&pin.git_blob===q.git_blob&&pin.bytes===fixed.get(path).size&&pin.bytes===q.bytes,"source tree membership");
   const n=lines(raw).length;need([note.lines,i.lines,s.lines,f.lines].every(x=>x===n),"complete source lines");
   need(note.semantic_read_complete===true&&note.read_credit===1&&note.normal_full_git_fetch===true&&note.local_exact===true,"full source evidence");
   need(Boolean(note.semantic_summary_zh)&&Boolean(note.product_chain_zh),"semantic notes");
   need(note.class===i.class&&note.class===classes[path]&&note.hepta===false,"classification");
   need(f.read_credit===0&&f.semantic_read_complete===false&&f.normal_full_git_fetch===true,"fetch zero credit");
   need(s.semantic_read_complete===true&&s.read_credit===1&&s.original_local_exact===true&&s.normal_full_git_fetch===true,"delivery source scope");
   const spans=accepted.filter(x=>x.path===path).sort((a,b)=>a.start_line-b.start_line);let cursor=1;
   for(const row of spans){need(row.start_line===cursor,"contiguous full read");cursor=row.end_line+1;}
   need(cursor===note.lines+1,"full source EOF");
   const ids=spans.map(x=>x.id),ranges=spans.map(x=>[x.start_line,x.end_line]);
   need(same(note.read_ids,ids)&&same(s.read_ids,ids)&&same(note.read_ranges,ranges),"all source ranges");
   coverageRows.push({path,...pin,lines:n,read_ids:ids,read_ranges:ranges,author_semantic_read_credit:1,receiver_new_semantic_read_credit:0});
  }

  for(const row of attempts){const plan=planMap.get(row.id);
   for(const k of ["path","git_blob","start_line","end_line","range_bytes","range_sha256"])need(same(row[k],plan[k]),"planned slice");
   need(row.git_blob===noteMap.get(row.path).git_blob,"slice fixed source");verifySlice(rawByPath.get(row.path),row,row.id);need(row.complete_display_pending===false,"no pending display");
   if(row.read_credit===1){need(row.display_complete===true&&!row.display_rejected,"accepted display");need(Boolean(row.tool_chunk_id)||Boolean(row.cached_display_id&&row.display_transport),"display provenance");}
   else need(row.read_credit===0&&row.display_complete===false&&row.display_rejected===true,"rejected zero credit");
  }
  need(setEq(rejected.map(x=>x.id),attempts.filter(x=>x.read_credit===0).map(x=>x.id)),"all zero-credit attempts");
  const replacements=[],declared=unique(d.rejected_replacements,"id");
  for(const row of rejected){const original=attemptMap.get(row.id);for(const k of ["id","path","git_blob","start_line","end_line","range_bytes","range_sha256"])need(same(row[k],original[k]),"rejected original");
   need(row.read_credit===0&&row.display_complete===false&&Boolean(row.rejection_reason),"rejection retained");const ids=row.replaced_by;need(ids.length>0&&ids.length===new Set(ids).size,"replacement IDs");const pieces=[];let cursor=row.start_line;
   for(const id of ids){const r=attemptMap.get(id);need(r.read_credit===1&&r.display_complete===true,"accepted replacement");need(r.path===row.path&&r.git_blob===row.git_blob&&r.start_line===cursor&&r.end_line<=row.end_line&&planMap.get(id).replaces===row.id,"contiguous replacement");pieces.push(verifySlice(rawByPath.get(row.path),r,id));cursor=r.end_line+1;}
   const combined=join(pieces);need(cursor===row.end_line+1&&combined.length===row.range_bytes&&sha256(combined)===row.range_sha256,"whole rejected span recovered");
   need(same(declared.get(row.id),{id:row.id,replaced_by:ids,credit:0}),"delivery rejection map");replacements.push(...ids);
  }
  need(replacements.length===7&&new Set(replacements).size===7&&d.complete_replacement_segments===7&&ledger.complete_replacement_segments===7,"seven replacements");
  const manifest=data(BATCH+"/FULL_READ_MANIFEST.json");
  need(same(manifest.new_files,notes)&&manifest.files===50&&manifest.bytes===873201&&manifest.lines===24146&&manifest.complete_segments===199&&manifest.rejected_segments===5&&manifest.rejected_credit===0&&manifest.complete_replacement_segments===7&&manifest.context_new_credit===0,"full read manifest");
  need(sum(notes,"lines")===24146&&sum(notes,"bytes")===873201,"source totals");
  const context=data(BATCH+"/CONTEXT_INPUT.json"),contextMap=unique(context.sources,"path"),contextDeclared=unique(d.cross_reference_evidence,"path");
  need(contextMap.size===4&&contextDeclared.size===4&&context.reads.length===4&&context.new_full_file_credit===0&&disjoint(contextMap.keys(),noteMap.keys()),"context zero credit");
  for(const [path,row] of contextMap){const x=contextDeclared.get(path);need(x.file==="context_sources/"+path,"context location");rawRead(within(BATCH,x.file),row);
   need(fixed.has(path)&&row.git_blob===fixed.get(path).sha&&row.bytes===fixed.get(path).size,"context fixed tree");
   need(["bytes","sha256","git_blob"].every(k=>x[k]===row[k]),"context delivery pin");
   need(row.full_file_coverage_credit===0&&row.full_source_semantics_read===false&&row.normal_full_git_fetch===true,"context partial scope");}
  for(const row of context.reads){const o=contextMap.get(row.path);verifySlice(rawRead(within(BATCH+"/context_sources",row.path)),row,row.id);
   need(row.git_blob===o.git_blob&&row.display_complete===true&&row.complete_display_pending===false&&row.read_credit===1&&row.full_file_coverage_credit===0&&row.new_coverage_credit===0,"context partial only");}

  const coverage=data(BATCH+"/CURRENT_COVERAGE.json"),currentMap=unique(coverage.current_reviewed_files,"path");
  need(currentMap.size===1693&&coverage.current_reviewed_path_count===1693&&setEq(currentMap.keys(),[...priorMap.keys(),...noteMap.keys()]),"candidate fixed union");
  need([...priorMap].every(([p,r])=>same(currentMap.get(p),r))&&same(coverage.new_full_read_files,notes),"full inherited/new rows");
  for(const [p,r] of noteMap)need(same(currentMap.get(p),{...r,scope:"new_full_semantic_coverage_same_blob_9b849"}),"exact new row");
  need(coverage.source_commit===OLD&&coverage.source_tree===OLD_TREE&&coverage.prior_coverage_git_blob===spec.external_inputs.prior_fixed_coverage.git_blob&&coverage.formal_prior_coverage_git_blob===spec.external_inputs.author_formal_fixed_coverage.git_blob&&coverage.prior_root_review_git_blob===spec.external_inputs.author_formal_fixed_review.git_blob,"coverage predecessor identities");
  need(coverage.same_blob_inherited_count===1643&&coverage.root_formally_accepted_at_delivery===1593&&coverage.formal_inherited_count===1593&&coverage.inherited_pending_root_count===50&&same(coverage.inherited_pending_batches,["B33"])&&coverage.new_50_root_review_pending===true,"historical pending preserved");
  const counts=Object.create(null);for(const r of notes)counts[r.class]=(counts[r.class]??0)+1;
  need(same(counts,{implementation_candidate:19,test_or_test_support_source:31})&&!notes.some(x=>x.path.startsWith("codex-rs/hepta-")),"19implementation31tests0Hepta");
  need(classification.source_count===50&&classification.implementation_count===19&&classification.test_or_support_count===31&&classification.full_file_classification_only===true,"classification totals");
  need(same(coverage.new_class_counts,counts)&&same(coverage.new_hepta_class_counts,{}),"new counts");
  const remaining={...prior.remaining_repository_class_counts};for(const [k,n] of Object.entries(counts)){need(own(remaining,k),"known class");remaining[k]-=n;}
  need(same(coverage.remaining_repository_class_counts,remaining)&&Object.values(remaining).every(x=>Number.isSafeInteger(x)&&x>=0),"remaining classes");
  need(same(coverage.remaining_hepta_class_counts,prior.remaining_hepta_class_counts)&&same(coverage.hepta_directory_counts,prior.hepta_directory_counts),"Hepta unchanged");
  need(Object.values(remaining).reduce((a,x)=>a+x,0)===12636-1693,"whole repository incomplete");
  const proof=data(BATCH+"/DD25_TREE_TRANSITION_PROOF.actual.json");need(same(proof,ext.accepted_tree_transition),"accepted transition identity");
  const tr=ext.tree_transition_ROOT_review;
  need(tr.normal===true&&tr.old_commit===OLD&&tr.new_commit===CURRENT&&tr.new_tree===CURRENT_TREE&&tr.independently_reconstructed_old_and_new_trees===8,"normal tree reconstruction");
  need(proof.old_commit===OLD&&proof.new_commit===CURRENT&&proof.old_tree===OLD_TREE&&proof.new_tree===CURRENT_TREE&&proof.changed_leaf_blobs===4&&proof.new_or_removed_paths===0,"complete tree transition");
  const changed=new Map();for(const level of proof.levels){need(level.entries-level.unchanged_entries===level.changed.length,"frontier counts");for(const row of level.changed)if(row.old.type==="blob"){need(!changed.has(row.path),"unique changed leaf");changed.set(row.path,row);}}
  const names=["prompt_delivery.rs","prompt_delivery_tests.rs","prompt_pipeline.rs","prompt_pipeline_tests.rs"].map(x=>"codex-rs/hepta-intelligence/src/"+x);
  need(setEq(changed.keys(),names)&&disjoint(noteMap.keys(),changed.keys())&&disjoint(pending.keys(),changed.keys()),"new rows unaffected by four changes");
  for(const [p,r] of changed)need(fixed.has(p)&&r.old.sha===fixed.get(p).sha&&r.old.size===fixed.get(p).size,"old changed leaf");
  for(const [p,r] of ddMap){const e=changed.has(p)?changed.get(p).new:fixed.get(p);need(e&&r.git_blob===e.sha,"all DD25blobs");if(own(r,"bytes"))need(r.bytes===e.size,"all DD25sizes");}

  const transfer=data(BATCH+"/DD25_SAME_BLOB_TRANSFER.json");
  need(transfer.fixed_commit===OLD&&transfer.fixed_tree===OLD_TREE&&transfer.dd25_commit===CURRENT&&transfer.dd25_tree===CURRENT_TREE,"transfer tree identities");
  need(transfer.accepted_prior_paths===1595&&transfer.pending_prior_same_blob_paths===50&&transfer.candidate_predecessor_paths===1645&&transfer.new_same_blob_paths===50&&transfer.candidate_paths===1695&&transfer.root_acceptance_pending===true,"historical transfer counts");
  for(const [name,label] of [["formal_prior_dd25_review_git_blob","author_formal_dd25_review"],["formal_prior_dd25_coverage_git_blob","author_formal_dd25_coverage"],["tree_transition_proof_git_blob","accepted_tree_transition"],["pending_prior_batch33_transfer_git_blob","prior_transfer"]])need(transfer[name]===spec.external_inputs[label].git_blob,"transfer exact original pin");
  const transferred=unique(transfer.new_paths,"path"),pendingTransfer=unique(transfer.pending_predecessor_paths,"path"),priorNew=unique(ext.prior_transfer.new_paths,"path");
  need(setEq(transferred.keys(),noteMap.keys())&&setEq(pendingTransfer.keys(),pending.keys())&&setEq(priorNew.keys(),pending.keys()),"complete transfer sets");
  for(const [path,row] of pending){const e={path,git_blob:row.git_blob,bytes:row.bytes};need(same(pendingTransfer.get(path),e)&&same(priorNew.get(path),e),"pending exact transfer");need(ddMap.has(path)&&ddMap.get(path).git_blob===row.git_blob,"pending now formally accepted");}
  const ddCandidate=new Map(ddMap);
  for(const [path,row] of noteMap){need(same(transferred.get(path),{path,git_blob:row.git_blob,bytes:row.bytes}),"new exact transfer");ddCandidate.set(path,row);}
  need(ddCandidate.size===1695&&[...ddMap].every(([p,r])=>same(ddCandidate.get(p),r)),"complete DD25union");
  need(transfer.changed_prompt_blobs_inherited_as_new===false&&transfer.whole_repository_complete===false&&transfer.project_execution===false,"transfer no expanded credit");
  const next=data(BATCH+"/NEXT_SCOPE_PLAN.json"),future=unique(next.files,"path");
  need(future.size===50&&next.file_count===50&&disjoint(future.keys(),currentMap.keys()),"fifty unread successors");
  for(const [p,r] of future)need(fixed.has(p)&&r.git_blob===fixed.get(p).sha&&r.bytes===fixed.get(p).size&&r.read_credit===0,"future fixed pins zero credit");
  need(sum([...future.values()],"bytes")===391075&&next.total_bytes===391075&&[...future.keys()].filter(p=>p.startsWith("codex-rs/hepta-")).length===27&&next.hepta_files===27,"future totals");
  need(next.previous_paths_formally_root_accepted===1593&&next.previous_paths_after_batch34_candidate===1693&&same(next.pending_prior_batches,["B33","B34"])&&next.source_semantics_unread===true,"future freeze-time status");
  const partial=data(BATCH+"/PARTIAL_SEMANTIC_NOTES.json");
  need(partial.additional_coverage_credit===0&&partial.notes.length===9&&unique(partial.notes,"id").size===9&&partial.superseded_for_full_file_completion_by==="COMPLETE_READ_INPUT.json","nine partial notes");
  for(const r of partial.notes){need(noteMap.has(r.path)&&r.git_blob===noteMap.get(r.path).git_blob&&r.full_file_credit===0&&r.source_execution===false,"partial scope");
   const pieces=r.read_ids.map(id=>attemptMap.get(id));need(pieces.every(p=>p&&p.read_credit===1&&p.path===r.path&&p.git_blob===r.git_blob),"partial accepted IDs");need(same(r.ranges,pieces.map(p=>[p.start_line,p.end_line])),"partial ranges");}

  for(const name of ["primary_report","primary_coverage","source_identity_manifest","source_read_notes","source_review_matrix","visible_read_ledger","rejected_read_ledger","training_consumer_chain","pure_metadata_validation","metadata_program","metadata_independent_receiver_prepared_only","metadata_inputs","metadata_predecessor_interruption","minimal_fix_design","findings_payload","context_input","partial_semantic_notes","next_scope","live_main_transfer"]){
   const a=d[name],b=payloadMap.get(a.file);need(b&&["bytes","sha256","git_blob"].every(k=>a[k]===b[k]),"full alias pin");
  }
  const declaredInputs=data(BATCH+"/VERIFICATION_INPUTS.json");need(unique(declaredInputs.files,"file").size===15,"fifteen original verifier inputs");
  for(const r of declaredInputs.files){const e=payloadMap.get(r.file);need(e&&["bytes","sha256","git_blob"].every(k=>r[k]===e[k]),"original verifier input");}
  for(const [name,label] of [["prior_coverage","prior_fixed_coverage"],["fixed_tree","complete_old_tree"]])need(["bytes","sha256","git_blob"].every(k=>declaredInputs[name][k]===spec.external_inputs[label][k]),"original external pin");
  need(declaredInputs.source_location==="sources/<original repository path>"&&declaredInputs.context_location==="context_sources/<original repository path>","original input locations");
  const author=data(BATCH+"/METADATA_VALIDATION.actual.json"),execution=d.metadata_execution;
  need(author.normal===true&&author.checks===9574&&execution.normal===true&&execution.checks===9574&&execution.engine==="functions.exec JS metadata only"&&execution.unix_exit_code===null&&execution.local_python_receiver_executed===false,"author JS receipt not Python exit");
  const expected={source_files:50,source_bytes:873201,source_lines:24146,complete_display_segments:199,rejected_display_segments:5,complete_replacement_segments:7,rejected_credit:0,context_new_credit:0,formal_prior_fixed:1593,formal_prior_dd25:1595,pending_predecessor_fixed:1643,pending_predecessor_dd25:1645,candidate_fixed:1693,candidate_dd25:1695,next_source_files:50,next_source_bytes:391075};
  for(const [k,v] of Object.entries(expected))need(author[k]===v,"original receipt "+k);
  need(same(author.pending_root_batches,["B33","B34"])&&author.audited_source_imported_or_executed===false&&author.tests_or_science_executed===false&&author.H_or_remote_process_called===false&&author.Git_refs_written===false,"author scope retained");
  need(same(author.remaining_repository_class_counts,coverage.remaining_repository_class_counts)&&same(author.remaining_hepta_class_counts,coverage.remaining_hepta_class_counts),"author residual classes");
  const ho=data(BATCH+"/HASH_METADATA_OBSERVATION.actual.json");
  need(ho.normal===true&&ho.checks===154&&ho.source_files===50&&ho.all_preexisting_python_pins_equal===true,"original hash crosscheck only");
  const interruption=data(BATCH+"/LOCAL_WRITE_INTERRUPTION.actual.json"),o=interruption.observation;
  need(o.session_id===49905&&o.initial_chunk_id==="51e38c"&&o.second_chunk_id==="51f060"&&o.final.chunk_id==="8a98d1"&&o.uncertain_until_verified===true&&o.session_no_longer_available===true&&o.local_state_requires_read_only_reconciliation===true&&interruption.project_execution===false,"original interrupted metadata retained");
  need(d.static_product_changes===false,"no applied product patch");
  need(used.size===101&&setEq(used,inputRows.keys()),"complete original101input closure");
  PHASE="postimage-validation";
  for(const [path,pin] of Object.entries(READS))rawRead(path,pin,true);
  need(READ_BYTES===30600096,"two whole passes of15300048 bytes");
  need(ORIGINAL_PINS===101&&POSTIMAGE_PINS===101,"one original and independent postimage hash for every path");
  need(LINE_COMPUTATIONS<=56,"50sources plus4context plus2fixture texts");
  const result={schema:"hepta.batch34.git-js-independent-metadata-reception.v3",normal:true,checks:CHECKS,
   source_files:50,source_bytes:873201,source_lines:24146,payloads:32,payload_bytes:3169462,
   complete_display_segments:199,rejected_zero_credit_segments:5,complete_replacement_segments:7,
   context_files:4,context_spans:4,context_new_credit:0,partial_notes:9,partial_notes_new_credit:0,
   author_original_JS_metadata_checks:9574,author_metadata_verifier_reexecuted:false,author_interrupted_metadata_session:49905,interrupted_session_reissued:false,
   source_semantic_reads_by_receiver:0,source_semantic_credit_origin:"Author full reads and explicit ledger; receiver checks complete bytes/ranges/sets.",
   formal_prior_at_author_freeze_fixed:1593,formal_prior_at_author_freeze_dd25:1595,later_ROOT_accepted_predecessor_fixed:1643,later_ROOT_accepted_predecessor_dd25:1645,
   later_ROOT_fixed_review:spec.external_inputs.prior_fixed_review,later_ROOT_dd25_review:spec.external_inputs.prior_dd25_review,
   verified_candidate_fixed:1693,verified_candidate_dd25:1695,ROOT_final_acceptance_pending:true,whole_repository_complete:false,
   fixed_commit:OLD,fixed_tree:OLD_TREE,mapped_current_commit:CURRENT,mapped_current_tree:CURRENT_TREE,live_branch_tip_queried_here:false,
   DD25_identity_basis:"Pinned normal ROOT full tree transition and complete accepted B33 sets.",
   next_source_files:50,next_source_bytes:391075,all_input_postimages_equal:true,project_tests_models_solvers_H_ref_calls:0,
   actual_cpu_seconds:null,original_Python_receiver_executed:false,original_Python_RLIMIT_enforced:false,
   carrier:"functions V8 pure metadata on two complete immutable Git text fetches",filesystem_stability_or_local_file_presence_claimed:false,
   cooperative_core_wall_ms:Date.now()-started,total_input_bytes_read:READ_BYTES,network_fetches_excluded_from_core_timer:true,cache_statistics:statistics()};
  function cpCompare(a,b){const x=Array.from(a),y=Array.from(b);for(let i=0;i<Math.min(x.length,y.length);i++){const d=x[i].codePointAt(0)-y[i].codePointAt(0);if(d)return d;}return x.length-y.length;}
  const unions={schema:"hepta.batch34.verified-candidate-unions.v1",ROOT_acceptance_pending:true,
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
  need(pack&&pack.schema==="hepta.batch34.git-js-transport.v3","new JS transport identity");
  need(typeof pack.input_text==="string","whole ROOT-fixed new input");const controlPin=pinText(pack.input_text);
  need(controlPin.sha256===pack.input_sha256,"ROOT-fixed new input");
  const control=parseJSON(pack.input_text);
  let controlAdmissionBytes=utf8(pack.input_text).length;
  need(control.schema==="hepta.batch34.git-js-independent-input.v3"&&control.execution_authority==="ROOT-only"&&control.source_execution_authorized===false,"metadata-only authority");
  need(same(control.limits,LIMIT)&&same(control.failure_publication_limits,FAILURE_LIMIT)&&control.original_python_receiver_executed===false,"declared60s work budget and unchanged separate bounded failure publication");
  for(const [field,pin] of [["adapter_source_text",control.adapter_source],["hash_helper_text",control.hash_helper],["dependency_plan_text",control.dependency_plan],["prior_failure_text",control.prior_failure],["prior_v2_receipt_text",control.prior_v2_receipt],["prior_v2_failure_text",control.prior_v2_failure]]){
   need(typeof pack[field]==="string"&&same(pinText(pack[field]),{bytes:pin.bytes,sha256:pin.sha256,git_blob:pin.git_blob}),"complete new source/plan admission");
   controlAdmissionBytes+=utf8(pack[field]).length;
  }
  need(control.prior_failure.bytes===1029&&control.prior_failure.sha256==="5d96c12e50bd85ae671e35aa4b2ecfcefd1cb9b6347b08ee9da9b2334bdcf028"&&control.prior_failure.git_blob==="da4a6a979e0e69b6812fb354f4d316dec8f2c3c4","exact original failed ROOT receipt");
  const priorFailure=parseJSON(pack.prior_failure_text);
  need(priorFailure.normal===false&&priorFailure.receiver_calls===1&&priorFailure.old_Python_receiver_executed===false,"v1 failure preserved, no old Python execution");
  need(control.transport.mode==="reuse-completed-v1-two-fetch-strings"&&control.transport.new_dependency_fetches===0&&control.transport.full_fetches_per_path===2,"explicit transport reuse, new full hash checks");
  need(control.dependency_plan.bytes===39552&&control.dependency_plan.sha256==="8ced7c70e592da81cd1490b05a4ee38f2ff7be7568968a3dbc4aa948dd18cb0e"&&control.dependency_plan.git_blob==="a39838a0e2255be88792fc5754f344e6b3dd8221","exact preserved101plan");
  const plan=parseJSON(pack.dependency_plan_text);
  need(plan.normal===true&&plan.files===101&&plan.bytes===15300048&&plan.receiver_executed===false,"historical metadata dependency plan");
  const planRows=unique(plan.rows,"path");need(planRows.size===101&&sum(plan.rows,"bytes")===15300048,"all101 plan identities");
  need(Array.isArray(pack.files)&&pack.files.length===101,"all transport slots");
  for(const item of pack.files){
   need(typeof item.path==="string"&&planRows.has(item.path)&&!inputRows.has(item.path),"exact unique transport path");
   const r=planRows.get(item.path);need(same(item.pin,{bytes:r.bytes,sha256:r.sha256,git_blob:r.git_blob}),"complete transport pin");
   need(item.normal_original_full_fetch===true&&item.normal_postimage_full_fetch===true,"two separately completed Git reads");
   need(typeof item.original_text==="string"&&typeof item.postimage_text==="string"&&utf8(item.original_text).length<=LIMIT.single&&utf8(item.postimage_text).length<=LIMIT.single,"full bounded transport strings");
   inputRows.set(item.path,Object.freeze({path:item.path,pin:Object.freeze({bytes:r.bytes,sha256:r.sha256,git_blob:r.git_blob}),original_text:item.original_text,postimage_text:item.postimage_text}));
  }
  need(setEq(inputRows.keys(),planRows.keys()),"whole input map");
  PHASE="metadata-functional-fixtures";
  // Normal functional fixtures for the metadata engine only, not project tests.
  need(sha256(utf8(""))==="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"&&sha256(utf8("abc"))==="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad","standard SHA256 vectors");
  need(pinText("").git_blob==="e69de29bb2d1d6434b8b29ae775ad8c2e48c5391","standard empty Git blob");
  let duplicate=false;try{parseJSON('{"a":1,"a":2}');}catch(e){if(String(e.message)!=="duplicate JSON key")throw e;duplicate=true;}need(duplicate,"duplicate key rejection fixture");
  const exact=parseJSON('{"n":9007199254740993,"s":"\\u00e9\\ud83d\\ude00","x":-0.25}');
  need(exact.n===9007199254740993n&&exact.s==="é😀"&&exact.x===-0.25,"exact JSON integer and UTF8 fixture");
  need(lines("a\r\nb\nc\rd").length===4&&lines("").length===0&&same([...join(lines("a\r\nb\nc\rd"))],[...utf8("a\r\nb\nc\rd")]),"complete CRLF/LF/CR byte ranges");
  PHASE="original-input-and-data-validation";
  const oldInputPath=PEER+"/INPUT.json";
  const raw=rawRead(oldInputPath,{bytes:9168,sha256:"22a1411232b56d61dc5543a46c00c7f104bef7b227fa8dfe4dcaf732201878fd",git_blob:"0aba7e9eeed4bf97f00e47eb8864beecb30139b2"});
  const spec=parseJSON(raw);
  need(spec.schema==="hepta.batch34.independent-peer-input.v1"&&same(spec.budget,{cpu_seconds:15,wall_seconds:30,single_read_bytes:8388608,total_read_bytes:67108864,total_output_bytes:8388608}),"unchanged original Python contract retained as data");
  rawRead(PEER+"/receive_metadata.py",spec.receiver);
  need(spec.output===PEER+"/actual_one","original output identity recorded only; no FS claim");
  const {result,unions,coverageRows}=receive(spec);
  need(READ_BYTES+controlAdmissionBytes<=LIMIT.total,"all original and control input bytes within same read cap");
  result.input={path:oldInputPath,...READS[oldInputPath]};
  result.control_admission_bytes=controlAdmissionBytes;
  result.combined_input_bytes_read=READ_BYTES+controlAdmissionBytes;
  result.JS_input=controlPin;
  result.JS_receiver=control.adapter_source;result.hash_helper=control.hash_helper;
  result.execution_attempt_id=control.execution_attempt_id;
  result.git_input_fetches_in_this_attempt=0;result.retained_normal_git_input_fetches=202;result.prior_failed_attempt_receipt=control.prior_failure;result.prior_v2_failed_attempt_receipt=control.prior_v2_receipt;result.prior_v2_failure_detail=control.prior_v2_failure;result.immutable_Git_postimages_not_filesystem_postimages=true;
  PHASE="normal-publication";
  put("VERIFIED_UNIONS.json",unions);put("READ_COVERAGE.json",coverageRows);put("INPUT_POSTIMAGES.json",READS);put("RESULT.json",result);
  put("MANIFEST.json",{schema:"hepta.batch34.git-js-peer-metadata-manifest.v3",normal:true,payloads:outputs.map(({text,...pin})=>pin),payload_bytes:outputs.reduce((a,x)=>a+x.bytes,0),ROOT_acceptance_pending:true,Python_receiver_executed:false});
  return {normal:true,publication_complete:true,checks:result.checks,publication_checks:CHECKS,phase:PHASE,cache_statistics:statistics(),outputs,receiver_calls:1,project_science_H_ref_calls:0};
 } catch(error) {
  const failureStarted=Date.now(),failure={schema:"hepta.batch34.git-js-peer-metadata-failure.v3",normal:false,checks:CHECKS,phase:PHASE,last_work_check:LAST_CHECK,last_read_path:LAST_READ_PATH,type:error.name,reason:String(error.message),known_outputs:outputs.map(({text,...pin})=>pin),input_identities_observed:READS,total_original_input_bytes_read:READ_BYTES,
   cache_statistics:statistics(),work_wall_ms:Date.now()-started,failure_publication_limits:FAILURE_LIMIT,Python_receiver_executed:false,project_science_H_ref_calls:0,no_original_failure_or_unknown_reclassified:true};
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
