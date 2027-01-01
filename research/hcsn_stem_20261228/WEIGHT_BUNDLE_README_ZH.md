# HCSN 三档直接赋权补丁与 Hepta 角色知识包

日期：2026-12-28。本包是可加载的实际权重增量与知识 bank，配合已存在的完整父模型使用。
MEM 补丁由 CPU 解析生成；知识以实际 K/V 矩阵存储。构造不使用梯度、优化器或 GPU 训练。

## 1. 包含内容与父模型依赖

- `prepared_v2/patches/{smoke,0.1B,0.5B,1B}/`：各含 `manifest.json`、`weights.npz`，保存原 MEM 权重、替换权重和 32 维读出。
- `prepared_v2/`：还包含 `preparation.json`、`evaluation.npz`、原始／纠正／撤销／清零 bank，用于冻结的完整资格与消融。
- `hepta_roles_v4/`：包含角色知识 `manifest.json`、原始 `cell_role.rs` 和 `bank/` 下的 JSON＋NPZ。
- 解压包若有额外顶层目录，下文路径应指向上述文件实际所在的位置；示例路径必须先替换。

本轮复用 Pocket4 的完整父模型目录：
`/home/alex/hcsn_direct_c7da57679085/models/{smoke,0.1B,0.5B,1B}`。
三个大模型原始参数数依次为 100,824,092、503,687,196、996,692,508。
**本包不包含这三个完整父模型的第二份副本。** 完整载荷约 6.4 GB，绝大部分参数没有变化；
保留一份已核验父模型，加显式补丁和 bank，可以避免复制相同张量，同时保留准确来源与恢复关系。
本包不能脱离匹配父模型单独作为完整 0.1B／0.5B／1B 模型加载。

## 2. 准备源码、环境与路径

在干净的 hepta-private-ci checkout 中取得本次研究分支；以下命令不会发布或激活生产模型。
Pocket4 已测试环境为 Linux x86-64、Python 3.14.4、NumPy 2.4.1、Torch 2.13.0＋ROCm 7.14.0、AMD Radeon 890M。
其他机器应选择适配其 GPU 的 Torch；CUDA 和 ROCm 的此处参数均为 `--device cuda`。
原生 HIA ELF 要求 Linux x86-64。将路径变量替换为实际值；结果目录必须是新的，不能覆盖历史回执。

```bash
set -euo pipefail
cd /path/to/clean/hepta-private-ci
git fetch origin research/hcsn-episodic-direct-memory-20261228-594abcc
git switch --detach FETCH_HEAD
HCSN_PYTHON=/home/alex/.local/share/heptatrader/laya-runtime/venvs/20261021-rocm714-torch213-transformers5202/bin/python
HCSN_PARENT=/home/alex/hcsn_direct_c7da57679085/models
HCSN_PREPARED=/path/to/extracted/prepared_v2
HCSN_ROLE_SEED=/path/to/extracted/hepta_roles_v4
HCSN_RESULTS=/path/to/new-hcsn-verification
```

必须保留本分支的父模型构造／消费源码和补丁源码；加载器会检查相关来源身份。
异地复现时，将已授权的完整父模型原样复制到本机后调整 `HCSN_PARENT`。
若父模型确实缺失，可按源码模块 README 的 `direct_stem_20261227.program` CLI 在新目录显式重建；
重建品仍须通过本包的 parent manifest 身份检查，不能只依据规模标签判定兼容。

## 3. 身份核验是加载过程的一部分

`adapter.load_edited` 在 CPU 上先核验完整父模型，再检查 parent manifest 与 patch 的绑定、MEM before-image，最后赋权。
`compile_patch.read_patch` 检查补丁 schema、NPZ 文件 SHA、各数组的 dtype／shape／有限值及字节 SHA。
`memory.load` 以 `allow_pickle=False` 读取 K/V，并验证元数据、代际和全部权重字节的 bank digest。
完整资格还核对 `preparation.json` 中的冻结 bank／patch 身份与 `evaluation.npz` 摘要。
角色资格核对 seed manifest、实际 K/V 摘要及包内原始源码字节；源码末尾多一个换行也会拒绝。
任何身份不符都应停止并取得正确制品，不应改写 manifest、摘要或预期结果以绕过检查。

父模型 manifest SHA-256 应与对应 patch 的 `base_manifest_sha256` 相等：

| 规模 | 本轮 parent manifest SHA-256 |
| --- | --- |
| 0.1B | `c66770794b9e197677d8e43bf996466c7853e254d4507988b661f2087361b55c` |
| 0.5B | `9e48b7a60f8d9eac98f5240f4d80238af743a3bd3c931d153becc04c102a0b19` |
| 1B | `cddaf10db9f1777ae98ad6207e9f95698c7668cbbedad9695ce529e28135631b` |

## 4. 重现完整三档、冷恢复与角色资格

从上述 checkout 根目录运行。第一条命令先执行 smoke，再逐档执行完整前向及独立进程冷恢复；
它要求父模型和补丁都包含 smoke，遇失败立即停止，不自动重试。

```bash
"$HCSN_PYTHON" -m tools.hcsn.episodic_memory_20261228.qualify_matrix \
  --parent "$HCSN_PARENT" --prepared "$HCSN_PREPARED" \
  --output "$HCSN_RESULTS/scales" --device cuda

for HCSN_PRESET in 0.1B 0.5B 1B; do
  "$HCSN_PYTHON" -m tools.hcsn.episodic_memory_20261228.qualify_hepta \
    --parent "$HCSN_PARENT" --prepared "$HCSN_PREPARED" \
    --seed "$HCSN_ROLE_SEED" --preset "$HCSN_PRESET" \
    --output "$HCSN_RESULTS/roles/$HCSN_PRESET" --device cuda
done
```

查看 `scales/matrix.json`、各规模与 `*_cold/report.json`、`roles/{规模}/report.json`，并保留原始 NPZ 和 HIA 调用日志。
本轮记录为三档各 15 项主检查、10 项冷恢复、9 项角色检查通过；每档角色 11/11、132 次真实 HIA 调用。
冷恢复和 HIA／Python 两条 GPU 路径在已记录设备上逐位一致；其他硬件应报告自己的实际结果。

## 5. 可选：重新执行 CPU 构造

下面输出路径也必须是新目录；这是创建新的构造记录，不覆盖包内冻结制品。
`prepare` 生成三档与 smoke 的解析补丁、合成数值测试 bank；合成键值是测试内容，不是随机模型初始化或样本拟合。
`hepta_seed` 将源码中十一条角色事实和本轮声明的 family 映射直接写入权重。

```bash
"$HCSN_PYTHON" -m tools.hcsn.episodic_memory_20261228.prepare \
  --parent "$HCSN_PARENT" --output /path/to/new-prepared \
  --presets smoke 0.1B 0.5B 1B
"$HCSN_PYTHON" -m tools.hcsn.episodic_memory_20261228.hepta_seed \
  --source "$HCSN_ROLE_SEED/cell_role.rs" --output /path/to/new-role-seed
```

角色源码固定在 commit `a09f6a410113eea200c5d4651d1c61d8dc7e0fea`；不要做空白或换行归一化。
只编译单档补丁的实际 CLI 为 `python -m tools.hcsn.episodic_memory_20261228.compile_patch --model 父模型单档目录 --output 新补丁目录`。
完整资格需要 `prepare` 的协议和测试 bank，因此单独一个 patch 目录不能作为 `--prepared` 使用。

## 6. 能力与使用边界

实现的是 32 维有限 F32、[-1,1]、最多 4,096 条的 exact-key 权重记忆；冲突、过期、撤销、未知和来源不符返回无值。
HIA 路径进一步要求键每维恰为 ±1、值可精确表示为 Q24；HIA 选择真实 V 行，host 管理生命周期，Torch 执行完整 stem。
状态身份绑定 parent manifest、patch manifest、backend_identity、bank digest/generation、scope 与 source_frontier；改变后需 reset。
十一条角色知识读回不等于十一种认知能力；本包没有开放语言／多模态前端，也未完成生产采用或整体 RSI。
精确回忆的 compact 基线误差为零，本轮 dense 消融没有证明质量增益；三档规模本身不是通用能力证据。
研究结论、历史失败与修复见源码分支 `research/hcsn_stem_20261228/REPORT_ZH.md` 及其原始结果。
