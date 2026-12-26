from ..direct_flight.simulator import check

ORIGINS = ("none", "visibility_only", "other_today", "other_earlier", "self_earlier", "unresolved")


def mask_for(initial, events, date, step, buyer, day_only=False, deleted=None):
    state = initial
    extra = []
    for j, (d, t, cell, mask, price) in enumerate(events):
        if (d, t) >= (date, step):
            break
        if d == date and t//4 == step//4 and cell != buyer:
            continue
        if price and (d != date or cell != buyer):
            extra.append(j)
            if day_only or j == deleted:
                continue
        state = (mask & 7) if mask >= 8 else (state | mask)
    return state, extra


def explain(initial, history, facts):
    seen = None
    for j, (main, day) in enumerate(zip(history["11"], history["day"], strict=True)):
        d, t, buyer, slot, mask, action, request, valid, right = main
        check(main[:4] == day[:4] and right == day[8], "common prefix")
        if main[4] != day[4] and seen is None:
            seen = j
        if main[5:7] == day[5:7]:
            continue
        key, profile = divmod(slot, 3)
        records = facts[key]
        base = (initial >> (key*3)) & 7
        current, candidates = mask_for(base, records, d, t, buyer)
        personal = mask_for(base, records, d, t, buyer, True)[0]
        check(current == mask and personal == day[4] and current != personal and candidates,
              "reconstruct divergent masks")

        def restores(v):
            arm = 1-((v >> profile) & 1)
            if arm != day[5]:
                return False
            return bool(right and v and (not day[7] or arm)) == day[6]

        check(restores(personal) and not restores(current), "replay first disagreement")
        pivotal = [k for k in candidates if restores(mask_for(base, records, d, t, buyer, deleted=k)[0])]
        origin = "unresolved"
        if len(pivotal) == 1:
            previous, _, source, _, _ = records[pivotal[0]]
            if previous == d:
                check(source != buyer, "earlier other")
                origin = "other_today"
            else:
                origin = "self_earlier" if source == buyer else "other_earlier"
        return dict(origin=origin, first_mask=seen, first_decision=j, arm_change=action != day[5],
                    purchase_change=request != day[6], candidates=len(candidates), pivotal=len(pivotal))
    return dict(origin="visibility_only" if seen is not None else "none", first_mask=seen,
                first_decision=None, arm_change=False, purchase_change=False, candidates=0, pivotal=0)
