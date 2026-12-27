(() => {
"use strict";

const Q24 = 16777216n;
const CLIP = Q24 / 16n;
const HEAD_RADIUS = 2097120n;
const CONTROL_RADIUS = 8388480n;
const CROSS_BOUND = 246290722062350n;
const MIXED_BOUND = 246291000983566n;

function need(ok, message) {
    if (!ok) throw new Error(message);
}

function absolute(value) {
    return value < 0n ? -value : value;
}

function verify(rank, required, weights, biases, native) {
    need(weights.length === 800
        && weights.every(row => row.length === 4), "800 by 4 weights");
    need(biases.length === 4, "four biases");
    need(required.length === 88
        && new Set(required.map(row => row.gid)).size === 88,
        "full old 88-choice closure");

    const meter = {};
    const rows = [];
    const feasibility = [];
    for (let action = 0; action < 4; action++) {
        const squares = [];
        for (let side = 0; side < 2; side++) {
            let total = 0n;
            for (let j = side * 384; j < (side + 1) * 384; j++) {
                const p = BigInt(weights[j][action]);
                total += p * p;
            }
            need(total <= HEAD_RADIUS * HEAD_RADIUS, "original C side norm");
            squares.push(total.toString());
        }
        let controlNorm = 0n;
        for (let j = 768; j < 800; j++) {
            controlNorm += absolute(BigInt(weights[j][action]));
        }
        need(controlNorm <= CONTROL_RADIUS
            && absolute(BigInt(biases[action])) <= HEAD_RADIUS,
            "original C controls and bias");
        feasibility.push({
            action,
            side_squares: squares,
            control_l1: controlNorm.toString(),
            bias_abs: Math.abs(biases[action]),
        });
    }

    for (const row of required) {
        const features = [
            rank.packet_sets.left[row.left].values,
            rank.packet_sets.right[row.right].values,
        ];
        const control = rank.packet_sets.controls[row.controls].values;
        const projections = [];
        const mixed = [];
        for (let action = 0; action < 4; action++) {
            const pair = [];
            for (let side = 0; side < 2; side++) {
                const headWeights = weights
                    .slice(side * 384, (side + 1) * 384)
                    .map(values => values[action]);
                pair.push(native.head(headWeights, features[side], meter));
            }
            projections.push(pair);
            let total = BigInt(biases[action]) * Q24;
            meter.control_bias_multiplies =
                (meter.control_bias_multiplies || 0) + 1;
            for (let j = 0; j < 32; j++) {
                total += BigInt(weights[j + 768][action]) * BigInt(control[j]);
                meter.control_multiplies = (meter.control_multiplies || 0) + 1;
            }
            const base = pair[0] + pair[1] + native.rne(total, Q24, meter);
            need(absolute(base) <= 53n * Q24 / 8n, "original bound before fusion");
            mixed.push(base);
            meter.control_returns = (meter.control_returns || 0) + 1;
        }

        const left = projections[1][0];
        const right = projections[1][1];
        need(absolute(left) <= 8n * Q24 && absolute(right) <= 8n * Q24,
            "full signed head clip domain");
        const product = (left + 32n) * (right + 32n);
        const numerator = 7n * product;
        need(absolute(numerator) <= 126100849695923200n
            && absolute(numerator) < (1n << 57n), "signed 64-bit numerator");
        const correction = -native.rne(numerator, 512n, meter);
        need(absolute(correction) <= CROSS_BOUND, "signed RNE bound");
        mixed[1] += correction;
        mixed[2] -= correction;
        need(mixed.every(value => absolute(value) <= MIXED_BOUND),
            "wide mixed bound before clip");

        const scores = mixed.map(value => {
            const limited = value < -CLIP ? -CLIP : value > CLIP ? CLIP : value;
            meter.critic_value_clips = (meter.critic_value_clips || 0)
                + Number(limited !== value);
            return limited * 16384n;
        });
        let best = scores[0];
        for (const score of scores) {
            if (score > best) best = score;
        }
        const ties = [0, 1, 2, 3].filter(action => scores[action] === best);
        const selected = ties.length === 1 ? ties[0] : 3;
        need(selected === row.target && ties.length === 1,
            "old required action " + row.gid);

        let gap = null;
        for (let action = 0; action < 4; action++) {
            if (action === row.target) continue;
            const difference = (scores[row.target] - scores[action]) / 16384n;
            if (gap === null || difference < gap) gap = difference;
        }
        need(gap !== null && gap > 0n, "strict dominance over all four slots");
        if (row.legal !== null) {
            need(row.legal[row.target] === true, "original legal target");
        }
        rows.push({
            gid: row.gid,
            target: row.target,
            selected,
            packets: [row.left, row.right, row.controls],
            phase_q24: row.phase_q24,
            projections_q24: projections.map(pair => pair.map(Number)),
            product_q48: product.toString(),
            cross_q24: Number(correction),
            mixed_q24: mixed.map(Number),
            scores_q32: scores.map(String),
            ties_all_four: ties,
            gap_q24: Number(gap),
            actual_legal: row.legal,
        });
    }

    return {
        base_C: { all_pass: true, checks: feasibility },
        exact_readout: {
            rows,
            all88_match: true,
            all_four_unique: true,
            min_gap_q24: Math.min(...rows.map(row => row.gap_q24)),
            max_abs_mixed_q24: Math.max(
                ...rows.flatMap(row => row.mixed_q24.map(Math.abs))),
            max_abs_cross_q24: Math.max(
                ...rows.map(row => Math.abs(row.cross_q24))),
            original_head_meter: meter,
            interaction_counts: {
                calls: 88,
                shift_adds: 176,
                cross_multiplies: 88,
                integer_scale_multiplies: 88,
                additional_RNE: 88,
                score_adds: 176,
                existing_projection_reads: 176,
            },
        },
    };
}

return { verify };
})()
