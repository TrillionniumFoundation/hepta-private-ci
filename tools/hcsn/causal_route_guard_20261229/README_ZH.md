# 在原生 Cell 路由中保持 Q24 零基线和掩码

原生 `CellHeadV1` 和 `CellCircuitRoutePolicyV1` 的组合可以精确复现限定域内、四个候选的 Q24 提议规则。三档各用真实模型对同一组四帧合成事件计算隐藏键。每帧遍历 16 个合法掩码，192 次原生路由和独立整数对照全部一致。没有安装 provider、调用候选执行、提交决定、更新生产模型或授予权限。

| 档位 | 弃权 | 选候选 0 | 选候选 2 | 与标量 FP32 判定不同 |
|---|---:|---:|---:|---:|
| 0.1B | 48 | 8 | 8 | 0 |
| 0.5B | 48 | 8 | 8 | 0 |
| 1B | 48 | 8 | 8 | 0 |

每帧的 16 个掩码共享同一输入，三档也用了相同事件。这里有 12 个模型帧，不能把 192 个掩码组合当成 192 个独立任务。候选 1 和 3 在这些模型帧中没有胜出。实测只评估提议计算，未测实际任务成功率或独立动作效用。

## 数值构造

固定 [主线 a8119162](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a8119162d689c9b5ee950ff85bad29226a501c78/codex-rs)，用临时独立测试例程直接引用 `hepta-intelligence/src/cell_circuit_route.rs`，由实际 `codex-hepta-neuron` 库构造原生头和共享特征。Git 子树和相关文件标识见 [SOURCES.json](SOURCES.json)。程序只读取封存的四帧键和四行 ACT 矩阵，校验固定 SHA-256。它自行计算原始四项分数、附加特征和最后路由，不从调用者接收分数、价值、阈值或决定。固定摘要用于离线输入身份核对，未验证现实用户授权。

设 $Q=2^{24}$，最小间隔 $m=\lceil0.04Q\rceil=671089$。对 F32 隐键、四行原系数及偏置乘 $Q$ 并按最近偶数取整。使用有符号宽累加器得到

$$
r_i=\sum_j w_{ij}x_j+b_iQ,\qquad a_i=\operatorname{trunc}(r_i/Q).
$$

第一遍原生四动作头使用 $U=Q$ 并固定弃权，仅取原生分数。任一 $|a_i|>4Q$ 时拒绝整帧，包括越界项本身被掩码禁用的情形。原生输入或输出已越出 ±8 Q24 接口范围时也拒绝。域外拒绝不会被计作正常弃权。

掩码的低四位中，位 $i$ 为 1 表示候选 $i$ 合法。令 $z_i$ 为不可用指示量，合法时取 0，否则取 $Q$。令

$$
V=\min(Q,\max(\{0\}\cup\{a_i\mid i\ \text{合法}\})).
$$

在原始特征后追加 $z_0,z_1,z_2,z_3,V$。四个动作行只给自己的不可用位置赋值 $-4Q$，其他新增项为零。附加的价值行复制 $V$，不确定性行给出 $Q-V$，阈值取 $Q-m$。两行仅为这条局部规则计算门槛。它们没有估计真实价值或校准不确定性。三档扩展宽度为 1,029、2,053、2,565，都低于库的 4,096 上限。额外代价包括多一次原始头计算、五个特征、独立的头部与编码身份。

## 等价性与 1 LSB

合法动作保持 $a_i$。对非法项，记 $x=r_i/Q$，原生先加罚再向零截断，结果是 $y_i=\operatorname{trunc}(x-4Q)$。由截断后的域界可得 $-4Q-1<x<4Q+1$，所以 $-8Q-1<x-4Q<1$，从而 $-8Q\le y_i\le0$。当 $0<x<4Q$ 且 $x$ 含小数时，跨过零点的截断会产生 $y_i=a_i-4Q+1$。其他情形为 $a_i-4Q$。所以 1 LSB 修正只会令扣分结果更接近零，绝不会让非法项得到正分。实现直接使用原生整行点积，并显式检查该上界和合法位。

头部严格大于阈值才弃权，等价于 $V<m$。当 $V\ge m$，必有合法候选分数至少为 $m$。非法分数均不为正，既不会胜出，也不会使胜者的有效间隔不足 $m$。数值路由再要求胜者至少领先所有其他项 $m$。二者合并正好等于

$$
a_{\mathrm{best}} - \max(0, a_{\mathrm{second\ legal}})\ge m .
$$

只有一个合法候选时，比较基线取 0。空掩码、所有合法分数非正或最高分并列都弃权。上式只针对这套整数解码、固定间隔和四候选域。

## 证据与反例

- [ROUTES.json](ROUTES.json) 按 0.1B、0.5B、1B，帧 0 至 3，掩码 0 至 15 排序。`selected=4` 表示弃权。`raw_q24` 和 `routed_q24` 分别来自两次真实原生计算。
- [EVIDENCE.json](EVIDENCE.json) 分开记录 456,976 次纯整数网格与 2,704 次实际原生边界测试。后者包含 1,664 个需加 1 LSB 的非法分量。另有 64 次整帧越界拒绝、4 次输入或范围错误、15 次身份不符拒绝。篡改回执中的原始分数、掩码后分数、阈值量或最终选择，均被独立 Python 复核拒绝。
- 三档样本上两种解码的决定相同，整数规则无法保证所有浮点输入也相同。合成分数 0.03999999538064003 是单精度 0.04 的前一个可表示值，其他分数为零且全部可选。FP32 弃权，最近偶数 Q24 得到 671089，刚好达到整数间隔并选择候选 0。
- Rust 原始数组文件 SHA-256 为 `64b3e66be075c5ef0c4dcffa848ac9d89d2abfc51f6cb5b718964d038c25ca3f`。按键排序、紧凑 JSON、结尾单个 LF 的 SHA-256 为 `e8495e32d1412aa7f7a333d98268e8aef0b8b018d537e618c8c77d25ba2b8417`，与独立 HIA 工作方在同一 Rust 键上冻结后报告的摘要相同。本包不代为验证另一环境的构建。

## 数据与重放

[INPUTS.json](INPUTS.json) 固定实际输入。这里使用 [causal_execute](../causal_execute_20261229/README_ZH.md) 的四个 32 维事件和初始 Q24 状态，未使用另一组 shadow.events()。按层依次物化四帧，保持每个点积从左至右单精度累加以及双状态逐时刻推进。既有 PRED 第 8 行干预不改主干键或 ACT 第 20–23 行。每档重新生成的文件只含小端 F32 的 `[4,d]` 键和带行末偏置的 `[4,d+1]` ACT 数值，无附带分数或决定。事件全部固化在 Rust 代码里，可由受固定 Git 标识约束的原始 vectors.json 独立比对。

使用受审阅的 Linux 独立副本以及 Rust 1.96.0、Python 3.10 以上版本和完整离线 Cargo 缓存。启动目录为本证据包，`CODEX` 是固定主线干净副本的 codex-rs 绝对路径，`WEIGHTS` 是三档已物化 F32 文件目录，`VECTORS` 是固定研究版本的 causal_execute_20261229/vectors.json。先从外部核对清单自身身份。

```bash
set -euo pipefail
: "${CODEX:?isolated codex-rs copy}"
: "${WEIGHTS:?expanded F32 files}"
: "${VECTORS:?pinned vectors.json}"
PACK="$(pwd)"
OUT="$(mktemp -d)"
export RUSTUP_TOOLCHAIN=1.96.0 CARGO_TARGET_DIR="$OUT/target"
export CARGO_NET_OFFLINE=true CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_BUILD_JOBS=3
sha256sum -c SHA256SUMS
python3 -I -B verify.py --codex-rs "$CODEX" --vectors "$VECTORS"
rustc --edition 2024 -C opt-level=3 keys.rs -o "$OUT/keys"
python3 -I -B keys.py "$OUT/keys" "$WEIGHTS" "$OUT/inputs" --sha256 "$(sha256sum "$OUT/keys" | cut -d " " -f 1)" > "$OUT/INPUTS.json"
cmp INPUTS.json "$OUT/INPUTS.json"
cd "$CODEX"
for file in route_guard.rs INPUTS.json; do
  (set -C; cat "$PACK/$file" > "hepta-neuron/examples/$file")
done
cargo rustc --offline --locked -p codex-hepta-neuron --example route_guard -- -C opt-level=3
"$CARGO_TARGET_DIR/debug/examples/route_guard" "$OUT/inputs" > "$OUT/run.json"
python3 -I -B "$PACK/verify.py" --codex-rs "$CODEX" --vectors "$VECTORS" --inputs "$OUT/inputs"
python3 -I -B - "$PACK" "$OUT/run.json" <<'PY'
import hashlib,json,pathlib,sys
root=pathlib.Path(sys.argv[1])
result=json.loads(pathlib.Path(sys.argv[2]).read_bytes())
rows=result.pop('rows')
if rows!=json.loads((root/'ROUTES.json').read_bytes()) or result!=json.loads((root/'EVIDENCE.json').read_bytes()):
    raise ValueError('Rust replay differs')
print(hashlib.sha256((json.dumps(rows,sort_keys=True,separators=(',',':'))+'\n').encode()).hexdigest())
PY
```

只核对保存的回执时可运行 `python3 -I -B verify.py`。加上 `--inputs` 后会从已固定的键和头独立复算宽整数点积、逐项 FP32 点积及每个掩码的全部决定。标量运算环境如果改变了 F32 键的末位，先核查差异，不能替换既定的输入摘要。
