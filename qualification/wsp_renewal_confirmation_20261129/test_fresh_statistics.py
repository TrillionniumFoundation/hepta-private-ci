"""Public fixed-pair statistical controls; no checkpoint or generated-world data."""
import copy
import unittest
import fresh_statistics

FITS = [11,23,37,53,71]
ARMS = ["KEEP","R2_B_FIXED","Q147_STRICT_V2","Q147_ACTIVE_SET","BP_Q147"]


def fixture():
    records = []
    for fit in FITS:
        for domain in ("iid","ood"):
            for index in range(16):
                shared = .2 + fit / 1000 + index / 100
                changes = dict(KEEP=0.,R2_B_FIXED=.005,Q147_STRICT_V2=.01,Q147_ACTIVE_SET=.02,BP_Q147=0.)
                arms = {arm:dict(utility=shared+changes[arm],expense_delta=0.,action_changes=0,
                    old_occupied_action_changes=0,new_reachable_states=0,occupancy_l1=0.) for arm in ARMS}
                raw = copy.deepcopy(arms)
                raw["BP_Q147"]["utility"] = shared-.1
                records.append(dict(fit=fit,domain=domain,index=index,arms=arms,raw_diagnostics=raw))
    return records


class FreshStatisticsTests(unittest.TestCase):
    def test_paired_common_shock_cancels_and_failed_raw_cannot_replace_routed_baseline(self):
        result = fresh_statistics.summarize(fixture(),FITS,ARMS,"fixed-test","a"*64)
        for row in result["direct_vs_baseline"]:
            expected = .01 if row["arm"]=="Q147_STRICT_V2" else .02
            self.assertAlmostEqual(row["observed_mean_difference"],expected,delta=1e-14)
            self.assertAlmostEqual(row["lower_one_sided_98_75_percent"],expected,delta=1e-14)
            self.assertTrue(row["strictly_positive_lower_bound"])
        self.assertEqual(result["raw_diagnostics"]["iid"]["BP_Q147"][0]["losses_above_point05"],16)
        self.assertEqual(result["per_fit_domain"]["iid"]["BP_Q147"]["mean_delta"],0.)

    def test_zero_bound_is_unresolved_not_noninferiority(self):
        records = fixture()
        for row in records:
            for arm in ("Q147_STRICT_V2","Q147_ACTIVE_SET"):
                row["arms"][arm] = dict(row["arms"]["BP_Q147"])
        result = fresh_statistics.summarize(records,FITS,ARMS,"fixed-test","a"*64)
        self.assertTrue(all(row["lower_one_sided_98_75_percent"]==0 for row in result["direct_vs_baseline"]))
        self.assertFalse(any(row["strictly_positive_lower_bound"] for row in result["direct_vs_baseline"]))

    def test_missing_or_duplicate_world_cannot_be_hidden_by_aggregation(self):
        for records in (fixture()[:-1],fixture()[:-1]+[fixture()[0]]):
            with self.assertRaises(ValueError):
                fresh_statistics.summarize(records,FITS,ARMS,"fixed-test","a"*64)


if __name__=="__main__":
    unittest.main()
