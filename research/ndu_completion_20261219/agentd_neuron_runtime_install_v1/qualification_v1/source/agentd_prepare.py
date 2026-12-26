"""Copy the fixed published Agentd workspace and original cache into one independent root."""
from pathlib import Path, PurePosixPath
from hashlib import sha1, sha256
