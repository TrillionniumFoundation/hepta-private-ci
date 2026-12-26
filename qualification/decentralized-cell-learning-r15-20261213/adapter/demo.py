"""Real local RPCs and deterministic process interleavings, with no external actions."""
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import subprocess
import socket
import sqlite3
import sys
from tempfile import TemporaryDirectory

from protocol import call, checksum, Blocked, HERE, R13, R14, SOURCES
from node import np, stats, fit, digest


class Peers:
    def __init__(self, root):
        self.root, self.ps = Path(root), {}
        self.pool = ThreadPoolExecutor(max_workers=6)
        self.nodes = ['p0','p1','p2','p3','r0','r1']
        self.controls = {name: socket.socketpair() for name in self.nodes}
        self.links = {(r,p): socket.socketpair() for r in self.nodes[4:] for p in self.nodes[:4]}

    def boot(self, name, new=False):
        assert name not in self.ps
        inputs = [self.controls[name][1].fileno()] + [b.fileno() for (r,x),(a,b) in self.links.items() if x == name]
        outputs = [a.fileno() for (r,x),(a,b) in self.links.items() if r == name]
        p = subprocess.Popen([sys.executable, '-B', str(HERE/'protocol.py'), str(self.root), name,
                              'new' if new else 'resume', json.dumps([inputs, outputs])],
                             pass_fds=inputs+outputs, stdout=subprocess.PIPE, text=True)
        self.ps[name] = p
        assert p.stdout.readline().strip() == 'ready'

    def stop(self, name, crash=False):
        p = self.ps.pop(name)
        if crash:
            p.kill()
        else:
            self.ask(name, 'stop')
        assert p.wait(timeout=10) == (-9 if crash else 0)
        p.stdout.close()

    def ask(self, name, op, *args):
        return call(self.controls[name][0], op, *args)

    def parallel(self, requests):
        jobs = [self.pool.submit(self.ask, *r) for r in requests]
        return [j.result() for j in jobs]

    def owners(self, command, *args):
        return self.parallel([(f'p{i}',command,*args) for i in SOURCES])

    def blocked(self, reason, *request):
        try:
            self.ask(*request)
        except Blocked as err:
            if reason:
                assert reason in str(err), (reason, err)
            return
        raise AssertionError(request[:2])

    def close(self):
        self.pool.shutdown(wait=True)
        for name in list(self.ps):
            if self.ps[name].poll() is None:
                self.stop(name)
        for a,b in [*self.controls.values(), *self.links.values()]:
            a.close()
            b.close()


def load():
    data = R13/'wsp/cases.npz'
    assert checksum(data.read_bytes())=='118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9'
    with np.load(data, allow_pickle=False) as f:
        bits = (f['X'].astype('i8')@(1<<np.arange(61))).tolist()
        y, owner, s, *_ = f['Z'].T.astype('i8').tolist()
    labels = R14/'shadow/terminal.csv'
    assert checksum(labels.read_bytes())=='364219cdeee9d109cc8004354c172f3907094480a5aaab6c07133a8a8fb544e8'
    episodes = [tuple(map(int,r)) for r in csv.reader(labels.read_text().splitlines())]
    first = {b:j for j,(_,b,r,t) in enumerate(episodes)}
    samples = [[] for _ in SOURCES]
    terminal = [[] for _ in SOURCES]
    for i,u in enumerate(owner):
        samples[s[i]].append([u,0,i,bits[i],y[i],first.get(i)])
    for end,b,r,t in episodes:
        terminal[s[b]].append([owner[b],0,b,r,t])
    return owner, bits, y, samples, terminal


def run(p):
    owner, bits, y, obs, labels = load()
    u = owner[0]
    retained = [i for i in range(len(y)) if owner[i] != u]
    probes = [bits[i] for i in retained[:512]]
    ref = json.loads((R14/'shadow/result.json').read_text())
    results = {}
    for name in ('p0','p1','p2','p3','r0','r1'):
        p.boot(name, True)
    setup = p.parallel([(f'p{i}', 'init', sorted({a[0] for a in obs[i]}), obs[i], labels[i])
                        for i in SOURCES])
    assert np.sum(setup, axis=0).tolist() == [15607,2624]
    result, second = p.parallel([(f'r{i}', 'read', f'{i}/init', probes, False) for i in range(2)])
    assert result == second and result['model'] == ref['installed']
    assert result['terminals'] == ref['by_source_success_turns']
    results['installed'] = result['model']
    results['cold_reader_bytes'] = [p.ask(f'r{i}', 'meter') for i in range(2)]

    # Cross-over assignment. Each reader runs both options with equal-length request ids.
    costs = {True: [], False: []}
    for j in range(16):
        forced = [bool(j%2), not j%2]
        answers = p.parallel([(f'r{i}', 'read', f'{i}/round{j:02d}', probes, forced[i]) for i in range(2)])
        assert answers == [result,result]
        for i in range(2):
            costs[forced[i]].append(p.ask(f'r{i}','meter'))
    results['forced_16'] = np.sum(costs[True], axis=0).tolist()
    results['cached_16'] = np.sum(costs[False], axis=0).tolist()

    # The second observation is already complete, but simulated sink use is delayed.
    unsafe = p.ask('r1', 'peek', probes)
    assert unsafe == [result['model'],result['actions']]
    p.parallel([(f'r{i}', 'arm', f'{i}/held', probes, False) for i in range(2)])
    consumed = p.ask('r1','consume','1/held',True)
    assert consumed == result
    p.stop('r1', crash=True)
    first_cut = p.owners('retire',u,0,'provider')
    assert all(z[1:] == [2,False] for z in first_cut)
    assert first_cut == p.owners('retire',u,0,'provider')
    # Loss of one source does not erase its unsettled permits.
    p.stop('p0', crash=True)
    p.boot('p0')
    assert first_cut == p.owners('status',u,0)
    p.blocked('outstanding readers','p0','grant',u,1,'user')
    p.blocked('snapshot moved','p0','validate','0/held',result['revisions'][0])
    p.boot('r1')
    assert p.ask('r1','count','1/held') == 1
    p.blocked('not armed','r1','consume','1/held',False)
    # Fresh readers progress before the two earlier readers have drained.
    p.ask('r1','meter')
    after = p.ask('r1','read','1/after',probes,False)
    results['post_cut_bytes'] = p.ask('r1','meter')
    assert after['model'] == digest(fit(stats([(bits[i], y[i]) for i in retained[::-1]])))
    assert after['model']==ref['after_revoke'] and after['terminals']==ref['after_by_source']
    assert after['count']==len(retained)
    # A previously armed reader can still commit before the external acknowledgment.
    assert p.ask('r0','consume','0/held',False) == result
    assert all(z[1:] == [1,False] for z in p.owners('status',u,0))
    assert p.ask('r1','settle','1/held') == ['consumed',[]]
    assert p.ask('r1','settle','1/held') == ['consumed',[]]
    assert all(z[1:] == [0,True] for z in p.owners('status',u,0))
    # Isolated, deliberately unsafe sink accepts a queued, twice-validated result.
    sink = sqlite3.connect(p.root/'negative.db')
    try:
        with sink:
            sink.execute('CREATE TABLE negative(model, actions)')
            sink.execute('INSERT INTO negative VALUES (?, ?)', (unsafe[0],bytes(unsafe[1])))
        head, action_blob = sink.execute('SELECT * FROM negative').fetchone()
        assert head != after['model'] and len(action_blob)==len(probes)
    finally:
        sink.close()
    wrong = sum(x!=z for x,z in zip(action_blob,after['actions']))
    assert wrong==ref['changed_in_512'] and wrong>0 and unsafe[0]!=after['model']
    results.update(after_cut=after['model'], pending_per_home=[2,1,0],
                   delayed_old_differences=wrong, kept_inputs=len(probes),
                   removed_actions=len(y)-len(retained),
                   removed_rewards=sum(a[0]-b[0] for a,b in zip(result['terminals'],after['terminals'])))
    for i in range(2):
        p.blocked('not armed', f'r{i}', 'consume', f'{i}/held',False)
        assert p.ask(f'r{i}', 'count', f'{i}/held') == 1
        assert p.ask(f'r{i}', 'read',f'{i}/new', probes,False)==after
        p.blocked('consumed or repeated','r'+str(i),'read',f'{i}/held',probes,False)
    for i in SOURCES:
        p.blocked('old or settled',f'p{i}','reserve','0/held',None)
        p.blocked('conflicting outcome', f'p{i}', 'settle','1/held','aborted')

    # No default membership shrink. Even a populated local cache cannot authorize.
    for k in SOURCES:
        home = f'p{k}'
        rid = f'0/isolated{k}'
        p.stop(home)
        p.blocked('timed out','r0','read',rid,probes,False)
        assert p.ask('r0','count',rid) == 0
        p.boot(home)
        assert p.ask('r0','settle',rid) == ['aborted',[]]
        for i in SOURCES:
            p.blocked('old or settled',f'p{i}','reserve',rid,None)
        assert p.ask('r0','read',f'0/healed{k}',probes,False) == after
    results['isolated_owners_blocked'] = 4

    # New epoch with both decisions. Authorized replay of the *same public simulation*
    # deliberately creates a model with identical weights but a different frontier.
    for i in SOURCES:
        home = f'p{i}'
        old = [r for r in obs[i] if r[0]==u]
        fresh = [[u,1,*r[2:]] for r in old]
        terminal = [[u,1,*r[2:]] for r in labels[i] if r[0]==u]
        p.blocked('retired generation',home,'grant',u,0,'user')
        p.ask(home,'grant',u,1,'user')
        p.blocked('both grants required',home,'observe',fresh)
        p.ask(home,'grant',u,1,'provider')
        p.blocked('both grants required',home,'observe',old)
        assert p.ask(home,'observe',fresh)==len(fresh)
        assert p.ask(home,'observe',fresh)==0
        assert p.ask(home,'feedback',terminal)==len(terminal)
        assert p.ask(home,'feedback',terminal)==0
    rejoined = p.ask('r0','read','0/rejoined',probes,False)
    assert rejoined['frontier']!=result['frontier'] and rejoined['revisions']!=result['revisions']
    assert all(rejoined[k] == result[k] for k in ('model','count','actions','terminals'))
    results['rejoin_revisions'] = [result['revisions'],rejoined['revisions']]

    # Crash before the local commit. Restart aborts any nonterminal durable intent.
    p.ask('r0','arm','0/crash',probes,False)
    p.stop('r0', crash=True)
    later = p.owners('retire',u,1,'user')
    assert all(z[1:] == [1,False] for z in later)
    live = p.ask('r1','read','1/current',probes,False)
    assert live['model']==after['model'] and live['actions']==after['actions']
    p.boot('r0')
    assert p.ask('r0','settle','0/crash') == ['aborted',[]]
    p.blocked('not armed','r0','consume','0/crash',False)
    assert p.ask('r0','count','0/crash')==0
    assert all(z[1:] == [0,True] for z in p.owners('status',u,1))
    results.update(crash_before_commit_uses=0,crash_after_commit_uses=1,
                   readers=2,origins=4,identical_head_distinct_frontier=True)
    return results


def main():
    with TemporaryDirectory() as root:
        peers=Peers(root)
        try:
            value=run(peers)
        finally:
            peers.close()
    print(json.dumps(value, indent=2, sort_keys=True))


if __name__=='__main__':
    main()
