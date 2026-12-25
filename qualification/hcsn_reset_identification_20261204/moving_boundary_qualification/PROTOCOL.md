# Moving-boundary finite-law and complete-gradient qualification

This protocol is frozen before the new program is executed. It extends the already published fixed-wall dynamic qualification; its earlier results are development information, not new blinded evidence. No labels, training, GPU job, optimizer, endpoint selection, or parameter sweep is used here.

## Scientific contract

The existing original-price force, reset, diffusion, upper reflection and reward functions are unchanged. There are two cells, 104 active nodes, a delayed refractory queue of duration h=.05, and a three-second horizon. Active probabilities use the existing fitted positive rates and an implicit conservative killed step; the released queue mass is injected after that step. This queue has earliest event-to-event duration h+dt and converges toward a hard refractory as dt decreases. It is not claimed to be the exact continuous diffusion or exact hard-delay law at finite dt.

Write beta=D/M=.004/1.3 and s=log(B)/beta. The fixed physical rest anchor and boundary reference are both zero, and physical leak a=1. Each cell has a positive boundary B=exp(beta*s). With row-major observation vector m=(z1,A1,B1,z2,A2,B2), define

    v = -gamma*s + b_boundary + K_dimensionless @ m
    u = b_input + amplitude*sin(2*pi*t/1.7) + step(t)
        + J_dimensionless @ m + (Id-U) @ s + v
    s_next = s + dt*v

The physical matrices in MOVING_BOUNDARY_CONTRACT.md are J=-beta*J_dimensionless and K=beta*K_dimensionless, while U is already physical. Thus ell=beta*s, ell_dot=beta*v and the generator input is exactly

    I_effective = .48-beta*external-beta*J_dimensionless@m
                  +U@ell-ell-ell_dot = .48-beta*u.

The signal ell (or equivalently B in fixed units) is transmitted through U; the anchor fixes the static scale ambiguity. These are controller-generated neural thresholds with price-derived forces. No claim is made that the original fixed-coupon financial value is a solution of a new moving-boundary financial optimal-stopping problem.

Between Euler nodes, interpret ell as the piecewise linear interpolation with the frozen step velocity; it is absolutely continuous and has no artificial jump that sweeps probability mass across a threshold. The relative generator uses its left-node effective drift, so this is still a first-order time discretization of the continuous contract.

The 40 parameters and all their initial values appear explicitly in BASE_THETA and PARAMETER_BLOCKS. They include input biases/amplitudes, both feedback matrices, all four U entries, boundary biases/decays, initial boundary values, and the two forced inputs defining complete initial active/age distributions. Boundary gamma is positive. All finite differences keep it positive; no projection, clipping or post-result adjustment is permitted. Initial relative law is the existing discrete forced stationary family, not equilibrium of the whole feedback system. Parameter dependence of that family is differentiated.

## Loss and derivative qualification

The fixed artificial loss is a time-integrated squared observation error plus squared scaled-boundary error with coefficient .01, and the same terminal errors without dt. The observation target is the original predeclared target; the boundary target is (.5,-.25)+sin(t)*(.2,.15). It is a smooth numerical functional for checking credit assignment, not a dataset or task-performance result.

Primary dt=.01. Central differences at every one of the 40 parameters use epsilon in [1e-3,1e-4,1e-5], always retaining both scalar losses. The sole primary gradient gate is absolute maximum error <=1e-6 at the preselected middle epsilon 1e-4. The adjacent epsilon results are diagnostics and cannot replace the primary result after observation.

The analytic reverse chain first obtains each u cotangent from the killed generator and event transfer. It then adds u_bar to the boundary-velocity cotangent, adds (Id-U)^T u_bar to the old boundary state, and differentiates the filter and its update. The complete initial active/age derivatives and initial boundary credit are included. Two deliberately incorrect derivatives use the same forward trajectory: one omits u's boundary-velocity chain, and the other omits the direct (Id-U) old-boundary chain. Each must differ from the primary finite difference by at least 1e-7 in maximum absolute error, confirming that this qualification can detect both omissions.

Other primary gates, all declared in advance:

- Across dt=.01,.005,.0025: absolute mass error <=1e-10; state minimum >=-1e-13; rate minimum >=0.
- Every observation is finite and lies in [-1e-13,1+1e-13]. Every B is finite and strictly positive.
- The independently evaluated physical-coordinate identity error is <=5e-15.
- The primary trajectory's physical log-boundary moves at least 1e-4 from its initial value.

All three time resolutions retain observations, boundary states/velocities, generator inputs, event masses and complete final distributions. The primary resolution additionally retains every active and age probability vector. Common-time output/boundary differences and cumulative event-count differences are reported without a fitted order or continuum certificate. Each grid initializes its own discrete forced stationary law; that initialization differs by O(dt).

## Execution and provenance

One CPU execution, one numerical thread, maximum 180 seconds on the existing HeptaRuntime CPU environment, after source/protocol and all imported dependencies have been SHA256 sealed and committed. No package installation, retry with modified scientific settings, or adaptive finite-difference selection is allowed. An environmental failure before science may be repaired using the exact frozen program and recorded as such. If a scientific gate fails, retain the failure and design any future study as a separately declared version.

Original results.json and arrays.npz bytes, standard output, execution receipts and environment identity are preserved. Files above the existing 512000-byte repository limit are split as original byte ranges no larger than 400000 bytes, with part and restored whole SHA256; the limit remains unchanged. Runtime is main-entry through array writing/hash, before final JSON, excluding imports and remote lifecycle. This is derivative qualification with zero training steps, not a training-speed benchmark.
