"""Purely local synthetic fixtures. No X server, client or external process."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import desktop as d

CASES=[['3','+','4','7'],['9876','-','876','9000'],['1111','*','9','9999'],
       ['8128','/','64','127'],['0','+','0','0'],['9999','-','9999','0'],
       ['0','*','9999','0'],['0','/','9999','0']]
ANSWERS=['7','9000','9999','127','0','0','0','0']
FORMULAS=['=3+4','=9876-876','=1111*9','=8128/64','=0+0','=9999-9999','=0*9999','=0/9999']


def trial():
    malformed=[None,[],CASES*9,[None],[[1,'+','2','3']],[['1','+','2']],
               [['','+','1','1']],[['01','+','2','3']],[['-1','+','2','1']],
               [['１２','+','2','14']],[['1',';','2','3']],[['1','+','2\n','3']],
               [['1','+','2','3;']],[['1','/','0','0']],[['1','/','2','0']],
               [['1','-','9','0']],[['9999','+','1','1']],[['200','*','120','1']]]
    with patch.object(d.shutil,'which',side_effect=AssertionError('must fail before program lookup')):
        for bad in malformed:
            report=d.run(bad)
            assert report['stage']=='validate' and not report['ok']
    assert d._single(b'123\n')=='123' and d._single(b'0')=='0'
    for raw in (b'=1+2',b'1.0000',b'-1',b'1\n2',b'12,345',b'0001',b'10000',b''):
        assert d._single(raw) is None
    assert d._lines(b'1\r\n0\r\n')==['1','0']
    assert d._lines(b'1\n2\n\n')==d._lines(b'1x')==[]
    paths=[]
    @contextmanager
    def fake_owned(cmd,root,env,pipe=False,fds=()):
        assert 'DISPLAY' not in env and 'WAYLAND_DISPLAY' not in env
        assert env['HOME']==str(root) and env['XAUTHORITY']==str(root/'authority')
        assert root.stat().st_mode&0o777==0o700 and (root/'authority').stat().st_mode&0o777==0o600
        assert (root/'profile/user/registrymodifications.xcu').exists()
        assert cmd[1]=='-displayfd' and int(cmd[2])==fds[0] and '-auth' in cmd and '-nolisten' in cmd
        paths.append(root)
        os.write(fds[0],b'53121\n')
        yield SimpleNamespace(poll=lambda:None)

    def calc(ui,formulas,out):
        assert ui.env['DISPLAY']==':53121' and formulas==FORMULAS
        out.extend(ANSWERS)

    def edit(ui,expected):
        assert ui.env['DISPLAY']==':53121'
        return ('\n'.join(expected)+'\n').encode(),'fixture'

    def aborted(ui,expected):
        raise d._Stop('synthetic_failure')

    with patch.dict(os.environ,{'DISPLAY':':9876','WAYLAND_DISPLAY':'old','XAUTHORITY':'old'}),\
            patch.object(d.shutil,'which',return_value='mock'),patch.object(d,'_owned',fake_owned),\
            patch.object(d._UI,'calc',calc),patch.object(d._UI,'edit',edit):
        ok=d.run(CASES)
        assert ok['ok'] and ok['cleanup'] and ok['calc_matches']==ok['xedit_matches']==8
        wrong=d.run([['3','+','4','8']]+CASES[1:])
        assert wrong['error']=='calc_mismatch' and wrong['calc_matches']==7 and wrong['xedit_matches']==8
        with patch.object(d._UI,'edit',aborted):
            failed=d.run(CASES)
            assert failed['error']=='synthetic_failure' and failed['cleanup']
        assert len(paths)==3 and all(not p.exists() for p in paths)
        assert os.environ['DISPLAY']==':9876'
    return dict(kind='synthetic_no_gui',cases=CASES,malformedRejected=len(malformed),
                detectedWrongExpectation=True,cleanupOnError=True,noExternalClient=True)


if __name__=='__main__':
    with patch.object(d.subprocess,'Popen',side_effect=AssertionError('no external process')):
        print(json.dumps(trial(),sort_keys=True,indent=2))
