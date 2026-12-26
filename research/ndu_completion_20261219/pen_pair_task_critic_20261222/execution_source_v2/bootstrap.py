"""Small stdlib-only first gate; no local helper is loaded before its frozen bytes."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys


def need(ok, name):
