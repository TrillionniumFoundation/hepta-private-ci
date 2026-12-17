"""Sharper analytic smooth-risk derivative bounds; primal equations unchanged."""
import numpy as np
from scipy.special import expit

from layer import Layer,QVI


def cost_bounds(contract):
    p=contract
    if p.delay<=0:
        raise ValueError("Strictly positive refractory delay is required")
    k=QVI.Solution(p).kappa
    missing=-np.expm1(-p.discount*p.delay)
    old=k*p.discount/(2*p.reward_slope*missing**3)
    improved=2*k*p.discount/(p.reward_slope*missing**2)
    return {"call":1/missing,"risk_old":old,"risk_improved":improved,
            "risk":min(old,improved),"boundary":p.discount/(p.reward_slope*missing)}


class TightLayer(Layer):
    """Same layer and adjoint, with the minimum of two proved global bounds."""
    def __init__(self,cells):
        super().__init__(cells)
        for i,cell in enumerate(self.cells):
            self.value_control_bounds[i,1]=expit(cell.control_limit)*cost_bounds(cell.contract)["risk"]
