"""Temporary fixtures; synthetic timings and fake Git endpoints receive no research credit."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import formula_lab
import probes
import scientist
import verify_and_publish as v


class AuditorTests(unittest.TestCase):
    def setUp(self):
        self.owner=tempfile.TemporaryDirectory()
        self.addCleanup(self.owner.cleanup)
        self.root=Path(self.owner.name)
        (self.root/"runs").mkdir()
        for p in v.REQUIRED_PINS:
            shutil.copy(Path(v.__file__).parent/p,self.root/p)
        self.cfg={"model":"qwen3:14b","model_digest":v.MODEL_PREFIX+"0"*52,"target_seconds":v.TARGET,
                  "code_sha256":{p:v.sha((self.root/p).read_bytes()) for p in v.REQUIRED_PINS}}
        self.put("config.json",self.cfg)
        self.rows=[]
        self.add("moving_wall",{})
        self.add("protected_edit",{})
        self.add("formula_lab",{"D":"1","b":"0","T":"x-x**2/2","n":32})

    def put(self,p,obj):
        (self.root/p).write_bytes(v.canonical(obj)+b"\n")

    def add(self,kind,params):
        n=len(self.rows)+1
        d=self.root/"runs"/f"{n:06d}"
        d.mkdir()
        seed=101+n
        r=formula_lab.run_formula(params,seed) if kind=="formula_lab" else probes.run_probe(kind,params,seed)
        propos={k:"An explicit synthetic test fixture for the numeric study of "+kind+"." for k in v.PROPOSAL}
        propos.update(kind=kind,params_json=json.dumps(params))
        review={k:"Independent temporary fixture verifying the numerical and temporal accounting." for k in v.REVIEW}
        table=scientist.flatten_metrics(r)
        review.update(verdict="mixed",evidence=[{"id":i,"value":table[i][1]} for i in (0,1)])
        record={"schema":1,"run":n,"model_digest":self.cfg["model_digest"],"seed":seed,"kind":kind,"params":params,
                "proposal":propos,"result":r,"review":review,"citations":v.extract_citations(r,review),
                "started_unix":1_700_000_000+n*4,"ended_unix":1_700_000_003+n*4,
                "sec":{"proposal":.85,"experiment":.5,"review":.9,"credited":2.25},
                "model_measurements":{k:{"wall":1,"eval_tokens":15,"prompt_tokens":32} for k in ("proposal","review")},
                "science_key":v.sha(v.canonical({"kind":kind,"params":params}))}
        self.rows.append(record)
        self.seal()

    def seal(self):
        prev=v.GENESIS
        for i,r in enumerate(self.rows,1):
            d=Path("runs")/f"{i:06d}"
            r.pop("sha256",None)
            r["preceding_sha256"]=prev
            prev=r["sha256"]=v.sha(v.canonical(r))
            self.put(d/"proposal.json",r["proposal"])
            self.put(d/"experiment.json",r["result"])
            self.put(d/"record.json",r)

    def test_replay_three_actual_experiment_kinds_with_no_terminal_credit(self):
        s=v.audit(self.root,terminal=False)
        self.assertEqual(s["replayed_rounds"],3)
        self.assertEqual(s["maximum_between_accepted_rounds_wall_gap_seconds"],1.)
        self.assertEqual(s["credited_active_seconds"],6.75)
        self.assertFalse((self.root/"terminal").exists())
        with patch.object(v,"gh",side_effect=AssertionError("network unexpectedly reached")):
            with self.assertRaisesRegex(ValueError,"duration"):
                v.publish_terminal(self.root)

    def test_self_rehashed_false_result_still_fails_independent_replay(self):
        self.rows[0]["result"]["scope"]="A tampered nonnumeric field to exercise full-result re-execution."
        self.seal()
        with self.assertRaisesRegex(ValueError,"replay"):
            v.audit(self.root,terminal=False)

    def test_wrong_quote_and_overlap_and_source_pin(self):
        r=self.rows[1]
        r["citations"][0]["value"]+=1
        self.seal()
        with self.assertRaisesRegex(ValueError,"observations"):
            v.audit(self.root,False,False)
        r["citations"]=v.extract_citations(r["result"],r["review"])
        r["started_unix"]-=2
        self.seal()
        with self.assertRaisesRegex(ValueError,"overlap"):
            v.audit(self.root,False,False)
        (self.root/"_native_prices.py").write_text("changed")
        with self.assertRaisesRegex(ValueError,"Pinned scientific input"):
            v.audit(self.root,False,False)

    def test_reject_duplicate_default_expansion(self):
        self.add("moving_wall",self.rows[0]["result"]["params"])
        with self.assertRaisesRegex(ValueError,"default-expanded"):
            v.audit(self.root,False,False)

    def test_test_only_short_target_makes_deterministic_immutable_archive(self):
        with patch.object(v,"TARGET",6):
            self.cfg["target_seconds"]=6
            self.put("config.json",self.cfg)
            first=v.audit(self.root,True,True)
            second=v.audit(self.root,True,True)
            self.assertEqual(first,second)
            output=self.root/"terminal"/"evidence.json.gz"
            self.assertEqual(v.sha(output.read_bytes()),first["evidence_sha256"])
            output.write_bytes(b"concurrent conflicting output")
            with self.assertRaisesRegex(ValueError,"Conflicting"):
                v.audit(self.root,True,True)


class GitApiDouble:
    def __init__(self,conflict=False):
        self.before="1"*40
        self.after="2"*40
        self.conflict=conflict
        self.applied=False
        self.files={}
        self.calls=[]

    def __call__(self,method,endpoint,body=None):
        self.calls.append((method,endpoint))
        if endpoint.endswith("/pulls/7750"):
            return {"state":"open","head":{"sha":self.after if self.applied else self.before,
                "ref":v.BRANCH,"repo":{"full_name":v.REPO,"node_id":"R_test"}}}
        if "/git/ref/heads/" in endpoint:
            return {"ref":"refs/heads/"+v.BRANCH,"object":{"sha":self.after if self.applied else self.before}}
        if method=="GET" and "/git/commits/" in endpoint:
            after=endpoint.endswith(self.after)
            return {"tree":{"sha":"after_tree" if after else "before_tree"},"parents":[{"sha":self.before}]}
        if method=="GET" and "/git/trees/" in endpoint:
            t=endpoint.rsplit("/",1)[1]
            if t=="before_tree": return {"tree":[]}
            i=0 if t=="after_tree" else int(t)
            names=v.DEST.split("/")
            entries=([{"path":names[i],"sha":str(i+1),"type":"tree","mode":"040000"}] if i<len(names)
                     else [dict(path=k,sha=s,type="blob",mode="100644") for k,s in self.files.items()])
            return {"tree":entries}
        if endpoint.endswith("/git/blobs"):
            return {"sha":v.git_blob(v.base64.b64decode(body["content"]))}
        if endpoint.endswith("/git/trees"):
            self.files={e["path"].rsplit("/",1)[1]:e["sha"] for e in body["tree"]}
            assert sorted(self.files)==sorted(v.FILES) and body["base_tree"]=="before_tree"
            return {"sha":"after_tree"}
        if endpoint.endswith("/git/commits"):
            assert body["parents"]==[self.before]
            return {"sha":self.after}
        if endpoint=="graphql":
            assert body["variables"]["input"]["refUpdates"] == [
                {"name":"refs/heads/"+v.BRANCH,"force":False,"beforeOid":self.before,"afterOid":self.after}]
            if self.conflict: raise ValueError("GitHub rejected concurrent beforeOid change")
            self.applied=True
            return {"data":{"updateRefs":{"clientMutationId":None}}}
        raise AssertionError(endpoint)


class PublisherTests(unittest.TestCase):
    def test_transaction_replay_and_conflicting_paths(self):
        files={k:k.encode() for k in v.FILES}
        api=GitApiDouble()
        self.assertEqual(v._publish_payloads(files,api)["state"],"published")
        self.assertEqual(v._publish_payloads(files,api)["state"],"already_present")
        with self.assertRaisesRegex(ValueError,"Conflicting"):
            v._publish_payloads({**files,"summary.json":b"different"},api)
        self.assertEqual(sum(e=="graphql" for _,e in api.calls),1)

    def test_concurrent_ref_never_forced(self):
        api=GitApiDouble(conflict=True)
        with self.assertRaisesRegex(ValueError,"beforeOid"):
            v._publish_payloads({k:b"fixture" for k in v.FILES},api)
        self.assertFalse(api.applied)
        self.assertEqual(sum(e=="graphql" for _,e in api.calls),1)
