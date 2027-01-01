# Copy5 完整隔离布局与三阶段实际资格：V2 源码交接

状态为 SOURCE_ONLY_READY_FOR_RUNTIME_BINDING。这里已经完成完整源码与运输元数据；尚未发生候选导入、AST、编译、测试、fixture、模型、native、provider 或 Git ref 操作。本包不是实际资格通过报告。Runtime 是唯一实际执行者与 ref writer。

## 1. 完整集合与唯一输入身份

完整 science packet 为 b8ed7c8e489b4524c9b0c930f8a5b75a97431cc9，SHA256 ca337a72a6b89093e94463344423f28620b5653ea66064b505588d371716f159，1,306,094 B；map 为 ccc8a3521949cf721f4b996b68a53465d6ecc16c，54,668 B / 79a4308aaa0ac21a682edd4990e874e3b27cebffc79379b60ed895325358cfbe。二者及 V2 run_phases 已逐字 Git 回读。packet.files[].text 给出所有 canonical repository path 的完整原文，不依赖共享目录在线。

165 件 science 源由原 Copy15 实际冻结 133 件、原 retained 10 件、已经通过独审的 Copy5 生产与资格 17 件、新 driver 5 件组成。源原文合计 1,200,597 B。原 160 件未改；新逻辑 run_common/run_phases/qualify_pruned 与包初始化共 471 行，复杂逻辑组均小于 500 行。base_source_layout.json 的 808 行是固定身份表，不是运行逻辑。

14 件 Copy5 production generation 为 66e07e276be6d8d93cf9979474d01056c0234a2180f5b539266de670caf3cd57。原 retained generation 6135511168817d5f630446a10be4e6fde63de65ca5442b741cbbe91fee7c4aca 保持独立。hash 只绑定源码和材料身份，不证明自然校准、物理模型真实性或性能优势。

STATIC_LAYOUT_V2.json 固定 169 件静态文件：science_repo/ 下 165 件，transport/ 下 4 件原工具。静态文件 1,231,986 B。另 36 件 private_inputs/ 身份来自原 RUN 0249e6fc2900e66bf657d8340f3005482eb8da38，合计 25,464,327 B；这里的 36 是清单所列 35 件加 ACTUAL_INPUTS.json。本轮 Runtime 已重新读回 6023 B 的 ACTUAL_INPUTS.json，SHA256 a01ae7bc5bc9d0c56c8852f65e7f8c1824d29d0473c5ca5b464ad23e3d1b3d19；不把历史每资产 pin 误写为本轮逐资产重新 hash。

运输交接包的文档、审阅记录和模板属于交接证据。执行 bundle 只取精确布局：169 静态件 + 36 私有输入件 + 1 最终绑定 source freeze = 206 件。不要把整个交接证据目录当成执行 bundle。

## 2. Runtime 最小绑定步骤

1. 从 science packet 的 canonical path 物化 science_repo/ 下完整 165 件；从本包取原字节的四件 transport 工具。使用受支持、原身份核验与 create-only 路线；此协议不授予新 host、路径或能力。
2. 从已经授权并有收据的原 rog 输入根取得完全相同的 36 件 private_inputs 身份。保留原 POLICY_MANIFEST、原 native binary 与原模型资产；不下载、不训练、不替换、不开新数据集。实际字节应由原准备与验证链核验。
3. 只将 SOURCE_FREEZE_V2.TEMPLATE.json 的 copy5.request_id 绑定为原 REQUESTS 中的一项：davis:train:bear:w0000、davis:validation:blackswan:w0000、davis:test:bmx-trees:w0000、davis:test:scooter-black:w0000。其余字段和 165 件身份不变。本次不是四请求套件。完成后保存为执行 bundle 的 transport/SOURCE_FREEZE_V2.json 并计算最终字节数与 SHA256。
4. RUN_BINDING_TEMPLATE_V2.json 目前有 205 件身份。将上述最终 source freeze 的精确一行加入 bundle_files，得到 206 件；将同一身份填入 scientific_source_freeze。由 Runtime 既有实际收据填写 bundle_directory、actual_directory、python_executable；不复用旧 owner SQLite。只用已经确定的 rog 路线和原解释器环境，不猜 host、IP 或 URL。
5. 保持 scientific_entry_relative_path 指向 shared_capture_copy_pruned_run_v1/qualify_pruned.py，保留原 RUN schema、external_root_final_run_gate_required=true、600/900 和容量。冻结最终 RUN，交 ROOT 作既定最终准入。模板中的 null 特意使它尚不能直接启动；不为绑定新增审查框架，也不要求重审已经通过的 17 源。
6. 按原 RUN_COPY / 原 supervisor 单次调用。本源码交付没有启动操作；失败或 UNKNOWN 不能自动再执行、换请求或换 key 重试。

原 RUN 文件身份由外层单独绑定，不把 RUN 放入自身的 bundle_files 造成自引用。SOURCE_FREEZE_V2 的文件名是旧 transport API 的既有名称，不代表覆写任何历史包。

## 3. 一项任务，三个实际独立 child

顺序固定为 paid_prefix（mode=prefix）→ restored_suffix（mode=suffix）→ charged_failure。父进程不加载 torch/numpy 模型，不自行完成任一科学 phase。每个 child 由原 q_processes.launch 创建、等待退出、刷写 stdout/stderr 与原 receipt；先前 child 已退出后才进入下一阶段。成功必须记录三个互不相同的实际 child PID、对应 parent PID，并与父 PID 区分；PID 值来自实际 Popen 和 child 自身，不用声明代替。

prefix 使用全新 normal_owner，完成一次 paid plan 和 slot 0/1 后保存完整 RESTORE_ANCHOR、value、scope、PHASE_STATE。父进程要求真实 controller READY、conditional_slot=2、非 failed/nonpending、19 次有限拒绝以及锚原文一致，才构造恢复输入。suffix 使用同一持久 owner 但全新进程，只接收原 POLICY_MANIFEST 与九件模型元数据/权重的 fresh_inputs、副本 pin、锚和配置；不会收到原 raw/训练 bank 入口。

恢复沿已经审阅的保存 value/law/cover/proof/owner epoch 与 revision 接线，不把历史 compact scope 当新票据，不重复已经收费的 plan/native。恢复后剩余 slot 仍会实际执行 decoder 并计入总物理费用；不能将整个 suffix 的 neural 调用写成零。已加载 producer 的 metadata observation、源身份检查和权重加载属于有限只读/初始化，并单独保存加载耗时。

charged_failure 使用另一全新 failed_owner 和第三个新进程，执行原三资格源码里的 wrong-past 收费失败，不进行额外科学请求。原 failed/pending 与 no-retry 语义保留；未知失败的工作不能填零。

## 4. 不重置时限、实际计量与完成门

父 entry 在任务开始设置一次 monotonic deadline=start+540。三个 child 接收同一个绝对值，原 launcher 用剩余时限；不为每个 phase 重新发 540 秒。源码 before/after、资源读回和最后 receipt flush 都包含在这个期限内；最终 flush 后再检查 deadline，超时 exit=1，不能仅凭较早写出的 passed 字段接纳。

原科学整树预算 600 秒、外层 900 秒不变。原 supervisor 的 owned-tree 收束、ECHILD 与最终物理留存验收仍是外层义务；child 顺利退出不替代整树无活跃进程证据。

通过门要求一次成功 native，restore/failure native 均为零；正常总量最多 2,193,408 dense MACs、8 neural calls、448 events，output reservation 最多 52,288 B；正常 owner operations 不超过 32。charged failure 必须实际保存三次 owner operations 与原资格定义的零 model/native。24 次拒绝按 19+3+2 分开留存；正常流程保存 11 个 retained prefix。完整 15 计划问题、实际 5 候选 native 求值与原完整费用合同保持不变。

V2 唯一 driver delta 是四个汇总计量由已保存的实际 suffix/charged 记录相加或取长度：总 native、总 neural、总拒绝和 retained prefix。完整 before/after 在 DRIVER_COUNTER_DELTA_V2.json。通过门、请求范围和全部时限未变。失败原件及已经完成阶段实际计量保留；没有调用到的阶段不得伪造成成功。

实际完成必须同时满足新 QUALIFICATION 的 gates、entry/child 零退出、完整 source before/after、实际 native 原件、owner/anchor/outbox 保存，以及旧外层 supervision/retention 验收。源码审通过仅解除可接入实现阻塞，不代表这些实际门已发生。

## 5. 原件保留与新 exact 白名单

不改原 RUN_COPY.py、baseline_setup_supervisor_v1.py、retention_io.py、public_paths.py。原 RUN_COPY 按 scientific_entry_relative_path 启动新 entry，读取 QUALIFICATION 的 passed/execution_complete/gates，没有旧 16 case 数量假定。原 RawGuard.attach 无旧 Session 名义类型限制，其实际 pending batch/capture 核验继续作用于新 Session。

PUBLIC_PATHS_COPY5_V2.json 给出 307 项 exact 路径，fullmatch_rules 为空；最终 RUN 逐字使用该对象。包括 165 science、四 transport、最终 source freeze，以及父/三 phase 的 SOURCE/RESOURCE/ENTRY/PHASE/失败原件、实际 child logs/receipts、24 拒绝、physical entries、raw admission、native 00 的 INPUT/OUTPUT/RECEIPT/VALIDATION/stderr。白名单只是允许公开，并不声称失败路径或可选原件必须存在。

原 permitted 对 private_inputs、fresh_inputs、模型权重、数据库/sidecar 等的硬拒绝保持；owner/anchor/outbox 的完整原件仍由原私有留存链保存。未知路径保持私有，不能用扩张正则公开。源码/metadata 身份不是绕过 ACL 或审批的能力。

总留存沿原上限：最多 8192 件，每件 268,435,456 B，总共 1,073,741,824 B。原 bundle、actual、日志、收据和 public copies 均由原计量链计入，不只计算本 1.2 MB science 源。静态输入小于容量不证明实际整树一定满足容量；上限是原收束后验收，并非新文件系统硬 quota。

## 6. 已有独审与当前边界

ROOT 七接线独审 286f612dc2b5da904a356ade3df595c9bb9b8f64、General 三资格独审 979679394763059abca39e1d62927d14d9eab365 原文随包保留。它们覆盖原 17 源，不把新增 driver 的作者检查冒称为独审。三 phase driver 与窄 V2 delta 已由 ROOT 在当前交接中逐字阅看；本包提供确切最后集合供其完成布局/预算准入。

AUTHOR_SOURCE_REVIEW_V2.json 记录有限源码检查和 341 项完整身份/集合核验。它们都是文字或 metadata 工作；本轮实际科学调用仍为零。自然校准、真实模型 identity 的外部证明、全模态一般化或 Copy5 相对 direct 的性能优势均未由这个 driver 推出。实际运行结果由 Runtime 的完整原件决定。
