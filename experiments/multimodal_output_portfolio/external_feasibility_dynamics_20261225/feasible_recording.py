"""Retain named losses and all requested reverse results without extra model calls."""
import numpy as np
from recording import Store,write_json

class FeasibleStore(Store):
    def assessment(self,name,value,anchor,reference,*,full=False):
        result = super().assessment(name,value,anchor,reference,full=full)
        directory = self.root/name
        external = getattr(value,"external_objective",None)
        if external is not None:
            np.save(directory/"external_terminal_weights.npy",external.terminal_weights,allow_pickle=False)
            write_json(directory/"objective_identity.json",{
                "external_loss":external.loss,"ndu_loss":value.objective.loss,
                "gradient_objective_kind":value.metrics["gradient_objective_kind"],
                "gradient_targets":value.metrics["gradient_targets"],
                "parameters_sha256":value.metrics["parameters_sha256"],
                "external_definition":"pooled physical n-by-21 path logmoment divided by eta",
                "ndu_definition":"original weighted nonentropic recursive loss"})
        for target,gradient in getattr(value,"named_gradients",{}).items():
            np.savez_compressed(directory/("named_"+target+"_gradient.npz"),
                input_bar=value.named_input_bars[target],
                **{"parameter_"+key:array for key,array in gradient.items()})
            write_json(directory/("named_"+target+"_diagnostics.json"),
                       value.named_gradient_diagnostics[target])
        return result
