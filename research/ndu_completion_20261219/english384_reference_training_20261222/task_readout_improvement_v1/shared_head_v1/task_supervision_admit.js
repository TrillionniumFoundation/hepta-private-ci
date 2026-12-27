"use strict";
function admitSharedTaskSupervision(capsule, expectedFullRows, expectedPrefixRows, graphPin) {
  let checks = 0;
  function need(ok, rule) { checks++; if (!ok) throw new Error(rule); }
  const key = x => JSON.stringify(x);
  const integer = n => Number.isInteger(n) && n >= 0 && n <= 128;
  need(capsule.schema === "hepta.FIT64.task-information-and-supervision.v1" &&
       capsule.words === 384 && capsule.root_denominator === 64, "registered capsule");
  need(capsule.original_graph.pin.bytes === graphPin.bytes &&
       capsule.original_graph.pin.sha256 === graphPin.sha256, "same accepted graph pin");
  need(capsule.rows.length === 64 && capsule.prefix_rows.length === 32 &&
       capsule.terminal_rows.length === 56, "fixed complete row cardinalities");
  const terminals = new Map(), worlds = new Set(), recoveredRisk = [0,0], bayes = [0,0];
  for (const t of capsule.terminal_rows) {
    need(typeof t.gid === "string" && !terminals.has(t.gid), "unique audit terminal");
    need(integer(t.mass) && t.mass > 0 && t.mass === t.support.length &&
         t.reason === "delivered_pair", "delivered terminal mass");
    need(t.outputs.length === 2 && t.counts.length === 2 &&
         t.conditional_risk.length === 2, "two terminal outputs");
    for (const world of t.support) {
      need(typeof world === "string" && !worlds.has(world), "audit world exactly once");
      worlds.add(world);
    }
    for (let side=0; side<2; side++) {
      const output=t.outputs[side], pair=t.conditional_risk[side], c=t.counts[side];
      need(output===0 || output===1, "binary terminal output");
      need(pair.length===2 && pair.every(x=>typeof x==="string"&&/^(0|[1-9][0-9]*)$/.test(x)),
           "original rational strings");
      const n=BigInt(pair[0]),d=BigInt(pair[1]),mass=BigInt(t.mass);
      need(d>0n && d<=64n && n<=d && mass*n%d===0n, "exact conditional risk mass");
      const error=Number(mass*n/d),ones=output===0?error:t.mass-error,zeros=t.mass-ones;
      need(c.output===output && c.error_mass===error && c.ones===ones && c.zeros===zeros &&
           c.bayes_error_mass===Math.min(zeros,ones), "independently recovered label counts");
      recoveredRisk[side]+=error; bayes[side]+=Math.min(zeros,ones);
    }
    terminals.set(t.gid,t);
  }
  need(worlds.size===64 && key(recoveredRisk)==="[10,11]" && key(bayes)==="[0,0]",
       "same complete root risk and joint information floor");

  function aggregate(rows, expected, name) {
    const expectedKeys=new Set(expected.map(r=>key(r.values)));
    need(expectedKeys.size===rows.length, "expected public packet set:"+name);
    const byKey=new Map(), occurrences=new Set(), massBySide=[0,0], keysBySide=[0,0];
    let totalMass=0, minimumError=0;
    for (let i=0; i<rows.length; i++) {
      const r=rows[i],x=r.words_q24,k=key(x);
      need(Array.isArray(x)&&x.length===384&&x.every(v=>Number.isInteger(v)&&Math.abs(v)<=16777216),
           "all384 original public words:"+name);
      need(expectedKeys.has(k)&&!byKey.has(k), "exact full public key set:"+name);
      need(integer(r.zeros)&&integer(r.ones)&&integer(r.mass)&&r.mass>0&&
           r.zeros+r.ones===r.mass, "aggregate binary counts:"+name);
      need(Array.isArray(r.public_texts)&&r.public_texts.length>0&&
           r.public_texts.every(s=>typeof s==="string"), "original text provenance:"+name);
      const n=[0,0],one=[0,0];
      for (const o of r.occurrences) {
        need((o.side===0||o.side===1)&&terminals.has(o.terminal_gid), "audit occurrence join:"+name);
        const t=terminals.get(o.terminal_gid),oid=o.terminal_gid+":"+o.side;
        need(o.mass===t.mass&&!occurrences.has(oid), "one complete side occurrence:"+name);
        occurrences.add(oid);n[o.side]+=o.mass;one[o.side]+=t.counts[o.side].ones;
      }
      need(n[0]+n[1]===r.mass&&one[0]+one[1]===r.ones,
           "aggregate equals original terminal counts:"+name);
      for(let side=0;side<2;side++){massBySide[side]+=n[side];if(n[side])keysBySide[side]++;}
      totalMass+=r.mass;minimumError+=Math.min(r.zeros,r.ones);
      byKey.set(k,{feature_q24:x.slice(),mass_by_side:n,label_ones_by_side:one,source_row:i});
    }
    need(occurrences.size===112&&key(massBySide)==="[64,64]"&&totalMass===128,
         "exact two-output complete law:"+name);
    const records=expected.map(row=>{
      const v=byKey.get(key(row.values));
      return {feature_q24:v.feature_q24,mass_by_side:v.mass_by_side,
              label_ones_by_side:v.label_ones_by_side};
    });
    return {records,source_row_permutation:expected.map(row=>byKey.get(key(row.values)).source_row),
            counts:{packet_keys:rows.length,mass:totalMass,mass_by_side:massBySide,
                    packet_keys_by_side:keysBySide,minimum_error_mass:minimumError}};
  }
  const full=aggregate(capsule.rows,expectedFullRows,"full");
  const prefix=aggregate(capsule.prefix_rows,expectedPrefixRows,"prefix");
  need(full.counts.minimum_error_mass===0&&prefix.counts.minimum_error_mass===32,
       "full pure labels and prefix32/128 information floor");
  need(key(full.counts.packet_keys_by_side)==="[32,32]"&&
       key(prefix.counts.packet_keys_by_side)==="[16,16]", "same per-side public packet registry");
  need(capsule.minimum_shared_unrestricted_error_mass===0&&
       capsule.prefix_irreducible_error_mass===32&&capsule.total_output_mass===128&&
       capsule.prefix_output_mass===128&&capsule.conflicting_full_packets===0,
       "capsule scalar summary agrees with independent counts");
  return {schema:"hepta.fit64.shared-task-supervision-admission.v1",complete:true,
          checks,terminal_cells:terminals.size,worlds:worlds.size,
          recovered_error_mass:recoveredRisk,joint_information_floor_mass:bayes,
          full,prefix,scope:"Only original public words are constructor inputs; IDs only audit joins; no parameter solve"};
}
