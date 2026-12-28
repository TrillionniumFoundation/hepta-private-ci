"""Owned finite input-use permits and one continuing local revocation registry.

Configured grants are trusted local policy input, not evidence of external
data rights. No production lease, renewal, remote issuance or expiry is added.
"""
from dataclasses import dataclass, field

from .authority import AuthorityRegistry
from .epoch_records import label
from .records import (AuthorityKey, Endpoint, QUERY_PROFILE, decoded, digest,
                      identity, is_digest, require)

MAX_INPUT_GRANTS = 16


@dataclass(frozen=True)
class InputGrant:
    label: str
    input_source: str
    endpoint: Endpoint

    def __post_init__(self):
        label(self.label)
        require(is_digest(self.input_source) and type(self.endpoint) is Endpoint,
                "input_source_and_complete_endpoint")


@dataclass(frozen=True)
class InputPermit:
    grant: InputGrant
    registry_identity: str
    build_identity: str
    issuer: object = field(repr=False, compare=False)

    @property
    def identity(self):
        return identity(dict(schema="hepta.memory-router.epoch-input-permit.v1",
            registry=self.registry_identity, input_source=self.grant.input_source,
            endpoint=self.grant.endpoint.identity, profile=digest(QUERY_PROFILE),
            build=self.build_identity))

    @property
    def authority_key(self):
        selected = decoded(self.grant.endpoint.selected_json)
        # All permits with this source/runtime/device/build share revocation.
        return AuthorityKey(self.grant.input_source, selected["runtime_digest"],
                            selected["device_digest"], self.build_identity)


class InputAuthority:
    def __init__(self, registry_identity, build_identity, grants):
        require(is_digest(registry_identity) and is_digest(build_identity),
                "input_registry_and_build")
        require(type(grants) is tuple and 1 <= len(grants) <= MAX_INPUT_GRANTS
                and all(type(grant) is InputGrant for grant in grants), "finite_input_grants")
        require(len({grant.label for grant in grants}) == len(grants),
                "duplicate_input_grant_label")
        issuer = object()
        permits = tuple(InputPermit(grant, registry_identity, build_identity, issuer)
                        for grant in grants)
        require(len({permit.identity for permit in permits}) == len(permits),
                "duplicate_complete_input_grant")
        self._by_label = {permit.grant.label: permit for permit in permits}
        self._owned = {permit.identity: permit for permit in permits}
        self._build = build_identity
        self._registry = AuthorityRegistry(registry_identity,
            tuple(sorted({permit.authority_key for permit in permits})))

    @property
    def registry(self):
        return self._registry

    @property
    def build_identity(self):
        return self._build

    def permit(self, configured_label):
        label(configured_label)
        require(configured_label in self._by_label, "unconfigured_input_label")
        return self._by_label[configured_label]

    def owns(self, permit):
        return (type(permit) is InputPermit
                and self._owned.get(permit.identity) is permit)

    def guard(self, permit, *, phase, attempt, event_budget=16):
        require(self.owns(permit), "owned_input_permit_required")
        return self._registry.guard((permit.authority_key,), phase=phase,
                                    attempt=attempt, event_budget=event_budget)

    def revoke(self, permit):
        require(self.owns(permit), "owned_input_permit_required")
        return self._registry.revoke(permit.authority_key)
