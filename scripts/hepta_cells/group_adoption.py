"""Joint qualification and SQLite transaction orchestration for the research owner.

The source snapshot pins population versions and epochs for reset-state episodes.
Host callbacks remain trusted. Group commit does not pin subsequent serving calls
or turn individual rollback into a group rollback.
"""

import json

from .component_types import (
    CellError,
    ComponentIdentity,
    GroupQualification,
    Partition,
    _bounded_json,
    digest,
)


def _population_snapshot(owner):
    if owner.population_plan is None:
        raise CellError("group adoption requires a retained population plan")
    versions = [
        dict(
            cell_id=row["cell_id"],
            identity=ComponentIdentity(**json.loads(row["identity"])).digest,
            logical_epoch=row["epoch"],
        )
        for row in owner.db.execute("SELECT * FROM population_current ORDER BY cell_id")
    ]
    if [row["cell_id"] for row in versions] != sorted(
        spec.cell_id for spec in owner.population_plan.cells
    ):
        raise CellError("group evaluation requires the complete admitted population")
    value = dict(population_digest=owner.population_plan.digest, versions=versions)
    return dict(digest=digest(value), **value)


def population_snapshot(owner):
    """Bind current versions/epochs for fresh-state evaluation, not live hidden state."""
    owner._begin()
    try:
        result = _population_snapshot(owner)
        owner.db.commit()
        return result
    except BaseException:
        owner.db.rollback()
        raise


def adopt_group(owner, members, qualification: GroupQualification):
    """Atomically adopt one jointly qualified combination in this SQLite owner.

    All original scope, epoch, observation and capacity checks run inside the
    same transaction. Exact retries return the retained historical receipt,
    even after later transitions. Member states reset, spent work is retained.
    The trusted host must evaluate the whole combination; individual approvals
    are insufficient. This does not introduce atomic external effects or group
    rollback, nor disable the existing separately authorized single-cell API.
    """
    if type(qualification) is not GroupQualification:
        raise CellError("host qualification must be a canonical GroupQualification")
    checked = GroupQualification(
        qualification.source_population_digest,
        qualification.members,
        qualification.evaluation_digest,
    )
    expected, group_digest = checked.record(), checked.digest
    if type(members) is not tuple or len(members) != len(checked.members):
        raise CellError("group components differ from the qualified members")
    if any(
        type(item) is not tuple or len(item) != 2 or type(item[0]) is not Partition
        for item in members
    ):
        raise CellError("group components require explicit partitions")
    identities = tuple(owner._identity(component) for _, component in members)
    bound = {member[0]: member for member in checked.members}
    if (
        len({partition.cell_id for partition, _ in members}) != len(members)
        or {partition.digest for partition, _ in members} != set(bound)
        or any(
            identity.digest != bound[partition.digest][2]
            for (partition, _), identity in zip(members, identities)
        )
    ):
        raise CellError("group components differ from the qualified combination")

    def retained():
        row = owner.db.execute(
            "SELECT receipt FROM group_adoptions WHERE digest=?", (group_digest,)
        ).fetchone()
        if row is None:
            return None
        result = json.loads(row["receipt"])
        if result["qualification"] != expected:
            raise CellError("retained group receipt differs from its qualification")
        return result

    previous = retained()
    if previous is not None:
        return previous
    if owner.qualify_group is None or owner.qualify_group(checked) is not True:
        raise CellError("host qualification did not admit this candidate combination")
    if checked.record() != expected or any(
        owner._identity(component).digest != bound[partition.digest][2]
        for partition, component in members
    ):
        raise CellError("group qualification or candidates changed during validation")
    owner._begin()
    try:
        previous = retained()
        if previous is not None:
            owner.db.commit()
            return previous
        if (
            _population_snapshot(owner)["digest"]
            != expected["source_population_digest"]
        ):
            raise CellError("joint evaluation belongs to a stale population snapshot")
        checkpoints = {}
        for (partition, component), identity in zip(members, identities):
            checkpoints[partition.digest] = owner._transition(
                partition,
                component,
                identity,
                bound[partition.digest][1],
                "adopt",
                _transaction_open=True,
            )
        if any(
            owner._identity(component).digest != bound[partition.digest][2]
            for partition, component in members
        ):
            raise CellError("group candidate changed during transition")
        receipt = dict(
            schema="hepta.cell.group-adoption.v1",
            group_digest=group_digest,
            qualification=expected,
            checkpoints=checkpoints,
        )
        # Each retained group consumes at least two bounded history rows.
        owner.db.execute(
            "INSERT INTO group_adoptions VALUES(?,?)",
            (group_digest, _bounded_json(receipt, 4194304)),
        )
        owner.db.commit()
        return receipt
    except BaseException:
        owner.db.rollback()
        raise
