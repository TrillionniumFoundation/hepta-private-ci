"""Synthetic checker fixtures only; no scientific actor is executed."""
import copy
import gzip
import json
import math
from pathlib import Path
import tempfile
import unittest

from .panel import ROOT, BASE_RUNTIME, RENEWAL_RUNTIME, STOP_RULE, environment, require_stage, validate, support, family_thresholds, additional_thresholds, preflight_check, reuse_input_files
from .protocol import ACTORS, ALPHA, BASE_ID, BOUNDS_PER_LOOK, DELTA, RENEWAL_ID, LOOKS, SCENARIOS, SEED_BASE, input_sha, sha, source_hashes, validate_baseline, expected_calls, declared_segments, input_filename, input_rows
from .reaggregate import aggregate, validate_record
from .statistics import decision, lower_bound


def fixture():
    """Declared model IDs with intentionally artificial checker outputs."""
    protocol=dict(looks=list(LOOKS),seed_base=SEED_BASE,bounds_per_look=BOUNDS_PER_LOOK,
        alpha_total=ALPHA,delta_per_bound=DELTA,scenarios=json.loads(json.dumps(SCENARIOS)),
        model_ids=dict(base=BASE_ID,renewal=RENEWAL_ID,hcsn_fast="synthetic-fast-fixture"),
        runtime_ids=dict(base="synthetic",renewal="synthetic",hcsn_fast="synthetic"),
        per_observation_nll_upper=dict(base=-math.log(.1),renewal=-math.log(1/32),hcsn_fast=-math.log(.01)))
    rows,expected=[],{}
    for group,(family,phases,_) in enumerate(SCENARIOS):
        n=phases[-1][0]
        for pair in range(LOOKS[0]):
            for mirror in (1,-1):
                original=dict(family=family,pair=pair,seed=SEED_BASE+100000*group+pair,
                    mirror=mirror,label=mirror,observations=("+" if mirror == 1 else "-")*n)
                expected[(family,pair,mirror)]=original
                rows.append(dict(original,input_sha256=input_sha(original),observation_sha256=sha(original["observations"].encode()),
                    model_ids=protocol["model_ids"],runtime_ids=protocol["runtime_ids"],
                    scores=dict(base=-mirror,renewal=mirror,hcsn_fast=-mirror),
                    prequential_log_loss=dict(base=n,renewal=.5*n,hcsn_fast=.8*n),
                    calls=expected_calls(n),base_port_state_matches=True))
    return rows,expected,protocol


class ProtocolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows,cls.expected,cls.protocol=fixture()

    def test_empirical_bernstein_variance_scaling_and_support(self):
        values=(-1.,-.5,0.,1.)
        result=lower_bound(values,-1.,1.,DELTA)
        n=len(values)
        pairwise=sum((a-b)**2 for i,a in enumerate(values) for b in values[i+1:])/(n*(n-1))
        self.assertAlmostEqual(result["sample_variance"],pairwise,places=15)
        independently=sum(values)/n-math.sqrt(2*pairwise*math.log(2/DELTA)/n)-14*math.log(2/DELTA)/(3*(n-1))
        self.assertAlmostEqual(result["raw_lower"],independently,places=14)
        scaled=lower_bound(tuple(3*x+4 for x in values),1.,7.,DELTA)
        self.assertAlmostEqual(scaled["raw_lower"],3*result["raw_lower"]+4,places=13)
        for bad in ((math.nan,0.),(-1.1,0.),(0.,)):
            with self.assertRaises(ValueError):lower_bound(bad,-1.,1.,DELTA)
        self.assertEqual(3*13*DELTA,ALPHA)

    def test_exact_thirteen_gates_and_stopping(self):
        all_good={str(i):True for i in range(13)}
        bad=dict(all_good,**{"0":False})
        self.assertEqual(decision(bad,all_good,128,list(LOOKS))["next_action"],"stop_finite_failure")
        self.assertEqual(decision(all_good,all_good,128,list(LOOKS))["next_action"],"stop_quality_pass")
        self.assertEqual(decision(all_good,bad,128,list(LOOKS))["next_pairs_per_family"],512)
        self.assertEqual(decision(all_good,bad,2048,list(LOOKS))["next_action"],"stop_inconclusive")
        with self.assertRaises(ValueError):decision({}, {},128,list(LOOKS))

    def test_full_synthetic_look_collapses_mirrors_before_variance(self):
        result=aggregate(self.rows,self.protocol,128,self.expected)
        self.assertEqual(result["independent_pairs"],1280)
        self.assertEqual(result["records"],2560)
        self.assertEqual(len(result["bounds"]),13)
        self.assertEqual(result["bounds"]["family:markov_iid"]["n"],128)
        self.assertEqual(result["bounds"]["overall_accuracy"]["n"],1280)
        self.assertEqual(result["bounds"]["new_four_nll"]["n"],512)
        self.assertEqual(result["bounds"]["new_four_accuracy"]["n"],512)
        self.assertEqual(result["bounds"]["family:static_iid"]["threshold"],.05)
        self.assertEqual(result["bounds"]["family:static_long_shift"]["threshold"],.05)
        self.assertEqual(result["bounds"]["family:regime_multiple"]["comparator"],"base")
        self.assertEqual(result["next_action"],"stop_quality_pass")

    def test_input_identity_actor_and_counter_corruption_rejected(self):
        first=self.rows[0]
        original=self.expected[(first["family"],first["pair"],first["mirror"])]
        mutations=[("seed",1),("observations","-"+first["observations"][1:]),("label",-first["label"]),
            ("mirror",True),("input_sha256","0"*64)]
        for field,value in mutations:
            changed=copy.deepcopy(first);changed[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):validate_record(changed,original,self.protocol,128)
        for field,key,value in (("model_ids","renewal","other"),("runtime_ids","hcsn_fast","other"),
                ("calls","hcsn_fast_forward",999),("prequential_log_loss","renewal",1e9)):
            changed=copy.deepcopy(first);changed[field][key]=value
            with self.subTest(field=field),self.assertRaises(ValueError):validate_record(changed,original,self.protocol,128)

    def test_missing_and_duplicate_independent_units_rejected(self):
        with self.assertRaises(ValueError):aggregate(self.rows[:-1],self.protocol,128,self.expected)
        bad=list(self.rows);bad[-1]=bad[-2]
        with self.assertRaises(ValueError):aggregate(bad,self.protocol,128,self.expected)
        altered=copy.deepcopy(self.protocol);altered["delta_per_bound"] *= 13
        with self.assertRaises(ValueError):aggregate(self.rows,altered,128,self.expected)

    def test_saved_stop_cannot_be_edited_into_escalation(self):
        with tempfile.TemporaryDirectory() as temporary:
            panel,work=Path(temporary)/"panel",Path(temporary)/"work"
            panel.mkdir();work.mkdir()
            protocol=copy.deepcopy(self.protocol);protocol["inputs"]={}
            for family,_,_ in SCENARIOS:
                segments=[]
                for left,right in declared_segments():
                    name=input_filename(family,left,right)
                    if left==0:
                        with gzip.open(panel/name,"wt") as stream:
                            for (f,p,m),row in self.expected.items():
                                if f==family:stream.write(json.dumps(row)+"\n")
                        digest=sha((panel/name).read_bytes())
                    else:digest="future-segment-deliberately-not-materialized"
                    segments.append(dict(file=name,sha256=digest,start=left,stop=right,records=2*(right-left)))
                protocol["inputs"][family]=dict(segments=segments,records=2*LOOKS[-1])
            folder=work/"look_0128";folder.mkdir()
            with gzip.open(folder/"RECORDS.jsonl.gz","wt") as stream:
                for row in self.rows:stream.write(json.dumps(row)+"\n")
            saved=aggregate(self.rows,protocol,128,self.expected)
            saved.update(protocol_sha256="synthetic-protocol",records_sha256=sha((folder/"RECORDS.jsonl.gz").read_bytes()))
            saved["next_action"]="escalate"
            (folder/"RESULT.json").write_text(json.dumps(saved))
            with self.assertRaises(ValueError):require_stage(panel,work,protocol,"synthetic-protocol",512)

    def test_seed_ranges_are_disjoint_from_old_panel_and_each_other(self):
        all_ranges=[range(SEED_BASE+100000*i,SEED_BASE+100000*i+LOOKS[-1]) for i in range(10)]
        self.assertEqual(sum(map(len,all_ranges)),20480)
        for a,b in zip(all_ranges,all_ranges[1:]):self.assertLess(a[-1],b[0])
        self.assertGreater(all_ranges[0][0],101231000+9*100000+8191)

    def test_source_artifact_protocol_and_support_rejected_before_execution(self):
        from ..numeric_belief_20261231.model import Belief
        from ..renewal_belief_20261231.model import RenewalBelief
        baseline=Path("/tmp/hcsn-forced-diagnosis-inputs-56618/bundle/historical_baseline")
        baseline_manifest=validate_baseline(baseline)
        with tempfile.TemporaryDirectory() as temporary:
            panel=Path(temporary)
            raw={name:(ROOT/"evidence/renewal-frozen-v2"/(name+".npz")).read_bytes() for name in ("base","renewal")}
            models=dict(base=Belief.loads(raw["base"]),renewal=RenewalBelief.loads(raw["renewal"]))
            for name,value in raw.items():(panel/(name+".npz")).write_bytes(value)
            freeze=(ROOT/"evidence/renewal-frozen-v2/FROZEN.json").read_bytes()
            preflight=(ROOT/"evidence/dyadic-fast-preflight/PREFLIGHT.json").read_bytes()
            qualification=b'{"synthetic_validation_fixture":true}\n'
            for name,value in (("CANDIDATE_FREEZE.json",freeze),("FAST_PREFLIGHT.json",preflight),("EVALUATOR_QUALIFICATION.json",qualification)):
                (panel/name).write_bytes(value)
            checked=preflight_check(preflight,baseline_manifest)
            minimum,upper=support(models)
            protocol=dict(schema="hepta.renewal-confirmatory-protocol.v1",source_hashes=source_hashes(ROOT),
                environment=environment(),baseline_manifest=baseline_manifest,candidate_authored_sources={},
                looks=list(LOOKS),seed_base=SEED_BASE,alpha_total=ALPHA,bounds_per_look=BOUNDS_PER_LOOK,
                delta_per_bound=DELTA,actors=list(ACTORS),scenarios=json.loads(json.dumps(SCENARIOS)),
                family_thresholds=family_thresholds(),additional_thresholds=additional_thresholds(),stop_rule=STOP_RULE,
                candidate_freeze_sha256=sha(freeze),fast_preflight_sha256=sha(preflight),evaluator_qualification_sha256=sha(qualification),
                artifacts={name:dict(file=name+".npz",sha256=sha(raw[name]),model_id=model.identity) for name,model in models.items()},
                model_ids={**{name:model.identity for name,model in models.items()},"hcsn_fast":checked["worker"]["model_id"]},
                runtime_ids=dict(base=BASE_RUNTIME,renewal=RENEWAL_RUNTIME,hcsn_fast=checked["worker"]["adapter_runtime"]),
                min_stored_emission=minimum,per_observation_nll_upper=upper,
                nll_difference_support=[-upper["renewal"],upper["base"]],nll_difference_range=upper["renewal"]+upper["base"])
            target=panel/"PROTOCOL.json"
            def save(value):
                target.write_text(json.dumps(value));return sha(target.read_bytes())
            original_sha=save(protocol);validate(panel,baseline,original_sha)
            changed=copy.deepcopy(protocol);changed["seed_base"]+=1;save(changed)
            with self.assertRaises(ValueError):validate(panel,baseline,original_sha)
            for field,value in (("seed_base",SEED_BASE+1),("delta_per_bound",.1),
                    ("min_stored_emission",dict(minimum,renewal=1/64)),
                    ("source_hashes",dict(protocol["source_hashes"],**{next(iter(protocol["source_hashes"])):"0"*64}))):
                changed=copy.deepcopy(protocol);changed[field]=value
                digest=save(changed)
                with self.subTest(field=field),self.assertRaises(ValueError):validate(panel,baseline,digest)
            digest=save(protocol)
            (panel/"renewal.npz").write_bytes(raw["renewal"]+b"changed")
            with self.assertRaises(ValueError):validate(panel,baseline,digest)
            (panel/"renewal.npz").write_bytes(raw["renewal"])
            (panel/"FAST_PREFLIGHT.json").write_bytes(preflight+b" ")
            with self.assertRaises(ValueError):validate(panel,baseline,digest)

    def test_future_input_segments_are_not_read(self):
        with tempfile.TemporaryDirectory() as temporary:
            panel=Path(temporary);family=SCENARIOS[0][0];segments=[]
            for left,right in declared_segments():
                name=input_filename(family,left,right)
                if left==0:
                    with gzip.open(panel/name,"wt") as stream:
                        for (f,p,m),row in self.expected.items():
                            if f==family:stream.write(json.dumps(row)+"\n")
                    digest=sha((panel/name).read_bytes())
                else:digest="file-is-absent-and-must-not-be-read"
                segments.append(dict(file=name,sha256=digest,start=left,stop=right,records=2*(right-left)))
            protocol=dict(inputs={family:dict(segments=segments,records=2*LOOKS[-1])})
            rows=input_rows(panel,protocol,0,0,LOOKS[0])
            self.assertEqual(len(rows),2*LOOKS[0])
            with self.assertRaises(FileNotFoundError):input_rows(panel,protocol,0,LOOKS[0],LOOKS[1])
            first=panel/segments[0]["file"];first.write_bytes(first.read_bytes()+b"tamper")
            with self.assertRaises(ValueError):input_rows(panel,protocol,0,0,LOOKS[0])

    def test_refreeze_preserves_all_original_input_bytes(self):
        previous=Path("/tmp/hcsn-renewal-confirmation-56618/frozen_confirmation")
        pin="95391cb5c8ad09620786052e70a5727d65169fe3f01bcf5b88508ffb836f4192"
        original=json.loads((previous/"PROTOCOL.json").read_bytes())
        with tempfile.TemporaryDirectory() as temporary:
            output=Path(temporary)
            manifest=reuse_input_files(output,previous,pin)
            self.assertEqual(manifest,original["inputs"])
            for item in manifest.values():
                for segment in item["segments"]:
                    self.assertEqual((output/segment["file"]).read_bytes(),(previous/segment["file"]).read_bytes())
            with self.assertRaisesRegex(ValueError,"protocol bytes"):
                reuse_input_files(output,previous,"0"*64)
            bad=output/"wrong-seed";bad.mkdir()
            altered=copy.deepcopy(original);altered["seed_base"]+=1
            payload=json.dumps(altered).encode();(bad/"PROTOCOL.json").write_bytes(payload)
            with self.assertRaisesRegex(ValueError,"generator declaration"):
                reuse_input_files(output,bad,sha(payload))


if __name__=="__main__":unittest.main()
