function verifyRectangle(capsule) {
  const ids=[223,222,233,232], target=[1,2,2,1];
  const rows=ids.map(id=>capsule.primary_reachable_rows.find(r=>r.key_id===id));
  const need=(yes,label)=>{if(!yes)throw Error(label);};
  need(rows.every(Boolean),"all four accepted reachable rows exist");
  need(rows.every((r,i)=>r.desired_slot===target[i]),"checkerboard desired slots");
  need(rows.every(r=>r.query_input_q24.length===800&&r.query_input_q24.every(Number.isSafeInteger)),"800 exact Q24 integer words");
  need(rows.every(r=>r.legal.length===4&&r.legal.every(x=>x===true)),"same four legal actions");
  const same=(a,b,start,end)=>a.query_input_q24.slice(start,end).every((v,i)=>v===b.query_input_q24[start+i]);
  need(same(rows[0],rows[1],0,384)&&same(rows[2],rows[3],0,384),"left block pairing");
  need(same(rows[0],rows[2],384,768)&&same(rows[1],rows[3],384,768),"right block pairing");
  need(rows.slice(1).every(r=>same(rows[0],r,768,800)),"all controls exactly equal");
  need(!same(rows[0],rows[2],0,384)&&!same(rows[0],rows[1],384,768),"two distinct left and right blocks");
  for(let j=0;j<800;j++)need(rows[0].query_input_q24[j]+rows[3].query_input_q24[j]===rows[1].query_input_q24[j]+rows[2].query_input_q24[j],"exact feature rectangle column "+j);
  return {
    schema:"hepta.fit64.native-additive-rectangle-witness.v1",
    source:"Original Root-accepted Rpi88 public input capsule",
    ordered_public_keys:ids,
    desired_slots:target,
    rows:rows.map(r=>({key_id:r.key_id,query_input_q24:r.query_input_q24,legal:r.legal,desired_slot:r.desired_slot})),
    exact_left_pairing:[[223,222],[233,232]],
    exact_right_pairing:[[223,233],[222,232]],
    equal_controls:true,
    all_800_column_identities:true,
    arithmetic:"All native per-action preclip scores are a left-only integer plus a right-only integer plus a control-only integer. The final common clip and positive scale are monotone.",
    necessary_pair_signs:["D223>=1","D222<=-1","D233<=-1","D232>=1"],
    identity:"D223+D232=D222+D233",
    contradiction:"left side >=2; right side <=-2",
    native_exact_reference_realization_possible:false,
    scope:"Original fixed public features, separate-side head interface, shared control words, common clip and positive utility scale; no change to encoder/interaction features/selector.",
    does_not_prove:["no positive-NDU original-class policy exists","no larger or interacting representation can realize the policy","finite oracle value is unattainable by every possible neural architecture"],
    new_H:0,new_fit:0,new_native_readout:0
  };
}
export { verifyRectangle };
