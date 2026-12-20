"""Atomic reset to the source combination of one retained group adoption.

This restores model identities with new epochs and reset states. It does not
rewind live hidden states, spent budgets, consumed observations or external effects.
The complete population must still have the adoption's resulting versions.
"""

import json

from .component_types import (
    CellError,
    GroupQualification,
    Partition,
    _bounded_json,
    _hex,
    digest,
)
from .group_adoption import _population_snapshot


def rollback_group(owner, members, adoption_digest, expected_population_digest):
    """Restore exactly the prior members of a retained, still-current adoption.

    The host supplies the old immutable components and the expected current
    population digest. Existing history, idle, scope and capacity checks apply.
    An exact historical retry returns its receipt even after later transitions.
    """
    _hex(adoption_digest)
    _hex(expected_population_digest)
    if (
        type(members) is not tuple
        or not 2 <= len(members) <= 3
        or any(
            type(item) is not tuple or len(item) != 2 or type(item[0]) is not Partition
            for item in members
        )
    ):
        raise CellError("group rollback requires two or three explicit members")
    identities = tuple(owner._identity(component) for _, component in members)
    if len({part.cell_id for part, _ in members}) != len(members) or any(
        identity.effectful for identity in identities
    ):
        raise CellError("group rollback requires distinct non-effectful cells")
    target_members = sorted(
        [part.digest, identity.digest]
        for (part, _), identity in zip(members, identities)
    )
    request = dict(
        schema="hepta.cell.group-rollback-request.v1",
        adoption_digest=adoption_digest,
        expected_population_digest=expected_population_digest,
        target_members=target_members,
    )
    rollback_digest = digest(request)
    owner._begin()
    try:
        saved = owner.db.execute(
            "SELECT receipt FROM group_rollbacks WHERE digest=?", (rollback_digest,)
        ).fetchone()
        if saved is not None:
            receipt = json.loads(saved["receipt"])
            if receipt["request"] != request:
                raise CellError("retained rollback differs from the request")
            owner.db.commit()
            return receipt
        row = owner.db.execute(
            "SELECT receipt FROM group_adoptions WHERE digest=?", (adoption_digest,)
        ).fetchone()
        if row is None:
            raise CellError("group adoption is not retained by this owner")
        adopted = json.loads(row["receipt"])
        record = adopted["qualification"]
        qualification = GroupQualification(
            record["source_population_digest"],
            tuple(tuple(member) for member in record["members"]),
            record["evaluation_digest"],
        )
        if (
            qualification.digest != adoption_digest
            or adopted["group_digest"] != adoption_digest
        ):
            raise CellError("retained group adoption identity differs")
        bound = {member[0]: member for member in qualification.members}
        if target_members != sorted([key, member[1]] for key, member in bound.items()):
            raise CellError(
                "rollback targets differ from the original source combination"
            )
        current = _population_snapshot(owner)
        if current["digest"] != expected_population_digest:
            raise CellError("group rollback belongs to a stale population snapshot")
        by_cell = {part.cell_id: bound[part.digest] for part, _ in members}
        source_versions, target_versions = [], []
        for version in current["versions"]:
            original, target = dict(version), dict(version)
            member = by_cell.get(version["cell_id"])
            if member is not None:
                if version["identity"] != member[2] or version["logical_epoch"] < 1:
                    raise CellError("adopted member is no longer current")
                original.update(
                    identity=member[1], logical_epoch=version["logical_epoch"] - 1
                )
                target.update(
                    identity=member[1], logical_epoch=version["logical_epoch"] + 1
                )
            source_versions.append(original)
            target_versions.append(target)
        reconstructed = dict(
            population_digest=current["population_digest"], versions=source_versions
        )
        if digest(reconstructed) != qualification.source_population_digest:
            raise CellError("population has changed since the original group adoption")
        checkpoints = {}
        for (part, component), identity in zip(members, identities):
            checkpoints[part.digest] = owner._transition(
                part,
                component,
                identity,
                bound[part.digest][2],
                "rollback",
                _transaction_open=True,
            )
        if any(
            owner._identity(component) != identity
            for (_, component), identity in zip(members, identities)
        ):
            raise CellError("rollback component changed during transition")
        expected = dict(
            population_digest=current["population_digest"], versions=target_versions
        )
        after = _population_snapshot(owner)
        if after["digest"] != digest(expected):
            raise CellError(
                "rollback did not preserve the complete population combination"
            )
        receipt = dict(
            schema="hepta.cell.group-rollback.v1",
            rollback_digest=rollback_digest,
            request=request,
            population_after=after,
            checkpoints=checkpoints,
            state_semantics="reset; budgets and consumed observations retained",
        )
        # Each successful rollback consumes at least two bounded history rows.
        owner.db.execute(
            "INSERT INTO group_rollbacks VALUES(?,?)",
            (rollback_digest, _bounded_json(receipt, 4194304)),
        )
        owner.db.commit()
        return receipt
    except BaseException:
        owner.db.rollback()
        raise
