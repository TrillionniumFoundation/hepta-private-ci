"""Manufactured source artifacts only; no private head or fresh sample is read."""
import copy
import gzip
import hashlib
import unittest
import numpy as np
import data_contract as DC
import upper_cohort as C


def encode_model(model):
    return gzip.compress(C.canonical(model)+b"\n",mtime=0)


def models():
    raws,spec={},{}
    for fit in C.FITS:
        base=dict(fit=fit,meta=dict(signed=-0.),network=dict(
            w1=[[1.,-0.]],b1=[0.],w2=np.zeros((4,48)).tolist(),b2=[0.]*4))
        base["network"]["w2"][0][0]=1.
        raws[fit],spec[fit]={},{}
        for i,arm in enumerate(C.ARMS):
            model=copy.deepcopy(base)
            model["network"]["b2"][0]=[0.,.1,-.2][i]
            raw=encode_model(model)
            raws[fit][arm]=raw
            spec[fit][arm]=dict(bytes=len(raw),sha256=C.digest(raw),head_sha256=C.word_hash(DC.head(model)))
    return raws,spec


def refresh(raws,spec,fit,arm,model):
    raw=encode_model(model);raws[fit][arm]=raw
    spec[fit][arm]=dict(bytes=len(raw),sha256=C.digest(raw),head_sha256=C.word_hash(DC.head(model)))


def history():
    old=[hashlib.sha256(("manufactured-old-"+str(i)).encode()).hexdigest() for i in range(4116)]
    cases=[]
    for fit in (11,23,37,53,71):
        for domain in ("iid","ood"):
            for index in range(16):
                public=dict(token=len(cases))
                cases.append(dict(fit=fit,domain=domain,index=index,public=public,
                                  fingerprint=C.digest(C.canonical(public))))
    hr=C.canonical(old)+b"\n";wr=C.canonical(dict(historical_count=4116,cases=cases))+b"\n"
    pins=dict(history=dict(bytes=len(hr),sha256=C.digest(hr)),old_worlds=dict(bytes=len(wr),sha256=C.digest(wr)))
    return hr,wr,pins


class CohortTests(unittest.TestCase):
    def test_both_complete_three_arm_cohorts_and_original_ball(self):
        raw,spec=models();work={}
        result,heads=C.authenticate_heads(raw,spec,work)
        self.assertEqual(work["gzip_model_decodes_completed"],6)
        self.assertEqual(work["exact_radius_checks_completed"],6)
        self.assertEqual(work["cohorts_completed"],1)
        self.assertFalse(result["expected_pins_authority_authenticated"])
        self.assertEqual(result["bp_adoption_route"],"KEEP; raw BP is descriptive only")
        for fit in C.FITS:
            for arm in C.ARMS:
                self.assertEqual(C.word_hash(heads[fit][arm]),spec[fit][arm]["head_sha256"])
                self.assertTrue(result["parents"][str(fit)][arm]["original_radius"]["within_shared_ball"])

    def test_corrupt_whole_bytes_or_partial_cohort_never_complete(self):
        raw,spec=models();raw[11]["SEALED_DIRECT"]+=b"corrupt";work={}
        with self.assertRaisesRegex(ValueError,"whole source"):
            C.authenticate_heads(raw,spec,work)
        self.assertNotIn("cohorts_completed",work)
        raw,spec=models();del raw[23]
        with self.assertRaisesRegex(ValueError,"both fixed"):
            C.authenticate_heads(raw,spec,{})

    def test_nonhead_signed_zero_belief_words_and_radius_remain_independent_gates(self):
        for kind in ("nonhead","belief","radius"):
            raw,spec=models()
            candidate=C.decode(gzip.decompress(raw[11]["SEALED_DIRECT"]))
            if kind=="nonhead":candidate["meta"]["signed"]=0.
            elif kind=="belief":candidate["network"]["w2"][3][0]=-0.
            else:candidate["network"]["b2"][0]=2.
            refresh(raw,spec,11,"SEALED_DIRECT",candidate)
            with self.assertRaisesRegex(ValueError,dict(nonhead="nonhead",belief="Belief49",radius="ball")[kind]):
                C.authenticate_heads(raw,spec,{})

    def test_complete_seen4276_is_bound_and_not_a_fresh_sample(self):
        hr,wr,pins=history();work={}
        report,combined=C.history_union(hr,wr,pins,["token"],work)
        self.assertEqual(report["count"],4276)
        self.assertEqual(C.digest(combined),report["combined_history_sha256"])
        self.assertEqual(work["prior_schedules_checked"],160)
        self.assertEqual(work["history_unions_completed"],1)
        self.assertEqual(report["new_entropy"],0)
        self.assertEqual(report["new_schedules"],0)
        self.assertFalse(report["source_of_schedule_fields_authenticated"])

    def test_prior_collision_or_fingerprint_error_does_not_discard_a_world(self):
        for kind in ("collision","fingerprint"):
            hr,wr,pins=history();old=C.decode(hr);worlds=C.decode(wr)
            if kind=="collision":
                old[0]=worlds["cases"][0]["fingerprint"]
                hr=C.canonical(old)+b"\n";pins["history"]=dict(bytes=len(hr),sha256=C.digest(hr))
            else:
                worlds["cases"][0]["fingerprint"]="f"*64
                wr=C.canonical(worlds)+b"\n";pins["old_worlds"]=dict(bytes=len(wr),sha256=C.digest(wr))
            work={}
            with self.assertRaisesRegex(ValueError,"fingerprint mismatch or reused"):
                C.history_union(hr,wr,pins,["token"],work)
            self.assertNotIn("history_unions_completed",work)


if __name__=="__main__":
    unittest.main()
