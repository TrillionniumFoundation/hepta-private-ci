"""New PEN NumPy-only epoch. Reuses the frozen Reader and loaded-set accounting; no old epoch admission."""
import hashlib
import os
from pathlib import Path
import sys
