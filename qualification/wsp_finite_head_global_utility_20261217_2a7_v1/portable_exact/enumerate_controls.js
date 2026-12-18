// Exact mathematical controls only. No model, RNG, filesystem or network.
function enumerateControls() {
  const absolute = x => x < 0n ? -x : x;
  function rational(n, d) {
    let a = absolute(n), b = d;
    while (b !== 0n) { const r = a % b; a = b; b = r; }
    const divisor = a === 0n ? 1n : a;
    return (n / divisor).toString() + "/" + (d / divisor).toString();
  }
  function occupancyValue(actions) {
    const incoming = [2n, 0n, 0n]; // Every mass is in units of 1/2.
    const occupancy = [[0n,0n],[0n,0n],[0n,0n]];
    const rewardTenths = [[1n,-3n],[10n,-10n],[-10n,10n]];
    let twentieths = 0n;
    for (let s = 0; s < 3; s++) {
      occupancy[s][actions[s]] = incoming[s];
      twentieths += incoming[s] * rewardTenths[s][actions[s]];
      if (s === 0 && actions[s] === 1) {
        incoming[1] += incoming[0] / 2n;
        incoming[2] += incoming[0] / 2n;
      }
    }
    if (occupancy[0][0] + occupancy[0][1] !== 2n) throw Error("root flow");
    for (let s = 1; s < 3; s++) {
      if (occupancy[s][0] + occupancy[s][1] !== occupancy[0][1] / 2n)
        throw Error("child flow");
    }
    return {twentieths, occupancy};
  }
  const specifications = [
    {name:"separable", features:[0n,-1n,1n]},
    {name:"aliased", features:[0n,0n,1n]}
  ];
  const result = {schema:"hepta.shared-head-exact-enumeration.v1",
    status:"PASS_EXACT_MATHEMATICAL_ENUMERATION",
    counts:{mathematical_examples:0, grid_points:0, real_model_forward:0,
      real_checkpoint_reads:0, hepta_worlds_read:0, neural_backward:0,
      milp_calls:0, rng_calls:0, model_writes:0, production_admission:0},
    cases:[]};
  for (const spec of specifications) {
    const policies = new Map();
    let feasible = 0, visited = 0;
    for (let wi = -20n; wi <= 20n; wi++) {
      for (let bi = -28n; bi <= 12n; bi++) {
        visited++; result.counts.grid_points++;
        const differences = spec.features.map(feature => wi * feature + bi);
        if (differences.some(d => absolute(d) < 2n)) continue;
        feasible++;
        const actions = differences.map(d => d > 0n ? 1 : 0);
        const key = actions.join("");
        const evaluated = occupancyValue(actions);
        const editFortieths = absolute(wi) + absolute(bi + 8n);
        const old = policies.get(key);
        if (!old) {
          policies.set(key, {actions, value:evaluated.twentieths,
            edit:editFortieths, witness:[wi,bi],
            occupancy:evaluated.occupancy, points:1});
        } else {
          old.points++;
          if (old.value !== evaluated.twentieths) throw Error("policy value inconsistency");
          if (editFortieths < old.edit) { old.edit=editFortieths; old.witness=[wi,bi]; }
        }
      }
    }
    if (visited !== 1681) throw Error("grid inventory");
    const rows = [...policies.entries()].sort(([a],[b]) => a < b ? -1 : a > b ? 1 : 0);
    let bestValue = null, bestEdit = null;
    for (const [,row] of rows) {
      if (bestValue === null || row.value > bestValue) {
        bestValue=row.value; bestEdit=row.edit;
      } else if (row.value === bestValue && row.edit < bestEdit) bestEdit=row.edit;
    }
    result.cases.push({name:spec.name, features:spec.features.map(Number),
      all_states_margin:"1/20", total_grid_points:visited,
      feasible_grid_points:feasible, feasible_policy_count:rows.length,
      global_value:rational(bestValue,20n), secondary_minimum_l1:rational(bestEdit,40n),
      baseline_root_value:"1/10",
      all_feasible_policies:rows.map(([key,row])=>({
        policy:key, actions:row.actions, grid_points:row.points,
        root_value:rational(row.value,20n), minimum_l1:rational(row.edit,40n),
        minimum_edit_witness:row.witness.map(v=>rational(v,40n)),
        occupancy:row.occupancy.map(pair=>pair.map(v=>rational(v,2n))),
        globally_optimal:row.value===bestValue && row.edit===bestEdit
      }))
    });
    result.counts.mathematical_examples++;
  }
  return result;
}
