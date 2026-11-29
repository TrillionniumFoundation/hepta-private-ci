"""Entry refusal controls, without original data or scientific imports."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import run_alias


class EntryTests(unittest.TestCase):
    def test_published_draft_cannot_touch_real_configuration(self):
        raw=(Path(run_alias.__file__).parent/"DRIVER_PROTOCOL.json").read_bytes()
        with patch.object(run_alias.importlib.util,"spec_from_file_location",
                side_effect=AssertionError("research import before freeze")):
            with self.assertRaisesRegex(ValueError,"remains DRAFT"):
                run_alias.execute({}, {}, hashlib.sha256(raw).hexdigest())

    def test_boolean_job_index_refuses_before_any_source_import(self):
        protocol=dict(status="FROZEN_FOR_ONE_STUDY",baseline_artifacts={})
        with patch.object(run_alias,"read_pin",return_value=json.dumps(protocol).encode()):
            with patch.object(run_alias.importlib.util,"spec_from_file_location",
                    side_effect=AssertionError("source import after invalid job")):
                with self.assertRaisesRegex(ValueError,"one separately identified"):
                    run_alias.execute(dict(job_index=True), {}, "0"*64)


if __name__=="__main__":
    unittest.main()
