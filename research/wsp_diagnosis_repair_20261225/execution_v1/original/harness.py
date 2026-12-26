"""Shared action protocol, evaluation and historical Gemma generation."""
import contextlib,hashlib,json,os,re,selectors,signal,stat,subprocess,sys,time
from pathlib import Path
import torch
from torch.utils.data import DataLoader,Subset
from torchvision.datasets import MNIST
from network import build_model,preprocess
ROOT=Path(__file__).resolve().parent
MODEL_FACTORY=build_model
ID_PATTERN=re.compile(r"[a-zA-Z0-9_]{1,40}\Z")
def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    temp.replace(path)


class Evaluator:
    def __init__(self, manifest):
        self.reference = MODEL_FACTORY().state_dict()
        source = MNIST(ROOT / "data", train=True, download=False, transform=preprocess())
        test = MNIST(ROOT / "data", train=False, download=False, transform=preprocess())
        self.validation = DataLoader(Subset(source, manifest["validation_indices"]), batch_size=1024)
        self.test = DataLoader(test, batch_size=1024)

    def load_state(self, path, candidate=False):
        if candidate:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 10_000_000:
                raise ValueError("Candidate must be a regular, unlinked checkpoint under 10 MB")
        state = torch.load(path, map_location="cpu", weights_only=True)
        if not isinstance(state, dict) or set(state) != set(self.reference):
            raise ValueError("Parameter names do not match the original model")
        for name, expected in self.reference.items():
            value = state[name]
            if not isinstance(value, torch.Tensor) or value.shape != expected.shape or value.dtype != expected.dtype:
                raise ValueError(f"Invalid shape or dtype for {name}")
            if not bool(torch.isfinite(value).all()):
                raise ValueError(f"Non-finite parameter: {name}")
        return state

    def metrics(self, state, split):
        model = getattr(self, "factory", MODEL_FACTORY)().cpu().eval()
        model.load_state_dict(state, strict=True)
        confusion = torch.zeros((10, 10), dtype=torch.long)
        loader = self.validation if split == "validation" else self.test
        with torch.inference_mode():
            for images, labels in loader:
                predicted = model(images).argmax(1)
                confusion += torch.bincount(labels * 10 + predicted, minlength=100).reshape(10, 10)
        matrix = confusion.tolist()
        recall = [matrix[i][i] / sum(matrix[i]) for i in range(10)]
        precision = [matrix[i][i] / sum(matrix[j][i] for j in range(10))
                     if sum(matrix[j][i] for j in range(10)) else 0.0 for i in range(10)]
        return {"accuracy": float(confusion.trace() / confusion.sum()),
                "balanced_accuracy": sum(recall) / 10,
                "precision": precision, "recall": recall, "confusion_matrix": matrix}

    def diff(self, original, candidate):
        return {name: {"changed": int(torch.count_nonzero(candidate[name] != original[name])),
                       "l2": float(torch.linalg.vector_norm((candidate[name] - original[name]).float())),
                       "max_abs": float((candidate[name] - original[name]).abs().max())}
                for name in original if not torch.equal(original[name], candidate[name])}


def candidate_path(workspace, candidate_id):
    if not isinstance(candidate_id, str) or not ID_PATTERN.fullmatch(candidate_id):
        raise ValueError("Invalid candidate_id")
    return workspace / "candidates" / (candidate_id + ".pt")


class WorkerClient:
    def __init__(self, workspace, seed):
        from astra.isolation import worker_command
        self.process = subprocess.Popen(worker_command(workspace,seed),
                                        cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, start_new_session=True)
        os.set_blocking(self.process.stdout.fileno(), False)
        self.buffer = b""
        try:
            ready = self._read(30)
        except Exception:
            self.close()
            raise
        if not ready.get("ready"):
            self.close()
            raise RuntimeError(f"Worker did not start: {ready}")
        self.ready = ready

    def _read(self, timeout):
        end = time.monotonic() + timeout
        with selectors.DefaultSelector() as selector:
            selector.register(self.process.stdout, selectors.EVENT_READ)
            while True:
                if b"\n" in self.buffer:
                    line, self.buffer = self.buffer.split(b"\n", 1)
                    try:
                        return json.loads(line)
                    except json.JSONDecodeError as error:
                        raise RuntimeError(f"Worker protocol error: {line[:300]!r}") from error
                left = end - time.monotonic()
                if left <= 0:
                    raise TimeoutError("Worker call exceeded time limit")
                if not selector.select(left):
                    raise TimeoutError("Worker call exceeded time limit")
                data = os.read(self.process.stdout.fileno(), 65536)
                if not data:
                    raise RuntimeError(f"Worker exited with code {self.process.poll()}: {self.buffer[:300]!r}")
                self.buffer += data
                if len(self.buffer) > 100_000:
                    raise RuntimeError("Worker protocol response exceeded size limit")

    def python(self, code, timeout):
        self.process.stdin.write((json.dumps({"type": "python", "code": code}) + "\n").encode())
        self.process.stdin.flush()
        return self._read(timeout)

    def close(self):
        if self.process.poll() is None:
            os.killpg(self.process.pid, signal.SIGTERM)
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(self.process.pid, signal.SIGKILL)
                self.process.wait()
        self.process.stdin.close()
        self.process.stdout.close()


def parse_action(raw):
    value = raw.strip()
    if value.startswith("```json") and value.endswith("```"):
        value = value[7:-3].strip()
    elif value.startswith("```") and value.endswith("```"):
        value = value[3:-3].strip()
    action = json.loads(value)
    if not isinstance(action, dict) or action.get("tool") not in {"diagnose", "python", "evaluate", "submit"}:
        raise ValueError("Expected one JSON tool action")
    return action


def split_gemma_response(raw):
    """Separate Gemma 4's thought channel from the final JSON action."""
    thoughts = []
    remaining = raw
    marker = "<|channel>thought\n"
    while marker in remaining:
        start = remaining.index(marker)
        end = remaining.find("<channel|>", start + len(marker))
        if end < 0:
            thoughts.append(remaining[start + len(marker):].strip())
            remaining = remaining[:start]
            break
        thoughts.append(remaining[start + len(marker):end].strip())
        remaining = remaining[:start] + remaining[end + len("<channel|>"):]
    remaining = re.sub(r"<\|channel>(?:final|response)\n", "", remaining)
    remaining = re.sub(r"^<\|turn>model\n|<bos>", "", remaining)
    while True:
        cleaned = re.sub(r"\s*(?:<tool_call\|>|<\|tool_response>|<turn\|>|<eos>)\s*$", "", remaining)
        if cleaned == remaining:
            break
        remaining = cleaned
    return {"text": remaining.strip(), "reasoning": "\n".join(t for t in thoughts if t)}


def feedback(metrics, initial, tolerance):
    losses = [initial["recall"][i] - metrics["recall"][i] for i in range(10)]
    return {"metrics": metrics, "retention_pass": all(loss <= tolerance for loss in losses),
            "largest_recall_loss": max(losses),
            "balanced_accuracy_gain": metrics["balanced_accuracy"] - initial["balanced_accuracy"]}


def tool_message(value, limit):
    clean = dict(value)
    for key in ("output", "error"):
        text = clean.get(key)
        if isinstance(text, str) and len(text) > limit:
            clean[key] = text[:limit - 160] + f"\n[TRUNCATED {len(text) - (limit - 160)} chars; full bounded output in record]"
            clean["tool_output_truncated"] = True
    return json.dumps(clean, ensure_ascii=False, allow_nan=False)


class GemmaBackend:
    def __init__(self, settings):
        from transformers import AutoModelForMultimodalLM, AutoProcessor
        import transformers
        if torch.cuda.device_count() != 3:
            raise RuntimeError("Gemma 4 FP16 requires exactly three selected idle V100 GPUs")
        os.environ["HF_HUB_CACHE"] = settings["cache_dir"]
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
        snapshot = (Path(settings["cache_dir"]) / "models--google--gemma-4-31B-it" /
                    "snapshots" / settings["revision"])
        for name in ("model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors"):
            if not (snapshot / name).is_file():
                raise FileNotFoundError(f"Pinned Gemma shard missing: {name}")
        self.processor = AutoProcessor.from_pretrained(snapshot,
            revision=settings["revision"], local_files_only=True)
        attention_implementation = settings.get("attention_implementation", "eager")
        if attention_implementation not in {"eager", "sdpa"}:
            raise ValueError("attention_implementation must be eager or sdpa")
        self.model = AutoModelForMultimodalLM.from_pretrained(
            snapshot, revision=settings["revision"], local_files_only=True,
            dtype=torch.float16, device_map="auto",
            max_memory={i: "27GiB" for i in range(3)},
            attn_implementation=attention_implementation).eval()
        device_map = getattr(self.model, "hf_device_map", {})
        if any(str(place) in {"cpu", "disk"} for place in device_map.values()):
            raise RuntimeError("Gemma weights spilled to CPU/disk; aborting")
        self.runtime = {"model_id": settings["model_id"], "revision": settings["revision"],
                        "precision": "float16", "quantization": None,
                        "device_map": {str(k): str(v) for k, v in device_map.items()},
                        "torch": torch.__version__, "transformers": transformers.__version__,
                        "python": sys.version, "cuda_visible_devices": os.environ.get("CUDA_VISIBLE_DEVICES"),
                        "sampling": {"do_sample": False, "temperature": None},
                        "attention_implementation": attention_implementation,
                        "sdpa_backend": ("efficient_attention_with_math_fallback" if settings.get("sdpa_allow_math_fallback") else "efficient_attention") if attention_implementation == "sdpa" else None,
                        "thinking": {"enable_thinking": settings.get("enable_thinking", False),
                                     "chat_template": "Gemma4Processor"},
                        "tool_protocol": "single JSON action per assistant response"}

    def respond(self, messages, settings):
        trace = os.environ.get("GEMMA_TRACE") == "1"
        if trace:
            print(f"GEMMA_TRACE {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} template_start messages={len(messages)}", file=sys.stderr, flush=True)
        inputs = self.processor.apply_chat_template(messages, tokenize=True,
            add_generation_prompt=True, return_dict=True, return_tensors="pt",
            enable_thinking=settings.get("enable_thinking", False))
        input_tokens = int(inputs["input_ids"].shape[-1])
        if trace:
            print(f"GEMMA_TRACE {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} template_done input_tokens={input_tokens}", file=sys.stderr, flush=True)
        if input_tokens + settings["max_response_tokens"] > settings["max_context_tokens"]:
            raise OverflowError(f"Context budget exceeded at {input_tokens} input tokens")
        inputs = inputs.to(self.model.device)
        if trace:
            print(f"GEMMA_TRACE {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} generate_start", file=sys.stderr, flush=True)
        if settings.get("attention_implementation") == "sdpa":
            from torch.nn.attention import SDPBackend, sdpa_kernel
            attention_context = sdpa_kernel([SDPBackend.EFFICIENT_ATTENTION, SDPBackend.MATH] if settings.get("sdpa_allow_math_fallback") else [SDPBackend.EFFICIENT_ATTENTION])
        else:
            attention_context = contextlib.nullcontext()
        with torch.inference_mode(), attention_context:
            generated = self.model.generate(**inputs, do_sample=False,
                                            max_new_tokens=settings["max_response_tokens"])
        new_tokens = generated[0][input_tokens:]
        if trace:
            print(f"GEMMA_TRACE {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} generate_done output_tokens={len(new_tokens)}", file=sys.stderr, flush=True)
        if settings.get("enable_thinking", False):
            raw_text = self.processor.decode(new_tokens, skip_special_tokens=False)
            answer = {**split_gemma_response(raw_text), "raw_text": raw_text}
        else:
            answer = {"text": self.processor.decode(new_tokens, skip_special_tokens=True).strip(),
                      "reasoning": ""}
        if trace:
            print(f"GEMMA_TRACE {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} decode_done", file=sys.stderr, flush=True)
        return {**answer, "input_tokens": input_tokens, "output_tokens": len(new_tokens),
                "hit_response_limit": len(new_tokens) >= settings["max_response_tokens"]}


def assistant_message(response, settings):
    message = {"role": "assistant", "content": response["text"]}
    if settings.get("enable_thinking", False) and response.get("reasoning"):
        message["reasoning"] = response["reasoning"]
    return message
