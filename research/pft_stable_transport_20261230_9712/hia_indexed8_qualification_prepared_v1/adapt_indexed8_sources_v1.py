"""Adapt retained orchestration/checker source without invoking either function."""

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if (ROOT / "RUN_INDEXED8_V1.js").exists() or (ROOT / "actual_v1").exists():
    raise SystemExit("No automatic source reentry")
freeze = json.loads((ROOT / "INPUT_FREEZE_V1.json").read_text())
pins = freeze["files"]
raw = (ROOT / "basis/RUN_GATE_INLINE2_V1.js").read_text()

def one(source, before, after):
    if source.count(before) != 1:
        raise ValueError("non-unique source anchor: " + before[:120])
    return source.replace(before, after, 1)

replacements = {
    "runQ16GateInline2V1": "runQ16Indexed8V1",
    "q16_gate_inline2_v1_actual_state": "q16_indexed8_r4_v1_actual_state",
    "pft.q16.gate-inline2.actual.v1": "pft.q16.indexed8.actual.v1",
    "Q16_DISTANCE_GATE12X128.core.json": "Q16_CELL_INDEX12X128.core.json",
    "WORKLOAD_INLINE2_V1.json": "WORKLOAD_INDEXED8_V1.json",
    "LITERAL_ORACLE_INLINE2_V1.json": "LITERAL_ORACLE_INDEXED8_V1.json",
    "REQUEST_SEQUENCE_INLINE2_V1.json": "REQUEST_SEQUENCE_INDEXED8_V1.json",
    "q16_distance_gate12x128": "q16_cell_index12x128",
    "Q16 inline2": "Q16 indexed8",
}
driver = raw
for a, b in replacements.items():
    driver = driver.replace(a, b)
driver = one(driver, "// Source-only inline-two-case coordinator.", "// Source-only indexed-eight-case coordinator.")
driver = re.sub(r"^  const PINS = .*;$", "  const PINS = " + json.dumps(pins, separators=(",", ":")) + ";", driver, count=1, flags=re.M)
driver = one(driver,
    'typeof rt.store === "function", "RUNTIME_INTERFACE"',
    'typeof rt.store === "function"\n    && typeof rt.reserve === "function" && typeof rt.persist === "function", "RUNTIME_INTERFACE"')
driver = one(driver, "  const save = () => rt.store(KEY, state);", '''  const save = () => rt.store(KEY, state);
  const persist = async phase => {
    require(await rt.persist(KEY,clone(state),phase) === true,"DURABLE_JOURNAL_ACK");
  };''')
driver = one(driver, '''    save();
    try {
      const raw=await rt.tools''', '''    save();
    await persist("before_rpc_"+rec.index);
    try {
      const raw=await rt.tools''')
driver = one(driver, '''      rec.elapsed_ms=now()-rec.start_ms;rec.state="RETURNED_RAW";save();
      return raw;''', '''      rec.elapsed_ms=now()-rec.start_ms;rec.state="RETURNED_RAW";save();
      await persist("after_rpc_"+rec.index);
      return raw;''')
driver = one(driver, '''      rec.elapsed_ms=now()-rec.start_ms;rec.state="TRANSPORT_UNKNOWN";save();throw e;''', '''      rec.elapsed_ms=now()-rec.start_ms;
      rec.state=rec.returned?"RETURNED_RAW_PERSIST_FAILED":"TRANSPORT_UNKNOWN";save();
      try { await persist("rpc_failure_"+rec.index); }
      catch(j) { state.journal_error=String(j?.message||j);save(); }
      throw e;''')
driver = one(driver, '''  save();
  try {
    for(const [name,pin]''', '''  save();
  require(await rt.reserve(KEY,{schema:"pft.q16-indexed8.reservation.v1",pins:PINS,
    state_key:KEY,new_mutations_attempted:0}) === true,"EXCLUSIVE_DURABLE_RESERVATION");
  await persist("reserved");
  try {
    for(const [name,pin]''')
start = driver.index('    require(workload.schema===')
end = driver.index('    for(const ref of Object.values(plan.reused_artifacts))reference(ref);', start)
preflight = '''    require(workload.schema==="hepta.hia.agent.workload.v2"&&workload.cases.length===8&&literal.cases.length===8
      &&workload.warmup_iterations===0&&workload.repetitions===1
      &&same(workload.foreign_buffer_exports,[{function:"q16_cell_index12x128",max_buffer_bytes:12384}])
      &&same(plan.foreign_buffer_exports,[["q16_cell_index12x128",12384]])
      &&plan.expected_call_counts.reference_top_level_calls===16
      &&plan.expected_call_counts.native_top_level_calls===16,"WORKLOAD");
    const fill=(byte_length,fill_byte=0)=>({byte_length,fill_byte});
    const hex=bytes_hex=>({bytes_hex});
    const centers="0000800100000000".repeat(1536),below="ffffffffffff7f00",equal="0000000000008000";
    const exactArguments=[
      [hex("000080c3".repeat(128)),fill(12384)],
      [hex("000000c3".repeat(128)),hex(centers+below.repeat(11)+equal)],
      [hex("000000c3".repeat(128)),hex(centers+below.repeat(12))],
      [fill(0),fill(0)], [fill(512),fill(0)], [fill(512),fill(12384,255)],
      [hex("00000000".repeat(127)+"0000c07f"),fill(12384)],
      [hex("00008043".repeat(128)),fill(12384)]
    ];
    const routes=[1,12,0,13,14,14,13,0],allocations=[1,1,1,0,0,0,1,1],loans=[256,1664,1664,0,0,0,127,140];
    require(literal.dimension===128&&literal.centers===12&&literal.entry==="q16_cell_index12x128"
      &&literal.source_core_sha256===plan.raw_core_sha256
      &&same(literal.cases.map(x=>x.route),routes)
      &&same(literal.cases.map(x=>x.allocations),allocations)
      &&same(literal.cases.map(x=>x.loans_started),loans)
      &&same(plan.scope.expected_return,routes),"HAND_LITERAL_CONTRACT");
    for(let i=0;i<8;i++) {
      const c=workload.cases[i],o=literal.cases[i];
      require(c.function==="q16_cell_index12x128"&&same(c.arguments,exactArguments[i])
        &&same(c.expected,{status:"returned",values:[routes[i]],buffers:o.buffers}),"LITERAL_EXPECTED_"+i);
    }
'''
driver = driver[:start] + preflight + driver[end:]
driver = one(driver, '''    state.recovery="No automatic reinvocation. Observe only original issued host/job or exact original key/arguments.";
    save();''', '''    state.recovery="No automatic reinvocation. Observe only original issued host/job or exact original key/arguments.";
    save();
    await persist("final");''')
(ROOT / "RUN_INDEXED8_V1.js").write_text(driver, encoding="utf-8")

checker = (ROOT / "basis/CHECK_RETAINED_INLINE2_V1.js").read_text()
checker = one(checker, "function checkQ16GateInline2Retained(state, plan, workload, data)",
              "function checkQ16Indexed8Retained(state, plan, workload, literal, data)")
for a, b in replacements.items():
    checker = checker.replace(a, b)
checker = checker.replace("pft.q16.gate-inline2.retained-checks.v1", "pft.q16.indexed8.retained-checks.v1")
checker = checker.replace("fe777da31d6d57ca5f4048d67a4829ae7e3ece83b9d9dcdc97035c4ce1181ef2", pins["REQUEST_SEQUENCE_INDEXED8_V1.json"]["sha256"])
checker = checker.replace("ea01d9652495fda0342b2aad82ac799e95573f79aaf61997e29ee9429ac744dc", pins["WORKLOAD_INDEXED8_V1.json"]["sha256"])
checker = one(checker, '    const r=state.results,ctx=',
    '    check("pinned_literal",sha256Utf8(JSON.stringify(literal,null,2)+"\\n")==="' + pins["LITERAL_ORACLE_INDEXED8_V1.json"]["sha256"] + '");\n    const r=state.results,ctx=')
for a, b in [
    ("workload.cases.length===2", "workload.cases.length===8"),
    ("measures.planned_cases===2", "measures.planned_cases===8"),
    ("measures.observations.length===2", "measures.observations.length===8"),
    ("report.planned_cases===2", "report.planned_cases===8"),
    ("report.completed_cases===2", "report.completed_cases===8"),
    ("report.observations.length===2", "report.observations.length===8"),
    ("report.measured_calls===2", "report.measured_calls===8"),
    ("for(let i=0;i<2;i++)", "for(let i=0;i<8;i++)"),
    ("complete_4_4", "complete_16_16"),
    ("counts.reference_calls===4", "counts.reference_calls===16"),
    ("counts.native_calls===4", "counts.native_calls===16"),
    ("FIXED_INLINE2_FUNCTIONAL_OBSERVATIONS_VERIFIED", "FIXED_INDEXED8_FUNCTIONAL_OBSERVATIONS_VERIFIED"),
]:
    if a not in checker:
        raise ValueError("checker anchor absent " + a)
    checker = checker.replace(a, b)
checker = one(checker,
    'const ledger=actual.ledger,resource=ledger?.resources,loans=128+(i===0?128:1536);',
    'const ledger=actual.ledger,resource=ledger?.resources,o=literal.cases[i],loans=o.loans_started;')
for name in ("allocation_attempts", "allocations", "frees", "owners_created", "owners_dropped"):
    checker = one(checker, "resource." + name + "===1" if name != "allocation_attempts" else "resource?." + name + "===1",
                  "resource." + name + "===o." + name if name != "allocation_attempts" else "resource?." + name + "===o." + name)
checker = one(checker, "resource.peak_bytes===1024", "resource.peak_bytes===o.peak_bytes")
checker = one(checker, "byte_length:12896,distinct_roots:2", "byte_length:o.external_bytes,distinct_roots:2")
(ROOT / "CHECK_RETAINED_INDEXED8_V1.js").write_text(checker, encoding="utf-8")
adaptation = {"schema": "pft.q16-indexed8.source-adaptation.v1",
    "basis_driver_sha256": hashlib.sha256(raw.encode()).hexdigest(),
    "new_driver_sha256": hashlib.sha256(driver.encode()).hexdigest(),
    "new_checker_sha256": hashlib.sha256(checker.encode()).hexdigest(),
    "changes": ["new Core and input pins", "8 hand-literal preflight cases", "16 VM/16 native counts",
                "per-case owner/loan/empty-buffer oracles", "exclusive local reservation and RPC snapshots"],
    "unchanged": ["normal existing profiles", "300 s / 10 s / 256 MiB", "exact-key reconciliation bounds",
                  "direct canonical emit", "complete encoding check with second build", "private full ledger boundary"],
    "core_or_vm_or_native_or_model_calls": 0, "new_coordinator_invocations": 0,
    "new_checker_invocations": 0}
(ROOT / "SOURCE_ADAPTATION_V1.json").write_text(json.dumps(adaptation, indent=2) + "\n")
print(json.dumps(adaptation, indent=2))
