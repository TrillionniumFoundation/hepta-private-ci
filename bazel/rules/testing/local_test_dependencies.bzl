"""Apply an explicit test variant to the package's own library edge."""

def local_test_dependencies(dependencies, library, replacements):
    """Leave build scripts and absent or unselected local libraries unchanged.

    Args:
        dependencies: Local dependency names accumulated by codex_rust_crate.
        library: This package's normal library target name.
        replacements: Original workspace labels to test-only library labels.

    Returns:
        The local edges, replacing only an explicitly selected own library.
    """
    if not replacements or library not in dependencies:
        return dependencies
    own_library = native.package_relative_label(":" + library)
    normalized = {
        native.package_relative_label(original): replacement
        for original, replacement in replacements.items()
    }
    if own_library not in normalized:
        return dependencies
    return [
        normalized[own_library] if dependency == library else dependency
        for dependency in dependencies
    ]
