"""Require an explicit complete owner-audit snapshot for GNU tests."""

def _unregistered_owner_sources(_ctx):
    fail(
        "GNU owner audit sources are not registered. Materialize the complete " +
        "current snapshot with hia/bazel_owner_source.py and pass " +
        "--override_repository=hia_owner_audit_sources=<snapshot-root>. " +
        "No empty or host-workspace fallback is supplied.",
    )

hia_owner_audit_sources = repository_rule(
    implementation = _unregistered_owner_sources,
    local = True,
    doc = "Fail closed unless the caller explicitly supplies the verified audit repository.",
)

