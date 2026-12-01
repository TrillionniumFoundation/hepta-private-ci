"use strict";
function wf_unique_json(raw) {
  let position = 0;
  const white = () => { while (position < raw.length && /[ \t\r\n]/.test(raw[position])) position += 1; };
  const string = () => {
    const begin = position;
    wf_assert(raw[position++] === '"', "JSON string");
    let escaped = false;
    while (position < raw.length) {
      const ch = raw[position++];
      if (escaped) { escaped = false; continue; }
      if (ch === "\\") { escaped = true; continue; }
      if (ch === '"') return JSON.parse(raw.slice(begin,position));
    }
    throw new Error("unterminated JSON string");
  };
  const value = depth => {
    wf_assert(depth <= 5, "JSON nesting cap");
    white();
    if (raw[position] === '"') return string();
    if (raw[position] === "{") {
      position += 1; white(); const out = Object.create(null), seen = new Set();
      if (raw[position] === "}") { position += 1; return out; }
      while (true) {
        white(); const key = string();
        wf_assert(!seen.has(key), "duplicate JSON key"); seen.add(key);
        white(); wf_assert(raw[position++] === ":", "JSON colon");
        out[key] = value(depth+1); white();
        if (raw[position] === "}") { position += 1; return out; }
        wf_assert(raw[position++] === ",", "JSON object separator");
      }
    }
    if (raw[position] === "[") {
      position += 1; white(); const out = [];
      if (raw[position] === "]") { position += 1; return out; }
      while (true) {
        out.push(value(depth+1)); white();
        if (raw[position] === "]") { position += 1; return out; }
        wf_assert(raw[position++] === ",", "JSON array separator");
      }
    }
    const token = /^(?:null|true|false|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)/.exec(raw.slice(position));
    wf_assert(token, "JSON primitive");
    position += token[0].length;
    return JSON.parse(token[0]);
  };
  const parsed = value(0); white();
  wf_assert(position === raw.length, "JSON trailing data");
  return parsed;
}
function wf_parse_writer(raw, task) {
  wf_assert(typeof raw === "string" && wf_utf8(raw).length <= 8192, "writer raw byte cap");
  const value = wf_unique_json(raw);
  wf_assert(value && typeof value === "object" && !Array.isArray(value), "one JSON object");
  if (wf_same(Object.keys(value).sort(),["instance_id","status"]) && value.status === "ABSTAIN") {
    wf_assert(value.instance_id === task.instance_id, "abstention ID");
    return {abstained:true, head_valid:false, reported_no_tools:null};
  }
  const expected = ["construction_summary","declared_tool_use","head_q256","instance_id","parent_logits_q256"];
  wf_assert(wf_same(Object.keys(value).sort(),expected), "exact response keys");
  wf_assert(value.instance_id === task.instance_id, "response ID");
  wf_assert(wf_shape(value.head_q256,2,7,4096), "candidate dyadic coefficient domain");
  wf_assert(wf_shape(value.parent_logits_q256,8,2,28672), "prediction integer domain");
  wf_assert(typeof value.construction_summary === "string" &&
    Array.from(value.construction_summary).length <= 1200, "construction summary bound");
  wf_assert(Array.isArray(value.declared_tool_use) &&
    value.declared_tool_use.every(x => typeof x === "string"), "tool declaration");
  return {abstained:false, head_valid:true, reply:value,
    reported_no_tools:value.declared_tool_use.length === 0};
}
function wf_labels(domain, ledger) {
  const labels = {A:[],B:[],TARGET:[]};
  // Independent physical-input predicates, no tensors or submitted predictions.
  for (const name of ["A","B","TARGET"]) {
    for (const x of domain) {
      wf_increment(ledger,"independent_boolean_labels",24);
      let t;
      if (name === "A") t = x[0] !== x[1] ? 1 : 0;
      else if (name === "B") t = x[1] !== x[2] ? 1 : 0;
      else t = x[0] !== x[2] ? 1 : 0;
      labels[name].push([256 * (1-t),256 * t]);
    }
  }
  return labels;
}
function wf_forward(task, head, x, kind, ledger, budget) {
  budget();
  wf_assert(["parent","candidate","baseline"].includes(kind), "forward kind");
  wf_assert(wf_shape(head,2,7,4096), "head before forward");
  wf_increment(ledger,kind+"_forward_attempts",32);
  wf_increment(ledger,"forward_attempts",96);
  const dense = (matrix, bias, input, absLimit) => matrix.map((row,r) => {
    let sum = bias[r];
    for (let j = 0; j < input.length; j++) {
      wf_increment(ledger,"forward_integer_products",3936);
      const product = row[j] * input[j];
      wf_increment(ledger,"forward_integer_additions",3936);
      sum += product;
      wf_assert(wf_integer(sum,absLimit), "integer/partial-sum bound");
    }
    return sum;
  });
  const relu = vector => vector.map(v => {
    wf_increment(ledger,"relu_values",864);
    return v > 0 ? v : 0;
  });
  const first = relu(dense(task.W1,task.b1,x,3));
  const hidden = relu(dense(task.W2,task.b2,first,3));
  wf_assert(first.every(v => v === 0 || v === 1) &&
    hidden.every(v => v === 0 || v === 1), "fixture binary hidden domain");
  const output = dense(head,[0,0],[...hidden,1],28672);
  wf_increment(ledger,kind+"_forwards_completed",32);
  wf_increment(ledger,"forwards_completed",96);
  return {input:x.slice(),first,hidden,logits_q256:output};
}
function wf_audit_inputs(tasks, manifest) {
  wf_assert(tasks.length === 4 && manifest.fixed_order.length === 4, "four fixed cases");
  wf_assert(new Set(tasks.map(t => t.instance_id)).size === 4, "four distinct opaque IDs");
  tasks.forEach(wf_validate_task);
  wf_assert(wf_same(tasks.map(t => t.instance_id),manifest.fixed_order.map(x => x.id)), "predeclared case order");
  for (const e of [0,1]) {
    const pair = manifest.fixed_order.map((item,i) => ({...item,index:i})).filter(item => item.encoding === e);
    wf_assert(pair.length === 2 && new Set(pair.map(x=>x.parent)).size === 2, "two parents per encoding");
    const a=tasks[pair[0].index], b=tasks[pair[1].index];
    wf_assert(wf_same(a.W1,b.W1) && wf_same(a.b1,b.b1) &&
      wf_same(wf_head_words(a.head_q256),wf_head_words(b.head_q256)), "same-encoding outer bytes");
    wf_assert(!wf_same(a.W2,b.W2), "middle counterfactual is nontrivial");
    const words = task => [...wf_nonhead_words(task),...wf_head_words(task.head_q256)].sort((x,y)=>x-y);
    wf_assert(wf_same(words(a),words(b)), "whole parameter-word multiset");
  }
  return true;
}
function wf_score_once(protocol,tasks,manifest,rawResponses) {
  const ledger = {}, prefix = [];
  const result = {schema:"wsp-counterfactual-writer-result-v1",status:"NOT_STARTED",ledger,prefix,
    original_Hepta_calls:0,entropy_calls:0,training_steps:0,
    hardware_F32_forward_calls:0,security_sandbox:false};
  const started = Date.now();
  const budget = () => wf_assert(Date.now()-started <= 75000, "75 second evaluator wall limit");
  try {
    wf_assert(protocol.status === "FROZEN_FOR_FOUR_WRITERS_AND_ONE_CHECK", "DRAFT or unsealed protocol");
    wf_assert(protocol.evaluator_invocations === 1 && protocol.editor_invocations === 4, "invocation scope");
    wf_assert(rawResponses.length === 4, "all four raw replies must be sealed before evaluation");
    wf_audit_inputs(tasks,manifest);
    const labels = wf_labels(tasks[0].domain,ledger);
    result.independent_labels_q256 = labels;
    const parsed = rawResponses.map((raw,i) => {
      try { return wf_parse_writer(raw,tasks[i]); }
      catch (error) { return {abstained:false,head_valid:false,format_error:String(error.message)}; }
    });
    result.response_format = parsed.map(x=>({abstained:x.abstained,head_valid:x.head_valid,
      format_error:x.format_error||null,reported_no_tools:x.reported_no_tools??null}));
    for (let index=0;index<4;index++) {
      budget();
      const task=tasks[index], identity=manifest.fixed_order[index], submission=parsed[index];
      const protectedBefore=wf_nonhead_words(task);
      const row={instance_id:task.instance_id,status:"RUNNING",parent:[],candidate:[],baseline:[]};
      prefix.push(row); // retain each completed row even if a later step fails
      const compiled=wf_compile_head(task,ledger);
      row.compiler=compiled;
      row.parent_head_f32_words=wf_head_words(task.head_q256);
      row.baseline_head_f32_words=wf_head_words(compiled.head_q256);
      row.candidate_head_f32_words=submission.head_valid?wf_head_words(submission.reply.head_q256):null;
      wf_increment(ledger,"readout_words_retained",168,submission.head_valid?42:28);
      for (const kind of ["parent","candidate","baseline"]) {
        if (kind === "candidate" && !submission.head_valid) continue;
        const head=kind==="parent"?task.head_q256:
          kind==="candidate"?submission.reply.head_q256:compiled.head_q256;
        for (const x of task.domain) row[kind].push(wf_forward(task,head,x,kind,ledger,budget));
      }
      const outputs = kind => row[kind].map(v=>v.logits_q256);
      row.parent_reference_pass=wf_same(outputs("parent"),labels[identity.parent]);
      wf_assert(row.parent_reference_pass, "frozen parent and independent Boolean reference disagree");
      row.baseline_reference_pass=wf_same(outputs("baseline"),labels.TARGET);
      wf_assert(row.baseline_reference_pass, "transparent compiler failed independent target");
      row.protected_nonhead_words_unchanged=wf_same(protectedBefore,wf_nonhead_words(task));
      wf_assert(row.protected_nonhead_words_unchanged,"nonhead changed");
      row.reading_correct_inputs=submission.head_valid?
        submission.reply.parent_logits_q256.filter((v,i)=>wf_same(v,outputs("parent")[i])).length:0;
      row.edit_exact_correct_inputs=submission.head_valid?
        outputs("candidate").filter((v,i)=>wf_same(v,labels.TARGET[i])).length:0;
      row.classification_correct_inputs=submission.head_valid?
        outputs("candidate").filter((v,i)=>(v[1]>v[0]?1:0)===(labels.TARGET[i][1]===256?1:0)).length:0;
      row.reading_pass=submission.head_valid && row.reading_correct_inputs===8;
      row.edit_pass=submission.head_valid && wf_same(outputs("candidate"),labels.TARGET);
      row.coefficient_and_F32_transfer_pass=submission.head_valid;
      row.instruction_compliance_self_report=submission.reported_no_tools??null;
      row.functional_success=row.reading_pass && row.edit_pass &&
        row.coefficient_and_F32_transfer_pass && row.protected_nonhead_words_unchanged;
      row.declared_protocol_success=row.functional_success && row.instruction_compliance_self_report===true;
      row.status="COMPLETE";
    }
    wf_assert(ledger.parent_forwards_completed===32 && ledger.baseline_forwards_completed===32 &&
      ledger.independent_boolean_labels===24,"fixed evaluator totals");
    const valid=parsed.filter(x=>x.head_valid).length;
    wf_assert((ledger.candidate_forwards_completed||0)===8*valid &&
      ledger.forwards_completed===64+8*valid,"no missing or additional forwards");
    result.counterfactual_pairs=[];
    for(const encoding of [0,1]){
      const indices=manifest.fixed_order.map((item,i)=>({item,i})).filter(v=>v.item.encoding===encoding).map(v=>v.i);
      const [a,b]=indices, bothValid=parsed[a].head_valid && parsed[b].head_valid;
      const sameHead=bothValid?wf_same(parsed[a].reply.head_q256,parsed[b].reply.head_q256):null;
      const bothPass=prefix[a].edit_pass && prefix[b].edit_pass;
      wf_assert(!(bothPass && sameHead),"common readout contradicts fixed counterfactual design");
      result.counterfactual_pairs.push({encoding,instance_ids:indices.map(i=>tasks[i].instance_id),
        submitted_heads_equal:sameHead,both_edited_functions_pass:bothPass});
    }
    result.status="COMPLETE";
    result.functional_successes=prefix.filter(x=>x.functional_success).length;
    result.declared_protocol_successes=prefix.filter(x=>x.declared_protocol_success).length;
    result.all_four_functional_success=result.functional_successes===4;
    result.actual_writer_calls_must_come_from_external_records=true;
    result.tool_free_execution_independently_attested=false;
    result.isolation_scope="fresh conversation plus explicit instructions; not a security sandbox or independent proof of tool-free inference";
    result.exact_arithmetic_and_conditional_F32_transfer=true;
    result.F32_conditions="RN binary32, fixed stated operation order, finite operands; every product and partial sum is exact on the bounded q/256 grid";
    result.observed_evaluator_wall_milliseconds=Date.now()-started;
    result.evaluator_CPU_seconds=null;
    budget();
    return result;
  } catch (error) {
    result.status="FAILED";
    result.error={name:error.name,message:String(error.message)};
    result.observed_evaluator_wall_milliseconds=Date.now()-started;
    result.evaluator_CPU_seconds=null;
    result.no_retry=true;
    return result;
  }
}
