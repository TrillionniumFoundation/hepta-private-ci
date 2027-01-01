"""Prepared pure-function wiring only; no file reader, run, controls, or model.
Caller must bind future Schur success/source/output and the original input bytes.
rounder must be the unchanged 59b22bce... round_binary32_exact function.
"""
from fractions import Fraction

def analyze_joint_storage(optimum, parent_raw, H_units, q_units,
                          ideal_half_energy, rounder, trace=None):
    """H_units is 76 rows of 128 F32 units (old protect, teacher, exposed).
    q_units is 3x76 in 2^-298 units, from the unchanged frozen D.
    This function does not authenticate external lineage or ideal feasibility.
    """
    if trace is None:
        trace = {}
    if type(trace) is not dict or trace:
        raise ValueError("EMPTY_TRACE")
    trace.update(status="entered", rne_attempted=0, rne_returned=0, rne_finite=0,
      parent_words_decoded=0, new_words_decoded=0, exact_error_checks=0,
      dot_products=0, dot_additions=0, residual_subtractions=0,
      update_subtractions=0, energy_squares=0, energy_additions=0,
      bound_squares=0, bound_additions=0, inequality_checks=0,
      model_calls=0, solver_calls=0, npz_decodes=0, old_controls_replayed=0)
    def need(ok, code):
        if not ok:
            raise ValueError(code)
    def frac_bits(value, cap):
        need(type(value) is Fraction and
             max(abs(value.numerator).bit_length(),value.denominator.bit_length()) <= cap,
             "FRACTION_CAP")
        return value
    def integer(value, cap):
        need(type(value) is int and abs(value).bit_length() <= cap,"INTEGER_CAP")
        return value
    def units(word):
        exponent,mantissa = (word >> 23)&255,word&0x7fffff
        need(exponent != 255,"FINITE_F32_REQUIRED")
        value = mantissa if exponent == 0 else (0x800000|mantissa) << (exponent-1)
        return -value if word >> 31 else value
    try:
        need(type(parent_raw) is bytes and len(parent_raw) == 1536,"PARENT_BYTES")
        need(type(optimum) in (tuple,list) and len(optimum) == 3 and
             all(type(row) in (tuple,list) and len(row) == 128 for row in optimum),
             "OPTIMUM_SHAPE")
        need(type(H_units) in (tuple,list) and len(H_units) == 76 and
             all(type(row) in (tuple,list) and len(row) == 128 for row in H_units),
             "FEATURE_SHAPE")
        for row in H_units:
            for value in row:
                integer(value,277)
        need(type(q_units) in (tuple,list) and len(q_units) == 3 and
             all(type(row) in (tuple,list) and len(row) == 76 for row in q_units),
             "TARGET_SHAPE")
        for row in q_units:
            for i,value in enumerate(row):
                integer(value,302)
                need(32 <= i < 44 or value == 0,"PROTECTED_TARGET_ZERO")
        frac_bits(ideal_half_energy,32768)
        need(ideal_half_energy >= 0,"IDEAL_ENERGY_NONNEGATIVE")
        parent_words,parent_units = [],[]
        for i in range(384):
            word = int.from_bytes(parent_raw[4*i:4*i+4],"little")
            parent_words.append(word)
            parent_units.append(units(word))
            trace["parent_words_decoded"] += 1
        new_words,new_units,bound_units,bound_powers = [],[],[],[]
        row_max_error = [Fraction(0) for unused in range(3)]
        bound_squared_units = 0
        for h in range(3):
            for coordinate in range(128):
                index = h*128+coordinate
                exact = frac_bits(optimum[h][coordinate],32768)
                trace["rne_attempted"] += 1
                record = rounder(exact,zero_sign=int(parent_words[index] == 0x80000000))
                trace["rne_returned"] += 1
                need(record["status"] == "finite","RNE_OVERFLOW")
                word = record["bits"]
                need(type(word) is int and 0 <= word < (1 << 32),"RNE_WORD")
                value_units = units(word)
                trace["new_words_decoded"] += 1
                value = Fraction(value_units,1 << 149)
                error = frac_bits(value-exact,33046)
                need(record["value"] == value and record["error"] == error,"RNE_RETURN_BINDING")
                exponent = (word >> 23)&255
                b_units = 1 << (max(exponent,1)-1)
                b = Fraction(b_units,1 << 150)
                need(abs(error) <= b,"RNE_ERROR_ENVELOPE")
                trace["exact_error_checks"] += 1
                row_max_error[h] = max(row_max_error[h],abs(error))
                new_words.append(word)
                new_units.append(value_units)
                bound_units.append(b_units)
                bound_powers.append(max(exponent,1)-151)
                square = integer(b_units*b_units,507)
                trace["bound_squares"] += 1
                bound_squared_units = integer(bound_squared_units+square,515)
                trace["bound_additions"] += 1
                trace["rne_finite"] += 1
        update = []
        energy_units = 0
        for new,parent in zip(new_units,parent_units):
            diff = integer(new-parent,278)
            trace["update_subtractions"] += 1
            update.append(diff)
            square = integer(diff*diff,556)
            trace["energy_squares"] += 1
            energy_units = integer(energy_units+square,565)
            trace["energy_additions"] += 1
        residuals,envelopes = [],[]
        for h in range(3):
            rr,bb = [],[]
            for i,feature in enumerate(H_units):
                total,envelope = 0,0
                for coordinate,x in enumerate(feature):
                    index = h*128+coordinate
                    product = integer(update[index]*x,555)
                    trace["dot_products"] += 1
                    total = integer(total+product,562)
                    trace["dot_additions"] += 1
                    product = integer(bound_units[index]*abs(x),530)
                    trace["dot_products"] += 1
                    envelope = integer(envelope+product,537)
                    trace["dot_additions"] += 1
                residual = integer(total-q_units[h][i],563)
                trace["residual_subtractions"] += 1
                # Uses sealed X*H=Bbar; failing this is a binding/arithmetic failure.
                need(2*abs(residual) <= envelope,"RESIDUAL_WITHIN_ROUNDING_ENVELOPE")
                trace["inequality_checks"] += 1
                rr.append(residual)
                bb.append(envelope)
            residuals.append(rr)
            envelopes.append(bb)
        stored_energy = Fraction(energy_units,1 << 299)
        gap = frac_bits(stored_energy-ideal_half_energy,33334)
        Q = Fraction(bound_squared_units,1 << 300)
        excess = frac_bits(abs(gap)-Q/2,65536)
        energy_bound = True
        if excess > 0:
            left = frac_bits(excess*excess,131072)
            right = frac_bits(2*ideal_half_energy*Q,65536)
            energy_bound = left <= right
        need(energy_bound,"ENERGY_ROUNDING_ENVELOPE")
        trace["inequality_checks"] += 1
        equality = all(x == 0 for row in residuals for x in row)
        need(not equality or gap >= 0,"FEASIBLE_OPTIMUM_GAP")
        protected = tuple(range(32))+tuple(range(44,76))
        passes = [[5000*abs(row[i]) <= (1 << 298) for i in protected]
                  for row in residuals]
        bounds_pass = [[5000*row[i] <= (1 << 299) for i in protected]
                       for row in envelopes]
        raw = b"".join(word.to_bytes(4,"little") for word in new_words)
        need(len(raw) == 1536 and trace["rne_finite"] == 384 and
             trace["dot_products"] == trace["dot_additions"] == 58368 and
             trace["residual_subtractions"] == 228 and trace["exact_error_checks"] == 384,
             "FINAL_COUNTS")
        result = {
          "schema":"pft.joint76.storage-draft-result.v1",
          "raw_rows":raw,"shape":[3,128],"dtype":"ieee754-binary32-little-endian",
          "column_order":"old protect32, original teacher12, exposed parent32",
          "residual_unit_power":-298,
          "all_228_residual_numerators":residuals,
          "rounding_envelope_unit_power":-299,
          "all_228_rounding_envelope_numerators":envelopes,
          "rounding_error_half_ulp_powers":bound_powers,
          "max_exact_abs_error_per_row":row_max_error,
          "rounding_l2_squared_upper":Q,
          "stored_half_squared_update":stored_energy,
          "inherited_ideal_half_squared_update":ideal_half_energy,
          "stored_minus_ideal_signed_difference":gap,
          "optimum_gap_only_if_all_exact_equalities":gap if equality else None,
          "all_228_equalities_exact":equality,
          "all_192_protection_STORED_residual_le_1_over_5000":all(map(all,passes)),
          "protection_STORED_pass_matrix":passes,
          "protection_half_ulp_sufficient_bound_pass_matrix":bounds_pass,
          "teacher_score_tolerance":None,
          "teacher_native_margin":None,"native_argmax":None,
          "native_protection":None,"candidate_installed":False,
          "word_differences_from_parent":sum(a != b for a,b in zip(new_words,parent_words)),
          "zero_policy":"exact zero keeps parent negative zero only; otherwise +0",
          "external_lineage_independently_verified_here":False,
          "ideal_energy_and_EH_identity_use_sealed_joint_feasibility":True,
          "scope":"stored-real diagnostics; no new holdout or native or optimal-F32 claim"}
        trace["status"] = "returned"
        return result
    except BaseException as error:
        trace.update(status="failed",error_type=type(error).__name__)
        raise
