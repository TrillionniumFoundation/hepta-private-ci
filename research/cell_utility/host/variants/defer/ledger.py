"""Account for archived calls even if the local policy will not see a later reply."""
from collections import Counter
from prefix import encoded
from ..follow.service import END
from ..source import boundary
from ..whole.service import context


def logbook(sequence, start, consent, waiting):
    """Count each request. A stop batch bills concurrent queries but releases no reply."""
    requests, feedback = [], {}
    bills = Counter()
    prior_ids = set()
    previous = set()
    if waiting:
        for msg in sequence[:start]:
            if msg["role"] == "assistant":
                prior_ids.update(c["id"] for c in msg.get("tool_calls") or [])
    answer = None
    end = len(sequence) if waiting else start
    for t in range(start if waiting else 0, end):
        consent()
        msg = sequence[t]
        if waiting and msg["role"] == "user" and (msg.get("content") or "").strip():
            answer = t
            break
        if msg["role"] == "tool":
            feedback.setdefault(msg["id"], []).append((t, bool(msg["error"])))
        if msg["role"] != "assistant":
            continue
        stop = False
        for c in msg.get("tool_calls") or []:
            kind = c["name"]
            if kind in END:
                stop = True
                continue
            category = {"get_product_details": "product", "get_order_details": "order"}.get(kind, "other")
            bills[category] += 1
            mark = encoded([kind, c.get("arguments")])
            if mark in previous:
                bills["repeated"] += 1
            previous.add(mark)
            if c["id"] in prior_ids:
                bills["duplicate_id"] += 1
            prior_ids.add(c["id"])
            requests.append((t, c))
        if stop:
            break
    for t, call in requests:
        replies = feedback.get(call["id"], [])
        if len(replies) != 1 or replies[0][0] <= t:
            bills["incomplete"] += 1
        elif replies[0][1]:
            bills["error"] += 1
    bills["count"] = len(requests)
    return dict(bills), [c for t, c in requests], answer


def permits(calls, env, bill):
    env.permit()
    for c in calls:
        params = c.get("arguments") or {}
        if c["name"] == "get_order_details":
            if params.get("order_id") not in env.reader.orders:
                return False
        elif c["name"] == "get_product_details":
            if params.get("product_id") not in env.pids:
                return False
        else:
            return False
    return not any(bill.get(k) for k in ("error", "incomplete", "duplicate_id"))


def old_cost(cases, db, episodes, consent, log):
    """Historical training inputs used only to assign overhead to the pre-existing teacher table."""
    prefix, span = Counter(), Counter()
    entire = 0
    for key, who in cases:
        for ep in episodes[key]:
            consent()
            if ep["reward_info"]["reward"] == 1:
                seq = ep["messages"]
                cut, _, _ = boundary(seq)
                pre, _, _ = logbook(seq, cut, consent, False)
                prefix.update(pre)
                if context(db, who, ep, consent) >= 0:
                    post, _, _ = logbook(seq, cut, consent, True)
                    span.update(post)
                entire += sum(c["name"] not in END for m in seq if m["role"] == "assistant"
                              for c in m.get("tool_calls") or [])
    log["archive_all_reads"] = entire
    log["archive_prefix"] = dict(prefix)
    log["archive_to_reply"] = dict(span)
