"""Declared synthetic finite laws; no model, training bank or observed media."""
BASE = dict(h=0.4, rho=0.7, lam=0.25, beta=0.35, c=0.04)
ZERO = dict(h=0.0, rho=0.0, lam=0.0, beta=0.0, c=0.0)
CASES = [
    dict(name="normalized_finite_law_all_parameters", kind="finite",
        profile=BASE, direction=dict(h=0.09,rho=-0.06,lam=0.05,beta=0.04,c=-0.02),
        atoms=[-0.8,-0.3,-0.55], atom_direction=[0.12,-0.08,0.05],
        weights=[2.0,3.0,5.0], weight_direction=[0.2,-0.1,0.15]),
    dict(name="parallel_marks_all_parameters", kind="euler",
        profile=BASE, direction=dict(h=0.08,rho=-0.04,lam=0.03,beta=0.025,c=0.012),
        values=[-0.65,-0.25,-0.42], value_direction=[0.1,-0.04,0.07],
        source=0, destinations=[1,0,2], rates=[0.4,0.25,0.3],
        rate_direction=[0.06,-0.03,0.02], fees=[0.12,0.2,0.06],
        fee_direction=[0.02,-0.05,0.03]),
    dict(name="physical_h_in_probability_and_implicit_node", kind="euler",
        profile=BASE, direction=dict(ZERO,h=1.0),
        values=[-0.65,-0.25,-0.42], value_direction=[0.0,0.0,0.0],
        source=0, destinations=[1,0,2], rates=[0.4,0.25,0.3],
        rate_direction=[0.0,0.0,0.0], fees=[0.12,0.2,0.06],
        fee_direction=[0.0,0.0,0.0]),
    dict(name="random_same_state_fee", kind="euler",
        profile=BASE, direction=ZERO, values=[-0.6], value_direction=[0.0],
        source=0, destinations=[0], rates=[0.7], rate_direction=[0.0],
        fees=[0.23], fee_direction=[0.1]),
    dict(name="three_stages_fixed_total_time", kind="recursive",
        profile=dict(h=0.25,rho=0.8,lam=0.22,beta=0.27,c=0.025),
        direction=dict(h=0.0,rho=0.03,lam=-0.02,beta=0.04,c=0.008),
        steps=[0.25,0.25,0.5], step_direction=[0.03125,-0.015625,-0.015625],
        terminal=[-0.7,-0.25], terminal_direction=[0.12,-0.05],
        transitions=[
            dict(source=0,destinations=[0,1],rates=[0.18,0.42],
                 rate_direction=[0.02,-0.04],fees=[0.09,0.12],fee_direction=[0.01,-0.015]),
            dict(source=1,destinations=[0,1],rates=[0.31,0.16],
                 rate_direction=[0.03,0.01],fees=[0.15,0.04],fee_direction=[0.025,0.005])])
]
STEP_EXPONENTS = [3,5,7,9,11,13,15,17]

