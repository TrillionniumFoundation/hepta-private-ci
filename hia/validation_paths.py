"""Private short temporary roots for Linux native consumer qualification."""

import json
import os
from pathlib import Path
import stat
import tempfile


def create_validation_temporary_directory(output):
    """Keep Unix socket fixture paths short without changing their assertions."""
    created = Path(tempfile.mkdtemp(prefix="hia-val-", dir="/tmp"))
    try:
        directory = created.resolve(strict=True)
        information = directory.stat()
        # Linux sun_path has 108 bytes. This leaves at least 43 bytes for
        # tempfile's child name and the existing search-only/socket fixture.
        if len(os.fsencode(directory)) > 64:
            raise ValueError("canonical validation temporary root exceeds 64 bytes")
        if information.st_uid != os.geteuid() or stat.S_IMODE(information.st_mode) != 0o700:
            raise ValueError("validation temporary root is not private to this user")
        record = {
            "path": str(directory),
            "output": str(output.resolve(strict=True)),
            "mode": "0700",
            "purpose": "private short temporary root for this validation attempt",
            "cleanup": "retained for diagnosis; remove only after this attempt's processes finish",
        }
        with (directory / "validation-owner.json").open("x") as target:
            json.dump(record, target, indent=2)
            target.write("\n")
        return record
    except BaseException:
        # Only remove an empty directory made by this call. Never recursively
        # clean a caller-selected or potentially still-active temporary root.
        try:
            created.rmdir()
        except OSError:
            pass
        raise
