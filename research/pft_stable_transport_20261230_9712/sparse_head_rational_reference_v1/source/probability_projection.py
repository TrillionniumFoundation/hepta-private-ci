"""Exact forward-KL ratio projection; does not evaluate logarithms."""
from rational_arithmetic import ReferenceError, ZERO, ONE, traced
from rational_records import Projection, validate_context, canonical, digest


def project_parent_probabilities(context, prefix_index, parent_probabilities, alpha, trace):
    with traced(trace, "project_parent_probabilities") as work:
        n, _ = validate_context(context, work)
        if type(prefix_index) is not int or not 0 <= prefix_index < n:
            raise ReferenceError("PREFIX_INDEX")
        if type(parent_probabilities) is not tuple or not 2 <= len(parent_probabilities) <= 32:
            raise ReferenceError("SMALL_PARENT_VOCABULARY")
        p = tuple(work.value(x) for x in parent_probabilities)
        if any(not work.lt(ZERO, x) for x in p) or not work.eq(work.total(p), ONE):
            raise ReferenceError("POSITIVE_NORMALIZED_PARENT")
        alpha = work.value(alpha)
        if not work.lt(ONE, alpha):
            raise ReferenceError("ALPHA_MUST_EXCEED_ONE")
        rows, y, size = context.edited_rows, context.targets[prefix_index], len(p)
        if len(rows) >= size or any(j >= size for j in rows):
            raise ReferenceError("PROPER_EDITED_VOCABULARY")
        outside = tuple(j for j in range(size) if j not in rows)
        p_outside = work.total(p[j] for j in outside)
        largest = p[outside[0]]
        for j in outside[1:]:
            if work.lt(largest, p[j]):
                largest = p[j]
        a_outside = work.div(work.mul(alpha, largest), p_outside)
        competitors = [(j, p[j], alpha, j) for j in rows if j != y]
        competitors.append(("outside", p_outside, a_outside, size))
        ranked = []
        for cid, pc, ac, tie_id in competitors:
            item = (cid, pc, ac, tie_id, work.mul(ac, pc))
            location = len(ranked)
            for index, old in enumerate(ranked):
                work.step("sort_comparison")
                if work.lt(old[4], item[4]) or (work.eq(old[4], item[4]) and tie_id < old[3]):
                    location = index
                    break
            ranked.insert(location, item)
        numerator, denominator, target = p[y], ONE, None
        for count in range(len(ranked) + 1):
            work.step("prefix_candidates")
            candidate = work.div(numerator, denominator)
            valid = True
            for index, item in enumerate(ranked):
                above = work.lt(candidate, item[4])
                if above != (index < count):
                    valid = False
            if valid:
                target = candidate
                break
            if count < len(ranked):
                numerator = work.add(numerator, ranked[count][1])
                denominator = work.add(denominator, work.div(ONE, ranked[count][2]))
        if target is None:
            raise ReferenceError("NO_EXACT_ACTIVE_PREFIX")
        q_competitors, multipliers, active, ties = [], [], [], []
        for cid, pc, ac, _ in competitors:
            ceiling = work.div(target, ac)
            qc = pc if work.lt(pc, ceiling) else ceiling
            q_competitors.append(qc)
            raw_mu = work.sub(work.div(pc, target), work.div(ONE, ac))
            mu = raw_mu if work.lt(ZERO, raw_mu) else ZERO
            multipliers.append(mu)
            threshold = work.mul(ac, pc)
            if work.lt(target, threshold):
                active.append(cid)
            elif work.eq(target, threshold):
                ties.append(cid)
            stationarity = work.add(work.sub(ONE, work.div(pc, qc)), work.mul(ac, mu))
            if not work.eq(stationarity, ZERO):
                raise ReferenceError("COMPETITOR_KKT_FAILED")
            slack = work.sub(work.mul(ac, qc), target)
            if work.lt(ZERO, slack) or not work.eq(work.mul(mu, slack), ZERO):
                raise ReferenceError("COMPLEMENTARITY_FAILED")
        if not work.eq(work.add(target, work.total(q_competitors)), ONE):
            raise ReferenceError("PROJECTED_NORMALIZATION")
        target_stationarity = work.sub(work.sub(ONE, work.div(p[y], target)), work.total(multipliers))
        if not work.eq(target_stationarity, ZERO):
            raise ReferenceError("TARGET_KKT_FAILED")
        q_outside = q_competitors[-1]
        full = list(p)
        full[y] = target
        for (cid, _, _, _), qc in zip(competitors[:-1], q_competitors[:-1]):
            full[cid] = qc
        for j in outside:
            full[j] = work.div(work.mul(q_outside, p[j]), p_outside)
        if not work.eq(work.total(full), ONE) or any(not work.lt(ZERO, x) for x in full):
            raise ReferenceError("FULL_PROBABILITY_RECONSTRUCTION")
        for j in range(size):
            if j != y and work.lt(full[y], work.mul(alpha, full[j])):
                raise ReferenceError("FULL_VOCABULARY_MARGIN")
        ratios = tuple(work.div(work.mul(full[j], p_outside), work.mul(p[j], q_outside)) for j in rows)
        scale = work.add(p_outside, work.total(work.mul(p[j], ratio) for j, ratio in zip(rows, ratios)))
        for j, ratio in zip(rows, ratios):
            if not work.eq(work.div(work.mul(p[j], ratio), scale), full[j]):
                raise ReferenceError("RATIO_INVERSE")
        if not work.eq(work.div(p_outside, scale), q_outside):
            raise ReferenceError("OUTSIDE_RATIO_INVERSE")
        parent_digest = digest({"context": context, "prefix_index": prefix_index, "parent": p, "alpha": alpha}, work)
        answer = Projection(
            context, prefix_index, parent_digest, rows,
            tuple(p[j] for j in rows) + (p_outside,),
            tuple(full[j] for j in rows) + (q_outside,),
            tuple(full), target, tuple(c[0] for c in competitors),
            tuple(c[2] for c in competitors), tuple(active), tuple(ties),
            tuple(multipliers), ONE, ratios)
        canonical(answer, work, 262144)
        trace["scope"] = "exact rational probability reference; logs, KL numeric value and native weights absent"
        return answer
