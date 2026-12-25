"""Reuse the already verified bounded writer; only five stream names change."""
import hashlib
from exact_cost import need
from npz_cheap_io import Outputs as PriorOutputs

EXPECTED_STREAMS={"7103_k4_NEW_CE_ROWS.jsonl","8207_k5_NEW_CE_ROWS.jsonl",
                  "9301_k4_NEW_CE_ROWS.jsonl","NPZ_MEMBERS.jsonl","PROGRESS.jsonl"}


class Outputs(PriorOutputs):
    def open_rows(self,name):
        need(name in EXPECTED_STREAMS and name not in self.active and name not in self.files,
             "unique_fixed_new_CE_stream")
        self.active[name]=dict(stream=(self.root/name).open("xb",buffering=0),bytes=0,records=0,
                               hash=hashlib.sha256(),close_attempted=False)
