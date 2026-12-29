"""Count prepared statements, never elapsed time. Disposable SQLite files; no Rust or networking."""
from ctypes import byref, c_int
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
OLD = HERE/'probe.py'
KEYS = ('row','counts','insert','update','clock')
BINDS = (2,4,7,7,4)
RUN, REPREPARE = 6, 5


def need(value, why):
    if not value:
        raise ValueError(why)


def use_earlier_probe():
    need(sha256(OLD.read_bytes()).hexdigest() == '169bc0aa4ed2832286124cff3e7d989f4f794dc2115d54b987ee3d40ce47852c',
         'pinned SQLite harness')
    spec = importlib.util.spec_from_file_location('frozen154', OLD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    need(module.sql((HERE/'formatted.rs').read_text()) == module.Q, 'same SQL programs')
    return module


def treatment(path, cache, prime):
    previous = use_earlier_probe()
    readonly = previous.api('stmt_readonly', c_int, previous.ptr)
    q = previous.Q
    if cache:
        previous.CACHED |= {q[k] for k in KEYS}
    events = []
    cold = []
    executions = []

    class Tracked(previous.Database):
        def warm(self):
            was = previous.changed(self.db)
            need(self.txn() == previous.READ, 'validated opening snapshot')
            for k, argc in zip(KEYS,BINDS,strict=True):
                sql = q[k]
                need(sql not in self.plans, 'cold cache')
                st, tail = previous.ptr(), previous.cstring()
                self.ok(previous.prepare(self.db,sql.encode(),-1,previous.PERSISTENT,byref(st),byref(tail)))
                need(previous.bind_count(st) == argc and
                     bool(readonly(st)) == (k in ('row','counts')) and
                     not tail.value and previous.status(st,RUN,0) == 0, 'no bound execution')
                self.plans[sql] = st
            need(self.txn() == previous.READ and was == previous.changed(self.db), 'no warm-up write')
            cold.append(dict(prepared=len(KEYS),steps=0,changes=0,read_snapshot=True))

        def focus(self, name):
            self.phase = name
            super().focus(name)
            if name.startswith('publication_'):
                self.counter = dict(phase=name,cold_plan_misses=0,reuses=0,executions=0,programs=[])
                events.append(self.counter)

        def run(self, query, *args):
            if prime and self.phase == 'open_checks' and query == 'COMMIT':
                self.warm()
            if self.phase.startswith('publication_'):
                executions.append((self.phase,query,args))
                labels = [k for k in KEYS if q[k] == query]
                if labels:
                    hit = query in self.plans
                    self.counter['reuses' if hit else 'cold_plan_misses'] += 1
                    self.counter['executions'] += 1
                    self.counter['programs'].append(labels[0])
                    if hit:
                        stmt = self.plans[query]
                        before = previous.status(stmt,RUN,0)
                    result = super().run(query,*args)
                    if hit:
                        need(previous.status(stmt,RUN,0) == before + 1, 'reused statement ran once')
                    return result
            return super().run(query,*args)

    previous.Database = Tracked
    result = previous.arm(path, True, True)
    need(sum(c['auto_reprepare'] for n in ('fresh','reopen','final') for c in result[n].values()) == 0,
         'unexpected SQLite automatic reprepare')
    phases = ['publication_1','publication_2','publication_3']
    need([e['phase'] for e in events] == phases, 'three calls')
    expected = [['row','counts','insert','clock','row','row']]*2 + [['row','update','clock','row','row']]
    need([e['programs'] for e in events] == expected, 'publication order')
    return dict(open_calls=3,prepares_at_open=cold,publication_notes=events,
                tracked_plan_compiles=len(cold)*len(KEYS)+sum(e['cold_plan_misses'] for e in events),
                total_steps_in_tracked_set=sum(e['executions'] for e in events),auto_reprepare=0,
                final_sha256=result['file_sha256'],final_bytes=result['file_bytes'],
                sqlite=previous.version().decode()), executions


def compare():
    with TemporaryDirectory(dir=HERE) as tmp:
        baseline, a = treatment(Path(tmp)/'prior',False,False)
        lazy, b = treatment(Path(tmp)/'lazy',True,False)
        eager, c = treatment(Path(tmp)/'warm',True,True)
        need(a == b == c, 'publication SQL, order and all parameter values')
        need((Path(tmp)/'prior').read_bytes() == (Path(tmp)/'lazy').read_bytes() ==
             (Path(tmp)/'warm').read_bytes(), 'file bytes after close')
    need([[e['cold_plan_misses'] for e in v['publication_notes']] for v in (baseline,lazy,eager)]
         == [[4,3,3],[4,0,3],[0,0,0]], 'observed plan counts')
    return dict(scope='SQLite preparation counts, synthetic fixed-length fields. No Rust, signatures, TCP or durations.',
                unchanged_publication_sql_calls=len(a), tracked=list(KEYS), prior=baseline,
                cache_only=lazy, early_prepare=eager, equality='publication SQL, args, order and final bytes')


if __name__ == '__main__':
    print(json.dumps(compare(),indent=2,sort_keys=True))
