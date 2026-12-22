"""Prepare pins and a review draft; never read tensor words or run scores."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / 'pocket72_parent_child_full_forward_proposal_v1'
SMALL = PRIOR / 'delivery/small_saved_outputs'


def pin(path, raw=None):
    raw = path.read_bytes() if raw is None else raw
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write(name, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with (ROOT / name).open('xb') as f:
        f.write(raw)
    return pin(ROOT / name, raw)


def main():
    source = (ROOT / 'run_once.py').read_bytes()
    ast.parse(source)
    compile(source, str(ROOT / 'run_once.py'), 'exec')
    paths = dict(science_result=PRIOR / 'delivery/SCIENCE_RESULT.private.json',
                 labels=PRIOR / 'source_review_v1/final_inputs/LABELS.private.json',
                 original_event_result=PRIOR / 'delivery/EVENT_RESULT.json')
    raw = {k: p.read_bytes() for k, p in paths.items()}
    values = {k: json.loads(v) for k, v in raw.items()}
    inputs = {k: pin(paths[k], v) for k, v in raw.items()}
    assert inputs['science_result']['sha256'] == '1cba7f5400e2eb25a021c7414b53b62e42518373caa3a76bc8915bb17a2c92db'
    assert inputs['labels']['sha256'] == 'ae55ea11f9ecd10e7def2a485a99958c89f11623bd69ae1bc7a11926ca02f8ec'
    selected = []
    for arm in ('parent', 'child'):
        records = values['science_result']['result']['arms'][arm]['capture']['records']
        assert [r['index'] for r in records] == list(range(72))
        for i in range(72):
            for channel in (('price_logits', 'raw_price_probs') if i < 32 else ('action_logits',)):
                item = records[i]['artifacts'][channel]
                assert item['name'] == f'{arm}_{i:03d}_{channel}.f32le.bin'
                selected.append(dict(arm=arm, index=i, channel=channel, **item, path=str(SMALL / item['name'])))
    assert len(selected) == 208 and sum(x['bytes'] for x in selected) == 4224
    labels = values['labels']
    protocol = dict(schema='hepta-pocket72-saved-proper-score-protocol-v1',
        event='wsp0b80-pocket72-saved-proper-scores-once-v1', status='DRAFT_AWAITING_ROOT_SOURCE_REVIEW',
        source=pin(ROOT / 'run_once.py', source), launcher=pin(ROOT / 'run_once.sh'),
        inputs=inputs, selected_words=selected,
        label_identity={k: labels[k] for k in ('original_index_sha256', 'capture_manifest_sha256', 'mapping')},
        metrics=dict(PRICE32=dict(NLL='stable logsumexp minus target logit', Brier='sum of seven squared probability errors'),
                     ACT40=dict(NLL='stable two-class logsumexp minus original target logit', Brier='single probability squared: (p1-y)^2'),
                     temperature=1, differences='child minus parent; lower score is better',
                     norms=['L1', 'L2', 'Linf'], raw_torch_PRICE='diagnostic only, never scoring input'),
        resources=dict(CPU_hard_seconds=2, AS_bytes=128 << 20, affinity_CPUs=1, nice_min=15,
                       alarm_seconds=4, outer_timeout_seconds=5, input_file_read_bytes=1 << 20,
                       artifact_bytes=120 << 10, terminal_bytes_reserved=8 << 10, total_output_bytes=128 << 10),
        read_scope='No zip, model, token, activation, other saved channel or sample decoded',
        expected_work=dict(word_files=208, word_bytes=4224, rows=72, PRICE_rows=32, ACT_rows=40,
                           score_vectors=144, new_forward=0, optimizer_steps=0, fits=0),
        original_completed_H_job='1a29df5416b-d253-aa5e',
        original_H_terminal_and_logs_independently_reviewed_by_ROOT=True,
        posthoc_exposed_diagnostic=True, original_primary_conclusions_unchanged=True,
        calibrated_stack_or_NDU_claim=False, no_retry=True,
        command=['/bin/sh', str(ROOT / 'run_once.sh'), '<FROZEN_PROTOCOL_SHA256>'])
    draft = write('PROTOCOL_DRAFT.json', protocol)
    bound = sum(x['bytes'] for x in inputs.values()) + sum(x['bytes'] for x in selected) + len(source) + draft['bytes']
    assert bound + 4096 < 1 << 20
    write('REVIEW_INDEX.json', dict(source=protocol['source'], launcher=protocol['launcher'], protocol=draft,
        method=pin(ROOT / 'METHOD_AND_SCOPE_ZH.md'), metadata_preparation=pin(Path(__file__).resolve()),
        exact_unfrozen_whitelist_bytes=bound, freeze_growth_reserve=4096,
        real_tensor_bytes_read_during_preparation=0, target_modules_imported=0,
        target_functions_called=0, score_evaluations=0, AST_and_compile_only=True))
    print(json.dumps(dict(protocol=draft, source=protocol['source'], whitelist_bytes=bound,
                         actual_saved_word_reads=0, score_evaluations=0)))


if __name__ == '__main__':
    main()
