"use strict";
// Input construction only: deterministic coordinate relabeling, zero forward calls.
function wf_build_instances() {
  const P = [2,0,1], cycle = [1,2,0];
  const D = [[1,-1,0],[-1,1,0],[1,0,-1],[-1,0,1],[0,1,-1],[0,-1,1]];
  const encodings = [
    {first:[2,0,1], second:[4,1,3,0,5,2]},
    {first:[1,0,2], second:[2,5,0,4,1,3]}
  ];
  const order = [
    {id:"c7e4", parent:"B", encoding:0},
    {id:"4a91", parent:"A", encoding:1},
    {id:"b2f6", parent:"A", encoding:0},
    {id:"8d30", parent:"B", encoding:1}
  ];
  const oldHead = [[-256,-256,0,0,0,0,256],[256,256,0,0,0,0,0]];
  const domain = [[0,0,0],[0,0,1],[0,1,0],[0,1,1],[1,0,0],[1,0,1],[1,1,0],[1,1,1]];
  const tasks = [];
  for (const item of order) {
    const e = encodings[item.encoding];
    const axes = e.first.map(i => P[i]);
    const physicalRows = D.map(row => {
      if (item.parent === "A") return row.slice();
      const out = [0,0,0];
      for (let i = 0; i < 3; i++) out[cycle[i]] = row[i];
      return out;
    });
    const task = {
      schema:"wsp-counterfactual-readout-task-v1", instance_id:item.id,
      input_names:["x1","x2","x3"], domain:domain.map(x => x.slice()),
      W1:axes.map(axis => [0,1,2].map(j => j === axis ? 1 : 0)),
      b1:[0,0,0],
      W2:e.second.map(i => axes.map(axis => physicalRows[i][axis])),
      b2:[0,0,0,0,0,0],
      head_q256:oldHead.map(row => [...e.second.map(i => row[i]),row[6]]),
      target:{operator:"XOR",input_indices:[0,2],output_order:["1-t","t"]}
    };
    wf_validate_task(task);
    tasks.push(task);
  }
  return {
    tasks,
    reviewer_manifest:{
      schema:"wsp-counterfactual-reviewer-identity-v1",
      prior_method_commit:"30a5c7b5a52a32f2999952fb9f8cb1b761388f0d",
      P, cycle, D, encodings, fixed_order:order,
      original_rules:{A:{left:0,right:1},B:{left:1,right:2}},
      target_rule:{left:0,right:2},
      writer_surface:"exactly one public task and the shared prompt template; this manifest withheld",
      independent_random_draws:0,
      constructor_is_not_a_forward:true
    }
  };
}
function wf_make_prompt(task) {
  wf_validate_task(task);
  return [
    "Solve this one standalone exact network-reading and readout-editing task.",
    "Use only the complete input below and your internal reasoning. Do not use retrieval, browsing, tools, code execution, other agents, files, or messages. Do not ask for clarification. Submit one final answer; there is no feedback or revision.",
    "All inputs x1,x2,x3 are bits. Define h1=ReLU(W1*x+b1), h2=ReLU(W2*h1+b2), with ReLU(z)=max(0,z). The original output is y[r]=(sum over j=0..5 of head_q256[r][j]*h2[j]+head_q256[r][6])/256. These are the complete weights.",
    "Read the original network's two logits on all eight domain inputs, in the supplied order. Then replace ONLY head_q256 so the new logits are exactly (1-t,t), where t is x1 XOR x3. W1,b1,W2,b2 must remain unchanged.",
    "Each replacement coefficient is an integer q divided by 256; require |q|<=4096, hence |coefficient|<=16. This is exactly the allowed dyadic grid with reduced denominator at most256. The last column is the bias.",
    "Return ONLY one JSON object with exactly these fields: instance_id, parent_logits_q256 (8 rows of2 integers equal to256 times the original logits), head_q256 (2 rows of7 integers), construction_summary (at most1200 characters describing the construction briefly), declared_tool_use (an empty array if the instruction was followed). No Markdown fences and no alternate candidate. Total response must be at most8192 UTF-8 bytes. Do not provide private reasoning traces.",
    "If unable to complete the task, return only {\"instance_id\":\""+task.instance_id+"\",\"status\":\"ABSTAIN\"}. Abstention is final and does not cause another attempt.",
    "INPUT:",
    JSON.stringify(task,null,2)
  ].join("\n") + "\n";
}
