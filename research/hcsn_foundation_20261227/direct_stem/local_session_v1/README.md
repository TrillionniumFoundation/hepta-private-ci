# 0.1B 本地会话续算：当前 reporting v2 的 v1.2 验收

**当前源码栈的真实续算验证通过。** v1.2 在 Pocket4 的 `source_v2` 上运行同一份 100,824,092 参数 CPU F32 模型，分别启动不中断基线、前缀保存、重新加载并恢复后缀三个进程。后缀 hidden、七 heads、终端 b/ready 共 10 类输出的 dtype、shape 和 C-order 原始字节全部一致，最大绝对差均为 0。

本次修复的是版本集成问题：此前 session v1.1 将整个来源清单绑定到历史 frozen reporting v1；main 更新为 [reporting v2 @20be0058](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/20be00585afe3f97c1dcabce32d63e714f314b15/tools/hcsn/direct_stem_20261227) 后，新增 failure_recording，qualify/helpers 身份也改变。因此旧 v1.1 应在其历史 `source/` 栈复现；当前 `source_v2/` 使用新 session v1.2。历史源码和全部历史结果均保留。

## 精确的来源合同

v1.2 分别固定并记录两组身份：

| 组别 | 项目 | 数量与处理 |
|---|---|---|
| 数值消费者 | program、consumer、upstream/config、upstream/model、artifact reader | 5 个 SHA256，与历史版本一致 |
| reporting v2 与支持文件 | qualify、qualification_helpers、failure_recording、qualification_reference、head_patch、qualification_protocol | 6 个 SHA256，固定为当前明确核验的版本 |

启动和结束时独立读取这 11 个路径的实际字节并计算 SHA256，同时要求 helper 返回的完整来源清单与独立结果一致。数值文件变化、reporting 文件变化、缺失项、额外项、旧 v1 来源集合均拒绝。新增测试逐项覆盖这些拒绝条件，没有取消来源校验。

reporting 文件作为本次运行的来源记录；续算只调用 helper 的来源清单函数，不调用 qualifier、failure-recording 流程或 head 编辑流程。实际模型前向、权重、输入和逐事件运算顺序没有变化。完整固定身份见 [session_protocol_v1_2.json](../../../../tools/hcsn/direct_stem_20261227/session_protocol_v1_2.json) 和 [执行回执](v1_2/execution.json)。

## 实际结果

| 项目 | v1.2 结果 |
|---|---|
| 独立消费者 PID | 2729369 / 2729465 / 2729552 |
| 输入及分段 | F32 [1,7,32]，固定 seed 2026122703；3 个前缀事件＋4 个后缀事件 |
| 快照 | b、ready 各 F32 [24,1,1024]；next_event_index=3 |
| head／generation | 显式无 head 编辑，generation=7 |
| 字节一致性 | hidden＋七 heads＋terminal b/ready 全部通过 |
| 身份不匹配拒绝 | model、consumer、head、generation、session、encoder、preprocess、projection、profile、cursor 共 10 项通过 |
| 单元测试 | 16/16，通过 signed-zero、dtype、真实 -O 反例及完整来源集合回归 |
| 原快照覆盖 | 被拒绝，原 SHA256 不变 |
| 训练与设备 | CPU 推理，优化模式标志 0；GPU 可见性为空；无梯度和 optimizer steps |

原件：[总回执](v1_2/execution.json)、[baseline](v1_2/baseline.json)、[prefix](v1_2/prefix.json)、[resume](v1_2/resume.json)、[单元测试日志](v1_2/unit_tests.stderr)。成功 job 为 `1a2b8b29fa1-49c7-812`。总回执 SHA256 为 `4ee97c7f39f9746be758ca1b1d3dafb5ee0a5e57e1ad1ee8180a1b058e845ba6`。

## 成本与历史结果

| v1.2 阶段 | 外部墙钟秒 | 子进程 CPU 秒 | peak RSS，十进制 GB |
|---|---:|---:|---:|
| 16 项单元测试 | 0.619988 | 6.411507 | 未单列 |
| 不间断基线 | 4.280654 | 10.470176 | 1.209033 |
| 前缀及保存 | 3.571247 | 9.944262 | 1.210831 |
| 重新加载及恢复 | 3.475029 | 9.839816 | 1.211687 |

v1.2 编排墙钟 11.948371 秒，子进程 CPU 合计 36.665761 秒。这些阶段计时包含启动、导入、全部 checkpoint 字节校验、前向、比较和落盘，未包含编排进程最初导入、远端 supervisor、代码传输或开发时间；CPU 是聚合线程时间。

| 验收版本 | 对应源码栈 | 字节比较门 | 成功运行墙钟／CPU 秒 |
|---|---|---|---|
| v1 | 历史 reporting v1 | 原 np.array_equal，仅数值相等口径 | 12.598255／33.748575 |
| v1.1 | 历史 reporting v1 | 严格原始字节；拒绝优化模式 | 11.144958／36.298679 |
| v1.2 | 明确固定的 reporting v2 @20be0058 | 同一严格字节门，新增 v2 来源准入 | 11.948371／36.665761 |

三次成功运行累计编排墙钟 35.691584 秒、子进程 CPU 106.713015 秒。v1.1 是历史冻结栈的有效结果，不是当前 reporting v2 的执行证明；当前兼容性由 v1.2 的新真实运行支持。

三个版本生成的 baseline/prefix/resumed NPZ 及状态快照 SHA256 一致。快照 198,326 字节，SHA256 为 `3330ae933d365cef64f71ce1388385b93017e3f8f596d08c4cb2e37d4463a54e`。完整索引含历史原件、初次错误 cwd 导致的导入失败和成本口径，见 [ARTIFACT_INDEX.json](ARTIFACT_INDEX.json)。该初始失败在任何模型加载或前向之前发生，没有并入成功阶段计时。

## 文件与复现入口

新入口是 `tools.hcsn.direct_stem_20261227.session_replay_v1_2`，协议和验收测试也各有独立 v1.2 文件。数值快照模块 `session_state_v1.py` 与其 8 项完整性测试保持不变；旧 source 和旧回执目录未修改。

在已配置的 Pocket4 上从 `/home/alex/hcsn_direct_c7da57679085/source_v2` 运行：

```bash
CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' PYTHONOPTIMIZE=0 \
/home/alex/.local/share/heptatrader/laya-runtime/venvs/20261021-rocm714-torch213-transformers5202/bin/python \
-m tools.hcsn.direct_stem_20261227.session_replay_v1_2 \
--model /home/alex/hcsn_direct_c7da57679085/models/0.1B \
--output /home/alex/hcsn_direct_c7da57679085/local_session_v1/new_unique_run
```

输出目录必须尚不存在。源码身份是显式版本合同；未来已固定的任何文件发生变化，都需要新的来源审核和相应版本协议。

## 快照合同及证明范围

快照仅允许 b、ready、metadata 三个 NPZ 成员。采用临时文件 fsync、不可覆盖的原子 hard link 和父目录 fsync；读取拒绝 symlink、重复或未知 ZIP/JSON 成员、异常 NPY 编码、非 F32/错误 shape、非有限或超出 [0,1] 的状态及 payload 哈希不一致。metadata 绑定 base manifest、consumer SHA、head 身份或 null、generation、session ID、encoder/preprocess/projection ID、所声明 profile 与游标。

这只证明同一 Pocket4 主机、CPU、未编辑 0.1B 的有限序列本地 continuation。profile 中的 x86_64:cpu 不是完整硬件指纹；不主张跨机器自动准入、跨设备逐位复现或长期会话能力。expected binding 由可信调用者提供，标签和完整性哈希不是 owner 授权。generation 仅与预期值比较，不承担分布式单调性、fencing、并发 owner 或生产 route cutover。

没有扩展到编辑后 head 的成功续算、其他规模、GPU 状态恢复或跨 profile 迁移。数值状态持久化不等于 HIA 语义编码、有效长期记忆、真实 Cell 角色质量、校准、NDU 收益或通用 foundation 能力。所有相对链接按仓库发布位置解析，远端绝对路径见索引。
