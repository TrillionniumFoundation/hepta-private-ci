# R5 首次 ROG 执行包装：原件私存与 witness 公开投影

## 状态和不可变范围

这是已发布、尚未执行的 R5 科学冻结的一次执行准备。科学清单 SHA256 为 d21d06dd8e0566665b39b7b80226b746db402a0b6934236b199a42dd4c6830b8；source generation 为 830cf2011f373c0c77bfbac61597786b5e3e3afb5a6d70ff336cba2184f68d6c。116 源共 828,609 B，其中 104 个历史 BASIS 路径和 12 个 R5 成员均重新逐字节核验。当前 checkout 的新 HEAD 没有被替换成科学身份；原 R4 科学结果、原 R5 源码均未修改。

本轮只完成源码装配、Python AST 和标准库投影资格。没有 H 调用，没有读远端银行、模型前向、逆求解、训练、owner 运行或科学重试。原 R5 PROTOCOL 保留历史“冻结前候选”措辞是其固定字节的一部分；本包装以已发布清单为身份，不改写历史文件。

包装源清单和两份待提交请求由 build_bundle.py 确定生成。source tar 为 117 个 regular 成员：116 源及原清单，无链接、设备文件、目录成员或额外源码。tar 使用固定 USTAR 元数据和零时间 gzip；每成员及原清单身份独立核对。

## 私有定位与新目录

原 R4 CONFIG 原件为 3,662 B，SHA256 14b081387608c5caab9f1cba57361a013afe19e8443db71d36f9846b74643734。其两个字段 original_inputs 与 python 根据根代理提供的原路径重新构造，先用 JavaScript SHA256、后用 Python hashlib 均核出相同原字节身份。未猜测其他路径或搜索设备。

原 17 输入共 859,559 B，仍是 policy manifest、checkpoint/model assets、已知 image/past 和 21 行训练 bank。首次 stage 只读每个原路径，按原 INPUT_SPEC 校验后 create-only 复制到新 private_inputs；原位与副本均前后核验。恢复子进程的白名单仍只有 policy manifest 与 model assets，原图像、past 和银行不进入 restore_policy。没有新增 query future terminal 或原 native binary。

PLAN.private.json、ORIGINAL_CONFIG.private.json、两个 H 请求包含真实私有定位，不能推 Git。新的 run root 取已观测 R4 执行根的固定兄弟目录；旧目录不复用、不清理、不续跑。新的 source archive 在本地重建并传输，不依赖猜测旧 R4 远端源码目录。

## 时间、进程和资源合同

| 层 | 本轮要求 |
| --- | --- |
| 原 R5 full 科学入口 | 原 240 秒 SIGALRM、deadline 与各阶段 bound_time，不改变源码 |
| 原 crash / resume 子入口 | 各自 120 秒；父 communicate 等待同时受父剩余 deadline 限制 |
| 独立原 subreaper | 整树 300 秒；清理后必须观察 ECHILD |
| H 外层请求 | 360 秒，包含预检、科学、清理与收集 |
| CPU / memory | affinity 1、线程 1、AS 16 GiB、实际 cgroup MemoryMax 2 GiB、CPUQuota 100%、nice 15 |

本轮没有沿用语音的 450 / 540 / 600 秒。原 7,348 B supervisor SHA256 93f7bdc11eb7f1fc60ef07683aa40f2c3680a1b6616106c3beefafa3d5375278 保持不变，调用时 deadline_seconds=300。

原 240 秒科学 alarm 抛 Python TimeoutError，不能声称它可在任何 native 调用内部立即执行；实际整树外部上限仍由 300 秒 subreaper 负责。包装不另加会被原入口覆盖的 alarm，也不篡改原异常/失败落盘流程。child receipt 的 elapsed_seconds 包含原 launch 的日志保留和有限清理，不能把它误称纯神经耗时。

ROG 计划采用此前实际观察的 Python 3.12.3 / Torch 2.9.1+cpu / NumPy 2.3.5。包装进程只查版本 metadata、设线程/AS/affinity，并从当前成员 cgroup 读回准确 quota；科学原入口实际 import 并重新核版本。这里没有将当前本地 Python 版本冒称 ROG 的新观测，也没有继承跨版本数值资格。

## 执行一次与失败保留

stage.py 是 source-only 的标准库阶段。它先核外部包装清单、所有 9 成员、原 CONFIG、源码压缩包及 17 输入；新目录必须不存在。任一失败都保留已创建文件，不能删除后再提交同一实验。

run_once.py 在导入本地 helper 前核验包装文件，create-only RUN_STARTED.json 阻止同目录第二次执行。其 scientific argv 只采用原 --mode full、--freeze-sha256、--inputs、--output，不添加不存在的 --repo 参数。crash 返回 77 是原协议的唯一预定故障注入，resume 必须是另一 OS 进程；它们不是自动科学重试。

未证明科学整树静止，不读取科学 stdout/stderr、owner DB、outbox 或任何结果。静止后按文件核原位 17 输入、副本 17 输入、116 源与科学清单、包装和 source archive；错误逐项保留，不把未知工作补为零。

H submit 若为 unknown，只能通过原请求/job 的正常通道核对，不得换 idempotency key 重发。正常 SSH owner 停止是现有访问边界，本稿没有创建替代 owner 或绕过访问机制。两个请求只是待根代理审阅的数据文件，本轮未提交。

## 结果读回

review_result.py 使用标准库读真实原件，不导入模型或数值 evaluator，不新增 inverse/residual solve。它核对三条轨迹的原完整 value、27 次合同篡改拒绝、owner operations/remaining、逐槽费用、神经 hooks 与 outbox 字节，以及原三次各 9 根、共 27 根 / 7,641 residual evaluations 的真实成功记录。

只有完整成功回执才能报告上述成功计数；失败时保留原失败上下文，未知求根工作不补为成功 27 根或零。物理上限为 30 neural calls、7,518,720 dense MAC、1,428 events、156,864 B 输出；setup 每请求固定 1,302,547 ticks 是声明费用规则，不是硬件总成本。

本轮外层读回能在执行主机直接核私有 outputs.bin / replay.bin 的实际字节和各帧 SHA；这与随后本地只读公共 manifest 的审计范围不同。原目标 frame3 的 image 在生成 slot1 输出，video frame4 在同一 slot1 输出；崩溃前缀为 15,424 B，DB slot2 / local slot1，4 neural calls / 1,271,296 MAC / 284 events。恢复先只读重放该前缀，四 epoch +1、其余语义不变，再跑 slot2..7。

恢复对自己的原完整 value、paid-work receipt、两个已测 past-read 时长要求一致。独立正常轨迹与恢复轨迹的比较只使用原协议允许的 evaluation.host_seconds 排除和相应 digest 重绑定；这个比较投影不能用作实际授权。原生成内容不会被冒称新的外部观测，两请求同 cell 的 self-exclusion 差异也不等于跨 cell 反馈、策略改变或媒体质量收益。

## 完整私有证据与公开投影

PRIVATE_EVIDENCE.zip 按实际原字节保存本次所有输出侧证据：完整 PAID_VALUE、RESULT、CRASH_BOUNDARY、原 paid receipts、owner.sqlite3 及仍在的 journal/WAL、私有 outbox、child 原日志、失败和 partial 文件。每成员 bytes/SHA 和 ZIP CRC 都复核。source 与初始 private_inputs 副本不重复入包，仍按原位保留并独立 pin。没有更改任何原 full own receipt value。

R5 新增 witness 带有同 cell 的原训练配对 loss words。旧 R4 公共白名单不足以授权发布这些行。本包装采用闭合的 JSON 路径白名单，公开侧结构化处理 dict/list，并递归解码 JSON 字符串；law_witness 整体、独立 witness schema、裸 paired atom、loss_bits 等原训练字段均以带 canonical identity 的明确占位投影替换。JSON 字符串被改动时标成 decoded-string projection，保留原字符串 UTF-8 identity，而非伪称同一个原字符串。

因此直接 value、controller/decision 内的 value_json，以及失败上下文中同形式嵌入，都不能靠多一层字符串绕过遮蔽。原件始终在私有包。畸形/重复键 JSON、嵌套超过界限、未知文件名或无法安全解析的内容，公开侧只保留元数据，不回退为原文。

所有原始日志、数据库、权重、媒体、私有定位文件均不直接公开。日志与失败原件仍完整私存；公共 manifest 列出未发布原件的名字、bytes/SHA 和原因。可安全发布的 JSON 保持原字节；需要遮蔽的 JSON 则使用 explicit-public-projection envelope，绑定原件 identity，明确 published_bytes_are_original=false、usable_for_execution_or_restore=false。公共投影不参与科学验收或恢复。

投影资格包含 22 个合成边界用例：直接 witness、裸 atom、1–6 层 JSON 字符串、转义键、repr/异常/畸形字符串、孤立 16hex word、重复键/非有限 JSON、深度界、私有 key/path、完整私有 ZIP 与安全公开 ZIP，以及遮蔽目标键与原有同名键的两种插入顺序。字典写入前先计算最终 target_key，碰撞一律拒绝而不覆盖。它不读取真实 train bank；V3 回执绑定实际 common/projection/collector/资格脚本前后 SHA。它是发布边界资格，不是模型或 R5 科学实验。

公包仍须实际产生后由根代理读回；本地合成资格不能替代真实证据审核。科学功能状态先写 RUN_RECEIPT，打包失败另写 COLLECTION_FAILURE，不能重写科学结论或触发新模型调用。容量上限为 384 原件、单件 64 MiB、私有原件 256 MiB、公包 32 MiB；超界保留全部原位材料并如实报告包装阻断。

## 当前可审交付

当前 bundle_v2 的包装清单 SHA256 为 eb555f4fb3ba4db360e806962089861d645b0cbb44942eed3293b99e68a53298，9 成员 74,400 B。旧 ee0bafcba1d723faa2585af54f64e9dd8623715d4480c934b7ee690272f8ca4e / bundle_v1 和旧资格回执保留，均未提交 H。新旧运行时成员仅 public_projection.py 的目标键碰撞检查不同，科学 116 源与 SOURCE.tar.gz 原字节不变。

bundle_v2 包含 SOURCE.tar.gz、原 116 源复制、9 个包装成员、包装清单、STAGE_REQUEST.private.json 和 SCIENCE_REQUEST.private.json。DRAFT_REVIEW.json 记录精确身份、数量、原 CONFIG、22 项纯资格回执及两份新请求 hash。同一任务的尚未提交稳定键保持，不因包装修订另造科学重跑任务。所有科学预算与接受条件保持原 R5；没有运行、质量通过、跨 cell 动态策略或生产自动采用结论。
