"""Explicit new owned T4 input/assets/execution contract. Old protocols remain separate."""
import hashlib,io,json,os,re,stat,zipfile
from pathlib import Path
SCHEMA = 'hepta-colab-private-inputs-owned-gpu-v1'
TASK_ID = 'ndu-prospective-seven-gpu-29c21622-v1'
TASK_WALL_SECONDS = 1560
MAX_FILES = 32
MAX_FILE = 4194304
MAX_TOTAL = 8388608
MAX_BUNDLE = 9437184
ATTESTATION = 'hepta-input-attestation.json'
RESOURCE_ATTESTATION = 'hepta-process-resources.json'
OWNED_RUNTIME = {'account': 'qiqian', 'provision_key': 'ndu-prospective-encoder-29c21622-v1', 'profile_fingerprint': '35a9a9e6a7114d3bb243b482660dcfc914b82f1e031cd6f5be01b9d306a351ec', 'endpoint': 'gpu-t4-s-ft-usc1a1-2fp2eprl2islm', 'kernel_id': '98b1db15-dfba-4739-894f-c8a772b071e4', 'client_session_id': '6f0a836c-20de-458c-91ea-86f4014bc1bb', 'session_name': 'hepta-797be8224dfe4ed19c39cb92e18150ea', 'profile_path': '/home/qian-qi/.local/state/hepta-colab/profiles/e6e40ada9a0b558d893ef71e22506b5fa7b41c23fb657ace8cafc12416def359.json'}
GPU_RESOURCE_CONTRACT = {'schema': 'hepta-colab-resource-owned-existing-gpu-v1', 'name': 'private-owned-t4-encoder-1560-assets2g-results128m-v1', 'limits': {'max_wall_seconds': 1560, 'max_artifact_bytes': 134217728, 'max_output_bytes': 8388608, 'max_work_file_bytes': 134217728, 'max_preparation_asset_bytes': 2147483648}, 'existing_base_profile_sha256': '35a9a9e6a7114d3bb243b482660dcfc914b82f1e031cd6f5be01b9d306a351ec', 'existing_runtime': {'account': 'qiqian', 'provision_key': 'ndu-prospective-encoder-29c21622-v1', 'profile_fingerprint': '35a9a9e6a7114d3bb243b482660dcfc914b82f1e031cd6f5be01b9d306a351ec', 'endpoint': 'gpu-t4-s-ft-usc1a1-2fp2eprl2islm', 'kernel_id': '98b1db15-dfba-4739-894f-c8a772b071e4', 'client_session_id': '6f0a836c-20de-458c-91ea-86f4014bc1bb', 'session_name': 'hepta-797be8224dfe4ed19c39cb92e18150ea', 'profile_path': '/home/qian-qi/.local/state/hepta-colab/profiles/e6e40ada9a0b558d893ef71e22506b5fa7b41c23fb657ace8cafc12416def359.json'}, 'sha256': '9e817290c619b8780d587aae894736fc65eba003c5c5b2637d138c7d48e42e7e'}
PREPARATION_RECIPE = {'schema': 'hepta.owned-gpu-assets.v1', 'files': [{'bytes': 1301, 'name': '.gitattributes', 'sha256': 'bcdccfaa66bc1240c7192dbd374cfb39b695bb1d8ff6b7ce0113aa5e9ac21a44', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/.gitattributes'}, {'bytes': 90, 'name': '1_Pooling/config.json', 'sha256': '8759bdf7c77efc7df7723f64856a593c8943b71ee38baf2a88771fbaf78438f9', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/1_Pooling/config.json'}, {'bytes': 97, 'name': '2_Normalize/config.json', 'sha256': 'cdb09dfca347a56aa2d691744e38d5ad3c7cbc2834e7181272b9a15328b82524', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/2_Normalize/config.json'}, {'bytes': 22234, 'name': 'README.md', 'sha256': '2c058c304c68221f1de80979594036eff3972b2bce686bb7b0f43621a6b0b011', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/README.md'}, {'bytes': 1016, 'name': 'chat_template.jinja', 'sha256': '4b852efc0b9960283e735363331e6f325b33bc74bdbaa076f595bc4e9b94d85e', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/chat_template.jinja'}, {'bytes': 4455, 'name': 'config.json', 'sha256': 'b8f1e9931b57fbc054acdb445c41765d55b0074c58d145fa82839941ad1b5bb3', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/config.json'}, {'bytes': 1565, 'name': 'config_sentence_transformers.json', 'sha256': '031e56a498d33c349ab489a21885bcfe25b4fcba841149dc99e1e90d4a7c28f5', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/config_sentence_transformers.json'}, {'bytes': 1488915288, 'name': 'model.safetensors', 'sha256': '197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/model.safetensors'}, {'bytes': 413, 'name': 'modules.json', 'sha256': '3d02572a0455b832de67fb8e63a54981bc7e8b46e337c95e917bd8122a533bfd', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/modules.json'}, {'bytes': 511, 'name': 'preprocessor_config.json', 'sha256': 'ea2ae257e901064abdd98dceb19f2b0da06af600bed15e0f99f5c85c37ee9d78', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/preprocessor_config.json'}, {'bytes': 1788, 'name': 'processor_config.json', 'sha256': '168f6a08522f3ce5dea596d94d003af2fd691742d4f41fe1f9d8cce76bfbf69c', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/processor_config.json'}, {'bytes': 747, 'name': 'sentence_bert_config.json', 'sha256': 'b1bcd9f2dce3ae863b359e87d0710b5dbc3314a59ecb4e2f97c7778fc8e4b228', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/sentence_bert_config.json'}, {'bytes': 32170510, 'name': 'tokenizer.json', 'sha256': '4d777ef5bdc1aa36227abdfb77c3e49e7b9c892d16e1b6bda41c393504828be4', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/tokenizer.json'}, {'bytes': 4689013, 'name': 'tokenizer.model', 'sha256': 'e594c8a90eb08d8bda498ff4747977dc827ae0c3c56b5c0d41a605a22d02ef03', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/tokenizer.model'}, {'bytes': 1599, 'name': 'tokenizer_config.json', 'sha256': '17bd5d6e9364ca49a534e1502076593317c298d4a663623091ed45388f004874', 'url': 'https://huggingface.co/google/embeddinggemma-2/resolve/f9972ac22e696a105c482202646979e33e4b5a1e/tokenizer_config.json'}], 'maximum_asset_bytes': 2147483648, 'total_bytes': 1525810627, 'retries': 0}
PREPARATION_CONTRACT = {'schema': 'hepta-owned-gpu-preparation-contract-v1', 'python_identity': {'executable': '/usr/bin/python3', 'bytes': 6536120, 'path': '/usr/bin/python3.13', 'sha256': 'dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f', 'version': '3.13.18'}, 'recipe_sha256': '9960e4c445da384b998d599d5e71ae2b0e3490ea18a65ed93e96c6214d7362a8', 'source': {'bytes': 12092, 'sha256': '2123e02dbf1970f0819744394cb6dc3c8e8454d16d56873d1fdb259b2565bba1'}, 'task_wall_seconds': 1560, 'preparation_wall_seconds': 900, 'scientific_wall_seconds': 600, 'reap_and_publication_seconds': 60, 'preparation_CPU': [240, 250], 'preparation_AS': 1073741824, 'preparation_FSIZE': 2147483648, 'preparation_NOFILE': 64, 'preparation_affinity': 1, 'preparation_nice': 15, 'initial_payload_attempts': 15, 'maximum_HTTP_requests_including_redirects': 90, 'complete_download_body_bytes': 1525810627, 'foundation_forward_calls_in_preparation': 0, 'existing_dedicated_runtime': {'account': 'qiqian', 'provision_key': 'ndu-prospective-encoder-29c21622-v1', 'profile_fingerprint': '35a9a9e6a7114d3bb243b482660dcfc914b82f1e031cd6f5be01b9d306a351ec', 'endpoint': 'gpu-t4-s-ft-usc1a1-2fp2eprl2islm', 'kernel_id': '98b1db15-dfba-4739-894f-c8a772b071e4', 'client_session_id': '6f0a836c-20de-458c-91ea-86f4014bc1bb', 'session_name': 'hepta-797be8224dfe4ed19c39cb92e18150ea', 'profile_path': '/home/qian-qi/.local/state/hepta-colab/profiles/e6e40ada9a0b558d893ef71e22506b5fa7b41c23fb657ace8cafc12416def359.json'}, 'no_runtime_allocation_or_restart': True}
PREPARATION_SOURCE = '"""Explicit 2 GiB asset-input profile; no model import, fallback or retry."""\nimport hashlib\nimport importlib.metadata as metadata\nimport json\nimport os\nfrom pathlib import Path\nimport platform\nimport resource\nimport stat\nimport sys\nimport time\nimport traceback\nfrom urllib.error import HTTPError\nfrom urllib.parse import urlsplit, urljoin\nfrom urllib.request import Request, HTTPSHandler, HTTPRedirectHandler, ProxyHandler, build_opener\n\n\ndef canonical(v): return (json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\\n").encode()\ndef need(v, text):\n    if not v: raise ValueError(text)\ndef save(p, raw):\n    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)\n    with os.fdopen(fd, "wb") as f:\n        view = memoryview(raw)\n        while view:\n            n = f.write(view); need(n > 0, "Progressing retained bytes"); view = view[n:]\n        f.flush(); os.fsync(f.fileno())\n    need(Path(p).read_bytes() == raw, "Readback complete original")\ndef whole(p, expected, check):\n    need(all(not q.is_symlink() for q in (p, *p.parents)), "Nonsymlink asset")\n    h = hashlib.sha256(); size = 0\n    with p.open("rb") as f:\n        a = os.fstat(f.fileno()); need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1, "Single link file")\n        while True:\n            check(); raw = f.read(1 << 20)\n            if not raw: break\n            size += len(raw); h.update(raw)\n        b = os.fstat(f.fileno())\n    need((a.st_size, a.st_mtime_ns, a.st_ctime_ns) == (b.st_size, b.st_mtime_ns, b.st_ctime_ns)\n         and size == expected["bytes"] and h.hexdigest() == expected["sha256"], "Whole original asset SHA")\n    return {"bytes": size, "sha256": h.hexdigest()}\n\n\nclass NoRedirect(HTTPRedirectHandler):\n    def redirect_request(self, *args, **kwargs): return None\n\n\nclass Preparation:\n    def __init__(self, cfg):\n        self.cfg = cfg; self.start = time.monotonic(); self.sequence = self.requests = self.returned_bytes = 0\n        self.root = Path(cfg["environment_root"])\n        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)\n        self.model = self.root / "model"; self.model.mkdir(mode=0o700)\n        self.logs = self.root / "preparation_records"; self.logs.mkdir(mode=0o700)\n        self.inventory = []\n        self.python_identity = None\n        self.opener = build_opener(ProxyHandler({}), HTTPSHandler(), NoRedirect())\n\n    def check(self):\n        need(time.monotonic() - self.start < 870, "Fixed preparation work boundary")\n\n    def record(self, tag, value):\n        self.sequence += 1\n        save(self.logs / ("%04d_%s.json" % (self.sequence, tag)), canonical(value))\n\n    def environment(self):\n        cfg = self.cfg; recipe = cfg["recipe"]\n        binding = json.loads(Path(cfg["binding_path"]).read_bytes())\n        need(recipe["maximum_asset_bytes"] == 2 << 30 and len(recipe["files"]) == 15\n             and sum(r["bytes"] for r in recipe["files"]) == 1525810627, "Declared exact asset capacity")\n        need(binding["model_assets"] == recipe["files"], "Fixed original fifteen-asset recipe")\n        env = binding["environment"]\n        need(env["approval"] == "root-frozen-before-model-load" and env["observed_only"] is False,\n             "Actual GPU environment lock before any asset GET")\n        resolved = Path(sys.executable).resolve(strict=True)\n        self.python_identity = {"executable": sys.executable, "path": str(resolved),\n                                "version": platform.python_version()}\n        # Keep the observed invocation alias and resolved binary distinct. Both\n        # are bound before any asset request; never rewrite the alias in a return.\n        need(self.python_identity == {k: cfg["python_identity"][k]\n             for k in ("executable", "path", "version")}, "Actual invocation and resolved Python")\n        binary = whole(resolved, env["python"], self.check)\n        self.python_identity.update(binary)\n        self.record("python_identity_before_assets", self.python_identity)\n        need(self.python_identity == env["python"] == cfg["python_identity"],\n             "Raw executable, resolved binary bytes and actual environment lock agree")\n        packages = {}\n        for dist in metadata.distributions():\n            name = dist.metadata["Name"].lower().replace("_", "-").replace(".", "-")\n            need(name not in packages, "Distinct normalized distribution")\n            packages[name] = dist.version\n        need(packages == env["all_distributions"], "All distributions unchanged")\n        for name, version in env["versions"].items():\n            need(metadata.version(name) == version, "Fixed new GPU packages")\n        tf = Path(metadata.distribution("transformers").locate_file("transformers"))\n        required_sources={\'__init__.py\',\'audio_utils.py\',\'models/auto/feature_extraction_auto.py\',\n            \'models/embedding_gemma2/modeling_embedding_gemma2.py\',\n            \'models/embedding_gemma2/processing_embedding_gemma2.py\',\n            \'models/embedding_gemma2/video_processing_embedding_gemma2.py\',\n            \'models/gemma4/feature_extraction_gemma4.py\',\'processing_utils.py\',\n            \'video_processing_utils.py\',\'video_utils.py\'}\n        need(set(env[\'transformers_sources\'])==required_sources,\'Exactly ten actual source pins before asset GET\')\n        sources = {}\n        for name, row in env["transformers_sources"].items():\n            whole(tf / name, row, self.check); sources[name] = (tf / name).read_text()\n        self.record("environment_before_assets", {"python": sys.version, "packages": packages,\n                    "source_originals": sources, "model_imports": 0})\n        statv = os.statvfs(self.root)\n        need(statv.f_bavail * statv.f_frsize >= 8 << 30, "Eight GiB actual free storage")\n\n    def asset(self, index, item):\n        self.check()\n        need(0 < item["bytes"] <= 2 << 30 and not item["name"].startswith("/")\n             and all(p not in ("", ".", "..") for p in item["name"].split("/")), "One canonical monolithic model asset")\n        url = item["url"]; response = None\n        for hop in range(6):\n            self.check(); u = urlsplit(url)\n            need(u.scheme == "https" and not u.username and not u.password and u.port in (None, 443)\n                 and u.hostname and (u.hostname == "huggingface.co" or u.hostname.endswith(".huggingface.co")\n                      or u.hostname.endswith(".hf.co") or u.hostname.endswith(".amazonaws.com")),\n                 "Official asset HTTPS redirect domain")\n            self.requests += 1\n            need(self.requests <= 90, "Fifteen assets, at most five redirects each")\n            self.record("http_intent", {"asset": index, "hop": hop, "url": url, "method": "GET"})\n            try: response = self.opener.open(Request(url, headers={"Accept-Encoding": "identity",\n                "User-Agent": "hepta-owned-gpu-assets/1"}), timeout=60)\n            except HTTPError as exc: response = exc\n            headers = {k: response.headers.get_all(k, []) for k in response.headers.keys()}\n            self.record("http_headers_return", {"asset": index, "hop": hop, "status": response.status,\n                        "url": response.geturl(), "headers": headers})\n            if response.status in (301, 302, 303, 307, 308):\n                locations = response.headers.get_all("Location", [])\n                response.close(); response = None\n                need(len(locations) == 1 and hop < 5, "Finite explicit redirect")\n                url = urljoin(url, locations[0]); continue\n            break\n        need(response is not None, "Final asset response")\n        partial = self.model / (item["name"] + ".partial")\n        partial.parent.mkdir(parents=True, exist_ok=True, mode=0o700)\n        need(all(not q.is_symlink() for q in (partial, *partial.parents)), "Canonical owned asset prefix")\n        h = hashlib.sha256(); written = 0; error = None\n        try:\n            need(response.status == 200 and response.headers.get_all("Content-Encoding", []) in ([], ["identity"])\n                 and not response.headers.get_all("Content-Range", []), "Whole identity response")\n            need(response.headers.get_all("Content-Length", []) in ([], [str(item["bytes"])]), "Original size")\n            fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)\n            with os.fdopen(fd, "wb") as f:\n                try:\n                    while True:\n                        self.check(); raw = response.read(min(1 << 20, item["bytes"] + 1 - written))\n                        if not raw: break\n                        # Retain each returned chunk before the subsequent size gate.\n                        view = memoryview(raw)\n                        while view:\n                            n = f.write(view); need(n > 0, "Progressing asset prefix")\n                            h.update(view[:n]); written += n; self.returned_bytes += n; view = view[n:]\n                        f.flush()\n                        need(written <= item["bytes"] and self.returned_bytes <= 1525810642, "Observed bytes bound")\n                except BaseException as exc:\n                    partial_return = getattr(exc, "partial", None)\n                    if type(partial_return) is bytes and partial_return:\n                        view = memoryview(partial_return)\n                        while view:\n                            n = f.write(view); need(n > 0, "Progressing exception partial")\n                            h.update(view[:n]); written += n; self.returned_bytes += n; view = view[n:]\n                        self.record("exception_partial", {"asset": index, "bytes": len(partial_return),\n                            "sha256": hashlib.sha256(partial_return).hexdigest(), "included_in_saved_prefix": True})\n                    raise\n                finally: f.flush(); os.fsync(f.fileno())\n        except BaseException as exc: error = exc\n        finally:\n            response.close()\n            self.record("asset_terminal", {"asset": index, "written_bytes": written, "sha256": h.hexdigest(),\n                        "error": None if error is None else {"type": type(error).__name__, "message": str(error)}})\n        if error is not None: raise error\n        actual = whole(partial, item, self.check)\n        target = self.model / item["name"]\n        need(not target.exists(), "No replacement of a model asset")\n        partial.rename(target)\n        self.inventory.append({"name": item["name"], **actual})\n\n\ndef main():\n    cfg = json.loads(Path(sys.argv[1]).read_bytes())\n    work = Path(cfg["work"]); prep = Preparation(cfg); failure = None\n    try:\n        prep.environment()\n        for index, item in enumerate(cfg["recipe"]["files"]): prep.asset(index, item)\n    except BaseException as exc:\n        failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}\n    finally:\n        records = []\n        for file in sorted(prep.logs.iterdir()):\n            raw = file.read_bytes()\n            records.append({"name": file.name, "original_text": raw.decode(), "bytes": len(raw),\n                            "sha256": hashlib.sha256(raw).hexdigest()})\n        details = {"python_executable": sys.executable, "python_identity": prep.python_identity,\n            "environment_root": str(prep.root),\n            "model_root": str(prep.model), "assets": prep.inventory, "http_requests": prep.requests,\n            "returned_body_bytes": prep.returned_bytes, "records": records,\n            "model_loads": 0, "foundation_forwards": 0}\n        report = {"schema": "hepta.owned-gpu-preparation.v1", "identity": cfg["identity"],\n            "recipe_sha256": cfg["recipe_sha256"], "success": failure is None, "error": failure,\n            "wall_seconds": time.monotonic() - prep.start, "details": details}\n        save(work / "GPU_PREPARATION.json", canonical(report))\n        save(work / "GPU_ASSET_INVENTORY.json", canonical({"assets": prep.inventory, "complete": failure is None}))\n    if failure is not None: raise RuntimeError("Owned GPU asset preparation failed")\n\n\nif __name__ == "__main__": main()\n'
PREPARATION_ARTIFACTS = ['GPU_PREPARATION.json', 'GPU_ASSET_INVENTORY.json']
SCIENCE_SOURCE_SHA256 = '6e5a5517ffdb14e60332340bee02e8596ff2f1e315bb76f81634515371dfb59c'
PROCESS_PROFILE = {'name': 'private-owned-t4-process-v1', 'wall_seconds': 600, 'cpu_soft_seconds': 550, 'cpu_hard_seconds': 560, 'address_space': 'inherited-unchanged', 'file_bytes': 134217728, 'rss_monitor_bytes': 8589934592, 'nofile': 128, 'nice': 15, 'affinity_count': 1, 'cgroup_enforced': False, 'gpu_allocator_fraction': 0.75, 'hard_gpu_memory_limit_claimed': False}
OWNED_INPUT_NAMES = frozenset({'SOURCE_PUBLIC_MANIFEST.json', 'observed_01_0.bin', 'observed_02_2.bin', 'observed_02_0.bin', 'observed_03_1.bin', 'observed_00_0.bin', 'observed_00_2.bin', 'observed_06_0.bin', 'observed_03_2.bin', 'observed_00_1.bin', 'observed_04_2.bin', 'observed_00_3.bin', 'observed_01_1.bin', 'observed_01_2.bin', 'observed_04_0.bin', 'observed_06_3.bin', 'observed_01_3.bin', 'observed_06_1.bin', 'GPU_INPUT_MANIFEST.json', 'observed_02_3.bin', 'GPU_BINDING.json', 'observed_06_2.bin', 'observed_02_1.bin', 'observed_04_1.bin', 'observed_05_0.bin', 'observed_05_2.bin', 'observed_05_3.bin', 'observed_03_0.bin', 'observed_04_3.bin', 'SCIENCE_SOURCES.json', 'observed_03_3.bin', 'observed_05_1.bin'})


class PrivateInputError(ValueError):
    pass


def require(value, code):
    if not value:
        raise PrivateInputError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(body):
    return hashlib.sha256(body).hexdigest()


def unique_json(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            require(key not in value, 'PRIVATE_DUPLICATE_JSON_KEY')
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: require(False, 'PRIVATE_NONFINITE_JSON'))


def regular_bytes(path, maximum, *, expected=None, owner_private=False):
    path = Path(path)
    require(path.is_absolute() and '..' not in path.parts, 'PRIVATE_ABSOLUTE_PATH_REQUIRED')
    for parent in (path, *path.parents):
        require(not parent.is_symlink(), 'PRIVATE_SYMLINK_PATH')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
                'PRIVATE_REGULAR_SINGLE_LINK_REQUIRED')
        require(0 <= before.st_size <= maximum, 'PRIVATE_FILE_SIZE_LIMIT')
        if owner_private:
            require(before.st_uid == os.geteuid() and not before.st_mode & 0o077,
                    'PRIVATE_LOCAL_SOURCE_NOT_PRIVATE')
        raw = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_nlink')
    current = path.lstat()
    require(all(getattr(before, k) == getattr(after, k) == getattr(current, k)
                for k in fields), 'PRIVATE_SOURCE_CHANGED')
    require(len(raw) <= maximum, 'PRIVATE_FILE_SIZE_LIMIT')
    if expected is not None:
        require(len(raw) == expected['bytes'] and digest(raw) == expected['sha256'],
                'PRIVATE_SOURCE_IDENTITY_MISMATCH')
    return raw


def declaration(raw, task_id):
    value = unique_json(raw)
    require(isinstance(value, dict) and set(value) ==
            {'schema', 'owning_task', 'is_private', 'license_name', 'total_bytes', 'files'},
            'PRIVATE_MANIFEST_FIELDS')
    require(value['schema'] == 'hepta-private-input-manifest-v1'
            and value['owning_task'] == task_id and value['is_private'] is True,
            'PRIVATE_MANIFEST_OWNER_OR_SCHEMA')
    require(isinstance(value['license_name'], str)
            and re.fullmatch(r'[A-Za-z0-9_.-]{1,80}', value['license_name']), 'PRIVATE_LICENSE_FIELD')
    files = value['files']
    require(isinstance(files, list) and 1 <= len(files) <= MAX_FILES, 'PRIVATE_FILE_COUNT')
    names, inventory = set(), []
    for row in files:
        require(isinstance(row, dict) and set(row) == {'name', 'path', 'bytes', 'sha256'},
                'PRIVATE_FILE_FIELDS')
        name = row['name']
        require(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,119}', name)
                and name not in names and name not in {'manifest.json', ATTESTATION, RESOURCE_ATTESTATION},
                'PRIVATE_FILE_NAME')
        require(type(row['bytes']) is int and 0 < row['bytes'] <= MAX_FILE
                and isinstance(row['sha256'], str) and re.fullmatch(r'[a-f0-9]{64}', row['sha256'])
                and isinstance(row['path'], str) and Path(row['path']).is_absolute(),
                'PRIVATE_FILE_IDENTITY')
        names.add(name)
        inventory.append({k: row[k] for k in ('name', 'bytes', 'sha256')})
    total = sum(row['bytes'] for row in inventory)
    require(type(value['total_bytes']) is int and value['total_bytes'] == total <= MAX_TOTAL,
            'PRIVATE_TOTAL_SIZE')
    return value, inventory


def pack_declared(raw, task_id):
    require(len(raw) <= 128 << 10, 'PRIVATE_MANIFEST_SIZE')
    value, inventory = declaration(raw, task_id)
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, 'w', compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for name, body in [('manifest.json', raw)] + [
                (row['name'], regular_bytes(row['path'], MAX_FILE, expected=row, owner_private=True))
                for row in value['files']]:
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o600) << 16
            archive.writestr(info, body)
    bundle = memory.getvalue()
    require(len(bundle) <= MAX_BUNDLE, 'PRIVATE_ARCHIVE_SIZE')
    return value, inventory, bundle


def plan_contract(raw, task_id):
    _value, _inventory, bundle = pack_declared(raw, task_id)
    return {'schema': SCHEMA, 'archive': {'bytes': len(bundle), 'sha256': digest(bundle)},
            'process_profile': PROCESS_PROFILE.copy(),
            'protocol_sha256': digest(Path(__file__).read_bytes()),
            'preparation': PREPARATION_CONTRACT.copy()}


def snapshot(manifest_path, expected_sha, binding):
    require(set(binding) == {'task_id', 'intent_sha256', 'account_identity_sha256'}, 'PRIVATE_ROUTER_BINDING')
    require(all(isinstance(binding[k], str) and re.fullmatch(r'[a-f0-9]{64}', binding[k])
                for k in ('intent_sha256', 'account_identity_sha256')), 'PRIVATE_ROUTER_DIGEST')
    raw = regular_bytes(manifest_path, 128 << 10, owner_private=True)
    require(digest(raw) == expected_sha, 'PRIVATE_MANIFEST_HASH')
    value, inventory, bundle = pack_declared(raw, binding['task_id'])
    return {'schema': SCHEMA, 'router_binding': binding, 'manifest_sha256': expected_sha,
            'files': inventory, 'total_bytes': value['total_bytes'],
            'archive': {'bytes': len(bundle), 'sha256': digest(bundle)},
            'process_profile': PROCESS_PROFILE.copy(),
            'protocol_sha256': digest(Path(__file__).read_bytes()),
            'preparation': PREPARATION_CONTRACT.copy()}, bundle


def router_contract(record):
    intent = record['intent']
    expected = dict(intent['colab_private_input_protocol'])
    expected.update(router_binding={'task_id': record['request_id'], 'intent_sha256': record['digest'],
                    'account_identity_sha256': record['account_identity_sha256']},
                    manifest_sha256=intent['private_input_manifest_sha256'],
                    files=intent['private_input_files'], total_bytes=intent['private_input_total_bytes'])
    return expected


def router_contract_matches(record, observed):
    return observed == router_contract(record)


def create_file(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def identity(payload):
    return {k: payload[k] for k in ('job_id', 'payload_sha256', 'endpoint', 'kernel_id', 'session_id')}


def contract(payload):
    gpu_payload_resources(payload)
    require(set(payload['artifacts']) == {ATTESTATION,RESOURCE_ATTESTATION,*PREPARATION_ARTIFACTS,'GPU_ENCODER.original.zip','GPU_ENCODER_RECEIPT.json','GPU_SOURCE_AFTER.json'}, 'GPU_EXACT_COMPLETE_ARTIFACT_SET')
    value = payload['private_inputs']
    require(isinstance(value, dict) and set(value) ==
            {'schema', 'router_binding', 'manifest_sha256', 'files', 'total_bytes',
             'archive', 'process_profile', 'protocol_sha256', 'preparation'}, 'PRIVATE_CONTRACT_FIELDS')
    require(value['schema'] == SCHEMA and value['process_profile'] == PROCESS_PROFILE,
            'PRIVATE_PROTOCOL_OR_RESOURCE_PROFILE')
    require(payload['wall_seconds'] == TASK_WALL_SECONDS, 'PRIVATE_FIXED_PARENT_WALL')
    require(value['preparation'] == PREPARATION_CONTRACT
            and payload['code_sha256'] == SCIENCE_SOURCE_SHA256
            and {row['name'] for row in value['files']} == OWNED_INPUT_NAMES,
            'OWNED_PREPARATION_RECIPE_SOURCE_AND_INPUTS')
    require(set(PREPARATION_ARTIFACTS) <= set(payload['artifacts']),
            'OWNED_PREPARATION_ARTIFACTS_REQUIRED')
    # Before-child canonicalization is intentionally restricted to the proven
    # ASCII identity / fixed integers / bool-null domain.
    require(all(isinstance(v, str) and v.isascii() and all(32 <= ord(c) < 127 for c in v)
                for v in identity(payload).values()), 'OWNED_IDENTITY_ASCII_DOMAIN')
    require(ATTESTATION in payload['artifacts'] and RESOURCE_ATTESTATION in payload['artifacts'],
            'PRIVATE_ATTESTATION_ARTIFACT_REQUIRED')
    require(type(value['archive']['bytes']) is int and 0 < value['archive']['bytes'] <= MAX_BUNDLE,
            'PRIVATE_ARCHIVE_SIZE')
    root = Path(payload['remote_dir'])
    require(root.is_absolute() and str(root).startswith('/content/') and '..' not in root.parts,
            'PRIVATE_REMOTE_ROOT')
    stage = root.with_name(root.name + '.private-inputs-owned-gpu-v1')
    claim = identity(payload) | {'private_inputs': value, 'code_sha256': payload['code_sha256']}
    return value, stage, claim


def prepare_remote(payload):
    value, stage, claim = contract(payload)
    for path in (stage, *stage.parents):
        require(not path.is_symlink(), 'PRIVATE_REMOTE_SYMLINK')
    stage.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    stage.mkdir(mode=0o700, exist_ok=False)
    create_file(stage / 'claim.json', canonical(claim))
    print(json.dumps({'job_id': payload['job_id'], 'private_inputs_claimed': True,
                      'scientific_child_started': False}), flush=True)


def stage_before_child(payload, work):
    value, stage, claim = contract(payload)
    require(unique_json(regular_bytes(stage / 'claim.json', 65536)) == claim, 'PRIVATE_REMOTE_CLAIM')
    raw = regular_bytes(stage / 'inputs.zip', MAX_BUNDLE, expected=value['archive'])
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        infos = archive.infolist()
        names = [row.filename for row in infos]
        require(len(names) == len(set(names)) and set(names) ==
                {'manifest.json', *(row['name'] for row in value['files'])} and not archive.comment,
                'PRIVATE_ARCHIVE_NAMESPACE')
        require(all(row.compress_type == zipfile.ZIP_STORED and not row.flag_bits & 1
                    and stat.S_ISREG(row.external_attr >> 16) and not row.is_dir() for row in infos),
                'PRIVATE_ARCHIVE_ENTRY')
        require(sum(row.file_size for row in infos) <= MAX_TOTAL + (128 << 10), 'PRIVATE_ARCHIVE_EXPANSION')
        manifest = archive.read('manifest.json')
        require(len(manifest) <= 128 << 10 and digest(manifest) == value['manifest_sha256'], 'PRIVATE_REMOTE_MANIFEST')
        declared, inventory = declaration(manifest, value['router_binding']['task_id'])
        require(inventory == value['files'] and declared['total_bytes'] == value['total_bytes'],
                'PRIVATE_REMOTE_INVENTORY')
        inputs = Path(work).parent / 'inputs'
        inputs.mkdir(mode=0o700, exist_ok=False)
        for row in inventory:
            body = archive.read(row['name'])
            require(len(body) == row['bytes'] and digest(body) == row['sha256'], 'PRIVATE_REMOTE_FILE')
            create_file(inputs / row['name'], body)
    verify_inputs(payload, inputs)
    receipt = attestation(payload, inputs, after=False)
    create_file(Path(work) / ATTESTATION, canonical(receipt))
    return inputs


def verify_inputs(payload, inputs):
    value = payload['private_inputs']
    require({path.name for path in Path(inputs).iterdir()} == {row['name'] for row in value['files']},
            'PRIVATE_INPUT_NAMESPACE_CHANGED')
    for row in value['files']:
        regular_bytes(Path(inputs) / row['name'], MAX_FILE, expected=row)


def stage_after_child(payload, work, inputs):
    verify_inputs(payload, inputs)
    path = Path(work) / ATTESTATION
    receipt = unique_json(regular_bytes(path, 65536))
    expected = attestation(payload, inputs, after=False)
    require(receipt == expected, 'PRIVATE_ATTESTATION_CHANGED')
    receipt['all_file_bytes_unchanged_after_child'] = True
    temporary = path.with_name(path.name + '.after.tmp')
    create_file(temporary, canonical(receipt))
    os.replace(temporary, path)


def attestation(payload, inputs, *, after):
    value = payload['private_inputs']
    return identity(payload) | {'schema': 'hepta-colab-private-input-attestation-owned-gpu-v1',
        'manifest_sha256': value['manifest_sha256'], 'files': value['files'], 'total_bytes': value['total_bytes'],
        'router_binding': value['router_binding'], 'all_file_bytes_verified_before_child': True,
        'all_file_bytes_unchanged_after_child': True if after else None, 'input_root': str(inputs)}


def owned_hash_file(path, expected, check_parent):
    path = Path(path)
    require(path.is_absolute() and '..' not in path.parts, 'OWNED_FILE_ABSOLUTE')
    for parent in (path, *path.parents):
        require(not parent.is_symlink(), 'OWNED_FILE_NO_SYMLINK')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and before.st_uid == os.geteuid() and 0 < before.st_size <= 2 << 30,
                'OWNED_FILE_REGULAR')
        h, size = hashlib.sha256(), 0
        while True:
            check_parent()
            chunk = os.read(fd, 1 << 20)
            if not chunk:
                break
            size += len(chunk)
            require(size <= before.st_size, 'OWNED_FILE_COMPLETE_SIZE')
            h.update(chunk)
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_mode', 'st_uid', 'st_nlink')
        after, current = os.fstat(fd), path.lstat()
        require(all(getattr(before, k) == getattr(after, k) == getattr(current, k) for k in fields)
                and size == before.st_size
                and {'bytes': size, 'sha256': h.hexdigest()} ==
                    {k: expected[k] for k in ('bytes', 'sha256')}, 'OWNED_FILE_FULL_POSTIMAGE')
        return {'bytes': size, 'sha256': h.hexdigest()}
    finally:
        os.close(fd)

"""Source fragment assembled into the independent immutable GPU protocol."""

def validate_bound_profile(profile, declaration):
    require(declaration.get('schema') == SCHEMA, 'GPU_SCHEMA_REQUIRED')
    require(profile.fingerprint == OWNED_RUNTIME['profile_fingerprint']
        and profile.endpoint == OWNED_RUNTIME['endpoint']
        and profile.kernel_id == OWNED_RUNTIME['kernel_id']
        and profile.session_id == OWNED_RUNTIME['client_session_id']
        and profile.session_name == OWNED_RUNTIME['session_name']
        and profile.resource_contract is None
        and (profile.max_wall_seconds, profile.max_artifact_bytes, profile.max_output_bytes)
            == (3600, 128 << 20, 8 << 20), 'EXACT_OWNED_GPU_BASE_PROFILE')

def validate_launcher_context(context, provision_key):
    require(provision_key == OWNED_RUNTIME['provision_key']
        and context['router_binding']['task_id'] == TASK_ID
        and context['process_profile'] == PROCESS_PROFILE
        and context['preparation'] == PREPARATION_CONTRACT,
        'GPU_EXPLICIT_OWNED_PROVISION_BINDING')

def payload_fields(profile, declaration):
    validate_bound_profile(profile, declaration)
    return {'resource_contract': GPU_RESOURCE_CONTRACT, 'max_work_file_bytes': 128 << 20}

def gpu_payload_resources(payload):
    require(payload.get('resource_contract') == GPU_RESOURCE_CONTRACT
        and payload.get('max_work_file_bytes') == 128 << 20
        and payload.get('wall_seconds') == 1560
        and payload.get('max_artifact_bytes') == 128 << 20
        and payload.get('max_output_bytes') == 8 << 20
        and payload.get('endpoint') == OWNED_RUNTIME['endpoint']
        and payload.get('kernel_id') == OWNED_RUNTIME['kernel_id']
        and payload.get('session_id') == OWNED_RUNTIME['client_session_id'],
        'GPU_EXPLICIT_OWNED_PAYLOAD_AND_CAPS')
    return GPU_RESOURCE_CONTRACT

def owned_environment_root(task_id):
    require(task_id == TASK_ID, 'ONE_PROSPECTIVE_GPU_TASK')
    return Path('/content/hepta_owned_gpu_encoder_v1') / digest(task_id.encode('ascii'))

def owned_science_environment(environment_root):
    return {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'LC_ALL': 'C.UTF-8',
        'TMPDIR': str(Path(environment_root) / 'tmp'), 'HOME': str(environment_root),
        'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1',
        'NUMEXPR_NUM_THREADS': '1', 'VECLIB_MAXIMUM_THREADS': '1', 'BLIS_NUM_THREADS': '1',
        'RAYON_NUM_THREADS': '1', 'TOKENIZERS_PARALLELISM': 'false', 'HF_HUB_OFFLINE': '1',
        'TRANSFORMERS_OFFLINE': '1', 'PYTHONDONTWRITEBYTECODE': '1',
        'CUBLAS_WORKSPACE_CONFIG': ':4096:8', 'CUDA_VISIBLE_DEVICES': '0',
        'HEPTA_GPU_MODEL_ROOT': str(Path(environment_root) / 'model')}


def owned_preparation_bootstrap():
    return """import os,resource,runpy,sys
os.umask(0o077)
for kind,soft,hard in ((resource.RLIMIT_CPU,240,250),
 (resource.RLIMIT_AS,1<<30,1<<30),(resource.RLIMIT_FSIZE,2<<30,2<<30),
 (resource.RLIMIT_NOFILE,64,64),(resource.RLIMIT_CORE,0,0)):
 a,b=resource.getrlimit(kind)
 cap=lambda old,new:new if old==resource.RLIM_INFINITY else min(old,new)
 hard=cap(b,hard);resource.setrlimit(kind,(min(cap(a,soft),hard),hard))
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
if os.nice(0)<15:os.nice(15-os.nice(0))
sys.argv=sys.argv[1:]
runpy.run_path(sys.argv[0],run_name='__main__')
"""


def child_bootstrap(payload, work, inputs):
    # This executes only in the new scientific child. It does not change its
    # authenticated parent kernel's limits or claim a cgroup/aggregate limit.
    resource_path = str(Path(work) / RESOURCE_ATTESTATION)
    profile = payload['private_inputs']['process_profile']
    return '''import os,resource,runpy,sys,json
os.umask(0o077)
p = ''' + repr(profile) + '''
def lower(kind,soft,hard):
    a,b=resource.getrlimit(kind)
    cap=lambda old,new:new if old==resource.RLIM_INFINITY else min(old,new)
    hard=cap(b,hard); resource.setrlimit(kind,(min(cap(a,soft),hard),hard))
    return list(resource.getrlimit(kind))
limits={"CPU":lower(resource.RLIMIT_CPU,p["cpu_soft_seconds"],p["cpu_hard_seconds"]),
 "AS":list(resource.getrlimit(resource.RLIMIT_AS)),
 "FSIZE":lower(resource.RLIMIT_FSIZE,p["file_bytes"],p["file_bytes"]),
 "NOFILE":lower(resource.RLIMIT_NOFILE,p["nofile"],p["nofile"]),
 "CORE":lower(resource.RLIMIT_CORE,0,0)}
os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
if os.nice(0)<p["nice"]: os.nice(p["nice"]-os.nice(0))
for key in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS",
            "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS",
            "RAYON_NUM_THREADS"):
    os.environ[key]="1"
for key in ("HF_HUB_OFFLINE","TRANSFORMERS_OFFLINE","PYTHONDONTWRITEBYTECODE"):
    os.environ[key]="1"
record={"schema":"hepta-colab-private-process-resource-owned-gpu-v1","profile":p,
 "identity":''' + repr(identity(payload)) + ''',"code_sha256":''' + repr(payload['code_sha256']) + ''',
 "actual_rlimits":limits,"affinity":sorted(os.sched_getaffinity(0)),"nice":os.nice(0),
 "python":sys.version,"python_executable":sys.executable,"pid":os.getpid(),
 "cgroup_enforced":False,"source_imports_before_limits":False,
 "address_space_inherited_unchanged":True,"hard_gpu_memory_limit_claimed":False}
with open(''' + repr(resource_path) + ''',"x") as f:
    json.dump(record,f,sort_keys=True,separators=(",",":")); f.flush(); os.fsync(f.fileno())
os.environ["HEPTA_PRIVATE_INPUT_ROOT"]=''' + repr(str(inputs)) + '''
os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]=''' + repr(str(Path(work) / ATTESTATION)) + '''
sys.argv=[sys.argv[1]]
runpy.run_path(sys.argv[0],run_name="__main__")
'''


def verify_resource_receipt(value, payload):
    require(value.get('schema') == 'hepta-colab-private-process-resource-owned-gpu-v1'
            and value.get('profile') == PROCESS_PROFILE and value.get('cgroup_enforced') is False,
            'PRIVATE_RESOURCE_RECEIPT_PROFILE')
    require(value.get('identity') == identity(payload)
            and value.get('code_sha256') == payload['code_sha256'], 'PRIVATE_RESOURCE_RECEIPT_IDENTITY')
    maxima = {'CPU': (550, 560), 'FSIZE': (128 << 20, 128 << 20),
              'NOFILE': (128, 128), 'CORE': (0, 0)}
    for name, bounds in maxima.items():
        observed = value.get('actual_rlimits', {}).get(name)
        require(isinstance(observed, list) and len(observed) == 2
                and all(type(v) is int and 0 <= v <= upper for v, upper in zip(observed, bounds)),
                'PRIVATE_RESOURCE_RECEIPT_LIMIT')
    require(isinstance(value.get('affinity'), list) and len(value['affinity']) == 1
            and type(value['affinity'][0]) is int and value['affinity'][0] >= 0
            and type(value.get('nice')) is int and value['nice'] >= 15,
            'PRIVATE_RESOURCE_RECEIPT_AFFINITY')
    require(value.get("address_space_inherited_unchanged") is True and value.get("hard_gpu_memory_limit_claimed") is False, "GPU_LIMIT_SCOPE")

def validate_python_identity(value):
    # Pure verification of a remote original. Do not resolve a GPU path on ROG.
    require(value == PREPARATION_CONTRACT['python_identity'], 'GPU_PYTHON_IDENTITY')


def validate_owned_preparation(receipt_raw, inventory_raw, payload):
    receipt = unique_json(receipt_raw); inventory = unique_json(inventory_raw)
    expected = [{k:r[k] for k in ('name','bytes','sha256')} for r in PREPARATION_RECIPE['files']]
    require(receipt.get('schema') == 'hepta.owned-gpu-preparation.v1'
        and receipt.get('identity') == identity(payload) and receipt.get('success') is True
        and receipt.get('error') is None and receipt.get('recipe_sha256') == PREPARATION_CONTRACT['recipe_sha256']
        and inventory == {'assets':expected,'complete':True}, 'GPU_COMPLETE_PREPARATION_RECEIPTS')
    detail = receipt['details']
    require(detail.get('assets') == expected and detail.get('model_loads') == 0
        and detail.get('foundation_forwards') == 0 and 15 <= detail.get('http_requests',0) <= 90
        and detail.get('returned_body_bytes') == 1525810627
        and detail.get('environment_root') == str(owned_environment_root(TASK_ID))
        and detail.get('model_root') == str(owned_environment_root(TASK_ID)/'model')
        and detail.get('python_executable') == PREPARATION_CONTRACT['python_identity']['executable'],
        'GPU_PREPARATION_IDENTITY')
    validate_python_identity(detail.get('python_identity'))
    for row in detail['records']:
        raw = row['original_text'].encode('utf8')
        require(len(raw)==row['bytes'] and digest(raw)==row['sha256'], 'GPU_COMPLETE_NETWORK_ORIGINAL')
    return receipt

def prepare_owned_environment(payload, work, inputs, run_phase, check_parent):
    import sys
    value, _stage, _claim = contract(payload)
    require(digest(PREPARATION_SOURCE.encode()) == PREPARATION_CONTRACT['source']['sha256'], 'GPU_PREPARER_PIN')
    root = owned_environment_root(TASK_ID)
    for p in (root,*root.parents): require(not p.is_symlink(),'GPU_OWNED_ROOT_SYMLINK')
    root.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    work = Path(work)
    script = work.parent/'provider-prepare.py'; config = work.parent/'provider-preparation-config.json'
    cfg = {'identity':identity(payload),'work':str(work),'environment_root':str(root),
           'binding_path':str(Path(inputs)/'GPU_BINDING.json'),'recipe':PREPARATION_RECIPE,
           'recipe_sha256':PREPARATION_CONTRACT['recipe_sha256'],
           'python_identity':PREPARATION_CONTRACT['python_identity']}
    create_file(script,PREPARATION_SOURCE.encode());create_file(config,canonical(cfg))
    check_parent()
    result = run_phase([sys.executable,'-I','-B','-u','-c',owned_preparation_bootstrap(),str(script),str(config)],
                        900,'provider_preparation',owned_science_environment(root))
    require(result['exit_code']==0 and result['stopped'] is True and result['reason'] is None,'GPU_PREP_NOT_READY')
    receipt_raw=regular_bytes(work/PREPARATION_ARTIFACTS[0],4<<20,owner_private=True)
    inventory_raw=regular_bytes(work/PREPARATION_ARTIFACTS[1],1<<20,owner_private=True)
    receipt=validate_owned_preparation(receipt_raw,inventory_raw,payload)
    binding=unique_json(regular_bytes(Path(inputs)/'GPU_BINDING.json',1<<20))
    for row in PREPARATION_RECIPE['files']:owned_hash_file(root/'model'/row['name'],row,check_parent)
    import importlib.metadata as metadata
    tf=Path(metadata.distribution('transformers').locate_file('transformers'))
    for name,row in binding['environment']['transformers_sources'].items():owned_hash_file(tf/name,row,check_parent)
    (root/'tmp').mkdir(mode=0o700,exist_ok=False)
    verify_inputs(payload,inputs)
    require(regular_bytes(script,256<<10)==PREPARATION_SOURCE.encode(),'GPU_PREPARER_POSTIMAGE')
    return {'python_executable':receipt['details']['python_executable'],'environment_root':str(root),
        'receipt_sha256':digest(receipt_raw),'inventory_sha256':digest(inventory_raw),
        'whole_preparation_closed':True,'all15_assets_and10_sources_whole_postimages':True,
        'fresh_scientific_child_required':True,'capacity_reserved':False,
        'foundation_forward_calls_in_preparation':0}


