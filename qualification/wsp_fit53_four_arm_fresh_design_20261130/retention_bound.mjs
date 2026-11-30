/** Planned four-arm retention bound, without compression or scientific calls.
 * Conditional on the explicit successful-world field/count contract below.
 * This is not a qualification of an unwritten four-arm executable or CPU.
 */
const N = 1317, E = 1316, MiB = 2 ** 20;
const F = chars => ({float_chars: chars});
function length(x, tagged) {
  if (x && typeof x === "object" && Object.keys(x).length === 1 && "float_chars" in x)
    return tagged ? 27 : x.float_chars;
  if (Array.isArray(x)) return 2 + x.reduce((s, v) => s + length(v, tagged), 0) + Math.max(0, x.length - 1);
  if (x && typeof x === "object") {
    const keys = Object.keys(x);
    return 2 + keys.reduce((s, k) => s + JSON.stringify(k).length + 1 + length(x[k], tagged), 0) + Math.max(0, keys.length - 1);
  }
  return JSON.stringify(x).length;
}
function quotes(x) {
  if (x && typeof x === "object" && "float_chars" in x) return 0;
  if (Array.isArray(x)) return x.reduce((s, v) => s + quotes(v), 0);
  if (x && typeof x === "object") return Object.keys(x).reduce((s, k) => s + 2 + quotes(x[k]), 0);
  return typeof x === "string" ? 2 : 0;
}
export function stateLengths(tick, reads, due, broken, history) {
  const record = {source_tick: 5, observation_tick: 6, observation: 1, reliability: F(4)};
  const state = {tick, budget: reads, pending: due < 0 ? null : {source_tick: 5, due_tick: 6},
    broken: !!broken, last_symbol: -1, last_reliability: F(4),
    history: Array(history).fill(record), elapsed: F(4), charges: F(24), terminal: false, submitted: null};
  return {plain: length(state, false), tagged: length(state, true),
    key: length(state, false) + quotes(state) + 2};
}
export function shapeBound(delays) {
  if (!Array.isArray(delays) || delays.length !== 6 || delays.some(x => x !== 1 && x !== 2))
    throw new Error("six exact public delays in {1,2}");
  let layer = new Map([["3,-1,0,0", 1]]);
  const stats = {nodes: 0, plain: 0, tagged: 0, keys: 0, levels: [], aggregate_visits: 0};
  for (let tick = 0; tick <= 6; ++tick) {
    let count = 0;
    for (const [key, multiplicity] of layer) {
      const [reads, due, broken, history] = key.split(",").map(Number);
      const s = stateLengths(tick, reads, due, broken, history);
      stats.nodes += multiplicity; count += multiplicity; ++stats.aggregate_visits;
      stats.plain += s.plain * multiplicity;
      stats.tagged += s.tagged * multiplicity;
      stats.keys += s.key * multiplicity;
    }
    stats.levels.push(count);
    if (tick === 6) break;
    const next = new Map();
    const add = (reads, due, broken, history, count) => {
      const key = [reads, due, Number(broken), history].join(",");
      next.set(key, (next.get(key) || 0) + count);
    };
    for (const [key, count] of layer) {
      const [reads, due, broken, history] = key.split(",").map(Number);
      const actions = [1];
      if (reads > 0 && !broken && due < 0 && tick + delays[tick] <= 6) actions.push(2);
      if (broken) actions.push(3);
      for (const action of actions) {
        const r = reads - Number(action === 2), d = action === 2 ? tick + delays[tick] : due;
        const b = action === 3 ? false : !!broken;
        if (d === tick + 1) {
          add(r, -1, true, history, count);
          add(r, -1, false, history + 1, 2 * count);
        } else add(r, d, b, history, count);
      }
    }
    layer = next;
  }
  return {delays: [...delays], ...stats, edges: stats.nodes - 1};
}
export function reportBound() {
  const z = F(24), hash = "0".repeat(64);
  const report = {utility: z, optimal_utility: z, optimal_regret: z, terminal_mass: z,
    expected_terminal_reward: z, expected_expense: z, expected_decisions: z,
    terminal_gap_contribution: z, continuation_gap_contribution: z, PDI_residual: z,
    PDI_tolerance: z, raw_minimum_gap: z, belief_diagnostics: {
      probability_source: "(existing_score_for_action5+1)/2; no extra forward",
      original_full_decision_occupancy_normalizer: z, candidate_full_decision_occupancy_normalizer: z,
      own_posterior_MSE_original_occupancy: z, own_posterior_MSE_candidate_occupancy: z,
      terminal_rank_own_gap_original_occupancy: z, terminal_rank_own_gap_candidate_occupancy: z,
      terminal_rank_own_gap_full_state_max: z, same_weights_across_candidates: "original occupancy only",
      selection_criterion: false}, complete_state_count: N, reached_state_count: N,
    action_sha256: hash, occupancy_sha256: hash};
  return {actual_tagged_template_bytes: length(report, true), assigned_bytes: 2048};
}
export function retentionBounds() {
  const rows = Array.from({length: 64}, (_, x) => shapeBound(Array.from({length: 6}, (_, i) => 1 + ((x >> i) & 1))));
  const maximum = rows.reduce((a, b) => a.keys + a.tagged >= b.keys + b.tagged ? a : b);
  if (rows.some(r => r.nodes > N || r.edges > E)) throw new Error("original structural bound changed");
  const keys = maximum.keys + N + 1, states = maximum.tagged + N + 1, order = 5 * N + 1;
  const sections = {
    original_build_return: 118 * N + 5 * 160 + keys + states + order + 11 * N + 74 * E + 1 + 8192 + 4096,
    normalized_graph: 434 * N + 5 + keys + states + order + 11 * N + 63 * E + 1 + 8192 + 4096,
    features_and_hidden: 1072 * N + 2 * 160,
    four_arm_seven_arrays: 480 * N,
    three_exact_certificates: 3 * 65536,
    final_result: 3 * 65536 + 4 * 10240 + 4 * 2048 + 16384,
    seven_construction_observations: 7 * (3400 + 512 + 1024 + 256),
    public_schedule_and_feature_report: 8192 + 16384 + 128,
    thirty_six_checkpoint_records: 36 * (3400 + 2048 + 512) + 28 * (7456 + 3400) + 60 * 2048 + 28 * 10240,
    at_most_two_hundred_frame_headers: 200 * 41 + 32
  };
  const world = Object.values(sections).reduce((a, b) => a + b, 0);
  const groupTotal = 64 * (world + 128) + 29 * 20;
  const worldsPerGroup = Math.floor((64 * MiB - 20) / (world + 128));
  const event = (work, fields) => work + fields + 100;
  const ledger = 128 * event(3400, 400) + 3 * event(3400, 1024) + event(3400, 65536);
  const manifest = 64 * 400 + 29 * 256 + 1024;
  return {
    schema: "hepta-fit53-planned-retention-bound-v1",
    status: "EXACT_SCHEMA_BOUND_CONDITIONAL_ON_FUTURE_SOURCE_MATCH",
    all_delay_shapes: rows, maximum_state_bytes_case: maximum, report: reportBound(),
    fraction_denominator_exponent: 7518, conservative_numerator_bits: 7524,
    denominator_decimal_digits: (1n << 7518n).toString().length,
    conservative_numerator_decimal_digits: (1n << 7524n).toString().length,
    exact_certificate_pair_count: 11, fraction_component_ascii_cap: 2267,
    sections, current_upper_bytes: world, current_hard_cap_bytes: 32 * MiB,
    sixty_four_world_groups_upper_bytes: groupTotal, group_hard_cap_bytes: 448 * MiB,
    group_capacity_margin_bytes: 448 * MiB - groupTotal, occupied_groups_upper: Math.ceil(64 / worldsPerGroup),
    group_slots: 29, ledger_success_upper_bytes: ledger, manifest_success_upper_bytes: manifest,
    each_metadata_hard_cap_bytes: 4 * MiB,
    declared_including_failed_current_and_metadata_upper_bytes: groupTotal + 40 * MiB,
    provider_with_twenty_four_MiB_overhead_upper_bytes: groupTotal + 64 * MiB,
    transient_pending_in_addition_upper_bytes: groupTotal + 68 * MiB,
    provider_hard_cap_bytes: 512 * MiB, scientific_workspace_hard_cap_bytes: 640 * MiB,
    compression_ratio_assumed: false, original_source_semantics_changed: false,
    new_four_arm_source_qualified: false, actual_physical_measurement: false,
    CPU_completion_upper_bound_known: false, actual_models: 0, actual_worlds: 0,
    actual_entropy_draws: 0, production_adoption: false
  };
}
