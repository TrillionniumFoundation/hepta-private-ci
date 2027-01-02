"""NDU path capture uses the unchanged SDK and direct inherited audit entry."""
import os, sys, types
from original_bound_open_guard import BoundOpenGuard, require, code_shape, file_identity

class Guard379OpenGuard(BoundOpenGuard):
    # Deliberately do not wrap/override audit: its exact caller depth is required.
    def init_artifact_path_guard(self):
        self.artifact_root=self.boundary.artifact_root
        self.artifact_store_path=self.compiler/"hepta/hia_agent_store.py"
        d=self.frozen.get(str(self.artifact_store_path))
        require(d is not None and d["bytes"]==21825 and
          d["sha256"]=="d51503beefbf043075deb7e626f1810b42d8842a51da21f4f71abddf1a3f0f9e",
          "EXACT_329F_ARTIFACT_CAPTURE_SOURCE")
        for key in ("artifact_resolver_python_compile_attempts",
                    "artifact_resolver_python_compile_completed",
                    "artifact_fd_leaf_open_attempts","artifact_fd_refusals"):
            self.audit_counts[key]=0
        self.audit_counts["artifact_resolver_python_compile_attempts"]+=1
        top=compile(self.boundary.bytes(self.artifact_store_path),str(self.artifact_store_path),
                    "exec",dont_inherit=True,optimize=sys.flags.optimize)
        names={"capture_path","stable_read"}
        found=[x for x in top.co_consts if type(x) is types.CodeType and x.co_name in names]
        require(len(found)==2 and {x.co_name for x in found}==names,"TWO_ORIGINAL_CAPTURE_FUNCTIONS")
        self.artifact_code_shapes={x.co_name:code_shape(x) for x in found}
        self.artifact_verified={}
        self.audit_counts["artifact_resolver_python_compile_completed"]+=1
        self.artifact_files={}
        for name in ("GUARD379.core.json","GUARD379.WORKLOAD.json"):
            target=self.artifact_root/name
            desc=self.frozen.get(str(target))
            require(desc is not None and 0<desc["bytes"]<=6*1024**2,"TWO_BOUND_TASK_ARTIFACTS")
            if name=="GUARD379.core.json":
                expected=self.boundary.core_descriptor
                require(desc["bytes"]==expected["bytes"] and desc["sha256"]==expected["sha256"],
                        "EXACT_DERIVED_AND_INDEPENDENTLY_REVIEWED_GUARD_CORE")
            else:
                require(desc["bytes"]<=6*1024**2,"FIXED_FINITE_WORKLOAD_CAP")
            identity=file_identity(os.stat(target,follow_symlinks=False))
            require(identity[2]==desc["bytes"],"ARTIFACT_BOUND_FILE_EXTENT")
            self.artifact_files[name]={"path":target,"descriptor":desc,"identity":identity}
        require(str(self.artifact_root) in self.directories,"ARTIFACT_ANCESTOR_BOUND")
        self.boundary.open_guard_metadata["artifact_path_extension"]={
          "schema":"hepta.original379-fixed21.path-open-guard.v1",
          "official_store_source_sha256":d["sha256"],
          "official_store_source_bytes":d["bytes"],
          "exact_paths":[str(self.artifact_root/n) for n in self.artifact_files],
          "relative_leaf_only":True,"intermediate_relative_directories_allowed":False,
          "capture_root_is_new_exact_artifact_directory":True,
          "original_SDK_capture_path_and_stable_read_unmodified":True,
          "audit_method_inherited_directly_without_wrapper_frame":True,
          "expected_artifact_resolver_python_compile_completed":1,
          "arbitrary_relative_open_permission":False}

def install(boundary,tasks):
    guard=Guard379OpenGuard(boundary,tasks)
    boundary.bound_open_guard=guard
    sys.addaudithook(guard.audit)
    return guard
