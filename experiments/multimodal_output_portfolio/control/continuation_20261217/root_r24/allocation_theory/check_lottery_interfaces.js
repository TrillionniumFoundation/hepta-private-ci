function checkLotteryInterfaces(blobs,pinText){
"use strict";const checks=[];const ok=(n,c)=>{if(!c)throw Error(n);checks.push(n);};
const sources=[
["J1 core","7df2baa1e8daac7fb930845b40462c78b96fcb2e"],
["actual NDU evaluator","496220f29ebef58f818ae9a0331ce38c8f664295"],
["original shared model","281650ab9c84f747bf87d44b771c5837e12ae51b"],
["J2 selected-output core","2be8759629d71968068dab975ae034ed01e9678c"],
["J1 registration","83e41bebd397a4d3aa1c1728eee3d87ff7e3cccd"],
["independent J1 evaluator source","bbbcfba3a3f4e0b3f968ccdda30fc125b4e3061f"],
["actual codec","1e6ede5207f0a41ab642e5d551460e025e1b5f97"]];
const inputs=[];for(const[name,sha]of sources){ok("whole source identity "+name,typeof blobs[sha]==="string"&&pinText(blobs[sha]).git_blob===sha);inputs.push({name,...pinText(blobs[sha])});}
const s=i=>blobs[sources[i][1]];
const groups=[
[0,["def control(model,h,action,observation,remaining,mask,counters,post=False):","need(action in range(4) and remaining in (1,2), \"joint control\")","1.0 if j//4==action else 0.25"]],
[0,["def emit_four(pre,sigma):","for mode in range(4):","head=model.head(pre,mode,sigma)","current=emit_four(pre,sigma)"]],
[0,["root_key=(words(h0),words(mask))+raw0","return root_key+(action,)+tuple(raws)","previous=shared.setdefault(key,record)","need(previous==record, \"one deterministic actor per complete public transcript\")"]],
[0,["leaves.append({\"payload_ids\":initial,\"count\":64*k[4]","for a in range(4):","for sigma in (-1,1):","for b in range(4):","\"count\":k[a]*ell[b]"]],
[0,["joint=codec.joint_quality(q);charge=fee(leaf[\"depth\"])","reward=joint-charge;phi=F(codec.q32(reward),1<<32)","0<=reward<=1 and 0<=phi<=1"]],
[0,["PRIMARY_LAW = \"fine64_q\"","PARAMETERS = 827123","RADIUS2 = F(1, 64)","all827123_shared_words_included","for p in model.parameters():","p.requires_grad_(True);p.grad=None"]],
[0,["for law in ndu.LAW_NAMES:","for m in range(4):","quality_pass=quality_pass and all(r[\"passed\"] for r in rows)","accepted=after[\"eligible\"] and strict and candidate!=current","continuous_family_global_optimum_claimed"]],
[1,["q = [(1 + 11 * v) / 16 for v in p]","FINE_N, FINE_DENOMINATOR, Q32, GRID = 1 << 60, 1 << 64, 1 << 32, 1 << 80","min(q + f) >= F(1, 16)"]],
[1,["reach = rows[0][action] / 2","masses.append(reach * rows[1 + n][4])","masses.extend([reach * rows[1 + n][second] / 2] * 2)"]],
[1,["all(0 <= v <= 1 for v in values)","variance = sum(w * (value - mean) ** 2","alpha = F(0) if profile == \"mean\" else F(1, 4)","rhs = mean - alpha * variance","result, certificate = inverse(rhs, check, counters)"]],
[1,["roots.setdefault(tree[\"root_key\"], []).append(c)","groups.setdefault(branch[\"key\"]","\"fresh shared public continuation actor\"","prior = F(len(members), 8)"]],
[2,["def policy(self, h, remaining, mask):","return torch.softmax(1.5 * torch.tanh(","self.linear(\"policy\", torch.cat((h, extra, mask)))), dim=0)","action_word = h.new_tensor([int(i == action) for i in range(5)])"]],
[3,["TASK_KIND=\"restoration_completed4\"","def submit(pre,selected,sigma,previous):","head=model.head(pre,selected,sigma)","all(current[m]==previous[m] for m in range(4) if m!=selected)","root=j1.policy(model,h0,2,mask,root_key,shared,counters)"]],
[6,["def joint_quality(values):","return sum(values, F(0))/8 + min(values)/2"]]
];
for(const[i,[j,parts]]of groups.entries())ok("semantic interface anchor group "+i,parts.every(x=>s(j).includes(x)));
const r=JSON.parse(s(4));
ok("registration pins exact frozen core",r.source.core.git_blob===sources[0][1]);
ok("registration primary law and actual domain",r.family.primary_law==="fine64_q"&&JSON.stringify(r.family.actual_NDU_domain)==="[0,1]");
ok("registered joint all-word sphere",r.family.sphere.includes("827123")&&r.family.sphere.includes("1/64"));
ok("registered full raw-restoration constraints retained",r.admission.step_acceptance.includes("all96")&&r.admission.step_acceptance.includes("all3 laws"));
ok("registered objective is equal-weight root mean not min-of-laws",r.admission.objective.includes("Global equal-weight mean over8 actual roots"));
ok("registered frozen real encoder cache",r.new_encoder_forward_calls===0&&r.new_encoder_vjp_calls===0);
return{schema:"hepta.lottery-portfolio.current-interface-binding.v1",passed:true,checks:checks.length,check_names:checks,input_pins:inputs,
interpretation:{J1:"Lottery over four latent control focuses and STOP; each productive branch actually emits all four modal outputs.",J2:"Same five-action lottery; selected modality restored/overwritten/residual-updated, other three payloads retained. Its fixed residual alpha is not a simultaneous allocation vector.",allocation_contract_present:false,shared_theta_words:827123,actual_primary_law:"fine64_q",all_three_law_quality_constraints:true,public_partition:"actual full public transcript grouping; identical key requires identical actor record",initial_parent_reported_public_classes:{root:8,child:64,actual_raw_records_replayed_here:false}},
scope:"Source/equation interface review only. Registration/results unchanged, no actual model/runtimes/native/H/ref execution. Does not certify sufficient latent state or shared-theta global optimum."};
}
