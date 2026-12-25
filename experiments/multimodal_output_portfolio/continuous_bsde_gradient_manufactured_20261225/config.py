"""Frozen bounded periodic manufactured-gradient profile; no work at import."""
T=1.0
BETA=0.5
ETA=1.0
C0=0.7
THETA=(0.25,-0.35,0.2,0.15,-0.2,0.3)
NAMES=("encoder","drift","sigma","reward","head","policy")
GRIDS=(16,32,64,128)
FD_GRID=32
FD_STEPS=(2e-5,1e-5)
KINDS=("ndu","external")
OMISSIONS=NAMES
TOL_DISCRETE=8e-11
TOL_ADJOINT=2e-11
TOL_FD=3e-8
NEGATIVE_FLOOR=1e-7
VALUE_CONTINUOUS_FACTOR=4.0
GRAD_CONTINUOUS_FACTOR=16.0
RAW_LIMIT=64*1024*1024
ZIP_LIMIT=32*1024*1024
COOPERATIVE_SECONDS=110.0
LIMITS={"forward_calls":56,"tangent_calls":8,"adjoint_calls":20,
 "reference_calls":11,"coefficient_evaluations":56,
 "stencil_cells":397824,"tangent_cells":1797120,
 "adjoint_cells":324096,"terminal_points":2016,
 "readout_points":2016,"math_calls":200000}
EXPECTED={k:v for k,v in LIMITS.items() if k!="math_calls"}
