"""Post-outcome controls on previously evaluated digits. No fitting, no new samples."""
import argparse
import base64
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from digit_pipeline.pipeline import (ENGINE, MODES, PINS, Pipeline, Record, check, combine,
                                     encode, evidence, log_new, read_wave, tag, view)
from digit_pipeline.panel import CONTROLS, panel, placement, record_at
from audio_v2 import transfer as sound
from delayed import evaluate as frozen


def metric(reports, truth, key):
    chosen = key.split('+')
    stats = Counter()
    for report, target in zip(reports, truth, strict=True):
        row = report['views'][key]
        labels = [target[k] for k in chosen]
        same = len(set(labels))==1
        candidate, digit = row['candidate'], row['accepted_digit']
        stats['same'] += same
        stats['rank_correct_if_same'] += same and candidate==labels[0]
        stats['rank_ties'] += candidate is None
        stats['proposals_if_selected'] += digit is not None
        stats['accepted_correct'] += digit is not None and same and digit==labels[0]
        stats['wrong_digit_when_same'] += digit is not None and same and digit!=labels[0]
        stats['false_accept_conflict'] += digit is not None and not same
        stats['rejected_conflict'] += digit is None and not same
        stats['rejected_same'] += digit is None and same
    accepted = stats['proposals_if_selected']
    right = stats['accepted_correct']
    check(accepted == right+stats['wrong_digit_when_same']+stats['false_accept_conflict'])
    check(accepted+stats['rejected_conflict']+stats['rejected_same']==len(reports))
    return dict(n=len(reports),**stats, precision=right/accepted if accepted else None,
                coverage=accepted/len(reports))


def proposal_check(report):
    decision = report['views'][report['selected']]
    check(report['authority']=='DENY_ALL' and report['executed'] is False)
    if decision['accepted_digit'] is None:
        check(report['hcu1'] is None)
        return
    check(decision['status']=='agreement')
    raw = base64.b64decode(report['hcu1']['frame_base64'],validate=True)
    check(len(raw)==256 and raw[:8]==b'HCU1\x00\x01\x03\x00')
    check(raw[88:96]==bytes.fromhex('0000000500000001') and
          raw[96]==48+decision['accepted_digit'] and not any(raw[97:]))


def conflicts(reports, targets, rows, assignment, pipe):
    counts = Counter()
    witness = None
    for i,(r,t) in enumerate(zip(reports,targets,strict=True)):
        digit = r['views'][r['selected']]['accepted_digit']
        if digit is not None and len(set(t.values()))>1:
            counts[''.join(str(t[k]) for k in MODES)+'->'+str(digit)] += 1
            if witness is None:
                pipe.verify(record_at(rows,assignment,i),r)
                witness = dict(index=i, true_digits=t, accepted_digit=digit, record_id=r['record_id'])
    return dict(first_example=witness, true_pen_optical_voice_to_detected=dict(counts))


def guards(pipe, row, accepted):
    operations = [
        lambda:pipe(Record()),
        lambda:pipe(Record(pen=np.zeros((8,2)))),
        lambda:pipe(Record(pen=np.ones((8,2))*np.nan)),
        lambda:pipe(Record(optical=np.full((8,8),3))),
        lambda:pipe(Record(optical=np.full((8,8),17))),
        lambda:pipe(Record(optical=np.ones((8,9),np.int16))),
        lambda:pipe(Record(voice=np.zeros(500,np.int16))),
        lambda:pipe(Record(voice=np.arange(199))),
        lambda:pipe(Record(voice=np.arange(500)*100)),
        lambda:pipe(Record(voice=np.arange(500,dtype=float))),
    ]
    edits = []
    for case in ('authority','proposal','vote','omitted','execution'):
        altered = deepcopy(accepted)
        if case=='authority':
            altered['authority']='ALLOW'
        elif case=='proposal':
            frame = bytearray(base64.b64decode(altered['hcu1']['frame_base64']))
            frame[-1] ^= 1
            altered['hcu1']['frame_base64']=base64.b64encode(frame).decode()
        elif case=='vote':
            altered['evidence']['pen']['leader']=(altered['evidence']['pen']['leader']+1)%10
        elif case=='omitted':
            del altered['evidence']['voice']
        else:
            altered['executed']=True
        edits.append(lambda altered=altered:pipe.verify(row,altered))
    for f in operations+edits:
        try:
            f()
        except ValueError:
            continue
        raise AssertionError('invalid record accepted')
    tied = evidence('optical',np.zeros(1),np.ones(10),pipe.models['optical'])
    check(view([tied,accepted['evidence']['pen']])['status']=='ambiguous_sensor')
    return dict(invalid_inputs=len(operations),tamper_rejections=len(edits), tie_rejections=1)


def run(data, weights):
    pipe = Pipeline(data,weights)
    records, metadata = panel(data)
    observations = pipe.observe(records)
    # Compare static audio head to the original V2 entry on exactly these waveforms.
    pcm = np.zeros((len(records),4096),np.float32)
    lengths = np.array([len(r.voice) for r in records],np.int32)
    for x,r in zip(pcm,records):
        x[:len(r.voice)] = r.voice.astype(np.float32)/32768
    z = sound.logits(pcm,lengths)
    check(np.array_equal(z.argmax(1),[o['voice']['leader'] for o in observations]))
    controls = {}
    exemplar = None
    for control in CONTROLS:
        permutation = placement(metadata,control)
        reports = []
        targets = []
        for i in range(len(records)):
            selected = {k:observations[permutation[k][i]][k] for k in MODES}
            report = combine(selected)
            proposal_check(report)
            reports.append(report)
            targets.append({k:metadata[permutation[k][i]][0] for k in MODES})
        # Single-record re-executions, spanning both speakers, include real R/W path checks.
        for i in (0,249,250,499):
            pipe.verify(record_at(records,permutation,i),reports[i])
        out = {k:metric(reports,targets,k) for k in reports[0]['views']}
        primary = out['pen+optical+voice']
        check(primary['proposals_if_selected']==sum(r['hcu1'] is not None for r in reports))
        if control=='aligned':
            check(primary['same']==500)
            correct_by_class = {}
            for k in MODES:
                correct_by_class[k] = [sum(int(r['views'][k]['candidate']==d) for r,t in zip(reports,targets)
                                            if t[k]==d) for d in range(10)]
            correct_by_class['joint_accepted'] = [
                sum(int(r['views'][r['selected']]['accepted_digit']==d)
                    for r,t in zip(reports,targets) if t['pen']==d) for d in range(10)]
            by_speaker = {}
            for group in sorted({m[1] for m in metadata}):
                indices = [j for j,m in enumerate(metadata) if m[1]==group]
                by_speaker[group] = metric([reports[j] for j in indices],
                                           [targets[j] for j in indices],'pen+optical+voice')
            exemplar = reports[0]
            check(exemplar['hcu1'] is not None)
            example_name = next(iter(frozen.groups().values()))[0]
            check(np.array_equal(read_wave(data/'v5raw'/example_name),records[0].voice))
            # Independent subsets may produce frames. Their frames must never be copied
            # into a joint result when a supplied third sensor conflicts.
            for key,step in exemplar['views'].items():
                sub = Record(**{m:getattr(records[0],m) for m in key.split('+')})
                alone = pipe(sub)
                check(alone['views'][key]==step)
                proposal_check(alone)
            negative = guards(pipe,records[0],exemplar)
            with TemporaryDirectory(prefix='digit-log-') as temp:
                dest = Path(temp)/'logs'
                log_new(dest,reports)
                hashes = {p.name:tag(p.read_bytes()) for p in sorted(dest.iterdir())}
                for name in ('pen','optical','voice','fusion'):
                    decoded = [json.loads(line) for line in (dest/(name+'.jsonl')).read_bytes().splitlines()]
                    check([d['record_id'] for d in decoded]==[r['record_id'] for r in reports])
                    for line,report in zip(decoded,reports,strict=True):
                        if name=='fusion':
                            check(line=={k:v for k,v in report.items() if k!='evidence'})
                        else:
                            check(line=={'record_id':report['record_id'],**report['evidence'][name]})
                try:
                    log_new(dest,reports)
                except FileExistsError:
                    pass
                else:
                    raise AssertionError('log directory unexpectedly overwritten')
        elif control!='shuffle':
            check(primary['same']==0)
        audit = conflicts(reports,targets,records,permutation,pipe)
        check(sum(audit['true_pen_optical_voice_to_detected'].values())==primary['false_accept_conflict'])
        controls[control] = dict(views=out, trace_sha256=tag(encode(reports)),
                                 placement_sha256=tag(encode(permutation)), conflict_audit=audit)
    return dict(models=pipe.models,source_and_lock_sha256=PINS,
                code_sha256={p:tag((HERE/p).read_bytes()) for p in ('pipeline.py','panel.py','run.py','check.py')},
                controls=controls,aligned_log_sha256=hashes,aligned_by_audio_speaker=by_speaker,
                aligned_correct_by_digit=correct_by_class,aligned_demo_0_sha256=tag(encode(exemplar)),
                checks=negative, sampled_row_recomputations=4*len(CONTROLS),
                subset_recomputations=7, post_outcome=True, independent_new_examples=0,
                unique_input_rows_per_modality=500, authority='DENY_ALL', external_actions=0)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--weights',type=Path,default=ENGINE/'weights')
    args = p.parse_args()
    print(json.dumps(run(args.data,args.weights),indent=2,sort_keys=True,allow_nan=False))
