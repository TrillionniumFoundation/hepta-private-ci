"""One finite public mechanism case; no existing neural checkpoint is loaded."""
from fractions import Fraction
import event_filter as E
import independent_oracle as O

GENERATOR = ((-1, 1), (1, -1))
COSTS = (Fraction(1, 8), Fraction(1, 4))
HEADS = {"ENDPOINT_READOUT": (-1, 1), "COLLAPSED_READOUT_EDIT": (1, 1),
         "JOINT_EVENT_LINEAR": (-1, 1, 1)}


def closed_transition():
    u = Fraction(1, 2)
    same, changed = (1 + u * u) / 2, (1 - u * u) / 2
    return ((u, same - u, changed), (Fraction(), same, changed), (Fraction(), changed, same))


def encode(values):
    return [O.pair(x) for x in values]


def choose(head, features):
    if len(head) != len(features):
        raise ValueError("declared feature/head schema")
    score = sum((a * b for a, b in zip(head, features)), Fraction())
    return (1 if score > 0 else -1), score  # lowest index NO wins a zero tie.


def exact_case(work, budget, stage):
    lifted = E.generator_lift(GENERATOR, {1})
    if lifted["states"] != ((0, 0), (1, 0), (1, 1)):
        raise ArithmeticError("declared three-state order")
    kernel = closed_transition()
    initial = E.initialize((1, 0), lifted)
    first_mass = E.predict(initial, kernel, work, budget)
    histories, filter_atoms = {}, {}
    for first in (0, 1):
        first_weight, posterior_s = E.observe(first_mass, (int(first == 0), int(first == 1)), lifted, work, budget)
        next_mass = E.predict(posterior_s, kernel, work, budget)
        for last in (0, 1):
            last_weight, posterior_t = E.observe(next_mass, (int(last == 0), int(last == 1)), lifted, work, budget)
            probability = first_weight * last_weight
            hit = E.event_probability(posterior_t, lifted)
            histories[first, last] = dict(probability=probability, posterior=posterior_t, event=hit)
            filter_atoms[first, last] = (probability * (1 - hit), probability * hit)
    skip_mass = E.predict(first_mass, kernel, work, budget)
    skipped = {}
    for last in (0, 1):
        probability, posterior = E.observe(skip_mass, (int(last == 0), int(last == 1)), lifted, work, budget)
        skipped[last] = dict(probability=probability, posterior=posterior,
                             event=E.event_probability(posterior, lifted))
    atoms, physical_kernel = O.physical_history_law()
    if filter_atoms != atoms:
        raise ArithmeticError("filter differs from independent physical-history/no-jump atom law")
    if histories[0, 0]["event"] != Fraction(9, 25) or histories[1, 0]["event"] != 1:
        raise ArithmeticError("fixed historical posterior identity")
    if skipped[0]["event"] != Fraction(9, 17):
        raise ArithmeticError("collapsed posterior identity")
    if E.marginal(histories[0, 0]["posterior"], lifted) != E.marginal(histories[1, 0]["posterior"], lifted):
        raise ArithmeticError("declared current-state alias missing")
    stage("INDEPENDENT_ATOM_LAW_AND_JOINT_FILTER_EQUAL")
    arms = {}
    for name, head in HEADS.items():
        read_outputs, skip_outputs, score_records = [], [], []
        for use_read, rows in ((False, skipped), (True, histories)):
            for key, row in rows.items():
                features = row["posterior"] if name == "JOINT_EVENT_LINEAR" else E.marginal(row["posterior"], lifted)
                action, score = choose(head, features)
                work["public_rational_linear_head_calls"] = work.get("public_rational_linear_head_calls", 0) + 1
                (read_outputs if use_read else skip_outputs).append(action)
                score_records.append(dict(early_action="READ" if use_read else "SKIP", observation=list(key) if use_read else key,
                                          score=O.pair(score), decision="YES" if action == 1 else "NO"))
        gross_skip = O.expectation(atoms, False, skip_outputs, Fraction())
        gross_read = O.expectation(atoms, True, read_outputs, Fraction())
        work["declared_arm_gross_expectations"] = work.get("declared_arm_gross_expectations", 0) + 2
        cost_records = []
        for cost in COSTS:
            options = (gross_skip, gross_read - cost)
            selected = 0 if options[0] >= options[1] else 1
            work["declared_arm_cost_option_values"] = work.get("declared_arm_cost_option_values", 0) + 2
            cost_records.append(dict(cost=O.pair(cost), skip=O.pair(options[0]), read=O.pair(options[1]),
                                     selected="SKIP" if selected == 0 else "READ", selected_value=O.pair(options[selected])))
        arms[name] = dict(head=list(head), gross_skip=O.pair(gross_skip), gross_read=O.pair(gross_read),
                          scores=score_records, costs=cost_records)
    oracle = O.enumerate_all(atoms, COSTS, work, budget)
    for arm, expected in (("ENDPOINT_READOUT", Fraction(7, 16)), ("COLLAPSED_READOUT_EDIT", Fraction(1, 2))):
        if arms[arm]["gross_skip"] != O.pair(expected) or arms[arm]["gross_read"] != O.pair(expected):
            raise ArithmeticError("fixed collapsed arm values")
    joint = arms["JOINT_EVENT_LINEAR"]
    if joint["gross_skip"] != O.pair(Fraction(1, 2)) or joint["gross_read"] != O.pair(Fraction(23, 32)):
        raise ArithmeticError("joint arm gross values")
    if [x["selected_value"] for x in joint["costs"]] != [x["maximum"] for x in oracle]:
        raise ArithmeticError("joint linear policy does not attain independent full-policy maximum")
    stage("ALL40_INDEPENDENT_POLICY_VALUES_AND_THREE_ARMS_COMPLETE")
    # A physical reset 1->0 leaves the event bit set. A new episode at state0 does not.
    after_physical_reset_interval = E.predict((0, 0, 1), kernel, work, budget)
    if after_physical_reset_interval != (Fraction(), Fraction(3, 8), Fraction(5, 8)) or E.event_probability(after_physical_reset_interval, lifted) != 1:
        raise ArithmeticError("physical reset erased historical event")
    episode = E.initialize((1, 0), lifted)
    initial_hit = E.initialize((0, 1), lifted)
    if episode != (Fraction(1), Fraction(), Fraction()) or initial_hit != (Fraction(), Fraction(), Fraction(1)):
        raise ArithmeticError("episode/time-zero event semantics")
    return dict(schema="hepta-first-hit-memory-public-mechanism-v1",
        atoms=[dict(history=list(k), unhit=O.pair(v[0]), hit=O.pair(v[1])) for k, v in atoms.items()],
        filter_histories=[dict(history=list(k), probability=O.pair(v["probability"]), event_posterior=O.pair(v["event"]),
                              joint_posterior=encode(v["posterior"])) for k, v in histories.items()],
        skipped_observations=[dict(last=k, probability=O.pair(v["probability"]), event_posterior=O.pair(v["event"])) for k, v in skipped.items()],
        generator=[encode(row) for row in lifted["generator"]], transition=[encode(row) for row in kernel],
        physical_transition=[encode(row) for row in physical_kernel], arms=arms, independent_oracle=oracle,
        information_value=O.pair(Fraction(7, 32)), strict_READ_cost_threshold=O.pair(Fraction(7, 32)),
        physical_reset_keeps_hit=encode(after_physical_reset_interval), new_episode_at0=encode(episode),
        initial_event_atom=encode(initial_hit), sensor_repair_contract="sensor metadata changes only; full repair action must still advance physical time; event memory does not clear",
        current_Hepta_H49_alias_claim=False, production_checkpoint_modified=False)
