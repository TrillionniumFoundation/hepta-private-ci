# Theta 负控制的 CI 可移植性修复

日期：2026-12-29。原 CI run 为 [52471737049](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52471737049)，源码提交 `1466940fc26191200410096cf40a2a9f9c02e963`。原 artifact 为 [failed_run_52471737049.zip](failed_run_52471737049.zip)，SHA256 `ac14e3ae33078417e0ad0b741504972a5fc7280449af1f06d31999246a03fac0`。

## 实际失败来源

该 CI 的 Python 3.12.16 / NumPy 2.2.6 / SciPy 1.15.3 / Torch 2.7.1+cpu 环境中，原四个 Torch unittest 全部通过，HX renewal 与 HX readout 也通过。Theta 为 39/42，失败恰为三个舍入负控制。R4 的 K=[1,−3]、Θ=[3S,S]、Δ=[.5,1/6] 在该后端的实际保留漂移为零，生产函数没有理由拒绝；测试却假定任意后端都会产生非零漂移。

这是负控制的算术前提不具可移植性，不是生产保留门遗漏了已观察到的非零漂移。原失败 artifact、39/42 回执和 [R4 实际源码](qualify_revision4.executed.py) 均保留；归档源码 SHA256 为 `f99a5d9af56735317c7923f56de9679af617c6e70479ef4c5b81b2ef0503116b`。

## 最小修复

R5 仅替换三个负控制：K=[1,−7]、Θ=[7×2ᵖ,2ᵖ]、Δ=[.5,.5/7]，p=43、46、49。除实际 NumPy 输出外，检查单独舍入两个乘积再相加，以及用精确有理运算求和后一次舍入至 binary64 的结果；后者是对应融合运算的数学参考，不依赖本机 `math.fma`。

| p | 单独舍入乘积的漂移 | 精确和一次舍入的漂移 | 本地 NumPy 漂移绝对值 |
|---:|---:|---:|---:|
| 43 | −0.0078125 | −0.005859375 | 0.005859375 |
| 46 | −0.0625 | −0.046875 | 0.046875 |
| 49 | −0.5 | −0.375 | 0.375 |

线性增量检查约为 2.77556e−17，而三项物化候选均被原生产函数以 affine retention 原因拒绝。后续更新范数控制显式恢复原 K=[1,−3] 与 Δ=[.5,1/6]，继续检验原 0.528 预算，避免新夹具污染该独立检查。

`memory.py`、生产门限、旧 `RESULTS.local.json`、全部 selection 协议、锁与结果均未修改。R4 源先归档，再修改当前资格源码。新正谱构造运行时记录的“12 个旧文件未变”仍是当时真实记录；其后仅本资格驱动升级到 R5，另存独立新结果。

## 实际本地结果与身份

R5 在 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、单线程 OpenBLAS 环境实际执行一次，42/42 通过，退出码为 0；主体约 0.156374 秒。原 81 点未正则编辑反例仍失败，候选仍未采用。资格运行复演这个原诊断，不重新选择候选或重评 selection 的新留出。

| 文件 | SHA256 |
|---|---|
| 当前 `tools/hcsn/theta_memory_20261229/qualify.py` | `2c5d93199cb2d0a514debf2f84d8b5ba8d808fd8b4a44f8dbbc4f77b1add7e5b` |
| 新 `RESULTS.portable_v5.json` | `8161b5db489e3adf812297dc6c68c56679dd6cbf9f72864d024bb71c71e43491` |
| 未变 `memory.py` | `e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b` |

复现当前资格时使用新输出路径：

```bash
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
python tools/hcsn/theta_memory_20261229/qualify.py \
  --output /tmp/theta-portable-v5-new.json
```

复现旧 R4 时，将归档驱动和未变生产模块放入一个新的隔离目录。R4 的来源记录会读取相邻 `memory.py`，因此仅设置导入路径还不够：

```bash
theta_replay_dir="$(mktemp -d)"
cp research/hcsn_rollover_theta_20261229/ci_qualification/qualify_revision4.executed.py "$theta_replay_dir/qualify.py"
cp tools/hcsn/theta_memory_20261229/memory.py "$theta_replay_dir/memory.py"
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
python "$theta_replay_dir/qualify.py" --output "$theta_replay_dir/RESULTS.replay.json"
```

两个驱动都拒绝覆盖已有结果。R5 的新 CI 复验须以该次远端实际回执为准；本地 42/42 不替代其他 NumPy/BLAS 环境的执行，也不把旧失败 run 改写为成功。
