"""Read-only independent reconstruction. Does not import the Ledger reducer."""
from fractions import Fraction as F
import hashlib
import json
import sqlite3


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def sha(x):
    return hashlib.sha256(encode(x)).hexdigest()


def verify(path, witness, v2):
    db = sqlite3.connect(path.as_uri()+'?mode=ro', uri=True)
    configuration = json.loads(db.execute('SELECT body FROM config').fetchone()[0])
    root = sha(configuration)
    episodes, attempts, tickets, launched = {}, {}, {}, set()
    preparations, vectors, results, closed = {}, {}, {}, {}
    count = 0
    i = 0
    def live(key, token):
        assert token in tickets and token in launched and tickets[token]['cost'] is None
        b = tickets[token]['body']
        assert b['attempt'] == key and b['phase'] == 'predecision' and b['episode'] not in closed
    for i, (n, raw, expected) in enumerate(db.execute('SELECT n,body,hash FROM events ORDER BY n'), 1):
        assert n == i
        x = json.loads(raw)
        assert encode(x).decode() == raw
        root = sha([root, n, x])
        assert root == expected
        op, b = x['op'], x['body']
        if op == 'episode':
            assert b['key'] not in episodes
            assert not any(q['member'] == b['member'] for q in episodes.values())
            episodes[b['key']] = b
        elif op == 'reserve':
            assert b['key'] not in attempts and b['episode'] in episodes and b['episode'] not in closed
            count += 1
            assert count <= 4096
            attempts[b['key']] = dict(body=b, index=count)
        elif op == 'start':
            assert b['token'] not in tickets and b['episode'] in episodes and b['episode'] not in closed
            if b['attempt'] is not None:
                assert attempts[b['attempt']]['body']['episode'] == b['episode']
                assert b['phase'] == 'predecision'
            else:
                assert b['phase'] == 'external-predecision'
            assert b['phase'] in ('predecision', 'external-predecision')
            assert b['cap'] is None or F(b['cap']) >= 0
            tickets[b['token']] = dict(body=b, cost=None)
        elif op == 'launch':
            t = b['token']
            assert t in tickets and t not in launched and tickets[t]['cost'] is None
            assert tickets[t]['body']['episode'] not in closed
            assert tickets[t]['body']['attempt'] is not None
            assert tickets[t]['body']['phase'] == 'predecision'
            launched.add(t)
        elif op == 'finish':
            t = tickets[b['token']]
            assert t['cost'] is None and t['body']['episode'] not in closed
            lo, hi = map(F, b['cost'])
            assert 0 <= lo <= hi
            t['cost'] = b['cost']
        elif op == 'prepared':
            assert b['key'] in attempts and b['key'] not in preparations and b['key'] not in results
            assert attempts[b['key']]['body']['episode'] not in closed
            live(b['key'], b['token'])
            a = attempts[b['key']]['body']['input']
            sealed, metadata = witness.prepare(a['trusted'], a['claim'])
            assert metadata == b['value']
            preparations[b['key']] = sealed, metadata
        elif op == 'challenge':
            a = b['key']
            assert a in preparations and a not in vectors and a not in results
            assert attempts[a]['body']['episode'] not in closed
            live(a, b['token'])
            assert preparations[a][1]['commitment_sha256'] == b['commitment']
            j = attempts[a]['index']
            risk = F(1, 2**100*j*(j+1))
            r = 2
            while risk*(2**61-1)**r < 1:
                r += 2
            assert len(b['vectors']) == r
            width = attempts[a]['body']['input']['trusted']['binding']['shape'][1]
            assert all(type(v) is list and len(v) == width and
                       all(type(q) is int and 0 <= q < 2**61-1 for q in v) for v in b['vectors'])
            vectors[a] = b['vectors']
        elif op == 'resolved':
            a, r = b['key'], b['value']
            assert a in attempts and a not in results and attempts[a]['body']['episode'] not in closed
            if r['stage'] != 'cancelled':
                live(a, b['token'])
            else:
                assert b['token'] is None
            if r['stage'] == 'checked':
                sealed, metadata = preparations[a]
                checks = [witness.check_sealed(sealed, metadata['commitment_sha256'], vectors[a][k:k+2])
                          for k in range(0, len(vectors[a]), 2)]
                assert r == dict(stage='checked', passed=all(z['passed'] for z in checks), checks=checks)
            elif r['stage'] == 'precheck':
                assert a not in preparations and a not in vectors
                q = attempts[a]['body']['input']
                try:
                    witness.prepare(q['trusted'], q['claim'])
                except ValueError as error:
                    assert r == dict(stage='precheck', passed=False, reason=str(error))
                else:
                    raise AssertionError('precheck actually passes')
            else:
                assert r == dict(stage='cancelled', passed=False)
            results[a] = r
        elif op == 'close':
            e, value = b['key'], b['value']
            assert e in episodes and e not in closed
            terminal = value['terminal']
            assert terminal['context'] == episodes[e]['context']
            selected = terminal['selected']
            if selected is not None:
                assert attempts[selected]['body']['episode'] == e and results[selected]['passed']
            lower, upper, pending = F(0), F(0), []
            for token, ticket in tickets.items():
                q = ticket['body']
                if q['episode'] != e:
                    continue
                cap = None if q['cap'] is None else F(q['cap'])
                if ticket['cost'] is None:
                    assert cap is not None
                    lo, hi = F(0), cap
                    pending.append(token)
                else:
                    lo, hi = map(F, ticket['cost'])
                    assert cap is None or hi <= cap
                lower, upper = lower+lo, upper+hi
            assert value['unknown_execution_costs'] == pending and value['attempt_cost'] == list(map(str, (lower, upper)))
            cc = (lower+F(terminal['followup_cost'][0]), upper+F(terminal['followup_cost'][1]))
            row = v2.Measurement(episodes[e]['member'], *(v2.Interval(*map(F, terminal[k]))
                                for k in ('parent_loss', 'candidate_loss', 'parent_cost')), v2.Interval(*cc))
            rho = v2.unpair(episodes[e]['terms']['cost_weight'])
            validated_bounds = row.bounds(v2.unpair(episodes[e]['terms']['cost_cap']), rho)
            lp, up = map(F, terminal['parent_loss'])
            lc, uc = map(F, terminal['candidate_loss'])
            cp, dp = map(F, terminal['parent_cost'])
            assert value['measurement'] == row.wire()
            assert value['lower'] == str(lp-uc+rho*(cp-cc[1]))
            assert value['upper'] == str(up-lc+rho*(dp-cc[0]))
            assert tuple(map(str, validated_bounds)) == (value['lower'], value['upper'])
            assert all(value[k] is False for k in ('owner_currentness_verified', 'complete_cost_authenticity_verified',
                                                   'useful_work_authorized', 'adoption_authorized', 'settlement_authorized'))
            closed[e] = value
        else:
            raise AssertionError(op)
    db.close()
    semantic = dict(episodes={k: dict(body=b, closed=closed.get(k)) for k, b in episodes.items()},
                    attempts={k: dict(body=q['body'], index=q['index'],
                                      prepared=preparations[k][1] if k in preparations else None,
                                      challenges=vectors.get(k), result=results.get(k)) for k, q in attempts.items()},
                    tickets={k: dict(body=q['body'], cost=q['cost'], launched=k in launched) for k, q in tickets.items()})
    return dict(head=root, events=i, attempts=len(attempts), executions=len(tickets),
                launches=len(launched), challenges=len(vectors), closed=len(closed),
                unresolved_costs=sum(t['cost'] is None for t in tickets.values()), semantic_sha256=sha(semantic))
