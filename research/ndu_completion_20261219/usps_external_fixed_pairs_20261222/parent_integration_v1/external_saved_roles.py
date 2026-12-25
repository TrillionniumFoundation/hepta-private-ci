"""Use the unchanged full21-role checker, with explicit external-definition annotations."""
from e96_saved_roles import Checker as OriginalChecker


class Checker(OriginalChecker):
    def __init__(self, boot, inner, files, bindings):
        self.bindings = bindings
        super().__init__(boot, inner, files,
            {seed: dict(identity=b["baseline_model_identity"]) for seed, b in bindings.items()})

    def check(self, seed, k, proposed, roles, wanted_roles):
        binding = self.bindings[str(seed)]
        self.boot.need(roles["analytic_proposals_scope"] ==
            "one retained candidate definition; not new computation"
            and type(roles["new_analytic_proposals"]) is int and roles["new_analytic_proposals"] == 0
            and roles["candidate_identity"] == binding["candidate_model_identity"]
            and (seed, k) == (binding["seed"], binding["selected_k"])
            and len(wanted_roles) == 2069, "external_definition_not_a_new_direction")
        original_fields = {name: value for name, value in roles.items()
            if name not in ("analytic_proposals_scope", "new_analytic_proposals")}
        return super().check(seed, k, proposed, original_fields, wanted_roles)
