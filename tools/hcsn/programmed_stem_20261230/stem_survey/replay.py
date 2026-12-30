"""Local replay of data-independent certificate verification, plus optional source replay."""
import tempfile,subprocess
from task import *
from verify import run
from readout import Survey
from eliminate import direct

def extra():
    archived=json.loads(Path('DECISIONS.json').read_bytes())['years']
    extra=json.loads(Path('EXTRA.json').read_bytes())
    num=0
    for year,t in archived.items():
        entry=extra[year]
        base=t['arms']['degree3']
        d=direct(t['n'],dict(zip(base['queries'],base['values'])))
        assert d==entry['exact'] and d['rank']==d['allowed']
        reader=Survey(int(year))
        assert all(reader.run(q)['answer']==a for q,a in zip(HOLD,d['predictions']))
        for arm in ('one_unknown','missing'):
            row=t['arms'][arm]
            count=0
            for q,(lo,hi) in zip(HOLD,row['limits']):
                if lo==hi:continue
                for expected,mass in zip((lo,hi),entry[arm]['pairs'][str(q)]):
                    assert mass is not None
                    h=np.zeros(M,dtype=np.int64)
                    for z,n in mass.items():h[int(z)]=n
                    assert h.min()>=0 and h.sum()==t['n']
                    assert INC[q]@h==expected and abs(INC[row['queries']]@h-row['values']).sum()<=row['eta']
                    num+=1
                count+=1
            assert count==entry[arm]['both']==entry[arm]['uncertain']
    print('exact independent ambiguity histograms',num)
    agent=Survey(2009,'degree2')
    old=agent._w.tobytes()
    row=archived['2009']['arms']['degree3']
    q=7
    v=row['values'][row['queries'].index(q)]
    ticket=agent.observe(q,v)
    try:agent.observe(q,v)
    except ValueError:pass
    else:raise AssertionError('duplicate')
    agent.undo(ticket)
    assert agent._w.tobytes()==old
    print('one live update, duplicate rejection and rollback OK')
def replay_source(path):
    exe=[sys.executable,'-B']
    with tempfile.TemporaryDirectory() as temp:
        work=Path(temp)
        for file in ('LOCK.json',):
            (work/file).write_bytes((HERE/file).read_bytes())
        def py(name,*args):
            subprocess.run(exe+[str(HERE/name)]+list(args),cwd=work,check=True)
        py('source.py','probes',str(path))
        assert (work/'PROBES.json').read_bytes()==Path('PROBES.json').read_bytes()
        py('predict.py')
        py('verify.py')
        py('source.py','release',str(path))
        assert (work/'TARGETS.json').read_bytes()==Path('TARGETS.json').read_bytes()
        py('score.py')
        py('verify.py','--targets')
        results=json.loads((work/'RESULTS.json').read_bytes())
        for y,entry in results['epochs'].items():
            last=entry['phases'][entry['final']]
            assert last['certified']==last['metrics']['physical'][0]==57 and last['certified_wrong']==0
        print('sealed native reproduction byte match:', (work/'DECISIONS.json').read_bytes()==Path('DECISIONS.json').read_bytes())
if __name__=='__main__':
    run(True)
    extra()
    if len(sys.argv)>1:replay_source(Path(sys.argv[1]).resolve())
