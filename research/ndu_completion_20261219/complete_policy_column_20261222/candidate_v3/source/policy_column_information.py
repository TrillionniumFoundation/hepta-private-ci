"""Adaptedness relative to one independently frozen observation/action catalog.

This proves consistency with the declared information projection. It does not
authenticate a producer, model projection, or real-time disclosure of an event.
No context, node, state, atom, session, weight, or future reward enters a key.
"""
from policy_column_math import (ColumnError, canonical_digest, digest, fields,
                                ident, integer, need)

PROFILE = "public-input-and-revealed-event-digests.v1"
MAX_VISITS = 4096 * 33

class Information:
    def __init__(self, document, common, law):
        need(type(document) is dict, "unsupported_missing_information_contract")
        need("action_catalog" in document, "unsupported_missing_frozen_action_catalog")
        need("observation_profile" in document and "revealed_events" in document
             and "initial_observations" in document, "unsupported_missing_observation_projection")
        fields(document, "schema observation_profile action_catalog initial_observations revealed_events",
               "information_contract_fields")
        need(document["schema"] == "hepta.policy-column.information.v1", "information_schema")
        profile = fields(document["observation_profile"], "kind producer_source_sha",
                         "observation_profile_fields")
        need(profile["kind"] == PROFILE, "unsupported_observation_profile")
        digest(profile["producer_source_sha"])
        self.profile_sha = canonical_digest(profile)
        catalog = fields(document["action_catalog"],
            "schema model_sha owner_source_sha projection_sha states", "action_catalog_fields")
        need(catalog["schema"] == "hepta.policy-column.owner-actions.v1"
             and digest(catalog["model_sha"]) == common["model_sha"], "action_catalog_model_binding")
        digest(catalog["owner_source_sha"])
        projected = {"model_sha": common["model_sha"], "owner_source_sha": catalog["owner_source_sha"],
                     "budget_units": common["model_budget_units"], "horizon": common["horizon"],
                     "eta_bits": common["eta_bits"], "states": catalog["states"]}
        need(digest(catalog["projection_sha"]) == canonical_digest(projected),
             "frozen_action_projection_sha")
        states = catalog["states"]
        need(type(states) is list and 1 <= len(states) <= 256, "action_state_cap")
        self.catalog_sha = canonical_digest(catalog)
        self.actions, self.states, global_ids = {}, {}, {}
        for index, state in enumerate(states):
            fields(state, "state_id state_index emission refinements", "action_state_fields")
            sid = ident(state["state_id"])
            need(integer(state["state_index"], 0, 255) == index
                 and sid not in self.states, "frozen_state_index_binding")
            self.states[sid] = index
            refinements = state["refinements"]
            need(type(refinements) is list and len(refinements) <= 8, "action_refinement_cap")
            entries = [("Refine", i, row) for i, row in enumerate(refinements)]
            if state["emission"] is not None:
                entries.append(("Emit", None, state["emission"]))
            for kind, slot, row in entries:
                fields(row, "action_id descriptor_sha parameters_sha modeled_units", "action_identity_fields")
                aid = ident(row["action_id"])
                descriptor = (kind, digest(row["descriptor_sha"]), digest(row["parameters_sha"]),
                              integer(row["modeled_units"], 1, 4096))
                need(aid not in global_ids or global_ids[aid] == descriptor,
                     "one_action_id_multiple_descriptors")
                global_ids[aid] = descriptor
                self.actions[(sid, kind, slot)] = (aid, descriptor[-1])
        # Every supplied physical law action must be registered for its state.
        registered = {(key[0], item[0]) for key, item in self.actions.items() if key[1] == "Refine"}
        need(set(law) <= registered, "unregistered_joint_law_action")
        initial = document["initial_observations"]
        need(type(initial) is list and 1 <= len(initial) <= 512, "initial_information_cap")
        self.initial = {}
        for row in initial:
            fields(row, "context_id input_sha initial_observation_digest", "initial_information_fields")
            cid = ident(row["context_id"])
            need(cid not in self.initial, "duplicate_initial_information")
            self.initial[cid] = (digest(row["input_sha"]), digest(row["initial_observation_digest"]))
        projections = document["revealed_events"]
        need(type(projections) is list and len(projections) <= 16384, "observation_projection_cap")
        self.projections = {}
        expected = {(sid, aid, atom) for (sid, aid), (_, atoms) in law.items() for atom in atoms}
        for row in projections:
            fields(row, "state_id action_id atom_id observation_digest", "observation_projection_fields")
            key = (ident(row["state_id"]), ident(row["action_id"]), ident(row["atom_id"]))
            need(key not in self.projections, "duplicate_observation_projection")
            self.projections[key] = digest(row["observation_digest"])
        need(set(self.projections) == expected, "complete_observation_projection")
        self.observation_sha = canonical_digest({"profile": profile, "initial": initial,
                                                 "revealed_events": projections})
        self.choices, self.contexts, self.visits, self.repeated = {}, set(), 0, 0

    def node_action(self, node):
        kind = "Refine" if node["kind"] == "refine" else "Emit"
        slot = node["action_index"] if kind == "Refine" else None
        key = (node["state_id"], kind, slot)
        need(node["state_id"] in self.states
             and node["state_index"] == self.states[node["state_id"]], "node_frozen_state_binding")
        need(key in self.actions and self.actions[key] ==
             (node["action_id"], node["cost"]["modeled_units"]), "frozen_action_index_binding")
        return kind, node["action_id"]

    def path(self, context, records, path, nodes):
        cid = context["id"]
        initial = (context["input_sha"], context["initial_observation_digest"])
        need(cid in self.initial and self.initial[cid] == initial, "frozen_initial_information_binding")
        self.contexts.add(cid)
        history = ()
        for index, (nid, record) in enumerate(zip(path, records)):
            need(self.visits < MAX_VISITS, "information_visit_incomplete")
            self.visits += 1
            node = nodes[nid]
            choice = self.node_action(node)
            # Tuple equality is exact. Hidden labels only locate frozen evidence;
            # none of those labels partitions this information set.
            key = (initial, history)
            if key in self.choices:
                self.repeated += 1
                need(self.choices[key] == choice, "nonadapted_policy_same_visible_history")
            else:
                need(len(self.choices) < 8192, "information_set_cap")
                self.choices[key] = choice
            if choice[0] == "Refine":
                target = path[index + 1]
                atoms = [row["atom_id"] for row in node["children"] if row["child"] == target]
                need(len(atoms) == 1, "unambiguous_observed_atom_projection")
                projected = self.projections[(node["state_id"], node["action_id"], atoms[0])]
                need(record["observation"]["observation_digest"] == projected,
                     "policy_invented_revealed_event")
                history = history + ((choice[1], projected),)

    def finish(self):
        need(self.contexts == set(self.initial), "complete_initial_information_set")
        return {"verified_relative_to_frozen_catalogs": True,
                "scope": "adapted choices on the declared finite support, conditional on the fixed disclosure projection",
                "observation_profile_sha": self.profile_sha, "observation_catalog_sha": self.observation_sha,
                "action_catalog_sha": self.catalog_sha, "information_sets": len(self.choices),
                "visited_path_decisions": self.visits, "repeated_information_set_checks": self.repeated,
                "visit_cap": MAX_VISITS, "producer_or_disclosure_authenticated": False,
                "hidden_labels_used_in_information_key": False}
