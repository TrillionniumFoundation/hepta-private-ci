// Root-only tool orchestration. Author has not invoked this function.
// All writes are in the two new declared recovery directories.
async function readQ13AdditionalPagesV3R1(batch, kind) {
  if (!((batch === 8 && kind === "cost_ledger") || (batch === 17 && kind === "measurements")))
    throw Error("Only batch08 cost_ledger and batch17 measurements are authorized here");
  const source = "/dev/shm/repo_audit_q13_page_transport_recovery_v3r1/source/recovery.py";
  const q = value => "'" + value.replaceAll("'", "'\\''") + "'";
  async function command(args) {
    const result = await tools.exec_command({cmd:"python3 -I -B " + q(source) + " " + args.map(q).join(" "),workdir:"/dev/shm",login:false,max_output_tokens:3000});
    if (result.exit_code !== 0) throw Error(result.output);
    return JSON.parse(result.output);
  }
  async function put(path, value) {
    if (typeof value !== "string" || value.length > 1048576) throw Error("Retained input exceeds bounded text transport");
    if (value.length <= 16000) return command(["put", path, value]);
    let position = 0, count = 0;
    while (position < value.length) {
      let end = Math.min(value.length, position + 16000);
      const word = value.charCodeAt(end - 1);
      if (end < value.length && word >= 0xd800 && word <= 0xdbff) end--;
      await command(["put", path + ".chunks/" + String(count).padStart(4,"0") + ".txt", value.slice(position,end)]);
      position = end; count++;
    }
    return command(["join", path, String(count)]);
  }
  for (let observation = 0; observation < 128; observation++) {
    const plan = await command(["state", String(batch), kind]);
    if (plan.complete) {
      notify({batch,kind,status:"WHOLE_ARTIFACT_SHA_EOF_VERIFIED",bytes:plan.report.bytes,pages:plan.report.pages});
      return plan;
    }
    // Save the exact arguments before the one read invocation. This is not a
    // reconstructed accepted response or a claim that an earlier read ran.
    await put(plan.request_arguments_path, JSON.stringify(plan.request) + "\n");
    let result;
    try {
      result = await tools.mcp__codex_apps__h_hia_read(plan.request);
    } catch (error) {
      const exception = {schema:"q13.read-invocation-exception.v1",name:String(error?.name),message:String(error?.message),
        remote_execution_status:"UNKNOWN",request:plan.request,no_tool_return_observed:true};
      store("q13_read_additional2_exception_" + plan.save_path, exception);
      await put(plan.save_path + ".INVOCATION_EXCEPTION.json", JSON.stringify(exception) + "\n");
      throw Error("Read invocation raised; exact request/exception retained, remote state UNKNOWN; no automatic reissue");
    }
    store("q13_read_additional2_original_" + plan.save_path, {plan,result});
    const texts = result.content?.filter(item => item.type === "text").map(item => item.text);
    if (!Array.isArray(texts) || texts.length === 0 || !texts.every(x => typeof x === "string")) {
      await put(plan.tool_result_path, JSON.stringify(result) + "\n");
      throw Error("Full tool return retained; no complete original text envelope");
    }
    const raw = texts.join("\n");
    await put(plan.tool_result_path, JSON.stringify(result) + "\n");
    await put(plan.save_path, raw);
    let value;
    try { value = JSON.parse(raw); }
    catch (error) {
      const known = ["Internal error","MCP request timed out"].some(message =>
        raw === "tool call error: tool call failed for `codex_apps/h.hia_read`\n\nCaused by:\n    Mcp error: -32603: " + message);
      if (!known) throw Error("Unrecognized non-JSON original retained; fail closed");
      const stopped = {batch,kind,status:"TRANSPORT_ERROR_ORIGINAL_RETAINED",remote_execution_status:"UNKNOWN",
        request:plan.request,raw_original:plan.save_path,full_tool_original:plan.tool_result_path,
        automatic_reissue:false,new_scientific_calls:0};
      notify(stopped);
      return stopped;
    }
    if (result.isError === true) throw Error("MCP error cannot be admitted as an official completed page");
    if (!["accepted","pending","completed"].includes(value.status) &&
        !(value.status === "unknown" && value.error?.retry_action === "observe_original"))
      throw Error("Actual official page status retained: " + value.status);
  }
  throw Error("Original bounded observation count exhausted; all attempts retained");
}
