"""Local source scopes explicitly covering state-derived feedback queries."""
from ..authority import AuthorityRegistry
from ..records import AuthorityKey, decoded, is_digest, require
from .owner_records import FeedbackContract, InputGrant, InputPermit, MAX_CONTEXTS


class FeedbackInputAuthority:
    def __init__(self, registry_identity, contract, grants):
        require(is_digest(registry_identity) and type(contract) is FeedbackContract,
                "feedback_input_registry_contract")
        require(type(grants) is tuple and 1 <= len(grants) <= MAX_CONTEXTS
                and all(type(grant) is InputGrant for grant in grants),
                "feedback_declared_finite_input_grants")
        require(len({grant.label for grant in grants}) == len(grants),
                "feedback_duplicate_input_label")
        selected = decoded(contract.selected_json)
        issuer = object()
        permits = tuple(InputPermit(grant, contract.identity, registry_identity,
            AuthorityKey(grant.input_source, selected["runtime_digest"],
                         selected["device_digest"], contract.build_identity), issuer)
            for grant in grants)
        self.contract_identity = contract.identity
        self.build_identity = contract.build_identity
        self._by_label = {permit.grant.label:permit for permit in permits}
        self._owned = {permit.identity:permit for permit in permits}
        self._registry = AuthorityRegistry(registry_identity,
            tuple(sorted({permit.key for permit in permits})))

    @property
    def registry(self):
        return self._registry

    def permit(self, label):
        require(type(label) is str and label in self._by_label, "feedback_unconfigured_input")
        return self._by_label[label]

    def owns(self, permit):
        return (type(permit) is InputPermit
                and self._owned.get(permit.identity) is permit
                and permit.contract_identity == self.contract_identity)

    def revoke(self, permit):
        require(self.owns(permit), "feedback_owned_input_permit")
        return self._registry.revoke(permit.key)
