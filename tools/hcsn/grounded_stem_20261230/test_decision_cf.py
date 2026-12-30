"""Verify local raw-reward arithmetic and replay bindings. No browser or predictions are run."""
from copy import deepcopy
import json
import unittest

from decision_cf import BASE,HERE,KINDS,STOP,digest,metric_row,port,verify,wire
from decision_cf_browser import CASES


def unique(fields):
    result={}
    for key,value in fields:
        if key in result:
            raise ValueError("duplicate field")
        result[key]=value
    return result


def load(path):
    rows=[json.loads(line,object_pairs_hook=unique) for line in (path/"decision_cf_rows.jsonl").read_bytes().splitlines()]
    report=json.loads((path/"decision_cf_results.json").read_bytes(),object_pairs_hook=unique)
    return rows,report


class DecisionCF(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows,cls.report=load(HERE)

    def test_checked_sources(self):
        pins={path:pin for pin,path in (line.split("  ",1) for line in
            (HERE/"DECISION_CF_RUNNER.sha256").read_text().splitlines())}
        self.assertEqual(pins,self.report["instruments"])
        for name,pin in pins.items():
            self.assertEqual(port.hashed(HERE/name),pin)
        manifest=HERE/"DECISION_CF_FROZEN.sha256"
        self.assertEqual(port.hashed(manifest),self.report["protocol"])
        for line in manifest.read_text().splitlines():
            pin,name=line.split("  ",1)
            source=(HERE if name=="DECISION_CF_PROTOCOL.md" else BASE)/name
            self.assertEqual(port.hashed(source),pin)

    def test_sealed_predictions(self):
        verify(self.rows,self.report)
        seal=digest([self.report["browser"][0]["digest"],[r["slot"] for r in self.rows],
                     [r["artifact"] for r in self.rows]])
        self.assertEqual(seal,self.report["selection_seal"])
        self.assertEqual(len(self.rows),50)
        self.assertEqual(len(set(CASES)),50)
        self.assertEqual(self.report["calibration"],
            json.loads((BASE/"decision_port_results.json").read_bytes())["results"]["in_sample"])

    def test_direct_raw_formulas(self):
        sums=[0]*5
        for row in self.rows:
            observed=row["actual"]["raw"]
            payments=[entry["raw"] for entry in row["first"]]
            regret=max(payments)-observed
            chosen=row["slot"]
            vals=[regret*4294967296,row["policy"][chosen],1000000*int(chosen<STOP),
                  1000000*int(chosen==STOP),1000000*int(observed==1)]
            self.assertEqual(wire(vals),wire(row["values"]))
            sums=[a+b for a,b in zip(sums,vals,strict=True)]
        self.assertEqual(self.report["native"]["metric_sums"],sums)
        self.assertEqual(dict(zip(KINDS,sums,strict=True)),self.report["statistics"]["total"]["metric_sums"])

    def test_nonzero_gaps_from_real_alternatives(self):
        # Only observed alternatives contribute. These are not model outputs.
        first_gap=stop_gap=0
        for row in self.rows:
            rewards=[a["raw"] for a in row["first"]]
            first_gap+=max(rewards)-rewards[0]
            stop_gap+=max(rewards)-rewards[-1]
        self.assertEqual((first_gap,stop_gap),(64,100))

    def test_arm_omission_duplicate_and_inconsistent(self):
        for item in self.rows:
            for change in ("drop","append","different","missing_done","bad_abstention"):
                row=deepcopy(item)
                if change=="drop":
                    row["first"].pop()
                elif change=="append":
                    row["first"].append(row["first"][0])
                elif change=="different":
                    row["second"][0]["raw"]*=-1
                else:
                    field="done" if change=="missing_done" else "timeout"
                    for key in ("first","second"):
                        row[key][-1][field]=False
                with self.assertRaises(ValueError):
                    metric_row(row)

    def test_altered_actual_choice_or_reward(self):
        for item in self.rows:
            for key in ("slot","raw","obs"):
                row=deepcopy(item)
                row["actual"][key]={"slot":100,"raw":-row["actual"]["raw"],"obs":"changed"}[key]
                with self.assertRaises(ValueError):
                    metric_row(row)

    def test_reject_shortcut_scores(self):
        for i in range(5):
            rows=deepcopy(self.rows)
            rows[0]["values"][i]+=1
            report=dict(self.report,rows=digest(rows))
            with self.assertRaises(ValueError):
                verify(rows,report)

    def test_partial_or_reordered_coverage(self):
        for rows in (self.rows[:-1],self.rows[::-1],self.rows[1:]+self.rows[1:2]):
            with self.assertRaises(ValueError):
                verify(rows,self.report)

    def test_no_qualification(self):
        with self.assertRaises(ValueError):
            verify(self.rows,dict(self.report,formal_admission=True))
        bad=deepcopy(self.report)
        bad["native"]["authority"]="admitted"
        with self.assertRaises(ValueError):
            verify(self.rows,bad)


if __name__=="__main__":
    unittest.main()
