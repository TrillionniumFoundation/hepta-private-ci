"""Exact predesigned L2 allowance for one nearest-box F32 storage pass."""
from fractions import Fraction as F
import math
import struct
import exact_numeric as exact
import matched_io as io


def upward_sqrt64(value):
    value=F(value)
    io.need(value==0 or F(1,1<<600)<=value<=F(1<<200),"bounded nonnegative preparation radicand")
    if value==0:return 0.0
    result=math.sqrt(float(value));steps=0
    while F.from_float(result)**2<value:
        result=math.nextafter(result,math.inf);steps+=1
        io.need(steps<=8,"bounded exact sqrt correction")
    while F.from_float(math.nextafter(result,-math.inf))**2>=value:
        result=math.nextafter(result,-math.inf);steps+=1
        io.need(steps<=8,"bounded exact sqrt correction")
    io.need(math.isfinite(result) and F.from_float(result)**2>=value,"exact upward sqrt bound")
    return result


def common_radius(parent, eta, available):
    """If x is in the exact common box and ball, storage obeys original R4.

    rho_i bounds half the largest F32 spacing over |x_i|<=|parent_i|+eta.
    Clipping RN32 to inward F32 endpoints is a nearest feasible grid point;
    therefore its distance to any x inside that continuous box is <=rho_i.
    With rho_bar>=sqrt(sum rho_i^2), ||stored-R_B||<=r+rho_bar.
    This is not a solver-tolerance bound; exact stored R4 remains mandatory.
    """
    eta,available=F(eta),F(available)
    io.need(len(parent)==49 and eta>=0 and available>=0,"frozen B49 geometry")
    epsilon=[exact.rn32_error_bound(abs(F(x))+eta) for x in parent]
    rho2=sum((x*x for x in epsilon),F(0))
    rho=upward_sqrt64(rho2);rho_exact=F.from_float(rho)
    io.need(rho_exact**2<=available,"nonempty conservative storage-safe radius required")
    radius=max(0.0,math.sqrt(float(available))-rho)
    corrections=0
    while (F.from_float(radius)+rho_exact)**2>available:
        radius=math.nextafter(radius,-math.inf);corrections+=1
        io.need(radius>=0 and corrections<=8,"bounded inward storage-safe radius correction")
    while (F.from_float(math.nextafter(radius,math.inf))+rho_exact)**2<=available:
        radius=math.nextafter(radius,math.inf);corrections+=1
        io.need(corrections<=8,"bounded radius maximality correction")
    bound=(F.from_float(radius)+rho_exact)**2
    io.need(bound<=available and math.isfinite(radius),"exact storage-safe radius inequality")
    return radius,{"epsilon49_exact":[str(x) for x in epsilon],"rho_squared_exact":str(rho2),
        "rho_upper_f64le_hex":struct.pack("<d",rho).hex(),"rho_upper_exact":str(rho_exact),
        "common_radius_f64le_hex":struct.pack("<d",radius).hex(),"common_radius_exact":str(F.from_float(radius)),
        "radius_plus_rho_squared_exact":str(bound),"available_B49_radius_squared_exact":str(available),
        "exact_squared_safety_inequality":True,"conditional_on_exact_common_continuous_membership":True,
        "solver_tolerance_is_not_a_proof":True,"largest_F64_radius_for_this_rho_upper":True,
        "radius_correction_steps":corrections,"target_dependent_margin_selection":False}
