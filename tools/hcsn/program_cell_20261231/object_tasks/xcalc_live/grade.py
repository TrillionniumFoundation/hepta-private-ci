"""Independent result checks: no policy, native kernel, adapter, or selector import."""
import base64
import hashlib
import json
from pathlib import Path
import sys


def symbols(record):
    raw = base64.b64decode(record['packed_base64'], validate=True)
    w, h = record['width'], record['height']
    if len(raw) != (w*h+7)//8 or hashlib.sha256(raw).hexdigest() != record['sha256']:
        raise AssertionError('pixel evidence bytes do not match shape or identity')
    if w*h % 8 and raw[-1] >> (w*h % 8):
        raise AssertionError('nonzero pixel padding')
    rows = [[(raw[(y*w+x)//8] >> ((y*w+x)%8)) & 1 for x in range(w)] for y in range(h)]
    columns = [x for x in range(w) if sum(row[x] for row in rows)]
    components = []
    for x in columns:
        if not components or x != components[-1][-1]+1:
            components.append([])
        components[-1].append(x)
    return [tuple(tuple(row[part[0]:part[-1]+1]) for row in rows if sum(row[part[0]:part[-1]+1])) for part in components]


def grade(directory):
    directory = Path(directory)
    result = json.loads((directory/'RESULTS.json').read_bytes())
    protocol = json.loads((directory/'PROTOCOL.json').read_bytes())
    if hashlib.sha256((directory/'TRACE.jsonl').read_bytes()).hexdigest() != result['trace_sha256']:
        raise AssertionError('trace changed')
    code, frames, trace_results, dispatches = {}, {}, {}, []
    observations = 0
    for raw in (directory/'TRACE.jsonl').read_text().splitlines():
        item = json.loads(raw)
        op, context = item['operation'], item['context']
        key = (context.get('layout'), context.get('case'), context.get('arm'))
        if op == 'calibration':
            shape = symbols(item['pixels'])
            label = item['label']
            if label.isdigit():
                if len(shape) != 1 or item['selection'] != label:
                    raise AssertionError('independent digit calibration mismatch')
            elif label == '-':
                if len(shape) != 2 or item['selection'] != '-1' or code[shape[1]] != '1':
                    raise AssertionError('independent minus calibration mismatch')
            else:
                raise AssertionError('undeclared calibration')
            if shape[0] in code:
                raise AssertionError('glyph collision')
            code[shape[0]] = label
        elif op == 'observation':
            if set(code.values()) != set('0123456789-'):
                raise AssertionError('observation before finite calibration')
            lcd = item['lcd']
            decoded = ''.join(code[s] for s in symbols(lcd['pixels']))
            if decoded != lcd['selection'] or decoded != lcd['decoded'] or int(decoded) != lcd['value']:
                raise AssertionError('independent pixel/selection readback mismatch')
            frame = item['frame']
            frames[(context['layout'], frame['revision'])] = frame
            observations += 1
        elif op == 'dispatch':
            frame = frames[(context['layout'], item['source_frame_revision'])]
            age = item['dispatch_started_ns']-frame['observed_ns']
            if not 0 <= age <= protocol['max_age_ns']:
                raise AssertionError('dispatch began outside frozen freshness bound')
            if item['explicit_suppression'] == item['dispatched']:
                raise AssertionError('invalid dispatch receipt')
            dispatches.append((key, item))
        elif op == 'trial_result':
            if key in trace_results:
                raise AssertionError('duplicate trial')
            trace_results[key] = item['result']
    if len(trace_results) != 36 or len(result['cases']) != 36:
        raise AssertionError('incomplete declared 36 trial matrix')
    expected_digit = {c['id']:int(c['digit']) for c in protocol['cases']}
    totals = {a:dict(trials=0, completions=0, proposals=0, delivered_task_clicks=0,
              suppressed_dispatches=0, total_left_clicks=0, native_forward_calls=0) for a in protocol['arms']}
    by_key = {}
    for row in result['cases']:
        key = (row['layout'], row['case'], row['arm'])
        # Layout is appended after the immutable trace record; all other fields match.
        if {k:v for k,v in row.items() if k!='layout'} != trace_results[key]:
            raise AssertionError('summary differs from raw trial record')
        case, parent = row['case'], row['arm']=='parent_native'
        success = case in ('clean','ambiguous_then_unique','stale_then_fresh') or case=='drop_once' and not parent
        attempts = 2 if case in ('drop_once','drop_always') and not parent else 1
        delivered = int(success)
        suppressed = attempts if case=='drop_always' else int(case=='drop_once')
        if (row['completed']!=success or row['proposals']!=attempts or row['delivered_task_clicks']!=delivered
                or row['suppressed_dispatches']!=suppressed or row['actual_final_lcd']['value']!=(expected_digit[case] if success else 0)
                or row['reset']['value']!=0 or row['pending']!=(case=='expired_proposal')
                or row['failed']!=(not success and case!='expired_proposal')
                or row['expired_revalidation_rejected']!=(case=='expired_proposal')):
            raise AssertionError(('unexpected finite task behavior',key))
        if row['withheld_conditions'] != ([case] if case in ('ambiguous_then_unique','stale_then_fresh') else []):
            raise AssertionError('missing initial abstention')
        if row['native_forward_calls'] != row['expected_native_forward_calls']:
            raise AssertionError('native execution ledger mismatch')
        if row['arm']!='direct_recovery' and row['native_forward_calls']<=0:
            raise AssertionError('native arm never called native code')
        if row['total_left_clicks'] != row['reset_clicks']+row['selection_clicks']+row['delivered_task_clicks']:
            raise AssertionError('click count mismatch')
        own = [d for k,d in dispatches if k==key]
        if len(own)!=row['dispatch_attempts'] or sum(d['dispatched'] for d in own)!=delivered:
            raise AssertionError('actual dispatch trace mismatch')
        by_key[key] = row
        total = totals[row['arm']];total['trials']+=1;total['completions']+=int(success)
        for field in ('proposals','delivered_task_clicks','suppressed_dispatches','total_left_clicks','native_forward_calls'):
            total[field]+=row[field]
    fields = ('completed','failed','pending','proposals','delivered_task_clicks','suppressed_dispatches','expired_revalidation_rejected','withheld_conditions')
    for layout in ('default','large'):
        for case in expected_digit:
            child=by_key[layout,case,'child_native'];direct=by_key[layout,case,'direct_recovery']
            if any(child[f]!=direct[f] for f in fields):
                raise AssertionError('strong direct comparison differs on declared outcome/effort projection')
    summary = dict(status='passed',scope=result['claimed_scope'],trials=36,finite_contract_checks_passed=36,
                   actual_observations_independently_decoded=observations,totals=totals,
                   calibration_and_layout_costs=result['layout_costs'],elapsed_seconds=result['elapsed_seconds'],
                   full_trace_sha256=result['trace_sha256'],automatic_reruns=0,
                   limits=['single installed calculator and six declared conditions at two sizes',
                           'ambiguity is an explicit semantic-observation fault over actual widgets',
                           'expired-proposal probe ends with intact pending owner; it is not abort recovery',
                           'HIA runs integer lifecycle; host runs selection, geometry, glyph reading and I/O',
                           'direct recovery matches child finite behavior; no native quality superiority claim'])
    (directory/'SUMMARY.json').write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n')
    return summary


if __name__=='__main__':
    print(json.dumps(grade(sys.argv[1]),sort_keys=True))
