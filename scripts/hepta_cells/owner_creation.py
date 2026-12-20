"""Create one partition using its original owner checks, alone or in a batch."""

from dataclasses import asdict

from .component_types import Budget, CellError, _bounded_json


def create(
    owner,
    partition,
    component,
    retrieval_view=None,
    budget=Budget(),
    total_work_units=1000000,
    *,
    _transaction_open=False,
):
    identity = owner._identity(component)
    if (
        type(total_work_units) is not int
        or not 1 <= total_work_units <= 1000000000000
    ):
        raise CellError("invalid total work budget")
    view, policy = _bounded_json(retrieval_view), _bounded_json(asdict(budget))
    if _transaction_open:
        if not owner.db.in_transaction:
            raise CellError("batch creation requires the owner transaction")
    else:
        owner._begin()
    try:
        if owner.db.execute(
            "SELECT 1 FROM cells WHERE partition=?", (partition.digest,)
        ).fetchone():
            raise CellError(
                "partition already exists; reopen its existing database"
            )
        for resource in ("cells", "epochs", "checkpoints"):
            owner._capacity(resource, partition)
        owner._population.create(partition, component, budget, total_work_units)
        state = _bounded_json(
            owner._initial(component, identity), budget.max_state_bytes
        )
        owner.db.execute(
            "INSERT INTO cells VALUES(?,?,?,?,?,?,?,?)",
            (
                partition.digest,
                _bounded_json(asdict(identity)),
                0,
                0,
                state,
                view,
                policy,
                total_work_units,
            ),
        )
        owner.db.execute(
            "INSERT INTO history VALUES(?,?,?)",
            (partition.digest, 0, identity.digest),
        )
        checkpoint = owner._checkpoint(partition, owner._cell(partition))
        if not _transaction_open:
            owner.db.commit()
    except BaseException:
        if not _transaction_open:
            owner.db.rollback()
        raise
    return checkpoint

