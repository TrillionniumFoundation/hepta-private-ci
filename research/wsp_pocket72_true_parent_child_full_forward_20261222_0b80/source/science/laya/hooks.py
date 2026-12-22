"""Opt-in prediction hooks: observe or shape every decision without forking.

A hook is either a plain callable or an object implementing any subset of the lifecycle
methods on `Hook`. Hooks are configured on `Agent` / `Router` and can be overridden per call.
Everything here is pure Python: importing `laya` must not start pulling torch.
"""
from __future__ import annotations

import asyncio
import contextvars
import inspect
import math
import threading
import time
import uuid
import warnings
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Optional, Protocol, Sequence, Union


@dataclass(eq=False)
class PredictContext:
    """Mutable state passed to every hook for one call.

    `states` / `questions` may be rewritten by `on_predict_start`; `results` may be rewritten
    by `on_predict_end`. A start hook can call `skip()` to short-circuit inference with a
    cached result.

    Identity semantics (`eq=False`): two contexts are never equal, and a context is hashable
    by identity, so a hook can keep one in a set without comparing agent/router internals.
    """

