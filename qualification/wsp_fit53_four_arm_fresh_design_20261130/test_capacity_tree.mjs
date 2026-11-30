import { pathBound, enumerateBounds, resourceChoices } from "./capacity_tree.mjs";

function assert(value, message) { if (!value) throw new Error(message); }

function explicitTree(delays) {
  // Deliberately keep every path; no Map and no state merging.
  let paths = [{reads: 3, request: null, broken: false}];
  const sizes = [1];
  let pathsVisited = 0;
  for (let t = 0; t < 6; ++t) {
    const expanded = [];
    for (const state of paths) {
      ++pathsVisited;
      const possible = [{...state}];
      if (state.broken) possible.push({...state, broken: false});
      if (!state.broken && state.request === null && state.reads > 0 && t + delays[t] <= 6)
        possible.push({...state, reads: state.reads - 1, request: t + delays[t]});
      for (const after of possible) {
        if (after.request !== t + 1) expanded.push(after);
        else {
          expanded.push({...after, request: null, broken: true});
          expanded.push({...after, request: null, broken: false});
          expanded.push({...after, request: null, broken: false});
        }
      }
    }
    paths = expanded;
    sizes.push(paths.length);
  }
  return {sizes, pathsVisited};
}

export function runControls() {
  const result = enumerateBounds();
  let explicitPathVisits = 0;
  for (const row of result.delay_vectors) {
    const tree = explicitTree(row.delays);
    explicitPathVisits += tree.pathsVisited;
    assert(tree.sizes.every((n, i) => String(n) === row.levels[i]), "merged multiplicity lost a path");
  }
  assert(JSON.stringify(result.maximum.levels) === JSON.stringify(["1","4","14","48","140","348","762"]),
         "fixed maximum level vector");
  assert(result.maximum.nodes === "1317" && result.maximum.edges === "1316", "fixed maximum totals");
  assert(result.delay_vectors.every(r => BigInt(r.nodes) <= 1317n), "all 64 vectors bounded");
  let refused = 0;
  for (const invalid of [[], [1,1,1,1,1,3], [1,1,1,1,1,true], [1,1,1,1,1,1,1]]) {
    try { pathBound(invalid); } catch { ++refused; }
  }
  assert(refused === 4, "public delay schema");
  const choices = resourceChoices(1317n);
  assert(!choices[0].fits_state_cap && !choices[1].fits_state_cap &&
         choices[2].fits_state_cap && choices[3].fits_state_cap, "batch state gate");
  return {
    status: "PURE_ARITHMETIC_CONTROLS_PASS",
    controls: ["all_64_against_explicit_paths", "exact_maximum", "schema_refusals", "batch_state_gate"],
    explicit_path_prefixes_visited: explicitPathVisits,
    recurrence_states_visited: result.aggregate_states_visited,
    recurrence_actions_visited: result.aggregate_actions_visited,
    result, resource_choices: choices,
    model_calls: 0, original_graph_reads: 0, entropy_calls: 0,
    provider_calls: 0, scientific_DP_calls: 0
  };
}
