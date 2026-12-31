# Runtime / HIA 审计公开版（2026-12-31）

## 结论与本轮执行状态

HIA、HeptaRuntime 与 HeptaTorch 已有可复核的权重文件编辑、有限数值计算和云端执行组件。它们可用于本研究的小规模试验；现有证据尚未闭合通用 LLM 权重逆解、真实多节点去中心化训练或完整 PyTorch 替代。HIA 的价值在于明确算术、执行身份和更新状态，并允许逐个验证内核；它不会补充输入与输出中缺失的参数识别信息。[S04][S06][S13][S19]

本轮主工作流已优先走正常 Colab/Kaggle 入口。Colab 计划先遭遇占用，随后因两份容量读数不一致而拒绝；Kaggle 三个候选账号均发生 HTTP 401、没有 ready 候选。本轮该云端请求没有进入 execute。随后建立独立 local-v2 冻结源并完成一次实际轨迹：26 次坐标提交、29 次完整观测，约 2.2009087678650662×10⁻¹⁴ 的记录后验上界；完整子进程 CPU 21.556816 秒、壁钟 26.447009 秒。计算是在一个物理进程中的七个逻辑 owner 上完成，新增 LLM 权重数为 0。[P]

另外两条并发工作流已有各自的固定 Git 证据：原 HCSN Colab 实际轨迹已收割且释放资源；Pythia 的元数据和环境预检也已收割且释放资源。它们分别属于独立请求，不能改写本轮云端计划被拒绝这一事实，也不能消除旧 unknown 任务的状态。[C01][C02][C03][C05][C06]

| 记录 | 已完成的工作 | 结论边界 |
|---|---|---|
| 本轮正常云端请求 | Colab 三次已知终态的 plan；Kaggle 一次 readiness | 无本轮云端 execute；readiness 成功返回不等于资源准入 |
| 本轮 local-v2 | 新冻结源资格 8/8；一次 actual 达到固定目标 | 单物理 worker、七坐标试验；不是全模型训练 |
| 独立原 HCSN Colab | COLLECTED、compute_succeeded=true、released；26 次提交、29 次观测 | 同样是单物理 worker 的有界试验 |
| 独立 Pythia Colab 预检 | 40 次 encode、8 次 decode；201/201 收割后检查 | 权重打开、模型初始化、模型 forward 均为 0 |

本报告所有部署、账号容量、主机健康和工具目录结论均是 **2026-12-31 读取时的采样**。文中时间采用 America/New_York，当日为 EST（UTC−5）。发布整理复用已保存的操作回执，仅补取固定 Git 文件，没有新增 runtime 调用。未来申请资源时仍需正常准入。[P]

## 审计范围与固定来源

本子审计固定了三个仓库当时读取到的 main，扫描相关目录清单并全文读取 20 份关键文件，共 468,383 字节；20/20 原始 Git blob、字节数及本地 SHA-256 复核一致。本范围包括 HIA、权重 runtime、计算路由及 HeptaTorch 验收，不代表三个仓库全部历史及每一行代码均已审计。原 20 份来源完整列于附录；并发工作流另有 6 份固定 Git 文件，6/6 Git blob 验证通过。[P]

| 仓库 | 本次固定的 main SHA |
|---|---|
| TrillionniumFoundation/Hepta | e599d2ecb812c90bbdf83aed0f88a5bb33d46c9c |
| TrillionniumFoundation/hepta-runtime | 2c23c7f0e7d4025c74fd4e06e79724c695d49fdc |
| TrillionniumFoundation/HeptaTorch | ac6c91ddf698d24710eb9d4a376577efb1ae1915 |

部署判断另外来自已保存的 MCP 工具合约、有效配置、HIA manifest、安装版计算合约及只读进程回执。这些部署证据与固定仓库源码分开记录；源码存在不自动代表所连接部署已开放同一能力。[P]

## 权重工具与数值实现

读取时连接器在 mcp__codex_apps__h_* 命名空间，实际暴露的权重工具为下表三项。部署合约的摘要和原始回执 SHA-256 承诺保存在公开事实投影中。[P]

| 工具 | 实际范围 |
|---|---|
| weight_artifact_patch | 修改一个 safetensors tensor 的 1–1024 个元素；支持 F32/F16/BF16；核对完整文件身份及旧字节；产生独立候选与反向补丁 |
| weight_artifact_restore | 核对候选身份后按已有反向补丁恢复 |
| weight_linear_forward | Rust CPU 单层 F32 的 input × weightᵀ + bias；有限值与文件身份检查 |

patch 是受身份约束的文件操作，合约不自动训练或激活候选。forward 限定 1–64 行、每个维度 1–4096、最多 1,048,576 个权重／4 MiB tensor、16,777,216 次 multiply-add、16,384 个输出值；源文件上限 2 GiB，响应上限 1 MiB，操作预算 60 秒。顺序 F32 累积没有承诺与 GPU 或 BLAS 逐位一致；该工具没有提供完整 Transformer、tokenizer 或训练图。[S04][S12][P]

仓库存在 ridge QR 与七段 workbench 实现，但本次读取的注册表没有暴露相应 planner/resident 工具。旧 workbench 的 54 行样本亦不能作为新模型的独立泛化集。[S05][P]

已实现的增广 Givens QR 针对无约束 ridge 中 F64 Gram 丢失 λ 或 Cholesky 失败的分支，求解：

\[
\begin{bmatrix}
\sqrt D X\\
\sqrt\lambda I
\end{bmatrix}\Delta
\approx
\begin{bmatrix}
\sqrt D(y-X\theta_0)\\
0
\end{bmatrix}.
\]

实现保持原目标和 nullspace anchor，使用 O(p²) 存储，在分配前计费，与规划路径共享 80,000,000 算术单位和 30 秒预算。检查包括有限值、秩、三角求解、normal residual，并支持 F32 导出。这闭合的是一个明确的数值失效分支；它没有证明通用约束 trust-region、向外舍入包围、全局最优或唯一 LLM 参数恢复。[S03][S11]

## HIA 的可用性与 hosted-python 边界

v9 opcode 直接提供整数、bool、控制流、所有权和 buffer 语义。所读目录没有直接的通用 F32/F64 算术或矩阵分解指令；整数语义仍可用于软件浮点和多精度实现。现有 binary64 文档所对应的能力是十进制 JSON 到 binary64 的正确舍入转换，使用 128 个 base-2³² limb 整数数组；它不能直接证明任意精度线性代数或区间求解器已经实现。[S06][S16][S17]

本次 HIA manifest 与有效配置读取结果如下。该采样没有执行目标程序。[P]

| 项目 | 读取到的值／范围 |
|---|---|
| contract | hepta.hia.agent-native.v1 |
| catalog SHA-256 | e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9 |
| target / artifact | x86_64-unknown-linux-gnu；object/shared |
| core schema | v1–v9 |
| worker_owner | hosted-python |
| whole_worker_self_hosted | false |
| whole_native_delivery_qualified | false |
| universal_refinement_proved | false |
| effective selfhost_compiler / delivery / execution | 均为 false |
| effective native_helpers | true |

profile 允许目标执行，不表示 discovery 已执行。独立 refinement 的范围限于有界 unsigned acyclic scalar；更广泛程序仍需各自的证明与执行验收。源码中的有限 native/selfhost 资格，也不能覆盖当前连接器默认部署的全部行为。Python 仍对生成、admission、custody、process、SQLite 与 transport 承担实质所有权；旧冻结 11 工具的 native 证据不能直接延伸到当前 12 工具目录。[S13][S20][P]

因此，HIA 对本研究可先承担精确端点或整数算术、更新身份与状态、以及单独验证后的热点内核。是否获得效率收益，需要在相同算法、精度、硬件与输入下比较编译、壁钟、RSS 和传输成本。本次实际 HCSN 成功没有自动转化成 HIA 相对 Python、PyTorch 或 GPU 的性能优势。

## HeptaTorch 验收状态

在固定提交的当前 ledger 中，whole_pytorch_rewrite_complete=false，状态为 HOLD；native schema inventory 为 2,590，derivative declaration inventory 为 688，共有 17 个完整子系统 gate。full schema parity 与 full derivative parity 的完成计数均为 0；这里的 0 统计的是完整契约完成项，不表示完全没有已实现的功能。[S18][S19]

已有范围明确的 F32/F64 Linear、state-copy/load_state_dict、MSE 和 axis reduction 等实现。完整 device/dtype/backend、通用图、模块、checkpoint、distributed 与 higher-order AD 等能力尚未全部验收。源码 partition 容量改进也不能代替冷构建、链接和镜像资格。附录中的 r46 验收文件作为历史记录保留，当前判断使用 compatibility/full-acceptance.json 及 capabilities.json。[S14][S15][S18][S19]

## 本轮云端准入时间线

读取时发现 7 个配置的 operator 主机别名，其中 3 个 SSH health 成功。健康检查只证明当时被检查的连接面；它没有验证所有目录或工作负载。Colab/Kaggle 通过配置 Linux worker 上的 hepta-compute 适配器接入，不是另两个独立 host alias。公开版只保留数量及能力，精确主机、账号和安装路径留在私有回执。[P][S07][S08][S09]

| 时间（2026-12-31 EST） | 操作 | 已确认的结果 |
|---|---|---|
| 04:01:44 | 只读 Colab evaluate | 进程 exit 0；3 个候选中当时 2 个 ready，一个容量双读数冲突；不是分配保证 |
| 04:02:46.655 | 本轮 Colab plan 第 1 次 | 已知 exit 2；NO_READY_ACCOUNT／ACCOUNT_OR_REQUEST_BUSY；没有 execute |
| 04:09:15.902 | 本轮 Colab plan 第 2 次 | 已知 exit 2；NO_READY_ACCOUNT／INVENTORY_CAPACITY_CONFLICT；没有 execute |
| 04:10:17.221 | 本轮 Colab plan 第 3 次 | 已知 exit 2；同类容量冲突；没有 execute |
| 04:11:29.625 | 本轮 Kaggle readiness | evaluator exit 0；3 个候选均 HTTP_ERROR，诊断含 HTTP 401，ready 数为 0 |

上述 plan 和 Kaggle evaluator 回执均有完整、持久输出及确认终态。两次容量拒绝记录为 list_count=0 与 reported_count=1 相互矛盾；不能从某一个读数自行推断空闲容量。Kaggle 的 exit 0 表示库存检查正常返回，并不表示鉴权或计算资源可用。04:01 的 ready 采样与几分钟后的拒绝可以同时成立；既没有分配保证，也没有开启自动账号轮转。[P]

安装版 public-ml-600s-work1g-art32m-v1 准入要求显式 provider=colab、timeout 为 1–600 秒、代码源不超过 262,144 字节、work files 不超过 1 GiB、artifacts 不超过 32 MiB 且最多 32 个相对路径、log 不超过 8 MiB，不附带 private manifest／协议 flags。网络策略是 provider_default，不保证禁网。本轮原始 HCSN 入口源为 240,159 字节；代码大小在范围内，不能因此跳过账号与容量准入。CPU、地址空间和壁钟限制还需由子进程合约执行并记录。[P]

正常生命周期是 evaluate → plan → execute → inspect → collect；collect 返回的 outputs.directory 是该次交付的权威目录，公开报告不展开生产路径。COLLECTED 描述收割状态，compute_succeeded 需要单独检查。本轮优先云端的实际尝试、阻断终态和本地回退源身份都有记录。[S07][S08][S09][S10][P]

## 本轮 local-v2 实际轨迹

云端拒绝之后，本轮另建 local-v2 请求和冻结源。33 份源文件中只有 PROTOCOL_V1.json 与 run_contract.py 的 provider_policy 值改变，其余 31 份及科学核心保持一致。原冻结 SHA-256 为 f2cdc7492e20a7627d72f1293be1a7c1ce4432ae105ac556abe95bb039dc2523，新冻结为 bc6d0ebf61f393af037321ec4d5e09aa92a864491b9a9790306bab190faa9671。原云端请求未 execute，没有把旧 unknown 换键重放。[P]

新源资格跑了 8 个组、通过 8 个组，使用 62 次 stub oracle 调用，real_graph_calls=0。资格检查之后进行一次实际运行，其结果为 target_reached、goal_success=true、source_unchanged=true。记录如下。[P]

| 指标 | local-v2 actual |
|---|---|
| 坐标事件 attempted / committed | 26 / 26 |
| 完整观测 attempted / completed | 29 / 29 |
| oracle attempted / returned | 29 / 29 |
| 记录的后验 root-distance 上界 | 2.2009087678650662×10⁻¹⁴ |
| 完整子进程 CPU / 壁钟 | 21.556816 秒 / 26.447009 秒 |
| 完整子进程 peak RSS | 19,876 KiB |
| CPU soft / hard；壁钟上限 | 210 / 211 秒；240 秒 |
| 地址空间上限 | 536,870,912 字节 |
| 自动科学重试 | 0 |
| 逻辑 owner / 物理 worker | 7 / 1 |
| 新 LLM 权重 | 0 |

后验数值在事实投影中保留精确有理数分子分母；其适用范围是冻结的七坐标模型、观测合约及相应数学假设。全盒数值证明的后续工作由主研究证明链单独报告，本 runtime 审计不把这个数值扩张为任意大模型权重唯一可恢复的结论。此运行也没有测量物理多节点网络、分布式容错、长期连续编辑或完整 LLM 前向的成本。[P]

## 两条独立并发工作流

### 原 HCSN Colab actual

固定提交 2da669945b4c58f18825242166d84dc0fb23ea94 的 provider 投影给出：COLLECTED、compute_succeeded=true、provider_terminal_state=succeeded、release_phase=released，云端执行已停止。科学提交、kernel 提交、runtime 提交和 release 均各 1 次。BUNDLE_EXECUTION 与 HCSN_PUBLIC_RESULTS 分别确认 passed／target_reached、源未变、26 次提交和 29 次完整观测。[C01][C02][C03]

这条记录使用原冻结源，属于另一请求。它证明该请求取得过实际 Colab 轨迹，不改变本轮请求的准入拒绝；同样没有测量物理去中心化训练。provider 投影明确未闭合旁支 unknown 进程，不能以成功收割的这个请求替代未知任务的身份核实。账单和 provider 总 CPU 未知项也不能由控制面耗时推算。[C01][C03]

### Pythia 元数据与环境预检

固定提交 28004097f06c0914a2fc12a5ca17bb153a1dd967 的记录给出 PLANNED → REMOTE_TERMINAL → COLLECTED、compute_succeeded=true，所拥有的 kernel/runtime 已释放；14 个输出 artifact、115,578 字节全部核对 SHA。收割后审计为 passed_completed_preflight_binding_audit，201/201 项完成。[C04][C05][C06]

实际调用包括 tokenizer 初始化 1 次、encode 40 次、decode 8 次。weight_open、model_init、pretrained_load、model_forward、network 和 subprocess 的实际尝试均为 0。该工作闭合元数据、tokenizer 输入与环境绑定预检，尚未完成模型科学试验。文档中的 112 forwards／900 positions 是将来上限，不能计入已执行工作；旧模型 fetch 仍标为 unknown_not_modified。[C04][C06]

## 已知拒绝、旧 unknown 与剩余边界

首个 plan 的 ACCOUNT_OR_REQUEST_BUSY 来自安装版先尝试账号互斥锁的准入步骤，不能等同于配额耗尽。NO_READY_ACCOUNT 在该分支发生于 source freeze、持久计划目录、账号绑定和数据库插入之前；随后对精确请求的只读 inspect 返回 REQUEST_NOT_FOUND，输出完整且 exit 2。后续显式选择已授权账号的计划也各自获得已知拒绝终态，不能绕锁、变更状态目录或把自动轮转当成回退。一次错误附带不支持参数的 inspect 只产生已知 argparse 错误，其后纠正参数取得有效只读结果；原错误回执保留。[P]

旧 launch_unknown 和旧模型 fetch 没有被本发布整理重放、取消、退休或清理。局部目录缺失不证明从未执行；之前的全局进程分页受 source row bound 限制，限定主机分页受 source time budget 限制，因此那些返回不能证明没有其他进程。历史未知状态与本轮已知终态的准入拒绝分开保留。[P][C01][C06]

后续能力距离仍分别存在于参数可识别性、条件数与精度、独立实际模型验证、连续编辑、多节点通信与一致性成本、HIA 同条件性能，以及完整训练栈验收。已取得的局部实际轨迹和云端预检应计入完成项；它们各自的适用范围仍由输入、源冻结、执行回执和产物共同限定。

## 公开事实投影与私有材料

相邻 RUNTIME_PUBLIC_EVIDENCE.json 保存本报告的脱敏事实、固定来源、精确后验有理数、local-v2 产物身份，以及原始私有回执的 SHA-256 承诺。原始运行回执包含账号、主机、生产路径及操作身份，需单独受控保留；不能把整个 runtime_sources 目录直接公开。已有 checkpoint 审计的完整运行绑定与 header 读取范围仍以其独立报告及投影为准。[P]

本公开版编写阶段仅整理已有证据及读取固定Git来源；生产配置与云端科学任务未变更。本轮最终Git提交与保存回执由根目录交付清单记录。

## 附录 A：原 20 份固定 Git 来源

下表保持原 SOURCE_MANIFEST 的 20 份范围；每个链接固定到上述提交。第 15 项作为历史资格记录保留，第 19 项用于当前完整验收判断。

| ID | 仓库 | 文件 |
|---|---|---|
| S01 | hepta-runtime | [AGENTS.md][S01] |
| S02 | hepta-runtime | [README.md][S02] |
| S03 | hepta-runtime | [docs/weight-runtime/NUMERICAL_RIDGE_QR.md][S03] |
| S04 | hepta-runtime | [docs/weight-runtime/NATIVE_LINEAR.md][S04] |
| S05 | hepta-runtime | [docs/weight-runtime/SEVEN_PART_WORKBENCH.md][S05] |
| S06 | Hepta | [docs/HIA_AGENT_BINARY64_NATIVE.md][S06] |
| S07 | hepta-runtime | [tools/cloud-compute/README.md][S07] |
| S08 | hepta-runtime | [tools/cloud-compute/colab/README.md][S08] |
| S09 | hepta-runtime | [tools/cloud-compute/kaggle/README.md][S09] |
| S10 | hepta-runtime | [tools/cloud-compute/router/README.md][S10] |
| S11 | hepta-runtime | [src/mcp/weight_ridge_qr.rs][S11] |
| S12 | hepta-runtime | [src/mcp/weight_forward.rs][S12] |
| S13 | Hepta | [docs/CURRENT.md][S13] |
| S14 | HeptaTorch | [docs/current-runtime.md][S14] |
| S15 | HeptaTorch | [docs/qualification/r46_full_acceptance_status.json][S15]（历史回执） |
| S16 | Hepta | [docs/HIA_OPCODE_REFERENCE.md][S16] |
| S17 | Hepta | [docs/hia-opcode-catalog.v9.json][S17] |
| S18 | HeptaTorch | [compatibility/capabilities.json][S18] |
| S19 | HeptaTorch | [compatibility/full-acceptance.json][S19] |
| S20 | hepta-runtime | [scripts/check_hia_rewrite_coverage.py][S20] |

## 附录 B：并发记录的固定 Git 来源

这些材料属于原 20 份代码审计范围之外的执行证据，分别核对了返回内容的 Git blob 身份。

| ID | 执行证据 |
|---|---|
| C01 | [原 HCSN Colab provider 公共投影][C01] |
| C02 | [原 HCSN Colab BUNDLE_EXECUTION][C02] |
| C03 | [原 HCSN Colab HCSN_PUBLIC_RESULTS][C03] |
| C04 | [Pythia 已完成预检说明][C04] |
| C05 | [Pythia NORMAL_CLOUD_EXECUTION.public][C05] |
| C06 | [Pythia POSTRUN_AUDIT.public][C06] |

[P]: RUNTIME_PUBLIC_EVIDENCE.json
[S01]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/2c23c7f0e7d4025c74fd4e06e79724c695d49fdc/AGENTS.md
[S02]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/2c23c7f0e7d4025c74fd4e06e79724c695d49fdc/README.md
[S03]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/2c23c7f0e7d4025c74fd4e06e79724c695d49fdc/docs/weight-runtime/NUMERICAL_RIDGE_QR.md
[S04]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/2c23c7f0e7d4025c74fd4e06e79724c695d49fdc/docs/weight-runtime/NATIVE_LINEAR.md
[S05]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/2c23c7f0e7d4025c74fd4e06e79724c695d49fdc/docs/weight-runtime/SEVEN_PART_WORKBENCH.md
[S06]: https://github.com/TrillionniumFoundation/Hepta/blob/e599d2ecb812c90bbdf83aed0f88a5bb33d46c9c/docs/HIA_AGENT_BINARY64_NATIVE.md
[S07]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/2c23c7f0e7d4025c74fd4e06e79724c695d49fdc/tools/cloud-compute/README.md
[S08]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/2c23c7f0e7d4025c74fd4e06e79724c695d49fdc/tools/cloud-compute/colab/README.md
[S09]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/2c23c7f0e7d4025c74fd4e06e79724c695d49fdc/tools/cloud-compute/kaggle/README.md
[S10]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/2c23c7f0e7d4025c74fd4e06e79724c695d49fdc/tools/cloud-compute/router/README.md
[S11]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/2c23c7f0e7d4025c74fd4e06e79724c695d49fdc/src/mcp/weight_ridge_qr.rs
[S12]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/2c23c7f0e7d4025c74fd4e06e79724c695d49fdc/src/mcp/weight_forward.rs
[S13]: https://github.com/TrillionniumFoundation/Hepta/blob/e599d2ecb812c90bbdf83aed0f88a5bb33d46c9c/docs/CURRENT.md
[S14]: https://github.com/TrillionniumFoundation/HeptaTorch/blob/ac6c91ddf698d24710eb9d4a376577efb1ae1915/docs/current-runtime.md
[S15]: https://github.com/TrillionniumFoundation/HeptaTorch/blob/ac6c91ddf698d24710eb9d4a376577efb1ae1915/docs/qualification/r46_full_acceptance_status.json
[S16]: https://github.com/TrillionniumFoundation/Hepta/blob/e599d2ecb812c90bbdf83aed0f88a5bb33d46c9c/docs/HIA_OPCODE_REFERENCE.md
[S17]: https://github.com/TrillionniumFoundation/Hepta/blob/e599d2ecb812c90bbdf83aed0f88a5bb33d46c9c/docs/hia-opcode-catalog.v9.json
[S18]: https://github.com/TrillionniumFoundation/HeptaTorch/blob/ac6c91ddf698d24710eb9d4a376577efb1ae1915/compatibility/capabilities.json
[S19]: https://github.com/TrillionniumFoundation/HeptaTorch/blob/ac6c91ddf698d24710eb9d4a376577efb1ae1915/compatibility/full-acceptance.json
[S20]: https://github.com/TrillionniumFoundation/hepta-runtime/blob/2c23c7f0e7d4025c74fd4e06e79724c695d49fdc/scripts/check_hia_rewrite_coverage.py
[C01]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da669945b4c58f18825242166d84dc0fb23ea94/research/pft_stable_transport_20261230_9712/hcsn_async_baseline_colab_v1/audit/readonly_actual_v1/PROVIDER_RECEIPTS_PUBLIC_PROJECTION_V1.json
[C02]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da669945b4c58f18825242166d84dc0fb23ea94/research/pft_stable_transport_20261230_9712/hcsn_async_baseline_colab_v1/original/actual_colab_v1/artifacts/result/BUNDLE_EXECUTION.json
[C03]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2da669945b4c58f18825242166d84dc0fb23ea94/research/pft_stable_transport_20261230_9712/hcsn_async_baseline_colab_v1/original/actual_colab_v1/artifacts/result/HCSN_PUBLIC_RESULTS.json
[C04]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/28004097f06c0914a2fc12a5ca17bb153a1dd967/research/pft_stable_transport_20261230_9712/pythia_colab_preflight_actual_v3/README_ZH.md
[C05]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/28004097f06c0914a2fc12a5ca17bb153a1dd967/research/pft_stable_transport_20261230_9712/pythia_colab_preflight_actual_v3/actual/NORMAL_CLOUD_EXECUTION.public.json
[C06]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/28004097f06c0914a2fc12a5ca17bb153a1dd967/research/pft_stable_transport_20261230_9712/pythia_colab_preflight_actual_v3/actual/POSTRUN_AUDIT.public.json
