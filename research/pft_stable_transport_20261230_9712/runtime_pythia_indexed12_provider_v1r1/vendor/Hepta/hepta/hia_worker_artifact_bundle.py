"""Explicit v4 worker custody for the existing native artifact byte store.

The artifact program is a separate sealed executable, not a six-argument image.
The v1/v2 base retains its own admission. The v3 scheduler capsule remains a
separate selection; it is not silently rebound to this worker owner.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path

from . import hia_native_helpers as authority

SCHEMA = "hepta.hia.native-helpers.v4"
SELECTOR = "HEPTA_HIA_AGENT_ARTIFACT_STORE_MANIFEST"
OPERATIONS = ("store-hash", "store-put", "store-get")
MAX_ARTIFACT_MANIFEST_BYTES = 8 << 20
FIELDS = {"schema", "target", "abi", "base_bundle", "base_bundle_sha256",
          "artifact_manifest", "artifact_manifest_sha256",
          "artifact_executable_sha256", "artifact_operations", "runtime_sha256"}


def production_paths():
    package = Path(authority.__file__).parent
    return {"hepta/" + path.relative_to(package).as_posix(): path
            for path in package.rglob("*.py")
            if path.relative_to(package).parts[0] != "_data"}


class ArtifactBundleInputs:
    """Pure byte/source admission; never maps or invokes an executable."""

    def __init__(self, record, parent):
        self.owner = (authority.os.getpid(), authority.threading.get_ident())
        self.snapshots = []
        if (type(record) is not dict or set(record) != FIELDS
                or record["schema"] != SCHEMA or record["target"] != authority.TARGET
                or record["abi"] != authority.ABI
                or record["artifact_operations"] != list(OPERATIONS)
                or any(not authority._digest(record[name]) for name in (
                    "base_bundle_sha256", "artifact_manifest_sha256",
                    "artifact_executable_sha256"))):
            raise ValueError("unsupported native artifact worker capsule")
        self.runtime = production_paths()
        pins = record["runtime_sha256"]
        if type(pins) is not dict or set(pins) != set(self.runtime):
            raise ValueError("native artifact runtime inventory differs")
        for name, path in sorted(self.runtime.items()):
            self.capture(path, authority.MAX_SOURCE_BYTES, pins[name])
        self.base = self.capture(authority._path(record["base_bundle"], parent),
                                 authority.MAX_BUNDLE_BYTES, record["base_bundle_sha256"])
        # Reuse the existing pure v1/v2 closure walk. Its later original loader
        # still validates every input independently before mapping its images.
        from .hia_worker_scheduling_bundle import NativeWorkerSchedulingBinding
        NativeWorkerSchedulingBinding.capture_base(self, self.base)
        self.artifact = self.capture(authority._path(record["artifact_manifest"], parent),
            MAX_ARTIFACT_MANIFEST_BYTES, record["artifact_manifest_sha256"])
        build = authority._decode(self.artifact.raw)
        from . import artifact_publication_native as native
        if (type(build) is not dict
                or build.get("schema") != "hepta.hia.artifact-publication-build.v1"
                or build.get("status") != "NATIVE_ARTIFACT_PUBLICATION_BUILT"
                or build.get("operations") != list(native.NATIVE_PUBLICATION_OPERATIONS)
                or build.get("executable_path") != "hia-artifact"
                or build.get("executable_sha256") != record["artifact_executable_sha256"]
                or type(build.get("source_sha256")) is not dict
                or set(build["source_sha256"]) != set(native.NATIVE_PUBLICATION_SOURCES)):
            raise ValueError("native artifact application contract differs")
        self.executable = self.capture(self.artifact.path.parent / "hia-artifact",
            authority.MAX_IMAGE_BYTES, record["artifact_executable_sha256"])
        from .hia_json_preflight_native import _source_resource_path
        for name in native.NATIVE_PUBLICATION_SOURCES:
            self.capture(_source_resource_path(name), authority.MAX_SOURCE_BYTES,
                         build["source_sha256"][name])
        self.capture(_source_resource_path("docs/HIA_SELFHOST_CORE_SUPPORT.json"),
                     MAX_ARTIFACT_MANIFEST_BYTES)
        # The existing complete source-contract admission remains mandatory in
        # both a checkout and a wheel. A capsule pin never substitutes for it.
        if native._validated_code(str(self.artifact.path)) != self.executable.raw:
            raise ValueError("native artifact admitted executable differs from its capsule")
        self.check_files()

    def capture(self, path, limit, pin=None):
        snapshot = authority._read(path, limit)
        if pin is not None and (not authority._digest(pin)
                                or sha256(snapshot.raw).hexdigest() != pin):
            raise ValueError("native artifact captured input identity mismatch")
        self.snapshots.append((snapshot, limit))
        return snapshot

    def capture_base(self, base):
        from .hia_worker_scheduling_bundle import NativeWorkerSchedulingBinding
        return NativeWorkerSchedulingBinding.capture_base(self, base)

    def capture_image(self, manifest, source, schema):
        from .hia_worker_scheduling_bundle import NativeWorkerSchedulingBinding
        return NativeWorkerSchedulingBinding.capture_image(self, manifest, source, schema)

    def check_owner(self):
        if self.owner != (authority.os.getpid(), authority.threading.get_ident()):
            raise ValueError("native artifact binding belongs to its original process and thread")

    def check_files(self):
        self.check_owner()
        if production_paths() != self.runtime:
            raise ValueError("native artifact runtime inventory changed")
        for original, limit in self.snapshots:
            if authority._read(original.path, limit) != original:
                raise ValueError("native artifact capsule inputs changed; observe the original operation")


class NativeWorkerArtifactBinding(ArtifactBundleInputs):
    def __init__(self, snapshot, expected_sha256):
        if (not authority._digest(expected_sha256)
                or sha256(snapshot.raw).hexdigest() != expected_sha256):
            raise ValueError("native artifact capsule identity mismatch")
        record = authority._decode(snapshot.raw)
        super().__init__(record, snapshot.path.parent)
        self.sha256 = expected_sha256
        self.snapshots.append((snapshot, authority.MAX_BUNDLE_BYTES))
        self.check_files()
        base = authority._decode(self.base.raw)
        if base["schema"] == authority.SCHEMA:
            self.legacy = authority.NativeHelpersBinding(str(self.base.path), record["base_bundle_sha256"])
        else:
            from .hia_worker_bundle import NativeWorkerBundleBinding
            self.legacy = NativeWorkerBundleBinding(self.base, record["base_bundle_sha256"])
        self.selections = dict(self.legacy.selections)
        self.images = dict(self.legacy.images)
        self.bundles = dict(getattr(self.legacy, "bundles", {}))
        self.selections[SELECTOR] = str(self.artifact.path)
        self.check_files()

    def check_files(self):
        super().check_files()
        legacy = getattr(self, "legacy", None)
        if legacy is not None:
            legacy.check_files()

    def check(self):
        self.check_owner()
        if authority._selectors() != self.selections:
            raise ValueError("native helper selection changed; observe the original operation")
        self.check_files()

    def artifact_store_code(self, manifest):
        self.check_artifact_store(manifest)
        from .artifact_publication_native import _validated_code
        code = _validated_code(manifest)
        if code != self.executable.raw:
            raise ValueError("native artifact public call admitted different code")
        self.check_artifact_store(manifest)
        return code

    def check_artifact_store(self, manifest, code=None):
        if (authority._ACTIVE is not self or authority._SCOPE_OWNER != self.owner
                or type(manifest) is not str or manifest != str(self.artifact.path)
                or (code is not None and (type(code) is not bytes or code != self.executable.raw))):
            raise ValueError("artifact store is outside its original pinned worker capsule")
        self.check()
