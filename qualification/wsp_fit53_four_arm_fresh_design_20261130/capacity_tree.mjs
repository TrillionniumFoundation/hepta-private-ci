/** Structural path bound for the fixed six-tick public task.
 * No NumPy, model, policy, probabilities, random input, or provider operations.
 * Multiplicity is the number of unmerged action/outcome paths, never probability.
 */
const HORIZON = 6;
const INITIAL_READS = 3;

function checkedDelays(delays) {
  if (!Array.isArray(delays) || delays.length !== HORIZON ||
      delays.some(x => !Number.isInteger(x) || (x !== 1 && x !== 2)))
    throw new Error("exactly six public delays in {1,2}");
  return delays;
}

export function pathBound(delays) {
  checkedDelays(delays);
  let current = new Map([["3,-1,0", 1n]]);
  const levels = [1n];
  let aggregateStatesVisited = 0, aggregateActionsVisited = 0;
  for (let tick = 0; tick < HORIZON; ++tick) {
    const next = new Map();
    const add = (reads, due, broken, count) => {
      const key = [reads, due, Number(broken)].join(",");
      next.set(key, (next.get(key) || 0n) + count);
    };
    for (const [key, count] of current) {
      ++aggregateStatesVisited;
      const [reads, due, broken] = key.split(",").map(Number);
      const actions = [1]; // WAIT is legal before tick six.
      if (reads > 0 && !broken && due === -1 &&
          tick + delays[tick] <= HORIZON) actions.push(2);
      if (broken) actions.push(3);
      for (const action of actions) {
        ++aggregateActionsVisited;
        const afterReads = reads - Number(action === 2);
        const afterDue = action === 2 ? tick + delays[tick] : due;
        const afterBroken = action === 3 ? false : Boolean(broken);
        if (afterDue === tick + 1) {
          add(afterReads, -1, true, count);      // Failure completion.
          add(afterReads, -1, false, 2n * count); // Two separate successful symbols.
        } else add(afterReads, afterDue, afterBroken, count);
      }
    }
    current = next;
    levels.push([...current.values()].reduce((a, b) => a + b, 0n));
  }
  const nodes = levels.reduce((a, b) => a + b, 0n);
  return {
    delays: [...delays], levels: levels.map(String),
    nodes: String(nodes), edges: String(nodes - 1n),
    aggregate_states_visited: aggregateStatesVisited,
    aggregate_actions_visited: aggregateActionsVisited
  };
}

export function enumerateBounds() {
  const rows = [];
  for (let word = 0; word < 64; ++word)
    rows.push(pathBound(Array.from({length: HORIZON}, (_, i) => 1 + ((word >> i) & 1))));
  const maximum = rows.reduce((a, b) => BigInt(a.nodes) >= BigInt(b.nodes) ? a : b);
  return {
    delay_vectors: rows, maximum,
    vectors_evaluated: rows.length,
    aggregate_states_visited: rows.reduce((s, r) => s + r.aggregate_states_visited, 0),
    aggregate_actions_visited: rows.reduce((s, r) => s + r.aggregate_actions_visited, 0)
  };
}

export function resourceChoices(nodes) {
  if (typeof nodes !== "bigint" || nodes < 1n) throw new Error("positive integer bound");
  return [512, 256, 128, 64].map(batch => {
    const jobs = 8192 / batch;
    return {
      worlds_per_job: batch, jobs_for_8192: jobs,
      worst_states_per_job: String(nodes * BigInt(batch)),
      state_cap: 312500, fits_state_cap: nodes * BigInt(batch) <= 312500n,
      science_cpu_limit_sum_seconds: jobs * 480,
      science_wall_limit_sum_seconds: jobs * 540,
      collection_cpu_limit_sum_seconds: jobs * 240,
      collection_wall_limit_sum_seconds: jobs * 300,
      declared_retention_limit_sum_bytes: String(BigInt(jobs) * 512n * 1024n * 1024n),
      complete_science_plus_collection_wall_limit_seconds: jobs * (540 + 300),
      byte_capacity_proven: false, completion_time_proven: false
    };
  });
}
