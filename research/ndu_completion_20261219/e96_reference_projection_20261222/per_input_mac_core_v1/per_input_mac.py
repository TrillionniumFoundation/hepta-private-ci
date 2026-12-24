"""Recover per-input derivatives of the same saved anchored MAC reference; zero AD."""
from e96_arithmetic import need, record

N, OLD, NEW = 512, 64, 32


class PerInputMAC:
    def __init__(self, cost, arithmetic, ids):
        need(len(ids) == len(set(ids)) == N and all(type(v) is int for v in ids),
             "fixed_complete_MAC_ID_order")
        self.cost, self.ar, self.ids = cost, arithmetic, tuple(ids)
        self.rows, self.finished, self.values = 0, False, []
        self.totals = [arithmetic.zero] * (OLD + NEW)
        self.weighted = [[arithmetic.mul(cost.coefficient[j], cost.weight[j][k])
                          for k in range(NEW)] for j in range(OLD)]

    def add(self, row, hidden, anchors):
        need(not self.finished and self.rows < N and row["input_index"] == self.rows
             and row["identifier"] == self.ids[self.rows], "same_MAC_row_before_add")
        # Fractions and dyadic tuples are immutable; copy the lists before the original update.
        before_old = list(self.cost.old)
        before_cross = [list(v) for v in self.cost.cross]
        self.cost.add(row, hidden, anchors)
        a = self.ar
        old = [a.dsub(self.cost.old[j], before_old[j]) for j in range(OLD)]
        cross = [[a.dsub(self.cost.cross[j][k], before_cross[j][k])
                  for k in range(NEW)] for j in range(OLD)]
        values = [a.mul(3200, a.mul(self.cost.coefficient[j], a.to_fraction(old[j])))
                  for j in range(OLD)]
        for k in range(NEW):
            total = a.zero
            for j in range(OLD):
                total = a.add(total, a.mul(self.weighted[j][k], a.to_fraction(cross[j][k])))
            values.append(a.mul(3200, total))
        for k, value in enumerate(values):
            self.totals[k] = a.add(self.totals[k], value)
        self.values.append(values)
        self.rows += 1
        return dict(schema="hepta.e96.saved-per-input-anchored-MAC.v1", input_index=self.rows-1,
            identifier=self.ids[self.rows-1], derivative=[record(v) for v in values],
            coordinate_order=["theta.image_refiner__2__bias[64]", "theta.image_refiner__0__bias[32]"],
            definition="Derivative of the original anchored cost extension at the saved original point.",
            integer_qplus_gradient_claimed=False, new_forward_calls=0, new_AD_calls=0)

    def finish(self, original):
        need(not self.finished and self.rows == N, "all_per_input_MAC_rows")
        new, proof = self.cost.finish()
        mean = [self.ar.div(v, N) for v in self.totals]
        expected = original["old_cost_gradient"] + original["new_cost_gradient"]
        need(len(expected) == OLD+NEW
             and mean == [self.ar.parse(v) for v in expected], "exact_96_mean_back_to_original_MAC")
        self.finished = True
        return new, proof, dict(rows=N, exact_all_96_mean_equal=True,
            mean=[record(v) for v in mean], original_cost_definition_unchanged=True,
            integer_qplus_gradient_claimed=False, new_forward_calls=0, new_AD_calls=0)
