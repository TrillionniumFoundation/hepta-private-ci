((rank, oldRequired, baseCandidate, helpers) => {
"use strict";

function need(ok, message) {
    if (!ok) throw new Error(message);
}

const bindings = new Map(rank.choice_bindings.map(row => [row.gid, row]));
const active = rank.choice_bindings.filter(row => row.active);
need(active.length === 88 && oldRequired.required.length === 88,
    "entire accepted old reachable choice set");
need(new Set(oldRequired.required.map(row => row.gid)).size === 88,
    "distinct old public choice bindings");

for (const row of oldRequired.required) {
    const binding = bindings.get(row.gid);
    need(binding && binding.active
        && binding.left === row.left
        && binding.right === row.right
        && binding.controls === row.controls,
        "old input from pinned public packets");
    need(rank.packet_sets.controls[row.controls].values[13] === row.phase_q24,
        "original phase feature");
}

const response = new Map();
const later = oldRequired.required.filter(row => row.phase_q24 !== 0);
need(later.length === 56, "complete old later choices");
for (const row of later) {
    need(row.target === 0 || row.target === 3, "old later target family");
    const desired = row.target === 0 ? 64 : -64;
    need(!response.has(row.right) || response.get(row.right) === desired,
        "one shared right packet response");
    response.set(row.right, desired);
}
const ids = Array.from(response.keys()).sort((a, b) => a - b);
const rhs = ids.map(id => response.get(id));
need(ids.length === 40 && response.get(37) === 64,
    "full old emitter packet set includes old-only R37");

const emitRight = helpers.gram.gramCompile(
    rank.packet_sets.right, ids, rhs, "interaction_old_emit_right_40");

const weights = baseCandidate.weights_q24.map(row => row.slice());
const biases = baseCandidate.bias_q24.slice();
for (let j = 0; j < 384; j++) {
    need(weights[j][0] === 0 && weights[j][3] === 0,
        "unchanged zero left emission heads");
    const p = emitRight.weights_q24[j];
    weights[j + 384][0] = p;
    weights[j + 384][3] = p === 0 ? 0 : -p;
}

const verified = helpers.verifier.verify(
    rank, oldRequired.required, weights, biases, helpers.native);

return {
    weights_q24: weights,
    bias_q24: biases,
    emit_right_exact_certificate: emitRight,
    base_C: verified.base_C,
    exact_readout: verified.exact_readout,
    interaction: {
        shift_ticks: 32,
        numerator: 7,
        denominator: 512,
        source_projection_action: 1,
        output_adjustment_actions: [1, 2],
        formula: "J=-RNE(7*(P1L+32)*(P1R+32)/512); m1+=J; m2-=J",
        rounding: "signed nearest ties even",
        public_input_dimension: 800,
        new_cross_scalars: 1,
        new_side_projection_parameters: 0,
    },
    execution_scope: {
        exact_Gram_solves: 1,
        gradient_fit_updates: 0,
        oracle_calls: 0,
        flow_calls: 0,
        shared_base_C_checked: true,
        original_additive_reader_class: false,
    },
};
})
