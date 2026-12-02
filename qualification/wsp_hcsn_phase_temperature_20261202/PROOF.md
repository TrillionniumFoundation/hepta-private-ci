# Positive power-of-two head calibration with actual-word checks

This follow-up addresses the NLL tradeoff in the already completed, fully reported three-arm experiment. It does not replace those outcomes. Each arm is calibrated separately using training labels only, over the same fixed nine multipliers. Previously disclosed test labels remain evaluation data and do not choose the multiplier. There is no new independent holdout.

## Real arithmetic

For a>0, multiplying every readout weight and bias by a multiplies every logit by a and preserves all pairwise orderings, including ties. Cross entropy on fixed logits is F(a)=mean(logsumexp(a*l)-a*l_y). Its second derivative is the mean softmax-weighted variance of l, hence nonnegative. Calibration can change probability quality while leaving the classification boundary fixed. This experiment uses a fixed finite grid, not derivative training or a claim of exact continuous optimization.

## A precise floating-point condition

The actual reader computes each 48-term output by repeated F32 mul_add and then adds its F32 bias. Let every fixed feature, weight and bias be an exactly represented dyadic. A normal F32 word with exponent field E has an integer-significand representation m*2^(E-150); a nonzero subnormal has exponent -149. Zero terms are ignored when finding a lower lattice exponent.

Choose emin no larger than every product exponent and bias exponent. Every exact product, partial sum, rounded accumulator and bias sum is an integer multiple of 2^emin. Rounding preserves this lattice: if the destination spacing is smaller, the lattice value is already representable; if it is larger, every destination is a multiple of the lattice spacing. Nonzero intermediates therefore have magnitude at least2^emin.

Use a positive sum S=sum|w*h|+|b| to bound all partial sums. Each F32 product is exact in F64. At most100 F64 operations are conservatively enclosed by nextafter(Shat*(1+2^-40),+inf); twice this bound covers the F32 accumulation error with ample margin for the48-term computation. Require the original and chosen scaled lower lattice exponent >=-125 and the scaled upper bound <=2^126.

Within this strictly normal finite window, RN32(2^k z)=2^k RN32(z). Induction over the same mul_add and final bias sequence then proves exact scaled logits for a=2^k. All scaled parameter words must separately pass inverse ldexp bit equality. This is a conditional theorem for the feature domain checked. It is not an assertion that arbitrary unseen inputs always meet the same bounds.

## Executable gates

Extract actual parent logits on all7,494 training traces using the unchanged frozen native reader. Evaluate nine stable F64 NLL values per parent and choose by(loss,abs(k),k). Check the range proof on the already retained actual native training features. If the chosen profile fails a prerequisite, stop; do not choose a different exponent.

Serialize all three calibrated heads and seal their hashes before evaluating the selected candidates. Execute full native train and test forwards. Require every output F32 bit to equal ldexp of the corresponding parent's actual logit, every class to remain unchanged, and every event count to remain unchanged. Test-side equality is an actual-word observation, independently of the training-domain proof.

Record all training grid losses, all selected multipliers, every test outcome, requested/completed forward counts, prefix identity, changed word counts, and exact inverse. The first inverse returns the corresponding parent arm; composing the original frozen inverse must recover the original KEEP file. No model is promoted. A calibrated direct head still inherits its parent's old-correct breaks; probability calibration cannot repair those classifications.
