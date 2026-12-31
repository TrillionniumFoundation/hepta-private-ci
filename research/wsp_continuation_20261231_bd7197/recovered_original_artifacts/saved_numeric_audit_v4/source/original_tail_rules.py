for g, spec in ((5, C.SCENARIOS[5]),):
    group = rows[2 * C.PAIRS * g:2 * C.PAIRS * (g + 1)]
    for j, row in enumerate(group):
        if time.perf_counter() - started > 120:
            raise TimeoutError('Frozen whole-checker budget exhausted')
        if 'HCSN_OUTER_DEADLINE_MONOTONIC' in os.environ and time.monotonic() >= float(os.environ['HCSN_OUTER_DEADLINE_MONOTONIC']):
            raise TimeoutError('Whole payload deadline exhausted during checker')
        pair, mirror = (j // 2, 1 if j % 2 == 0 else -1)
        seed = schedules[g][pair]
        assert (row['scenario'], row['scenario_index'], row['pair'], row['seed'], row['mirror'], row['row_id']) == (spec[0], g, pair, seed, mirror, 2 * seed + int(mirror == -1))
        inputs, truth = reconstruct(spec, seed, mirror)
        counters['deterministic_generator_replays'] += 1
        digest = lambda a: hashlib.sha256(np.asarray(a, dtype='<f8').tobytes()).hexdigest()
        assert digest(inputs) == row['observation_input_f64le_sha256']
        assert digest(inputs[:, 1:]) == row['distractor_f64le_sha256']
        observations = ''.join(('+' if x > 0 else '-' for x in inputs[:, 0]))
        assert row['observations'] == observations
        assert row['latent_evaluation_path'] == ''.join(('+' if x > 0 else '-' for x in truth))
        assert row['label'] == truth[-1] and row['core_calls'] == 2 * (spec[2] + 1) + 2
        assert type(row['row_id']) is int and row['row_id'] >= 0
        assert set(row['scores']) == set(C.method_roles())
        assert all((math.isfinite(value) for value in row['scores'].values()))
        assert row['scores']['known_process_bayes'] == known_process_reference(observations, spec)
        assert row['scores']['last'] == (1.0 if observations[-1] == '+' else -1.0)
        assert row['scores']['majority'] == sum((1 if v == '+' else -1 for v in observations))
        assert row['scores']['uniform'] == 0.0
        assert row['scores']['hcsn_equal'] == (row['scores']['hcsn_fast'] + row['scores']['hcsn_slow']) / 3
        if g == j == 0:
            assert cold['input_sha256'] == row['observation_input_f64le_sha256']
        q = np.asarray(row['joint'], dtype=np.float64)
        assert q.shape == (24,) and np.isfinite(q).all() and np.all(q > 0) and (abs(q.sum() - 1) <= 1e-12)
        reference = exact_joint(observations, counters)
        errors = [abs(F(float(v)) - v0) for v, v0 in zip(q, reference)]
        maximum_q_error = max(maximum_q_error, *errors)
        b_exact = sum(reference[::2]) - sum(reference[1::2])
        report['exact_bank_vs_float_decision_changes'] += int((b_exact > 0) != (row['scores']['unknown_bayes'] > 0))
        assert abs(float(q[::2].sum() - q[1::2].sum()) - row['scores']['unknown_bayes']) <= 1e-12
        for r in ('hcsn', 'ewma'):
            h = np.asarray(row['features'][r], dtype=np.float64)
            assert h.shape == (24,) and np.isfinite(h).all() and (np.max(abs(h[:4])) <= 1 + 2e-12)
            assert np.array_equal(h, features(h[:4]))
            if r == 'ewma':
                assert row['scores']['ewma_fast'] == h[0] and row['scores']['ewma_slow'] == h[2]
            for mode, positions in (('erase_fast', (0, 1)), ('erase_slow', (2, 3)), ('erase_both', (0, 1, 2, 3))):
                u = h[:4].copy()
                u[list(positions)] = 0.0
                assert np.array_equal(np.asarray(row['ablations'][r][mode]), features(u))
            designs = {C.PARENTS[r]: (fields[C.PARENTS[r]], np.r_[h, q]), C.PRIMARY[r]: (fields[C.PRIMARY[r]], np.r_[h, q]), C.CONTROLS[r]: (fields[C.CONTROLS[r]], np.r_[h, q])}
            designs.update({C.PRIMARY[r] + '_' + m: (fields[C.PRIMARY[r]], np.r_[row['ablations'][r][m], q]) for m in ('erase_fast', 'erase_slow', 'erase_both')})
            designs[C.PRIMARY[r] + '_reset_belief'] = (fields[C.PRIMARY[r]], np.r_[h, np.full(24, 1 / 24)])
            designs[C.PRIMARY[r] + '_erase_both_reset_belief'] = (fields[C.PRIMARY[r]], np.r_[np.zeros(24), np.full(24, 1 / 24)])
            for name, (field, design) in designs.items():
                exact, weights, bound = stored_readout(field, design, row['scores'][name])
                maximum_readout_error = max(maximum_readout_error, bound)
                if name == C.PRIMARY[r]:
                    e = sum((abs(w) * err for w, err in zip(weights[24:], errors)))
                    stable = exact - e > 0 if row['scores'][name] > 0 else exact + e <= 0
                    report['ideal_q_decision_ambiguous'][r] += int(not stable)
            assert (row['scores'][C.PARENTS[r]] > 0) == (row['scores'][r + '_fast'] > 0)
        if j % 2 == 1:
            checkpoint_pair(g, j // 2, maximum_q_error, maximum_readout_error, report, counters)
    labels = np.asarray([r['label'] for r in group])
    actual = result['summaries'][spec[0]]
    predictions = {m: np.asarray([r['scores'][m] > 0 for r in group]) * 2 - 1 for m in actual['methods']}
    correct = {m: predictions[m] == labels for m in predictions}
    for m, values in actual['methods'].items():
        assert values == dict(correct=int(correct[m].sum()), accuracy=float(correct[m].mean()), zero_scores=sum((row['scores'][m] == 0 for row in group)))
    for r in ('hcsn', 'ewma'):
        assert float(correct[C.PRIMARY[r] + '_erase_both_reset_belief'].mean()) == 0.5
    indices = np.random.Generator(np.random.PCG64(C.BOOTSTRAP_BASE + g)).integers(C.PAIRS, size=(C.BOOTSTRAPS, C.PAIRS))
    assert set(actual['comparisons']) == {a + '__vs__' + b for a, b in C.comparisons(sorted(correct))}
    for key, values in actual['comparisons'].items():
        a, b = key.split('__vs__')
        delta = (correct[a].astype(float) - correct[b].astype(float)).reshape(C.PAIRS, 2).mean(axis=1)
        mean = float(delta.mean())
        assert np.array_equal(delta, values['paired_accuracy_change'])
        assert mean == values['mean_accuracy_change']
        assert values['repairs'] == int(np.sum(~correct[b] & correct[a]))
        assert values['regressions'] == int(np.sum(correct[b] & ~correct[a]))
        assert values['both_correct'] == int(np.sum(correct[b] & correct[a]))
        assert values['both_wrong'] == int(np.sum(~correct[b] & ~correct[a]))
        assert np.array_equal(np.quantile(delta[indices].mean(axis=1), (0.025, 0.975), method='linear'), values['descriptive_bootstrap_95'])
        radius = math.sqrt(2 * math.log(40) / C.PAIRS)
        assert values['pointwise_hoeffding_95'] == [max(-1.0, mean - radius), min(1.0, mean + radius)]
        sim = math.sqrt(2 * math.log(480) / C.PAIRS)
        expected = [max(-1.0, mean - sim), min(1.0, mean + sim)] if (a, b) in [(C.PRIMARY[r], C.PARENTS[r]) for r in C.PRIMARY] else None
        assert values['simultaneous_primary_12_hoeffding_95'] == expected
    b = np.asarray([r['scores']['unknown_bayes'] for r in group])
    for r in C.PRIMARY:
        assert actual['bank_model_disagreement_penalty'][C.PRIMARY[r]] == float(np.mean(abs(b) * (predictions[C.PRIMARY[r]] != predictions['unknown_bayes'])))
    summaries[spec[0]] = {r: actual['comparisons'][C.PRIMARY[r] + '__vs__' + C.PARENTS[r]]['mean_accuracy_change'] for r in C.PRIMARY}
    C.write_json(output_file, report)
