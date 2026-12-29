# Continuous full-network reverse adjoint

Let a=2^(-1/2). For layer l and event t, x is the layer input, r=sqrt(mean(x_i^2)+epsilon), n=x/r. The three affine preactivations are d=W_d n+b_d, u=W_t n+b_t, z=W_g n+b_g. The verified scalar flow produces b+,r+ (ready state) from d,u and b-,r-. Write its state map as b+=db*b-+g*r-+rb, r+=da*r-+ra. Gate s=sigmoid(z), boundary c=6*(b+-3/8), mix m=c*s, and x+=x+a*(W_o*m+b_o). Seven affine heads read x after layer 1.

The loss is the sum of all squared head errors divided by 2T. For implementation, first differentiate the unnormalized half-square sum; divide all gradient and boundary/input cotangents by T at the end.

For each event in reverse order, initialize the hidden cotangent with the sum of W_head^T*error and accumulate each head weight gradient error outer x_final and bias error. For each layer in reverse order:

1. q=a*bar(x+); accumulate dW_o=q outer m, db_o=q. Set bar(m)=W_o^T*q. The direct residual carries bar(x+) to bar(x).
2. Combine future recurrent cotangents: B=bar(b+)_future+6*s*bar(m), R=bar(ready+)_future. Set bar(z)=bar(m)*c*s*(1-s).
3. Local drive and time derivatives are the verified 2-by-2 continuous scalar partials. Set bar(d)=B*b_d+R*ready_d and bar(u)=B*b_u+R*ready_u. These are derivatives at fixed pre-state; do not fold parameter history into these local partials.
4. Accumulate drive/time/gate affine weight gradients bar(pre) outer n and biases bar(pre). The normalized-input cotangent is U=W_d^T*bar(d)+W_t^T*bar(u)+W_g^T*bar(z).
5. The exact RMS Jacobian is symmetric. Its pullback is bar(x)_norm=(U-n*mean(n*U))/r. Add the residual cotangent from step 1.
6. The prior-state cotangent is (db*B, g*B+da*R). If this event resets state, replace this prior-state cotangent by zero; otherwise carry it into the preceding event.

After layer 0, accumulate input-projection gradients bar(x0) outer features and bias bar(x0), and feature cotangent W_input^T*bar(x0). No parameter derivative of the initial state is added: initial state is an independent input. At the end, the carried state cotangents are the derivative with respect to initial state.

All 32 parameter blocks contribute through this chain. In particular, gate, out and input projections cannot be omitted while calling the result full-network credit. The local last-layer drive/time eligibility from the previous stage is sufficient only because its normalized inputs are independent of those selected parameters. That simplification does not apply to the new full parameter set.

Reset acts on both layers' b/ready states. Clearing only the b cotangent, only the last layer, or only an eligibility buffer is incorrect. The exact decomposition for a split loss requires the prefix terminal-state cotangent from the suffix; this version does not expose a terminal-seed ABI and therefore makes no general split-BPTT claim. Its all-reset composition check is valid because all cross-event state paths are explicitly cut.
