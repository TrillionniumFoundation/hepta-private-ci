"use strict";

/*
 * Closed-form sufficient-statistic audit, not a policy optimizer.
 * Caller supplies the already verified fixed_LR_emit terminal closure.
 * Full graph pin, root reachability and service partition checks remain caller evidence.
 * Grouping keys contain only public text or exact384 words; no audit IDs/labels.
 */
function reaggregateFullTaskInformation(terminals, events) {
  function need(x, m) { if (!x) throw new Error("task information: " + m); }
  const key = x => JSON.stringify(x);
  const shared = new Map(), joint = new Map(), raw = new Map();
  const textPacket = new Map(), packetScore = new Map(), auditWorlds = new Set();
  const frozen = [0, 0];
  const work = {terminals: 0, event_lookups: 0, rational_masses: 0, feature_words: 0};
  function add(map, k, n, ones) {
    let a = map.get(k);
    if (!a) { a = {n: 0, ones: [0, 0]}; map.set(k, a); }
    a.n += n; for (let j = 0; j < 2; j++) a.ones[j] += ones[j];
  }
  need(Array.isArray(terminals) && 1 <= terminals.length && terminals.length <= 64,
       "bounded nonempty accepted terminal closure");
  for (const row of terminals) {
    need(row.complete === true && row.kind === "terminal" &&
         row.program === "fixed_LR_emit" && row.state.completed_mask === 3 &&
         row.state.paid_mask === 3 && key(row.state.history) === "[0,1]",
         "complete delivered fixed LR terminal");
    const n = row.support.length;
    need(n > 0 && n <= 64, "positive terminal mass");
    for (const world of row.support) {
      need(typeof world === "string" && !auditWorlds.has(world),
           "each audit world exactly once");
      auditWorlds.add(world);
    }
    const outputs = row.state.outputs, ones = [];
    need(Array.isArray(outputs) && outputs.length === 2 &&
         outputs.every(x => x === 0 || x === 1), "two binary outputs");
    for (let j = 0; j < 2; j++) {
      const pair = row.risk[j];
      need(Array.isArray(pair) && pair.length === 2 &&
           pair.every(x => typeof x === "string" && /^(0|[1-9][0-9]*)$/.test(x)),
           "original rational risk strings");
      const a = BigInt(pair[0]), b = BigInt(pair[1]);
      need(1n <= b && b <= 64n && 0n <= a && a <= b &&
           (BigInt(n) * a) % b === 0n, "exact integer error mass");
      const e = Number(BigInt(n) * a / b);
      frozen[j] += e; ones.push(outputs[j] === 0 ? e : n - e);
      work.rational_masses++;
    }
    let i0 = null;
    const packets = [[null, null], [null, null]], heads = [null, null];
    for (const eid of row.events) {
      const e = events[eid]; work.event_lookups++;
      need(Array.isArray(e), "actual public event payload");
      if (e[0] === "I0_prefix_texts") {
        need(i0 === null, "one I0"); i0 = e[1];
      } else if (e[0] === "encoder_return") {
        const side = e[1], level = e[2], text = e[3], x = e[4];
        need([0,1].includes(side) && [0,1].includes(level) &&
             packets[side][level] === null && typeof text === "string" &&
             Array.isArray(x) && x.length === 384 &&
             x.every(v => Number.isInteger(v) && Math.abs(v) <= 16777216),
             "one original public384 packet per side and level");
        const xkey = key(x);
        need(!textPacket.has(text) || textPacket.get(text) === xkey,
             "same text same saved encoder");
        textPacket.set(text, xkey); packets[side][level] = e;
        work.feature_words += 384;
      } else if (e[0] === "paid_head_return") {
        const side = e[1], score = e[2], bit = e[3];
        need([0,1].includes(side) && heads[side] === null &&
             Number.isInteger(score) && Math.abs(score) <= 8 * 16777216 &&
             bit === Number(score > 0) && bit === outputs[side], "original head result");
        heads[side] = e;
      } else throw new Error("unexpected fixed-LR event kind");
    }
    need(i0 !== null && packets.flat().every(x => x !== null) &&
         heads.every(x => x !== null), "complete public transcript");
    need(key(i0) === key([[0, packets[0][0][3]], [1, packets[1][0][3]]]),
         "both initial raw texts retained");
    const full = [packets[0][1], packets[1][1]];
    need(full.every(x => typeof x[5] === "string"), "returned continuation");
    add(raw, key([i0, [0, full[0][3], full[0][5]], [1, full[1][3], full[1][5]]]),
        n, ones);
    add(joint, key([full[0][4], full[1][4]]), n, ones);
    for (let j = 0; j < 2; j++) {
      const k = key(full[j][4]), score = heads[j][2];
      need(!packetScore.has(k) || packetScore.get(k) === score,
           "same384 has one shared saved task score");
      packetScore.set(k, score);
      let a = shared.get(k);
      if (!a) { a = {n: [0,0], ones: [0,0]}; shared.set(k, a); }
      a.n[j] += n; a.ones[j] += ones[j];
    }
    work.terminals++;
  }
  need(auditWorlds.size === 64, "complete64 population");
  function summarize(map) {
    const floor = [0,0]; let mass = 0;
    for (const a of map.values()) {
      mass += a.n;
      for (let j = 0; j < 2; j++) floor[j] += Math.min(a.ones[j], a.n - a.ones[j]);
    }
    need(mass === 64, "group mass conservation");
    return {cells: map.size, floor_mass: floor};
  }
  const localFloor = [0,0], localMass = [0,0], localCells = [0,0];
  let sharedSum = 0, oppositeMajorities = 0;
  const sharedCounts = [];
  for (const a of shared.values()) {
    const signs = [Math.sign(2*a.ones[0]-a.n[0]), Math.sign(2*a.ones[1]-a.n[1])];
    if (signs[0]*signs[1] === -1) oppositeMajorities++;
    sharedSum += Math.min(a.ones[0]+a.ones[1], a.n[0]+a.n[1]-a.ones[0]-a.ones[1]);
    for (let j = 0; j < 2; j++) {
      localFloor[j] += Math.min(a.ones[j], a.n[j]-a.ones[j]);
      localMass[j] += a.n[j]; if (a.n[j]) localCells[j]++;
    }
    sharedCounts.push({mass_by_side:a.n, label_ones_by_side:a.ones});
  }
  need(key(localMass) === "[64,64]", "two side populations");
  const rawResult=summarize(raw), jointResult=summarize(joint);
  for(let j=0;j<2;j++) need(rawResult.floor_mass[j]<=jointResult.floor_mass[j] &&
      jointResult.floor_mass[j]<=localFloor[j] && localFloor[j]<=frozen[j],
      "information refinement inequality");
  return {
    schema:"hepta.fit64.public-task-information-counts.v1",
    complete:true, root_denominator:64, frozen_error_mass:frozen,
    full_public_text:rawResult, joint_full384:jointResult,
    same_side_full384:{cells:localCells,floor_mass:localFloor},
    shared_full384:{cells:shared.size,minimum_total_error_mass:sharedSum,
      conflicting_strict_majority_cells:oppositeMajorities,
      coordinate_minima_jointly_attainable:oppositeMajorities===0,counts:sharedCounts},
    work, scope:{counts_only:true, no_new_fit_or_head_or_model_or_oracle_or_flow:true,
      original_C_or_quantized_head_feasibility_proved:false,
      no_population_claim:true, no_deployment_artifact:true}
  };
}
