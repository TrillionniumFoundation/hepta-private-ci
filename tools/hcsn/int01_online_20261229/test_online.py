"""Check live execution ordering, output digests and fail-closed staging."""
import copy
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import check_online as check
import coupled
from check_online import OUT,parent,read

REPO=HERE.parents[2]


class Online(unittest.TestCase):
    def test_full(self):
        results=check.verify(REPO)
        self.assertEqual(results,read(OUT/'RESULT.json'))
        self.assertEqual(results['total'],dict(forwards=44,commits=308,readbacks=308,replays=308,
                         vm_calls=608,vm_steps=6005216,native_calls=5856))

    def test_live_protocol(self):
        label='SMALL'
        with patch.object(parent,'OUT',OUT):
            obs,plan,_=parent.observed(REPO,label)
        ref=parent.reference(label,plan,obs)
        rows,updates=parent.decode(obs,ref,16)
        abi=list(parent.abi_rows('0.1B',updates,steps=16))
        identity=check.sources(REPO)
        meta=read(OUT/'JOBS.json')[label]
        def verify(data):
            return check.protocol(label,identity,meta,data,abi,16)
        self.assertEqual(verify(obs)['vm_calls'],480)
        for k in ('new_batches','vm_calls','steps','decision_transcript','driver','measured_native_ns'):
            data=copy.deepcopy(obs)
            actual=data['online']
            if k=='new_batches':
                actual[k][0]+=1
            else:
                actual[k]=0
            with self.assertRaisesRegex(ValueError,'online report'):
                verify(data)

    def test_fail_closed(self):
        # A deliberately inconsistent worker is a unit fixture, never a source of trial evidence.
        lib='ac'*32
        engine=SimpleNamespace(LIBRARY=lib,step=lambda f,src:bytes(24))
        for vm in (bytes(191)+bytes([1]),bytes(191)):
            sink=BytesIO()
            with patch.object(coupled,'load',return_value=(None,{},engine,None)),\
                 patch.object(coupled,'interpret',return_value=vm):
                with self.assertRaisesRegex(ValueError,'VM versus native'):
                    coupled.run(HERE,BytesIO(bytes(320)),sink)
            self.assertEqual(sink.getvalue(),bytes.fromhex(lib))

    def test_replay_changed(self):
        lib='ac'*32
        stack=[bytes(24)]*15+[bytes(23)+bytes([1])]
        engine=SimpleNamespace(LIBRARY=lib,step=lambda f,src:stack.pop(0))
        sink=BytesIO()
        with patch.object(coupled,'load',return_value=(None,{},engine,None)),\
             patch.object(coupled,'interpret',return_value=bytes(192)) as seen:
            with self.assertRaisesRegex(ValueError,'replay divergence'):
                coupled.run(HERE,BytesIO(bytes(640)),sink)
        self.assertEqual(seen.call_count,1)
        self.assertEqual(sink.getvalue(),bytes.fromhex(lib)+bytes(192))

    def test_rejected_inputs(self):
        preview=read(OUT/'PREFLIGHT.json')
        self.assertEqual(preview['HALF']['rejected'],['short','last_dt','first_tau'])
        self.assertEqual([sum(x['report'][k] for x in preview.values()) for k in ('vm_calls','calls')],
                         [608,5856])


if __name__=='__main__':
    unittest.main()
