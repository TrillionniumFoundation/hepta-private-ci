"""Exercise the entry's real six-source mapping through the original AST loader."""
import copy
import hashlib
import json
import os
from pathlib import Path
import unittest
import own_context
import value_graph as VG
import run_capacity as R


class OriginalLoaderControl(unittest.TestCase):
    def test_actual_entry_mapping_and_original_six_source_loader(self):
        p=json.loads(Path(__file__).with_name("DRIVER_PROTOCOL.json").read_bytes())
        root=Path(os.environ["WSP_SEMANTIC_CONTROL_ROOT"])
        locations={"_semantic_"+key:(root/item["path"],item["sha256"])
                   for key,item in p["semantic_sources"].items()}
        supplied=R.semantic_pins(p,locations)
        for key,item in p["semantic_sources"].items():
            expected=dict(path=str(root/item["path"]),bytes=item["bytes"],sha256=item["sha256"])
            self.assertEqual(supplied[key],expected)
            raw=Path(expected["path"]).read_bytes()
            self.assertEqual((len(raw),hashlib.sha256(raw).hexdigest()),
                             (item["bytes"],item["sha256"]))
        before=dict(VG.WORK)
        missing={key:{field:value for field,value in item.items() if field!="bytes"}
                 for key,item in supplied.items()}
        with self.assertRaises(KeyError):own_context.load(missing)
        ctx=own_context.load(supplied)
        for name in ("NumpyPolicy","OwnTableLaw","WorldPolicy","checked_mm","public_features",
                     "history_features","initial","legal","successor","policy_value"):
            self.assertTrue(callable(getattr(ctx,name)))
        self.assertEqual(ctx.arithmetic_audit,
            dict(count=0,max_abs_difference=0.,max_input_abs=0.,max_output_abs=0.,nonfinite_count=0))
        self.assertEqual(VG.WORK,before)
        bad=copy.deepcopy(p);bad["semantic_sources"]["checked_replay"]["bytes"]+=1
        with self.assertRaisesRegex(ValueError,"source pin changed"):
            own_context.load(R.semantic_pins(bad,locations))
        self.assertEqual(VG.WORK,before)


if __name__=="__main__":unittest.main()
