"use strict";
function publicFullPacketRank(rows, modulus = 65521) {
  if (!Array.isArray(rows) || rows.length !== 64 ||
      rows.some(r => !Array.isArray(r.values) || r.values.length !== 384))
    throw new Error("exact64 distinct full384 public packets required");
  const work = {prime_divisors_checked: 0, inverse_multiplies: 0,
                normalized_entries: 0, elimination_entries: 0, pivot_searches: 0};
  for (let d = 2; d * d <= modulus; d++) {
    work.prime_divisors_checked++;
    if (modulus % d === 0) throw new Error("modulus is not prime");
  }
  const mod = x => ((x % modulus) + modulus) % modulus;
  function inverse(a) {
    let b = a, power = modulus - 2, result = 1;
    while (power > 0) {
      if (power % 2) { result = mod(result * b); work.inverse_multiplies++; }
      power = Math.floor(power / 2);
      if (power) { b = mod(b * b); work.inverse_multiplies++; }
    }
    if (mod(a * result) !== 1) throw new Error("inverse identity");
    return result;
  }
  const matrix = rows.map(r => r.values.map(x => {
    if (!Number.isInteger(x) || Math.abs(x) > 16777216)
      throw new Error("original Q24 word");
    return mod(x);
  }));
  const originalOrder = Array.from({length: rows.length}, (_, i) => i);
  const pivotColumns = [], selectedPivots = [];
  let rank = 0, determinant = 1, swaps = 0;
  for (let col = 0; col < 384 && rank < rows.length; col++) {
    let pivot = rank;
    while (pivot < rows.length && matrix[pivot][col] === 0) {
      work.pivot_searches++; pivot++;
    }
    if (pivot === rows.length) continue;
    if (pivot !== rank) {
      [matrix[pivot], matrix[rank]] = [matrix[rank], matrix[pivot]];
      [originalOrder[pivot], originalOrder[rank]] =
        [originalOrder[rank], originalOrder[pivot]];
      determinant = mod(-determinant); swaps++;
    }
    const value = matrix[rank][col];
    selectedPivots.push(value);
    determinant = mod(determinant * value);
    const inv = inverse(value);
    for (let j = col; j < 384; j++) {
      matrix[rank][j] = mod(matrix[rank][j] * inv);
      work.normalized_entries++;
    }
    for (let i = rank + 1; i < rows.length; i++) {
      const factor = matrix[i][col];
      if (factor === 0) continue;
      for (let j = col; j < 384; j++) {
        matrix[i][j] = mod(matrix[i][j] - factor * matrix[rank][j]);
        work.elimination_entries++;
      }
    }
    pivotColumns.push(col); rank++;
  }
  return {
    schema: "hepta.fit64.shared-full-task-packet-rank.v1",
    rows: rows.length, columns: 384, modulus, rank,
    full_row_rank: rank === rows.length,
    pivot_columns: pivotColumns, pivot_values_mod_p: selectedPivots,
    selected_minor_determinant_mod_p: rank === rows.length ? determinant : null,
    row_swaps: swaps, final_row_order: originalOrder, work,
    arithmetic: "Exact integer operations; every multiplication <65521^2<2^53",
    scope: "Unbounded continuous shared affine responses on original full packets; no labels, fit, C or Q24 representability certificate"
  };
}
