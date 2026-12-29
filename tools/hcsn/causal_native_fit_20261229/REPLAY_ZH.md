# 固定环境中的复核与重放

主体结论和限制见 [README_ZH.md](README_ZH.md)。只需审核已归档结果时，在本目录用 Python 3.10 或以上版本运行。先将 SHA256SUMS 自身的摘要与独立保存的可信值比较。

```bash
sha256sum -c SHA256SUMS
python3 -I -B verify.py
```

完整复核使用离线 Linux、Rust 与 Cargo 1.96.0 和已经审阅的干净主线源码副本。设 `CODEX` 为独立可写副本中的 codex-rs 绝对路径，`STEM` 为固定研究分支下的 tools/hcsn/causal_stem_20261229，`WEIGHTS` 为已按该基座原协议物化的 0.1B.f32、0.5B.f32、1B.f32 所在本地目录。以下脚本由本证据包目录启动，依赖完整的离线 Cargo 缓存。构建目录在副本外，三个新增文件均要求原先不存在。

```bash
set -euo pipefail
: "${CODEX:?clean independent codex-rs copy}"
: "${WEIGHTS:?expanded local f32 directory}"
: "${STEM:?pinned causal_stem_20261229}"
PACK="$(pwd)"
python3 -I -B verify.py --codex-rs "$CODEX" --stem "$STEM"
OUT="$(mktemp -d)"
export CARGO_TARGET_DIR="$OUT/target"
export CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0
export CARGO_BUILD_JOBS=3 RUSTUP_TOOLCHAIN=1.96.0
cd "$CODEX"
for name in fit binding shards; do
  package=hepta-neuron
  if [ "$name" = shards ]; then package=hepta-learning-artifacts; fi
  file="native_$name.rs"
  mkdir -p "$package/examples"
  (set -C; cat "$PACK/$file" > "$package/examples/$file")
  cargo rustc --offline --locked -p "codex-$package" --example "native_$name" -- -C opt-level=3
  binary="$CARGO_TARGET_DIR/debug/examples/native_$name"
  digest="$(sha256sum "$binary" | cut -d " " -f 1)"
  case "$name" in
    fit) python3 -I -B "$PACK/probe.py" "$binary" "$WEIGHTS" --sha256 "$digest" > "$OUT/RESULTS.json" ;;
    binding) python3 -I -B "$PACK/binding.py" "$binary" "$WEIGHTS" --sha256 "$digest" > "$OUT/BINDINGS.json" ;;
    shards) python3 -I -B "$PACK/shards.py" "$binary" "$WEIGHTS" "$STEM" --sha256 "$digest" > "$OUT/SHARDS.json" ;;
  esac
done
python3 -I -B "$PACK/verify.py" --codex-rs "$CODEX" --stem "$STEM"
python3 -I -B - "$PACK" "$OUT" <<'PY'
import json, pathlib, sys
for name in ("RESULTS.json", "BINDINGS.json", "SHARDS.json"):
    a, b = [json.loads((pathlib.Path(d) / name).read_bytes()) for d in sys.argv[1:]]
    for doc in (a, b):
        doc.pop("binary_sha256")
        doc.pop("run_seconds", None)
    if a != b:
        raise ValueError(name)
    print(name, "OK")
PY
```

`verify.py` 不运行上游程序。提供 `--codex-rs` 时重算完整 Git 树，在识别到三个例程时先核实它们的文件字节才从主线根比较中排除。提供 `--stem` 时额外从受固定摘要约束的 NPZ 核算七个读出分片的字节身份。复跑比较只放过本地编译二进制本身的哈希与耗时差异。实际构建参数、版本、二进制摘要及编译诊断摘要在 [BUILDS.json](BUILDS.json)。

`native_fit.rs` 与 `native_binding.rs` 通过 Rust 路径模块直接引用同一固定树里已有的例程、工作器、路由和参数包源文件，不调用其生产服务。PFT 例程使用原库的公开接口。分片测试保留外部图、布局、两套清单的十六进制和校验结果，数值来自原权重，临时文件在测试结束后清除。结果中出现的夹具身份、CAS 记录和 `DENY_ALL` 只说明这个离线实验的执行范围。
