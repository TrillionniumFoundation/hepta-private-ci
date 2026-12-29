"""Managed lifetime v2 for the retained HIA affine quotient witness.

This is a new host API. Frozen scientific driver.py and both Colab bundles are
unchanged. Callers own scalar state and coefficient/quotient generation.
"""
import _ctypes
import hashlib
from pathlib import Path
import threading

from . import driver as retained

API_VERSION = "hepta.hcsn.affine-witness.managed-lifetime.v2"
RETAINED_DRIVER_SHA256 = "d8661a2610a9afcc5286818f046ee4b0aa17416ec9918cca036b3889970a5a9e"
DRIVER_SHA256 = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


class ManagedNativeWitness(retained.NativeWitness):
    """Serialize step/pair with close, including same-thread close requests.

    A concurrent close waits for the whole operation. A close reentered on the
    calling thread is deferred until the outermost step or pair leaves. Native
    or return-validation failure permanently closes the session. Input-domain
    rejection before execution leaves an otherwise healthy session usable.
    """

    def __init__(self, image):
        self._lifetime_lock = threading.RLock()
        self._lifetime_closed = True
        self._close_requested = False
        self._operation_depth = 0
        self._native_active = False
        self._owned_handle = None
        self._library = None
        self._function = None
        self._directory = None
        self.native_calls = 0
        try:
            if hashlib.sha256(Path(retained.__file__).read_bytes()).hexdigest() != RETAINED_DRIVER_SHA256:
                raise ValueError("retained numerical driver identity mismatch")
            super().__init__(image)
            self._owned_handle = self._library._handle
            self._lifetime_closed = False
        except BaseException:
            if self._owned_handle is None and self._library is not None:
                self._owned_handle = self._library._handle
            self.close()
            raise

    def _require_open(self):
        if self._lifetime_closed:
            raise RuntimeError("native witness session closed")
        if self._native_active:
            raise RuntimeError("reentrant native invocation is not supported")

    def _finish_operation(self):
        self._operation_depth -= 1
        if self._operation_depth == 0 and self._close_requested:
            self._dispose_locked()

    def step(self, b, ready, db, coupling, rb):
        with self._lifetime_lock:
            self._require_open()
            retained.validate_row((b, ready, db, coupling, rb))
            self._operation_depth += 1
            self._native_active = True
            try:
                return super().step(b, ready, db, coupling, rb)
            except BaseException:
                self._close_requested = True
                raise
            finally:
                self._native_active = False
                self._finish_operation()

    def pair(self, b, ready, coefficients):
        with self._lifetime_lock:
            self._require_open()
            coefficients = tuple(coefficients)
            db, coupling, rb, da, ra = coefficients
            retained.validate_row((b, ready, db, coupling, rb))
            retained.validate_row((ready, 0, da, 0, ra))
            self._operation_depth += 1
            try:
                return super().pair(b, ready, coefficients)
            except BaseException:
                self._close_requested = True
                raise
            finally:
                self._finish_operation()

    def _dispose_locked(self):
        self._lifetime_closed = True
        self._function = None
        self._library = None
        handle, self._owned_handle = self._owned_handle, None
        directory, self._directory = self._directory, None
        try:
            if handle is not None:
                _ctypes.dlclose(handle)
        finally:
            if directory is not None:
                directory.cleanup()

    def close(self):
        with self._lifetime_lock:
            self._close_requested = True
            if self._operation_depth == 0:
                self._dispose_locked()

    @property
    def closed(self):
        with self._lifetime_lock:
            return self._lifetime_closed

    def __enter__(self):
        with self._lifetime_lock:
            self._require_open()
            return self
