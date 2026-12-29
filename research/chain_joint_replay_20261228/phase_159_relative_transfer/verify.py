"""Offline G17A protocol replay. Never executes the numeric model or remote commands."""
import argparse
from base64 import b64decode
from collections import Counter

import json
from pathlib import Path
import re
import sqlite3
import struct
import sys
from tempfile import TemporaryDirectory
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from sources import check, metadata, unbundle, project, FLAT, HOSTS, NAMES, ROLES, H
from receiver import Pins, Receiver, NotReady, TOP1, RESTORE

PROVENANCE = '7fa2fbfe6a6b246ac931c05f0301fdcefb2184bedbd34bd4b70e280167341b57'
FROZEN_OUTPUT = '2790ec36a9a84da4144b0c6c47b96a90f4507ee38fdd6fd872f56f11f880b3c2'
CLOUD = '1db506fd53cda0e29a90e3f78f4965bb89195662ea218650b972d29f07dbff56'
DIGEST = r'[0-9a-f]{64}'
UTC = r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ'
SIZE = dict(manifest=108, body=1093, offset=514)
COMPACT = dict(sort_keys=True, separators=(',', ':'))


def inputs(stage96=None):
    evidence = (HERE/'provenance.json').read_bytes()
    check(H(evidence) == PROVENANCE, 'frozen provenance')
    prov = json.loads(evidence)
    raw = unbundle((HERE/'receipts.zb64').read_bytes())
    if stage96 is not None:
        check((prov, raw) == project(stage96), 'stage96 evidence')
    files = {p: (HERE/name).read_bytes() for p, name in FLAT.items()}
    files.update(raw)
    check({k: metadata(v) for k, v in files.items()} == prov['roots'], 'exact originals')
    for row in files['offset156/SHA256SUMS'].decode().splitlines():
        digest, name = row.split('  ')
        check(H(files['offset156/'+name]) == digest, 'original receiver artifact')
    return files, prov


def envelope(files):
    receipts = {}
    jobs = set()
    for key in NAMES:
        obj = json.loads(files['logs/' + key + '-succeeded.json'])
        jid = files['runs/' + key + '.job'].decode().strip()
        check(obj['host'] + '-' + obj['tag'] == key and jid == obj['job_id'] and jid not in jobs,
              'H job identity')
        check(obj['state'] == 'succeeded' and obj['exit'] == 0, 'H job state')
        jobs.add(jid)
        receipts[key] = obj['output'].rstrip('\n')
    return receipts


def source_arrays(files):
    # Read the fixed source literals without importing or executing its numeric routines.
    script = files['cloud/relative156.py']
    check(H(script) == CLOUD, 'frozen source')
    literals = re.findall(rb"(?m)^ *(m|raw)=zlib.decompress\(base64.b64decode\(b'([A-Za-z0-9+/=]+)'", script)
    check([k for k, _ in literals] == [b'm', b'raw'], 'two input literals')
    third, merged = [zlib.decompress(b64decode(b, validate=True)) for _, b in literals]
    x = json.loads(files['relative156/features.json'])
    check(len(x) == 271 and len(third) == 1542 and len(merged) == 72731, 'input sizes')
    check(all(len(row)==257 and row[-1]==8 and all(type(t) is int and abs(t)<=8 for t in row)
              for row in x), 'public input shape')
    check(b''.join(struct.pack('<257b', *row) for row in x) == merged[3084:], 'feature order')
    return [merged[:1542], merged[1542:3084], third], x, H(merged)


def frozen(files, prov, logs):
    script = files['relative156/execute.py']
    check(b"enumerate((['-IB'],['-IBO']))" in script and b'assert result[0]==result[1]' in script,
          'fixed run protocol')
    source, = re.findall(rb"raw=zlib.decompress\(base64.b64decode\('([A-Za-z0-9+/=]+)'", script)
    check(zlib.decompress(b64decode(source, validate=True)) == files['cloud/relative156.py'],
          'embedded source')
    plan_key = 'rog-s156relative'
    plan = prov['runner'][plan_key]['binding']
    check(plan == dict(source=CLOUD, providers=['colab', 'kaggle']), 'request binding')
    lines = logs[plan_key].splitlines()
    check(len(lines)==3 and lines[-1]=='dispatch [False, False]', 'no cloud execution')
    attempts = {}
    for line in lines[:-1]:
        hit = re.fullmatch(r'(colab|kaggle) plan False NO_READY_ACCOUNT None ('+DIGEST+') ('+UTC+')', line)
        check(hit, 'capacity observation')
        provider, digest, when = hit.groups()
        attempts[provider] = dict(status='NO_READY_ACCOUNT', reported_plan_sha256=digest, utc=when)
    check(set(attempts)==set(plan['providers']), 'both providers')
    data = files['relative156/rog.json']
    check(data == files['relative156/desktop.json'] and H(data)==FROZEN_OUTPUT and len(data)==2376,
          'identical observed payload')
    product = json.loads(data)
    models, vectors, pair_digest = source_arrays(files)
    rows = product['rows']
    check(product == dict(schema='G17A-positive-v1', input_sha256=pair_digest, training=False,
              labels=False, production=False, rows=rows, direct=1582, rank_only=1281, complete=1835,
              relative_bound=257*8*65535), 'numeric receipt')
    for i, (row, model) in enumerate(zip(rows, models, strict=True)):
        check(row['layout']==int(bool(i)) and row['matrix']==H(model)
              and row['observations']==row['equal']==271 and row['reassembled'] is True
              and 0 <= row['largest_observed'] <= product['relative_bound']
              and all(re.fullmatch(DIGEST, row[k]) for k in (*ROLES,'ordered','relative','scores','choices')),
              'reported row')
    brief = [[v[k] for k in ('equal','observations','ties','largest_observed')] for v in rows]
    check(brief == [[271,271,0,7744], [271,271,0,1073682], [271,271,0,1053674]], 'recorded observations')
    calls = {}
    for host in HOSTS:
        key = host + '-s156fixed'
        task = prov['runner'][key]
        check(task['binding']==dict(source=CLOUD) and task['payload']==metadata(script), 'fixed job')
        expected = '\n'.join(['source ' + CLOUD, 'run 0 0 '+H(data)+' 2376', '',
                              'run 1 0 '+H(data)+' 2376', '', 'result 2376 '+H(data),
                              'identity '+json.dumps(brief)+' '])
        when = logs[key].removeprefix(expected)
        check(re.fullmatch(UTC, when) and when>max(a['utc'] for a in attempts.values()), 'fixed runs')
        calls[host] = dict(flags=['-IB', '-IBO'], exits=[0,0], reported_utc=when)
    return (dict(plans=attempts, fixed=calls, source_sha256=CLOUD, common_result=metadata(data),
                matrices=[r['matrix'] for r in rows], equal=sum(r['equal'] for r in rows),
                public_rows=len(vectors), distinct_vectors=len(set(map(tuple,vectors))),
                numeric_repeats_are_additional_samples=False,
                component_order='equal, observations, ties, maximum absolute difference', reported=brief),
            rows, models, vectors)


def pieces(files, prov, logs, rows):
    seeds = {}
    frame_bytes = Counter()
    by_role = {}
    service = []
    for h, host in enumerate(HOSTS):
        key = host+'-s159seed'
        task = prov['runner'][key]
        code = f'target={h}\n'.encode() + files['relative156/seed.py']
        check(task['binding']==dict(target=h) and task['payload']==metadata(code), 'seed target')
        expected = [[i, role, row[role], SIZE[role]] for i,row in enumerate(rows)
                    for j,role in enumerate(ROLES) if (i+j)%2==h]
        check(logs[key]=='seed '+str(h)+' '+json.dumps(expected, separators=(',',':')), 'seed result')
        seeds[host] = dict(objects=len(expected), bytes=sum(r[-1] for r in expected))
    for step, role in enumerate(ROLES):
        merged = []
        for h, host in enumerate(HOSTS):
            key = host+'-s159'+role
            task = prov['runner'][key]
            batch = [[i, '47455431'+row[role]] for i,row in enumerate(rows) if (i+step)%2==h]
            arg = 'batch='+json.dumps(batch,separators=(',',':'))+'\n'
            check(task['binding']==dict(batch=batch) and
                  task['payload']==metadata(arg.encode()+files['relative156/serve.py']), 'service binding')
            hit = re.fullmatch(r'receipt (\d+) ('+UTC+r') (\[.+\])', logs[key])
            check(hit is not None, 'receipt')
            pid, when, records = hit.groups()
            response = json.loads(records)
            check(len(batch)==len(response), 'GET1 denominator')
            for (i, q), (got, query, rhex) in zip(batch, response, strict=True):
                r = bytes.fromhex(rhex)
                check(i==got and q==query and len(bytes.fromhex(q))==36, 'GET1 request')
                check(len(r)==4+SIZE[role] and int.from_bytes(r[:4],'big')==SIZE[role]
                      and H(r[4:])==rows[i][role], 'GET1 response')
                frame_bytes[host] += 36+len(r)
                merged.append(dict(index=i, kind=role, request=q, response=rhex, host=host,
                                   time=when, pid=int(pid)))
            service.append(dict(host=host, kind=role, requests=len(batch), utc=when))
        merged.sort(key=lambda d:d['index'])
        check(merged==json.loads(files['relative156/fetch'+str(step)+'.json']), 'forwarded records')
        by_role[role]=merged
    report=dict(seeds=seeds, service=service, jobs=len(service), requests=sum(x['requests'] for x in service),
                per_host_framed=dict(frame_bytes), bytes=sum(frame_bytes.values()),
                get_request_bytes=36*9, length_prefix_bytes=4*9, payload=sum(s['bytes'] for s in seeds.values()))
    check((report['jobs'], report['requests'], report['bytes']) == (6,9,5505), 'transport denominator')
    return by_role, report


def database(path):
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1', uri=True) as conn:
        check(conn.execute('PRAGMA quick_check').fetchall()==[('ok',)], 'database opened')
        objects = conn.execute('SELECT role,digest,payload FROM parts ORDER BY role,digest').fetchall()
        pointer = conn.execute('SELECT id,manifest,original,level,revision FROM current').fetchall()
    conn.close()
    return objects, pointer


# Frozen choreography, independent of schedule.py. M,B,O = one verified object, S = switch, R = read.
STEPS = {'rank': 'M0 B0 S0 R0 M1 R0 B1 S1 R1 M2 R1 B2 S2 R2 S1 R1 S2 R2',
         'restore': 'O2 R2 S2 R2 O1 R2 S1 R1 O0 R1 S0 R0 S2 R2'}


def replay(files, rows, models, vectors, frames):
    # Reconstruct every caller input, state transition, original and per-process summary.
    # Repeated classifications are checked against the observed digests, never recomputed here.
    journal = [json.loads(line) for line in files['relative156/original/journal.jsonl'].splitlines()]
    check(len(journal)==32, 'process journal count')
    plan = files['relative156/schedule.py']
    use = files['relative156/use.py']
    check(all(v in plan for v in [b"command=[sys.executable,'-IBO',str(HERE/'use.py')]",
              b'subprocess.run(command,input=arg,capture_output=True', b'log.open(\'a\')']) and
          all(v in use for v in [b'pid=os.getpid()', b'snap=db.open_current(', b'snap.top1(x)',
              b"sha(answers)==v['choices']", b"snap.original_verified==(level==RESTORE)"]), 'process evidence')
    curs = 0
    revision = 0
    prior = None
    current = None
    switches = []
    modes = Counter()
    traces = {}
    times = []
    reads = Counter()
    offsets = set()
    pins = [Pins(v['manifest'],v['matrix']) for v in rows]
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/'copy.sqlite'
        for phase, sequence in STEPS.items():
            pids = []
            total = 0
            for token in sequence.split():
                event = journal[curs]
                curs += 1
                check(event['phase']==phase and event['code']==0 and event['error']=='', 'journal exit')
                times.append(event['utc_ns'])
                action, i = token[0], int(token[1])
                role = {'M':'manifest','B':'body','O':'offset'}.get(action)
                mode = 'part' if role else ('switch' if action=='S' else 'read')
                level = TOP1 if phase=='rank' else RESTORE
                if mode=='read':
                    check(i==prior[0], 'read of active version')
                    level = prior[1]
                revision += int(mode=='switch')
                request = dict(index=i, mode=mode, level=level, revision=revision, versions=rows)
                output = json.loads(event['output'])
                pid = output['pid']
                check(type(pid) is int and pid>0, 'recorded PID')
                pids.append(pid)
                expected = dict(index=i, op=mode, level=level, pid=pid, revision=revision)
                db = Receiver(path, readonly=mode=='read')
                if role:
                    rec = frames[role][i]
                    request['frame'] = rec
                    need = db.next_part(pins[i],level)
                    check(need and need.kind==role and need.sha256==rows[i][role], 'on-demand parts')
                    check(db.accept(pins[i],role,bytes.fromhex(rec['response'])[4:]), 'committed object')
                    if role=='offset':
                        offsets.add(i)
                    nxt = db.next_part(pins[i],level)
                    target = 'body' if role=='manifest' else None
                    check((nxt.kind if nxt else None)==target, 'next object')
                    expected.update(framed=need.framed_bytes, kind=role, next_part=target)
                    total += need.framed_bytes
                else:
                    if mode=='switch':
                        request['expected'] = prior
                        current = db.select(pins[i], level, expected=current)
                        check(current.revision == revision, 'current revision')
                        prior = [i,level,revision]
                        switches.append(prior)
                    view = db.open_current(pins[i],level,revision=revision)
                    check(view.selection==current and view.layout==rows[i]['layout'], 'durable selection')
                    check(view.original_verified==(level==RESTORE),'exact access level')
                    if level==RESTORE:
                        check(view.original()==models[i], 'original bytes')
                        expected['matrix']=H(models[i])
                    else:
                        try:
                            view.original()
                        except NotReady:
                            pass
                        else:
                            raise ValueError('unverified original')
                    if mode=='read':
                        reads[level] += 1
                        request['features']=vectors
                        extra = db.next_part(pins[i],RESTORE)
                        wanted = None if i in offsets else ['offset',rows[i]['offset'],514]
                        check((list(extra) if extra else None)==wanted, 'verified outstanding offset')
                        expected.update(choices=rows[i]['choices'], next=wanted)
                modes[mode] += 1
                check(H(json.dumps(request, **COMPACT).encode())==event['request_sha256'], 'caller input')
                check(json.dumps(expected,sort_keys=True)+'\n'==event['output'], 'complete child output')
            traces[phase] = dict(launched=len(pids), numbers=pids, bytes=total)
        frozen = Path(tmp)/'recorded.sqlite'
        frozen.write_bytes(files['relative156/original/current.sqlite'])
        actual = database(frozen)
        check(actual==database(path) and len(actual[0])==9 and
              actual[1]==[(1, rows[2]['manifest'],rows[2]['matrix'],RESTORE,9)], 'database state')
        view = Receiver(frozen,readonly=True).open_current(pins[2], RESTORE, revision=9)
        check(view.original()==models[2], 'original final read')
    first = set(traces['rank']['numbers'])
    second = set(traces['restore']['numbers'])
    check((len(first),len(second),len(first & second))==(18,14,14), 'PID reuse')
    check((traces['rank']['bytes'],traces['restore']['bytes'])==(3843,1662), 'part counts')
    check(modes==dict(part=9, switch=9, read=14) and reads==dict(TOP1=8,RESTORE=6), 'operation denominator')
    check(all(a<b for a,b in zip(times,times[1:])), 'journal ordering')
    return dict(launches=curs, flags='-IBO', distinct_pid_numbers=len(first|second),
                repeated_pid_numbers=len(first & second), by_phase=traces, transitions=switches,
                operations=dict(modes), explicit_reads=dict(reads), exits_0=curs,
                sqlite_original=metadata(files['relative156/original/current.sqlite']),
                parts_in_store=len(actual[0]), final_version=2, final_revision=9,
                database_matches='exact part keys and bytes, plus all pointer columns')


def audit(files, prov):
    logs = envelope(files)
    numerics, rows, matrices, vectors = frozen(files, prov, logs)
    frames, transport = pieces(files, prov, logs, rows)
    state = replay(files, rows, matrices, vectors, frames)
    return dict(host_jobs=len(logs), numeric_receipts=numerics, forwarding=transport, receiver=state,
                audit_executes_model=False, new_samples=0, independently_operated=False,
                application_framing_only=True, external_authorization=False)


def extract(folder, files):
    folder.mkdir(mode=0o700)
    for path,data in files.items():
        item = folder/path
        item.parent.mkdir(parents=True,exist_ok=True)
        with item.open('xb') as stream:
            stream.write(data)
    print('Wrote',len(files),'original artifacts to the new directory')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--stage96',type=Path)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--extract',type=Path)
    args = parser.parse_args()
    files, prov = inputs(args.stage96)
    answer = json.dumps(audit(files,prov), sort_keys=True,indent=2)+'\n'
    if args.check:
        check((HERE/'verified.json').read_text()==answer, 'summary consistency')
        print('OK G17A receipts, forwarder, 32 calls and restored bytes')
    else:
        print(answer,end='')
    if args.extract:
        extract(args.extract,files)


if __name__ == '__main__':
    main()
