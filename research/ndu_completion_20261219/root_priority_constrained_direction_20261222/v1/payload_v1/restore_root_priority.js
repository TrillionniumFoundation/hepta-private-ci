function restoreRootPriorityResult(engine, proposals, record) {
  const result = engine(proposals, record.plan, record.execution_amendment);
  const reconstructionWork = result.work;
  for (const display of record.diagnostics_display) {
    const d = result.seeds.find(s => s.seed === display.seed).diagnostics;
    d.norm_approx = display.norm_approx;
    d.h_norm_2_approx = display.h_norm_2_approx;
    d.h_over_smallest_gradient_norm_approx = display.h_over_smallest_gradient_norm_approx;
    for (const p of display.pairwise) {
      const target = d.pairwise.find(q => q.indices[0] === p.indices[0] && q.indices[1] === p.indices[1]);
      target.cosine_approx = p.cosine_approx;
      target.angle_degrees_approx = p.angle_degrees_approx;
    }
  }
  result.work = record.original_work;
  return {json: JSON.stringify(result) + "\n", reconstructionWork};
}