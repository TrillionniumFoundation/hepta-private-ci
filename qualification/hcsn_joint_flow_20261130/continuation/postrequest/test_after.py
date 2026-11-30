import json
from pathlib import Path
import select
import tempfile
import threading
import unittest
from unittest.mock import patch
import after_gate as job
from study_records import sha

class ReceiptTests(unittest.TestCase):
    def test_prefix_and_minimum(self):
        lines=[b'one\n',b'two\n',b'three\n'];rows=[{'n':500},{'n':700},{'n':100}]
        with patch.multiple(job,ANCHOR_ROW=2,ANCHOR_MS=1200,ANCHOR_HASH=sha(b''.join(lines[:2])),milliseconds=lambda x:x['n']),patch.object(job,'verified_gate',return_value={'accepted_ms':75000}):
            self.assertEqual(job.receipt(None,lines,rows)['accepted_after_anchor_ms'],73800)
            with self.assertRaises(ValueError):job.anchor([b'changed\n']+lines[1:],rows)
            with self.assertRaises(ValueError):job.anchor(lines,[{'n':499}]+rows[1:])
    def test_missing_gate(self):
        with patch.object(job,'anchor'),patch.object(job,'verified_gate',return_value=None):
            self.assertIsNone(job.receipt(None,[],[]))
    @unittest.skipUnless(hasattr(select,'kqueue'),'native macOS event')
    def test_real_apple_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            area=Path(d);log=area/'science-events.jsonl';log.write_text('')
            def notify():
                (area/'new-work-gate.json').write_text('{"ok":true}')
                with log.open('a') as handle:handle.write('{"event":"done"}\n')
            timer=threading.Timer(.1,notify);timer.start()
            result=job.observe(area);timer.join();self.assertEqual(result,{'ok':True})
    @unittest.skipUnless(hasattr(select,'kqueue'),'native macOS event')
    def test_closed_failed_predecessor(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d);(a/'science-events.jsonl').write_text('{"event":"original_stopped_before_gate"}\n')
            with self.assertRaises(RuntimeError):job.observe(a)
if __name__=='__main__':unittest.main()
