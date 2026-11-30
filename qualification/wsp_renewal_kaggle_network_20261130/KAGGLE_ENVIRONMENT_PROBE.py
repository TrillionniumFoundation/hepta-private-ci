import base64,hashlib,json,os,resource,signal,stat,subprocess,time
from pathlib import Path
START=time.monotonic()
def save(path,data):
    with path.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
def canonical(value):return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def wait_owner(argv,output):
    """A failed owner ACK never licenses reading a still-written export tree."""
    child=None;fd=None;usage=None;reaped=False;timeout=False;wait_attempted=False;errors=[];logs=[]
    try:
        out=(output/"BOOTSTRAP_OWNER.stdout").open("xb");logs.append(out)
        err=(output/"BOOTSTRAP_OWNER.stderr").open("xb");logs.append(err)
        child=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True)
        fd=os.pidfd_open(child.pid);started=time.monotonic()
        import select
        poll=select.poll();poll.register(fd,select.POLLIN)
        while not poll.poll(50):
            if time.monotonic()-started>50:
                timeout=True;signal.pidfd_send_signal(fd,signal.SIGKILL);break
        wait_attempted=True;pid,status,usage=os.wait4(child.pid,0)
        if pid!=child.pid:raise RuntimeError("unexpected waited owner identity")
        reaped=True;child.returncode=os.waitstatus_to_exitcode(status)
    except Exception as exc:
        errors.append(dict(stage="owner_supervision",type=type(exc).__name__,message=str(exc)))
        if child is not None and not reaped:
            try:
                if fd is not None:signal.pidfd_send_signal(fd,signal.SIGKILL)
                elif not wait_attempted:os.kill(child.pid,signal.SIGKILL)
                # The PID fallback is used only while this child's unreaped
                # identity is certain. A lost wait ACK cannot authorize it.
                deadline=time.monotonic()+5
                while time.monotonic()<deadline:
                    wait_attempted=True;pid,status,observed=os.wait4(child.pid,os.WNOHANG)
                    if pid==child.pid:
                        usage=observed;reaped=True;child.returncode=os.waitstatus_to_exitcode(status);break
                    if pid!=0:raise RuntimeError("unexpected cleanup wait identity")
                    time.sleep(.01)
            except Exception as cleanup:
                errors.append(dict(stage="owner_cleanup",type=type(cleanup).__name__,message=str(cleanup)))
    finally:
        if fd is not None:
            try:os.close(fd)
            except Exception as exc:errors.append(dict(stage="pidfd_close",type=type(exc).__name__,message=str(exc)))
        for log in logs:
            for operation in (log.flush,lambda log=log:os.fsync(log.fileno()),log.close):
                try:operation()
                except Exception as exc:errors.append(dict(stage="log_close",type=type(exc).__name__,message=str(exc)))
    return dict(child_started=child is not None,owner_pid=None if child is None else child.pid,
        owner_exit_code=None if child is None or not reaped else child.returncode,owner_reaped=reaped,
        owner_timed_out=timeout,supervision_errors=errors,
        waited_owner_cpu_seconds=None if usage is None else usage.ru_utime+usage.ru_stime)

def main(child_source,child_sha,request_id,output=Path("/kaggle/working"),scratch=None):
    os.umask(0o077);output=Path(output)
    if not output.is_dir() or output.is_symlink() or any(output.iterdir()):raise ValueError("fresh output directory")
    if hashlib.sha256(child_source).hexdigest()!=child_sha:raise ValueError("whole public child source")
    scratch=Path(scratch or "/tmp")/("hepta-public-network-"+hashlib.sha256(request_id.encode()).hexdigest()[:24])
    scratch.mkdir(mode=0o700,exist_ok=False);save(scratch/"probe.py",child_source)
    argv=[os.path.abspath(__import__("sys").executable),"-B",str(scratch/"probe.py"),str(output)]
    observed=wait_owner(argv,output)
    closed=observed["owner_reaped"] or not observed["child_started"]
    usage=resource.getrusage(resource.RUSAGE_SELF)
    cpu=None if observed["waited_owner_cpu_seconds"] is None else usage.ru_utime+usage.ru_stime+observed["waited_owner_cpu_seconds"]
    child_result=None
    if closed and (output/"ENVIRONMENT_RESULT.json").exists():
        data=(output/"ENVIRONMENT_RESULT.json").read_bytes()
        if len(data)>65536:raise ValueError("bounded diagnostic result")
        child_result=json.loads(data)
    result=dict(schema="hepta-public-kaggle-environment-owner-v1",request_id=request_id,
        child_source_sha256=child_sha,**observed,child_result=child_result,
        cleanup_certain=bool(observed["owner_reaped"] and not observed["supervision_errors"]),
        cleanup_scope="Reviewed one-process stdlib child with zero subprocess/fork calls",
        complete_waited_cpu_seconds=cpu,wall_before_receipt=time.monotonic()-START,
        environment_complete=bool(observed["owner_exit_code"]==0 and not observed["supervision_errors"]
            and child_result and child_result["status"]=="ALL_FOUR_PLANNED_OBSERVATIONS_RECORDED"),
        scientific_qualification=False,private_inputs=0,model_calls=0,worlds=0,entropy=0,
        provider_terminal_required=True,cost_tail="Manifest, final console and interpreter exit remain a prefix")
    save(output/"ENVIRONMENT_OWNER.json",canonical(result))
    if not closed:
        print(json.dumps(dict(schema="hepta-public-kaggle-environment-ack-v1",request_id=request_id,
            cleanup_unknown=True,manifest_written=False,scientific_qualification=False)),flush=True)
        return result
    records=[];total=0
    for path in sorted(output.iterdir()):
        info=path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>1<<20:
            raise ValueError("bounded complete environment output")
        raw=path.read_bytes();total+=len(raw)
        records.append(dict(path=path.name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()))
    if len(records)>16 or total>(2<<20)-65536:raise ValueError("bounded complete environment outputs including manifest reserve")
    manifest=canonical(dict(schema="hepta-artifact-manifest-v1",request_id=request_id,files=records))
    if len(manifest)>65536:raise ValueError("small execution manifest")
    save(output/"KAGGLE_MANIFEST.json",manifest)
    print(json.dumps(dict(schema="hepta-public-kaggle-environment-ack-v1",request_id=request_id,
        cleanup_unknown=not result["cleanup_certain"],manifest_written=True,
        manifest=dict(bytes=len(manifest),sha256=hashlib.sha256(manifest).hexdigest()),
        environment_complete=result["environment_complete"],complete_waited_cpu_seconds=cpu,
        wall_before_final_print=time.monotonic()-START,scientific_qualification=False)),flush=True)
    return result

if __name__=='__main__':
    main(b'"""One public-only environment diagnostic, with no model or scientific input."""\nimport importlib.metadata\nimport json\nimport os\nfrom pathlib import Path\nimport platform\nimport resource\nimport signal\nimport socket\nimport sys\nimport sysconfig\nimport time\nimport urllib.error\nimport urllib.parse\nimport urllib.request\n\nURLS = (\n    ("original_public_source_bundle", "https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/0dd796093e677ca1d522705def844c51f1bbcc1b/qualification/wsp_renewal_upper_cloud_20261130/SOURCE_BUNDLE.json"),\n    ("original_cp313_numpy_wheel", "https://files.pythonhosted.org/packages/f5/10/ca162f45a102738958dcec8023062dad0cbc17d1ab99d68c4e4a6c45fb2b/numpy-2.3.5-cp313-cp313-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl"),\n)\n\n\ndef save(path, value):\n    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\\n").encode()\n    if len(raw) > 65536:\n        raise ValueError("bounded public metadata")\n    with path.open("xb") as stream:\n        stream.write(raw); stream.flush(); os.fsync(stream.fileno())\n\n\ndef fail_alarm(_number, _frame):\n    raise TimeoutError("fixed environment phase deadline")\n\n\nclass NoRedirect(urllib.request.HTTPRedirectHandler):\n    def redirect_request(self, req, fp, code, msg, headers, newurl):\n        return None\n\n\ndef dns(host):\n    rows = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)\n    return dict(answer_count=len(rows), address_families=sorted({int(row[0]) for row in rows}),\n                addresses_not_exported=True)\n\n\ndef head(url):\n    opener = urllib.request.build_opener(NoRedirect())\n    request = urllib.request.Request(url, method="HEAD", headers={"Accept-Encoding": "identity"})\n    with opener.open(request, timeout=5) as response:\n        if response.geturl() != url:\n            raise ValueError("fixed URL changed")\n        return dict(status=response.status, content_length=response.headers.get("Content-Length"),\n                    content_type=response.headers.get("Content-Type"), body_bytes_read=0)\n\n\ndef run(root, resolver=dns, requester=head):\n    root = Path(root); started = time.monotonic(); records = []\n    resource.setrlimit(resource.RLIMIT_CPU, (8, 10))\n    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))\n    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))\n    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})\n    signal.signal(signal.SIGALRM, fail_alarm)\n    packages = ("numpy", "scipy", "torch", "transformers", "tokenizers", "safetensors", "huggingface_hub")\n    package_versions = {}\n    for name in packages:\n        try:\n            package_versions[name] = importlib.metadata.version(name)\n        except importlib.metadata.PackageNotFoundError:\n            package_versions[name] = None\n    identity = dict(python=sys.version, executable_basename=Path(sys.executable).name,\n                    implementation=sys.implementation.name, cache_tag=sys.implementation.cache_tag,\n                    soabi=sysconfig.get_config_var("SOABI"), machine=platform.machine(),\n                    libc=list(platform.libc_ver()), byteorder=sys.byteorder,\n                    package_versions=package_versions, numpy_distribution=package_versions["numpy"],\n                    numpy_imported="numpy" in sys.modules,\n                    inspected_packages_imported={name: name in sys.modules for name in packages})\n    save(root / "ENVIRONMENT_IDENTITY.json", identity)\n    try:\n        for label, url in URLS:\n            host = urllib.parse.urlparse(url).hostname\n            for operation, function, argument in (("DNS", resolver, host), ("HEAD", requester, url)):\n                remaining = 40 - (time.monotonic() - started)\n                if remaining <= 0:\n                    raise TimeoutError("whole environment child40wall")\n                index = len(records)\n                row = dict(index=index, label=label, hostname=host, operation=operation,\n                           url=url, status="STARTED", retries=0, body_bytes_read=0)\n                save(root / (f"PHASE_{index:02d}_STARTED.json"), row)\n                phase_start = time.monotonic()\n                signal.setitimer(signal.ITIMER_REAL, min(8, remaining))\n                try:\n                    row["observation"] = function(argument); row["status"] = "OBSERVED"\n                except Exception as exc:\n                    row["status"] = "FAILED"\n                    row["error"] = dict(type=type(exc).__name__, message=str(exc)[:2048],\n                                        errno=getattr(exc, "errno", None))\n                finally:\n                    signal.setitimer(signal.ITIMER_REAL, 0)\n                    row["wall_seconds"] = time.monotonic() - phase_start\n                    records.append(row)\n                    save(root / (f"PHASE_{index:02d}_RESULT.json"), row)\n        status = "ALL_FOUR_PLANNED_OBSERVATIONS_RECORDED"\n        error = None\n    except BaseException as exc:\n        status = "INCOMPLETE"\n        error = dict(type=type(exc).__name__, message=str(exc)[:2048])\n    finally:\n        signal.setitimer(signal.ITIMER_REAL, 0)\n        usage = resource.getrusage(resource.RUSAGE_SELF)\n        result = dict(schema="hepta-public-kaggle-environment-result-v1", status=status,\n                      identity=identity, phases=records, error=error, new_worlds=0,\n                      entropy_draws=0, model_calls=0, numpy_imports=0, private_input_files=0,\n                      dependency_payload_downloads=0, process_children_started=0,\n                      process_cpu_prefix_seconds=usage.ru_utime + usage.ru_stime,\n                      wall_prefix_seconds=time.monotonic() - started,\n                      scope="Public DNS and HEAD observations only; no inference about an earlier execution",\n                      cost_tail="Final metadata write and interpreter exit accounted by parent wait4")\n        save(root / "ENVIRONMENT_RESULT.json", result)\n    return result\n\n\nif __name__ == "__main__":\n    run(Path(sys.argv[1]))\n','b626440942246c9f1d0cf9f87d26f13c9d4fdbcfee93c7171077e12ec86f0aa0','wsp-20261130-upper-public-network-4cbd-v1')
