"""Same exact interpreter; verify all eight-file output words before any dot."""
from stdlib_binary64_profile import qualify, check_word
from oof_input_binding import OOF_NAMES, WORD_COUNT


def qualify_oof(parameter_words, bound):
    result = qualify(parameter_words)
    arrays = []
    for name,array in zip(OOF_NAMES,bound.outputs):
        complete = 0
        for word in array.words:
            check_word(word,result["counters"])
            complete += 1
        arrays.append({"array":name,"completed_words":complete})
    if (len(arrays) != 4 or sum(x["completed_words"] for x in arrays) != WORD_COUNT
            or result["counters"]["word_comparisons_completed"] != WORD_COUNT+13):
        raise ValueError("all four original output arrays qualified")
    result.update(schema="hepta.oof-stdlib-word-qualification.v1",
                  actual_input_arrays=arrays,
                  output_path="alpha_times_stored_post_tanh_output",
                  head_scaling_equivalence_claimed=False)
    return result
