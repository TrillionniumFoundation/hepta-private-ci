function deriveTaskInformation(graph) {
  "use strict";
  const need = (ok, message) => { if (!ok) throw new Error(message); };
  const seen = new Set(), terminals = [], roots = graph.roots.fixed_LR_emit;
  const rootWorlds = [], terminalWorlds = [];
  function visit(id) {
    need(!seen.has(id), "original fixed route has no repeated path");
    seen.add(id);
    const n = graph.nodes[id];
    need(n.complete && n.program === "fixed_LR_emit", "original fixed complete route");
    if (n.kind === "terminal") { terminals.push(n); return; }
    need(n.kind === "service", "no extra controller in fixed route");
    const worlds = [];
    for (const [child, mass] of n.edges) {
      need(mass === graph.nodes[child].support.length, "exact original child mass");
      worlds.push(...graph.nodes[child].support);
      visit(child);
    }
    need(JSON.stringify(worlds.sort()) === JSON.stringify([...n.support].sort()), "service partition");
  }
  for (const [id, mass] of roots) {
    need(mass === graph.nodes[id].support.length, "root mass");
    rootWorlds.push(...graph.nodes[id].support);
    visit(id);
  }
  const terminalRows = [], levels = [new Map(), new Map()], sideFull = [new Set(), new Set()];
  const nominal = [0, 0], jointBayes = [0, 0];
  for (const n of terminals) {
    const mass = n.support.length, counts = [];
    terminalWorlds.push(...n.support);
    for (let side = 0; side < 2; side++) {
      const output = n.state.outputs[side];
      need(output === 0 || output === 1, "original binary emitted output");
      const [a, b] = n.risk[side].map(BigInt), m = BigInt(mass);
      need(b > 0n && a >= 0n && a <= b && a * m % b === 0n, "exact error count");
      const errors = Number(a * m / b), ones = output ? mass - errors : errors;
      const labelCount = {output, error_mass: errors, zeros: mass - ones,
        ones, bayes_error_mass: Math.min(ones, mass - ones)};
      counts.push(labelCount); nominal[side] += errors; jointBayes[side] += labelCount.bayes_error_mass;
      for (let level = 0; level < 2; level++) {
        const returned = n.events.map(id => graph.events[id]).filter(e =>
          e[0] === "encoder_return" && e[1] === side && e[2] === level);
        need(returned.length === 1, "one original encoder return per side and level");
        const event = returned[0], words = event[4];
        need(words.length === 384 && words.every(Number.isSafeInteger), "original384 public words");
        const key = JSON.stringify(words), map = levels[level];
        if (!map.has(key)) map.set(key, {words_q24: words, zeros: 0, ones: 0,
          mass: 0, occurrences: [], public_texts: []});
        const row = map.get(key);
        row.zeros += labelCount.zeros; row.ones += labelCount.ones; row.mass += mass;
        row.occurrences.push({side, terminal_gid: String(n.id), mass});
        if (!row.public_texts.includes(event[3])) row.public_texts.push(event[3]);
        if (level === 1) sideFull[side].add(key);
      }
    }
    terminalRows.push({gid: String(n.id), support: n.support, mass,
      reason: n.state.reason, outputs: n.state.outputs, conditional_risk: n.risk, counts});
  }
  need(rootWorlds.length === 64 && new Set(rootWorlds).size === 64, "original64 root law");
  need(terminalWorlds.length === 64 && new Set(terminalWorlds).size === 64 &&
    JSON.stringify(terminalWorlds.sort()) === JSON.stringify(rootWorlds.sort()), "exact terminal partition");
  const full = [...levels[1].values()], prefix = [...levels[0].values()];
  const total = rows => rows.reduce((s, r) => s + r.mass, 0);
  const bayes = rows => rows.reduce((s, r) => s + Math.min(r.zeros, r.ones), 0);
  need(total(full) === 128 && total(prefix) === 128, "two outputs per original world");
  return {
    schema: "hepta.FIT64.task-information-and-supervision.v1", words: 384,
    route_nodes: seen.size, terminal_cells: terminalRows.length, root_denominator: 64,
    nominal_error_mass: nominal, minimum_joint_cell_error_mass: jointBayes,
    full_packet_keys: full.length, side_packet_keys: sideFull.map(x => x.size),
    total_output_mass: total(full), conflicting_full_packets: full.filter(r => r.zeros && r.ones).length,
    minimum_shared_unrestricted_error_mass: bayes(full),
    prefix_packet_keys: prefix.length, prefix_irreducible_error_mass: bayes(prefix),
    prefix_output_mass: total(prefix), rows: full, prefix_rows: prefix, terminal_rows: terminalRows,
    scope: "Offline counts from original binary assessments and actual public384 returns. Audit occurrence IDs/labels are not actor inputs. No head weights or new NDU evaluation constructed here."
  };
}
