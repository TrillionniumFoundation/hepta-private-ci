# Model-error bounds V1 independent static review

Outcome: GO for the first frozen Colab CPU qualification. This review did not execute bounds.py, its references, or its qualifier.

Reviewed all four Python sources, the complete protocol/theory, the source manifest, and reference pins. The seven scientific sources match manifest 5840761523d822bedaf4f7905eaf2181016b55db7b0cca1225345f1c381e52bd. All eight prior-source pins and the revised tail-document pin match local retained bytes. The eight-member source archive is 15,346 bytes with SHA-256 963887323ecf7215d4a61feafaf26933e9975f8c5dc3b0f9ed69b23641e77149.

The bound uses the probability that complete visible histories remain coupled, not a product of marginal one-step prediction accuracy. The uniform conditions cover all policy-visible next inputs; the attaining good/bad witness keeps evaluation cost hidden from policy. Zero-probability histories have a completed common bad-state kernel. The same admissible history-policy class and shared randomness are necessary for the policy and optimal-value comparisons.

For H+1 stages, the formula is C*S_H(gamma) - (C-e_c)*S_H(gamma*(1-e_p)). The independent reference updates two-state mass literally. Its infinite witness solves two Bellman equations, including the remaining value from the terminal distribution. Action regret requires two model-error terms; the 12 three-action examples expose the failure of using one term. The true-cost floor improves only the tail width in action_bounds; no tighter model-error premise is silently substituted.

Input Fractions are strict, horizon is bounded by 64, and checked scalar limits are 4096 bits. Gamma=1 is accepted only for finite targets. The geometric helper and the weighted comparison have bounded loops, with no general planning solver. The computed-q rejection has legal 4096-bit inputs and a 4097-bit derived denominator.

Static count arithmetic agrees: 3*6*6*5*8 = 4,320 grid cases; the horizon lengths sum to 135, giving 72,900 literal stage updates. 3,456 grid cases have gamma<1; 864 gamma=1 cases reject each infinite API. With 12 counterexamples, 2 zero-cap cases, and 26 input/resource rejects, the retained stream contains 4,360 records.

The qualifier creates a fresh output, checks frozen source bytes before and after, records ordinary failures without retry, and preserves partial progress. This establishes numerical implementation qualification if execution passes; it does not estimate real uniform TV, qualify a fitted world model, establish MEM benefit, or perform any owner/native/training call.
