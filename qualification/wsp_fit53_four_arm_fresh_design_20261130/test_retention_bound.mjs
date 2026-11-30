import {shapeBound, retentionBounds} from "./retention_bound.mjs";

function assert(ok, message) { if (!ok) throw new Error(message); }
function independentExpanded(delays) {
  let paths = [[3, -1, false, 0]], nodes = 0, keys = 0, tagged = 0;
  for (let tick = 0; tick <= 6; ++tick) {
    nodes += paths.length;
    for (const [reads, due, broken, history] of paths) {
      const record = '{"source_tick":5,"observation_tick":6,"observation":1,"reliability":0.55}';
      const pending = due < 0 ? "null" : '{"source_tick":5,"due_tick":6}';
      const raw = '{"tick":'+tick+',"budget":'+reads+',"pending":'+pending+',"broken":'+broken+
        ',"last_symbol":-1,"last_reliability":0.55,"history":['+Array(history).fill(record).join(",")+
        '],"elapsed":1.25,"charges":1.1234567890123456789012,"terminal":false,"submitted":null}';
      keys += JSON.stringify(raw).length;
      const floatTag = '{"$f64":"0000000000000000"}';
      tagged += raw.replaceAll("0.55", floatTag).replaceAll("1.25", floatTag)
        .replaceAll("1.1234567890123456789012", floatTag).length;
    }
    if (tick === 6) break;
    const next = [];
    for (const [reads, due, broken, history] of paths) {
      const actions = [1];
      if (reads > 0 && !broken && due < 0 && tick + delays[tick] <= 6) actions.push(2);
      if (broken) actions.push(3);
      for (const action of actions) {
        const r = reads - Number(action === 2), d = action === 2 ? tick + delays[tick] : due;
        const b = action === 3 ? false : broken;
        if (d === tick + 1) next.push([r,-1,true,history],[r,-1,false,history+1],[r,-1,false,history+1]);
        else next.push([r,d,b,history]);
      }
    }
    paths = next;
  }
  return {nodes, keys, tagged};
}
export function controls() {
  const passed = [];
  for (let bits = 0; bits < 64; ++bits) {
    const d = Array.from({length:6}, (_,i)=>1+((bits>>i)&1));
    const got = shapeBound(d), independent = independentExpanded(d);
    for (const key of ["nodes","keys","tagged"])
      assert(got[key] === independent[key], "all64 explicit path/string "+key);
  }
  passed.push("All64 weighted recurrence vs independently expanded paths and literal JSON");
  const r = retentionBounds();
  assert(r.maximum_state_bytes_case.keys === 466098 && r.maximum_state_bytes_case.tagged === 533253,
    "fixed worst aggregate state bytes");
  assert(r.report.actual_tagged_template_bytes === 1476 && r.denominator_decimal_digits === 2264 &&
    r.conservative_numerator_decimal_digits === 2265 && r.fraction_component_ascii_cap === 2267,
    "actual report shape and exact BigInt Fraction length");
  passed.push("Report template and dyadic numerator/denominator digit bounds");
  assert(r.current_upper_bytes === 6479243 && r.sixty_four_world_groups_upper_bytes === 414680324 &&
    r.group_capacity_margin_bytes === 55081724 && r.occupied_groups_upper <= 29 &&
    r.ledger_success_upper_bytes < 4*2**20 && r.manifest_success_upper_bytes < 4*2**20 &&
    r.provider_with_twenty_four_MiB_overhead_upper_bytes < 512*2**20,
    "complete64 framing and separate declared/provider limits");
  passed.push("64 complete-world, group, manifest, ledger and provider arithmetic");
  for (const d of [[], [1,1,1,1,1,3], [1,1,1,1,1,true], "111111"]) {
    let refused = false;
    try { shapeBound(d); } catch (_) { refused = true; }
    assert(refused, "invalid delay input");
  }
  passed.push("Invalid shapes refused");
  return {passed, count:passed.length, models:0, scientific_graphs:0, scientific_DPs:0, entropy_draws:0};
}
