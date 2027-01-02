# 冻结 V2 完整物理核的复现方式

本启动器不改动候选六源、核资格四个输入或冻结协议。最终版本已对回收的十个输入完成 `--verify-only` 身份检查，退出码 0；包括静态复核前后两个启动器版本在内，共两次纯身份检查，**本轮没有重新运行科学资格**。启动器源为 [replay_frozen_kernel_v2.py](replay_frozen_kernel_v2.py)。

## 1. 必需输入

`--inputs` 指向一个目录，包含：

- `SOURCE_FREEZE.json`；
- `PROTOCOL.json`、`THEORY.md`、`kernel_reference.py`、`qualify_kernel.py` 四个原输入；
- `candidate_source/` 下的 `count_potential.py`、`entropy_control.py`、`fixed_budget_feedback.py`、`independent_reference.py`、`qualify_feedback.py`、`transient_reference.py` 六个原源。

启动器内置本 V2 十项 SHA256，既核对原文件，也核对 SOURCE_FREEZE 的名称、组别、哈希和无重复/无额外 Python 源。协议 SHA256 必须为 `4298274f9d352fd499a1f15d33b017f36d8fa19031cde1f21ac71788ac067a20`。当前恢复位置是 `/tmp/hcsn-ee51/restored_kernel_v2`，目录可搬到其他位置作为 `--inputs`。

依赖为 Python、NumPy、SciPy、mpmath 及 POSIX 的 `resource.RLIMIT_CPU`。启动器不安装依赖。Python/依赖版本、longdouble mantissa 和运行平台由每次原 driver 的 RESULT.json 记录；不同主机的浮点环境不保证相同误差或相同资格结果。应保留失败而不是更改容差。

从本仓准备十源包时，在本 `full_state_kernel_20270101` 目录运行以下命令。六份依赖在固定提交 `b892c6542b3b52fc780efdcdfb300feb9aa6862b` 与本协议一致；后续 main 若已修改它们，身份验证会拒绝，应读取该固定提交的依赖，不能修改 expected hash。命令只在新的临时目录复制现有源并核对身份，打印可传给 `--inputs` 的路径：

```bash
python3 - <<'PY'
from pathlib import Path
import shutil
import tempfile
from replay_frozen_kernel_v2 import validate_inputs
here = Path.cwd()
dest = Path(tempfile.mkdtemp(prefix='hcsn-kernel-inputs-'))
(dest / 'candidate_source').mkdir()
for name in ('PROTOCOL.json', 'THEORY.md', 'kernel_reference.py',
             'qualify_kernel.py', 'SOURCE_FREEZE.json'):
    shutil.copyfile(here / name, dest / name)
for name in ('count_potential.py', 'entropy_control.py',
             'fixed_budget_feedback.py', 'transient_reference.py'):
    shutil.copyfile(here.parents[1] / name, dest / 'candidate_source' / name)
for name in ('independent_reference.py', 'qualify_feedback.py'):
    shutil.copyfile(here.parent / name, dest / 'candidate_source' / name)
validate_inputs(dest)
print(dest)
PY
```

## 2. 先核对原输入

```bash
python3 replay_frozen_kernel_v2.py \
  --inputs /absolute/path/to/frozen_v2 \
  --verify-only
```

该模式不创建原绝对源路径、不调用候选、不生成新的科学结果。当前实际检查报告为：十项输入通过、协议身份匹配、原绝对源路径已存在、科学执行 0。

## 3. 使用原协议实际复现

冻结 `qualify_kernel.py` 的 CLI 只有 `--output`。冻结协议的 `frozen_candidate_source` 是：

```text
/tmp/hcsn-ee51/local_qualification_v2/frozen_src
```

因此本启动器并不声称原 driver 已支持任意 source-dir。它在新的临时工作目录复制四个原资格输入，并为六源保留上述原绝对路径约定。默认只有该路径尚不存在时，才独占创建 task-owned 目录与完全相同的六源；不会覆盖已存在目录、文件或符号链接。

输出目录必须尚不存在，其父目录已存在，并位于输入树之外。在可写该 /tmp 路径的 POSIX 主机上执行：

```bash
python3 replay_frozen_kernel_v2.py \
  --inputs /absolute/path/to/frozen_v2 \
  --output /tmp/hcsn_kernel_replay_new_001 \
  --run
```

如果原绝对源目录已存在，默认拒绝。可以显式允许**只读复用完全相同的六源**：

```bash
python3 replay_frozen_kernel_v2.py \
  --inputs /absolute/path/to/frozen_v2 \
  --output /tmp/hcsn_kernel_replay_new_002 \
  --reuse-existing-exact-source \
  --run
```

只读复用要求全部路径和哈希匹配，不能含额外 .py 文件；不会覆盖或清理该既有目录。启动器不通过改协议、猴子补丁、环境重定向或替换科学源码来绕过原路径约定。Windows 或不可建立/验证该路径的主机不能按此冻结协议直接运行；需要另行声明新协议，而不是沿用旧冻结身份。

## 4. 日志与不覆盖规则

启动器先创建独立临时目录，保留四个原资格输入、预期 SOURCE_FREEZE、启动 receipt 和 stdout/stderr。使用原 driver 的 `--output` 创建新结果目录；原 driver 会把六源和四输入复制进去并生成其 SOURCE_FREEZE、CASES、RESULT/FAILURE 与数值数组。

启动器额外记录命令、输入路径、源身份、是否新建或只读复用原绝对目录、线程环境、退出码和墙钟。仅清理它自己本次独占创建、inode/内容仍完全一致的原路径六源副本；既有目录不清理。临时工作目录与失败日志保留。它不会覆盖历史 V1/V2 结果。

准备阶段（创建目录、复制六源或写首份启动回执）发生在科学子进程的 try/finally 之前；该阶段读写失败可能只留下本次临时目录，不一定生成 LAUNCH_RESULT.json。这不表示科学已经启动。应核对实际子进程和日志，不能由临时目录存在推断完成，也不能用缺失结果覆盖先前原件。

本启动器为新运行把 BLAS/OpenMP 等线程数设为 1，并关闭 Python bytecode 写入和用户 site 路径，清除 PYTHONPATH。这些执行设置在 LAUNCH_RECEIPT/LAUNCH_RESULT 中明确记录；不改原十项输入。科学 CPU 上限仍为原协议 90 秒，科学段停止预算 80 秒、候选调用上限 16,000；这些不是“持续 20 小时研究”的替代量。

每次实际启动都属于**新的有限资格运行**。只读验证、复制原包、或本启动器存在本身均不算科学执行成功。当前工作仅验证原输入并提供启动器，没有再跑候选或将新结果充当丢失的原始记录。

## 5. 数学范围和冻结文本约定

该 V2 验证两个已知、被动独立 cell 的完整 count-labelled phase/coordinate/age 条件核，保留原终点和固定 δ，包括多事件、根历史 64 后 65/66、混合 phase、确定原子、零资源权重和 pair cost。固定 case 的 Gauss 升阶与 tail 不等式不构成全域浮点误差界、随机路径实验、强解或 pathwise uniqueness 证明。

原 driver 的 `candidate_mass` 是独立 H 构造权重的 mass gate；候选 logH/q/J 逐点对照后，在该独立权重下积分候选 q/J。因此不能把该字段描述为“候选 H 直接构造的归一化积分”。以前从保存数组另外重组候选权重的 postprocess 必须引用其独立原件；启动器不会补造或重跑该历史原件。

尾界的常数约定应保持一致：源码使用
`H=E exp(−(ΔC+δ·1_A)/λ)`，外加常数费用 g 不在 H 中，
`V=g−λ log H`。因此该源码的 Fmin 是 `min(ΔC+δ·1_A)`，不包含外置 g。若把 g 放进 Fmin，也必须同时把 H 换成 `exp(−g/λ)H`，比值才相同。此说明澄清冻结 THEORY.md 的“total terminal cost”措辞，不修改冻结输入或原资格计算。

原目标组合
`E_Q[paid+J_current]+λ KL(Q_step||P_step)=J_root`
与 mass/risk tower 存在代数联系，不能记作第三个独立学习效果实验。完整相位、年龄、计数及资源是 prefix likelihood 仅依赖当前状态的充分性条件；缺失这些量时，不能沿用状态核 KL 等于 prefix-path KL 的结论。

