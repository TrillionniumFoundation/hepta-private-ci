"use strict";
// Architecture-specific transparent compiler. Receives only the writer's public task.
// It never reads parent labels, encoding keys, sibling tasks, or Boolean oracle outputs.
function wf_compile_head(task, ledger) {
  wf_validate_task(task);
  wf_increment(ledger,"compiler_invocations",4);
  wf_assert(task.W1.every(row => row.filter(x => x === 1).length === 1 &&
    row.every(x => x === 0 || x === 1)), "compiler requires permutation W1");
  for (let col = 0; col < 3; col++) {
    wf_assert(task.W1.reduce((s,row) => s + row[col],0) === 1, "compiler permutation columns");
  }
  const effective = [];
  for (let row = 0; row < 6; row++) {
    const out = [];
    for (let col = 0; col < 3; col++) {
      let sum = 0;
      for (let k = 0; k < 3; k++) {
        wf_increment(ledger,"compiler_composition_products",216);
        const product = task.W2[row][k] * task.W1[k][col];
        wf_increment(ledger,"compiler_composition_additions",216);
        sum += product;
        wf_assert(wf_integer(sum,3), "compiler exact integer domain");
      }
      out.push(sum);
    }
    effective.push(out);
  }
  const [left,right] = task.target.input_indices;
  const plus = [0,0,0], minus = [0,0,0];
  plus[left] = 1; plus[right] = -1;
  minus[left] = -1; minus[right] = 1;
  const positive = [], negative = [];
  for (let row = 0; row < 6; row++) {
    if (wf_same(effective[row],plus)) positive.push(row);
    if (wf_same(effective[row],minus)) negative.push(row);
  }
  wf_assert(positive.length === 1 && negative.length === 1, "unique exact positive-part pair");
  const head = [Array(7).fill(0),Array(7).fill(0)];
  for (const j of [positive[0],negative[0]]) { head[0][j] = -256; head[1][j] = 256; }
  head[0][6] = 256;
  return {head_q256:head, effective_middle_rows:effective,
    selected_rows:[positive[0],negative[0]],
    proof:"ReLU(x_left-x_right)+ReLU(x_right-x_left)=XOR on the declared binary domain",
    hidden_identity_used:false};
}
