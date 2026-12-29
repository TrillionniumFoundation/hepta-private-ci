"""Offline comparison of the two aggregate receipts with the original pins."""
import json
from pathlib import Path
import sys

from compare_policy import check


def verify(root):
    saved=json.loads((root/"report.json").read_bytes())
    independent=json.loads((root/"independent.json").read_bytes())
    check(independent["agree"] is True and saved["without_timing"]==independent["without_timing"]
          =="80523b8cce23404b7b1ed38ee129d318b20ab7f6284115bfb2b5de835eaf1ddc")
    check(saved["verdict"]==independent["verdict"])
    v=saved["verdict"]
    check(v["case_count"]==54 and v["independent_scalar_reference_solves"]==144 and
          v["reused_policy_root_records"]==576 and v["training_steps"]==v["natural_model_calls"]==0)
    check(v["precision_target_met"] is v["passed"] is True)
    check(v["cases_with_replacement"]==18 and v["replaced_states"]==66)
    for test in (saved["saved"],saved["repeat"],independent["repeat"]):
        check(len(test["times"])==54 and 0<test["elapsed"]<120)
        check(all(type(t) is int and 0<t<=2_000_000_000 for t in test["times"]))
        for k in ("PROBE_INPUT.tsv","BACKUP_REFERENCES.partial.jsonl","COMPARISONS.partial.jsonl"):
            check(test["sha256"][k]==saved["saved"]["sha256"][k])
    return {"status":"matched","cases":54,"changed_states":66,"learned_quality":False}


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True))
