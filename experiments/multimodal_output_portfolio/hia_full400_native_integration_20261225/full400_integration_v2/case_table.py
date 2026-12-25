"""Enumerate only consumed u4 prefixes and selected innovation support.

This reads an already retained public export. It never executes a physical
model, chooses a winning policy, or claims to certify a random generator.
"""
from collections import Counter


def cases(context):
    rows = []

    def emit(key, path, buckets, uniforms, mass):
        decisions = buckets + ((0,) if len(path) == 2 else ())
        codes, returned_words = [], []
        for generation, bucket in enumerate(decisions):
            budget, horizon = 39-18*generation, 2-generation
            action = path[generation][0] if generation < len(path) else 0
            done = action == 0
            codes.append(bucket + 16*horizon + 64*(3-generation))
            returned_words.append(action + 4*(0 if done else horizon-1)
                                  + 16*(budget-(3 if done else 18)) + 1024*int(done))
        rows.append({"context": context["index"], "case_index": len(rows),
            "terminal_key": key, "path": path, "consumed_buckets": buckets,
            "actor_buckets": buckets + (0,) * (2 - len(buckets)),
            "result_uniforms": uniforms + (0.,) * (2 - len(uniforms)),
            "native_input_codes": codes, "native_expected_words": returned_words,
            "bucket_mass_numerator": 1, "bucket_mass_denominator": 16 ** len(buckets),
            "expected_mass": mass, "work_units": 4 + 18 * len(path)})

    def visit(key, path, buckets, uniforms, mass):
        node = context["nodes"][key]
        generation = len(path)
        if node["generation"] != generation or generation > 2:
            raise ValueError("The frozen path clock is inconsistent")
        if generation == 2:
            emit(key, path, buckets, uniforms, mass)
            return
        for bucket in range(16):
            consumed = buckets + (bucket,)
            probability = mass / 16
            if bucket < 14:
                emit(key, path, consumed, uniforms, probability)
                continue
            action = bucket - 13
            branch = node["refinements"][str(action)]
            plus = branch["p_plus"]
            if not 0 < plus < 1:
                raise ValueError("Both frozen innovation outcomes must have positive support")
            for sign, side in ((-1, "minus"), (1, "plus")):
                draw = (1-plus)/2 if sign == -1 else (1-plus)+plus/2
                if not 0 <= draw < 1 or ((draw < 1-plus) != (sign == -1)):
                    raise ValueError("The retained finite midpoint does not select its stated sign")
                visit(branch[side], path + ((action, sign),), consumed, uniforms + (draw,),
                      probability * (plus if sign == 1 else 1-plus))

    visit(context["root_key"], (), (), (), 1.)
    if len(rows) != 86 or Counter(len(row["path"]) for row in rows) != {0: 14, 1: 56, 2: 16}:
        raise AssertionError("The complete consumed-prefix enumeration differs")
    if len({row["path"] for row in rows}) != 21:
        raise AssertionError("The 86 bucket traces must cover the original 21 physical paths")
    return tuple(rows)
