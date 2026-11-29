"""Reject plausible but unbound cached scores before any DP or model access."""
import copy
import unittest
from run_actual_envelope import check_score_seal


class ScoreSealTests(unittest.TestCase):
    def fixture(self):
        rows=[dict(world_index=i,graph_sha256="graph"+str(i)) for i in range(32)]
        original=dict(model=dict(sha256="parent"),hidden=dict(sha256="hidden"),
            graphs=[dict(world_index=i,graph=dict(sha256="graph"+str(i))) for i in range(32)])
        bank=dict(status="BANK83_GENERATION_DIAGNOSTIC_COMPLETE",scores_archive_sha256="archive",
            source_reconstruction=rows)
        seal=dict(parent_model_sha256="parent",hidden_cache_sha256="hidden",
            parameters_changed=False,scores_archive_sha256="archive",worlds=copy.deepcopy(rows))
        return original,bank,seal

    def test_complete_seal_is_bound_to_original_result(self):
        original,bank,seal=self.fixture()
        self.assertEqual(set(check_score_seal(original,bank,seal)),set(range(32)))

    def test_recomputed_wrong_graph_manifest_does_not_override_original_result(self):
        original,bank,seal=self.fixture()
        seal["worlds"][3]["graph_sha256"]="replacement"
        with self.assertRaisesRegex(ValueError,"complete original bank RESULT"):
            check_score_seal(original,bank,seal)

    def test_another_parent_or_hidden_cache_is_refused(self):
        original,bank,seal=self.fixture()
        for field in ("parent_model_sha256","hidden_cache_sha256"):
            changed=copy.deepcopy(seal);changed[field]="another"
            with self.assertRaisesRegex(ValueError,"parent/hidden/edit"):
                check_score_seal(original,bank,changed)


if __name__=="__main__":
    unittest.main()
