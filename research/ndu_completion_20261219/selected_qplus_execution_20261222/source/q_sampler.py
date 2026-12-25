"""Fresh high 52 bits per visited node; directed cells are labelled witnesses."""
import copy
import time

import numpy as np

from cost_trace import finite, hex64, need
from positive_midpoint import compile_positive_midpoint, select_cell

PREFIX, Q = (20261222, 1), 1 << 52
WITNESSES = {
    "STOP": (("p0", 0), ("actor0", 0)),
    "T": (("p0", 0), ("actor0", 1), ("pt", 1), ("actorT", 0)),
    "TI": (("p0", 0), ("actor0", 1), ("pt", 1), ("actorT", 2)),
    "I": (("p0", 0), ("actor0", 2), ("actorI", 0)),
    "IT": (("p0", 0), ("actor0", 2), ("actorI", 1), ("pit", 1)),
}


class QSampler:
    def __init__(self, seed, input_id, record, witness=None):
        need(seed in (7103, 8207, 9301) and type(input_id) is int and 0 <= input_id < 1 << 32,
             "sampler_identity")
        need(witness is None or witness in WITNESSES, "witness_route")
        self.record, self.witness = record, witness
        self.draws = record.setdefault("draws", [])
        self.rng = None if witness else np.random.PCG64(np.random.SeedSequence([*PREFIX, seed, input_id]))
        record.update(sampling_mode="directed_cell_witness" if witness else "pcg64_high52",
                      seed_sequence=None if witness else [*PREFIX, seed, input_id], witness=witness,
                      initial_rng=None if witness else copy.deepcopy(self.rng.state))

    def draw(self, probability, name):
        finite(probability, name)
        width = 3 if name.startswith("actor") else 10
        need(probability.numel() == width and len(self.draws) < 4, "draw_layout_or_limit")
        values = [float(v) for v in probability.reshape(-1)]
        row = dict(index=len(self.draws), name=name, probability_f64_le_hex=hex64(probability),
                   probability=values, returned=False)
        self.draws.append(row)
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            table = compile_positive_midpoint(values, Q)
            row["compiled"] = table
            if self.witness:
                expected_name, chosen = WITNESSES[self.witness][row["index"]]
                need(name == expected_name and table["counts"][chosen] > 0, "witness_positive_support")
                cell = 0 if chosen == 0 else table["boundaries"][chosen - 1]
                row.update(raw_u64=None, rng_before=None, rng_after=None)
            else:
                row["rng_before"] = copy.deepcopy(self.rng.state)
                word = int(self.rng.random_raw())
                cell = word >> 12
                row.update(raw_u64=word, rng_after=copy.deepcopy(self.rng.state))
            selected = select_cell(table, cell)
            if self.witness:
                need(selected == chosen, "witness_cell_selection")
            row.update(cell=cell, selected=selected, returned=True)
            return selected
        except BaseException as error:
            row["error_type"] = type(error).__name__
            raise
        finally:
            row.update(wall_ns=time.perf_counter_ns() - wall, cpu_ns=time.process_time_ns() - cpu)

    def snapshot(self):
        self.record["final_rng"] = None if self.rng is None else copy.deepcopy(self.rng.state)

    def finish(self, route):
        if self.witness:
            need(route == self.witness and len(self.draws) == len(WITNESSES[route]), "complete_witness")
        need(all(row["returned"] for row in self.draws), "all_selected_nodes_complete")
        self.snapshot()
