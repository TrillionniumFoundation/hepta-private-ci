# Route and derivative interface

The existing actual Q3 decoder uses initial c for text, current public h for other outputs, and h for the policy and state update. The old training surrogate used h for every text head. This postimage corrects that route in the training graph only; it leaves soft quality, soft feedback and continuous soft policy unchanged.

Let generator parameters be theta, fixed policy parameters phi, fixed input embedding e, and c=f_theta(e). With memory routing the text raw logits at any action depth use head_theta(c,sigma). A nontext raw head uses head_theta(h,sigma). The public transition still uses h and the smooth feedback of the output just produced. Therefore c is persistent state in the graph, not a detached constant.

For a differentiable point of the surrogate, a text occurrence contributes
dL/dtheta = (dL/draw) [partial_theta head + (partial_c head)(dc/dtheta)].
The same c is used by all text occurrences, so their derivatives add at the original initial-state tensor. Other paths through h, transition parameters, future nontext outputs and policy probabilities also remain present. Freezing the 115 policy words does not detach policy derivatives with respect to h.

The objective contains min and clamp operations; their PyTorch graph derivatives at ties or boundaries are the implementation's selected derivatives. The package does not assert classical differentiability there. Full-gradient comparisons use the same operators and fixed ordering on both sides.

The explicit H2 reference expands initial, first-action and last-action loops separately. Its terminal, quality and soft-feedback helpers deliberately have the same definitions as the old source. It validates route/control flow and gradient accumulation, not an independent quality metric or a global optimizer.

For the fixed analytic probe, all input masks are one and c_j=tanh(u_j). A direct text logit has derivative W_j(1-c_j^2) with respect to the corresponding adapter bias. For sigma +/-1, private_j=tanh(c_j+sigma*delta_j), giving the extra factor (1-private_j^2). The expected formula uses observed F32 c/private/W values and a fixed observed-error tolerance. No finite-difference step or feature is chosen from development data.

The real propose caller now passes its keyword-only text_route into soft_partition. The validation enters that actual caller for three routes and stops at a restored-in-finally forwarding sentry before loss/backprop/proposal. Separate real loss/autograd runs exercise the branch without invoking the proposal or Hildreth solver. Successful caller forwarding is not claimed to be a real optimizer-step validation.

All actual inference, development observations, prior failures, CE interval rules, integer-policy map and acceptance gates remain unchanged. No new candidate or functional model is accepted by this test. A later generator experiment must explicitly pass text-initial-memory-v1, reconstruct the actual trees, bind the new model source in its functional identity, and evaluate its stated gate.

For the current accepted training state, the uniform canonical text quality is exactly one. The original strict-all-B predicate requires every one of four qualities to increase strictly, so another generator cannot pass that historical predicate. A later policy-law or context-quality nonregression/floor protocol must be a new version with its own frozen measure and thresholds; this routing validation does not grant such a change.
