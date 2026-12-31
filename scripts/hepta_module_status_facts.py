"""Keep source coverage distinct from implementation-map execution claims."""


def validate_module_status_facts(module: dict, implementation: dict) -> None:
    """Reject inconsistent facts without promoting source coverage to execution.

    The registry's ``production_implementation`` records a composed product
    path with executable tests. The map's ``productionImplementation`` is an
    execution claim, so source coverage may be true while that claim is false.
    A map cannot claim execution before the registry records the source path.
    """
    for name in ("source_root_present", "production_implementation"):
        if type(module.get(name)) is not bool:
            raise ValueError(f"module registry {name} must be boolean")
    if module["production_implementation"] and not module["source_root_present"]:
        raise ValueError("registry production implementation requires a source root")

    for name, registry_name in (
        ("sourceRootPresent", "source_root_present"),
        ("productionImplementation", "production_implementation"),
    ):
        # Legacy maps can omit these fields before schema migration. Verification
        # separately requires both fields in the canonical v3 map.
        if name not in implementation:
            continue
        value = implementation[name]
        if type(value) is not bool:
            raise ValueError(f"{name} must be boolean")
        if name == "sourceRootPresent" and value is not module[registry_name]:
            raise ValueError("sourceRootPresent disagrees with module registry")
        if name == "productionImplementation" and value and not module[registry_name]:
            raise ValueError(
                "productionImplementation execution claim requires registry "
                "production_implementation source coverage"
            )
        for boundary_name in ("claimBoundary", "completion"):
            boundary = implementation.get(boundary_name)
            if boundary is None:
                continue
            if not isinstance(boundary, dict):
                raise ValueError(f"{boundary_name} must be an object")
            if name in boundary and boundary[name] is not value:
                raise ValueError(f"{boundary_name}.{name} disagrees with map status")
