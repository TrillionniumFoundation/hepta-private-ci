"""Create-only fixed PEN four-crate successor; original locked registry sources, no subprocess."""
from pathlib import Path, PurePosixPath
from hashlib import sha256
import base64
import gzip
import io
import json
import os
import stat
import tarfile
import tomllib
import byte_inputs as bio

