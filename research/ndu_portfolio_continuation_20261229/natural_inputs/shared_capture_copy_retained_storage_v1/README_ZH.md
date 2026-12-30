# Copy15 retained storage：210 例实际资格与明确边界

本目录保存独立 HCSCF32 typed-tree 存储 profile V2 的唯一实际资格。固定 **210 条记录全部通过，其中 166 条正例、44 条预期拒绝**；三个真实原 JointOwner 夹具、六次真实 Torch F32 位往返及声明方法来源核验均完成。原件、源冻结、V1 静态缺陷、运输、收取及 ROOT 独立复核保持原字节。

这次通过的范围是有限类型 wire、固定 schema、owner 账本与存储上界。它没有创建原 decoder、运行神经前向、求 NDU 根或执行 native，也没有实现或验证五计划剪枝选择器。原资格报告的 `actual_producer_guard_qualified=false`、`actual_decoder_execution_qualified=false`、`pruned_five_plan_selector_qualified=false` 全部保留；只有 `actual_declared_method_origins_qualified=true`。

## 1. 唯一实际与原件入口

唯一科学作业为 `1a2c712571b-49c7-22905`，权威终态 succeeded / exit 0。科学源冻结 SHA256 为 `98e6c0b6cd54ace3939d4dcdd82794c6810f6f2c3be1202c05a66bf67ad31c5c`；RUN 冻结为 `7d1275584bf8e20927506e8a591f6d2f7e5a1a46593795d6fcbce5664f0bcc7a`。未运行原 V1 的 195 例，也没有因后续只读审阅修订而重新运行 V2。

- [完整 QUALIFICATION](actual/public_review/results/QUALIFICATION.json)：1,021,090 B，SHA256 `a7762ff7c22acbb38c9b5141edbcefe2f4d26b8eb7ab8f1fefa3f3d1e1be6cd5`。
- [原 RUN_RECEIPT](actual/public_review/RUN_RECEIPT.json)：13,730 B，SHA256 `951ccf5336bfb74ea37487df08a10c258a38d0df48b41cc24fec9dffc791262a`。
- [收取摘要](actual/RESULT_SUMMARY_V1.json)与[逐原件回读](actual/ARTIFACT_REVIEW_V1.json)：公开 18 件、私有 14 件的身份与实际容量。
- [ROOT 实际发布门](reviews/root_actual_review/ROOT_ACTUAL_PUBLICATION_GATE_V1.json)与[独立只读回读](reviews/root_actual_review/ROOT_ACTUAL_READBACK_V1.json)：核对身份、固定记录、所有前缀、资源和容量。

原 SOURCE_ONLY、`qualification_runs=0`、来源审查里的 `actual_qualification_passed=false` 等字段描述各自冻结时点，未经事后覆盖。实际运行事实由后来的 invocation、RUN、原结果与 ROOT actual gate 单独绑定。

## 2. 固定记录与通过范围

|记录类别|数量|实际检查|
|---|---:|---|
|双成员阶段 schema|150|3 种 image 模式 × 5 个 video 前缀 × 10 个槽或结束阶段，完整 payload 往返|
|最大 metadata / emission|3|decision 的 value 与独立 proof 字段、image 与 video emission 的固定界|
|真实原 JointOwner|3|正常 pending、setup outbox 已 ACK、四成员真实 restore 后 pending|
|真实 Torch 位往返|6|CPU F32 有限位、正负零、边界值与固定状态；原 tree digest 独立比较|
|codec 计量|1|encode/decode 尝试、完成、字节与 host 时间|
|声明方法来源正例|3|两处原 no_grad 单层包装与一处未包装方法|
|wire 拒绝|16|不支持类型、长度、形状、位值及格式边界|
|owner 拒绝|20|Binding、epoch、票据、费用、账本、初态字段及状态变化|
|方法来源拒绝|8|wrapped/closure 不一致、额外包装、替换 context、伪装路径或代码与 globals|

三个 owner 都使用原 SQLite owner 实现和全四成员 scope。它们是本轮新建的独立夹具，未读取或修改旧科学数据库。拒绝前后的声明状态保持；故意损坏的账本仅属于隔离负例。所有 scope 的 `authority=DENY_ALL`：证明记录本身不授予执行票据，也不能绕过原 admission、epoch 或失败计费规则。

方法来源资格 import 原类并检查真实函数对象及已安装 Torch 来源；没有实例化原 decoder，也没有调用这些原方法。它不等同于实际 producer、完整新 bridge 或模型执行资格。

## 3. retained 上界的含义

旧 owner 的 retained 账本是四成员当前 snapshot 加所有尚未确认 outbox 的序列化字节。本轮用独立有界 wire 替代旧 torch.save ZIP，保留 list / tuple 区别、字典顺序、字段、F32 原始位和每次 Tensor 出现；不靠 storage 共享或别名缩小界。新 wire 与旧 blob / Binding 身份不同，旧 ZIP 不能被重新解释为新格式。

限定树的结构上界为 `16 + 16N + 32K + U + D`。原理论逐项计入所有快照、未确认 emission、decision 原 value 和新 proof；不把“编码超限后拒绝”当作保证编码成功的证明。适用点是 setup 完成、controller 与 decision 两票 pending、原四轴全预算和 32 owner operations 的固定初始规划点。任意小预算、中途重规划或任意 Python payload 不在已验证范围。

|计划或集合|每个真实 owner 核验得到的前缀上界峰值 / B|
|---|---:|
|copy_video0|198,016|
|copy_video1|263,840|
|copy_video2|288,512|
|copy_video3|313,184|
|copy_video4|325,536|
|全部 15 个固定计划|326,176|

三个 owner 各核对 15 × 12 = 180 行前缀，表中结果相同。它们实际起点的 retained 账本均为 1,350 B，proof JSON 分别为 9,769 / 9,772 / 9,769 B。表中数值是绑定具体 owner 的保守前缀上界，不是 SQLite 文件峰值、进程 RAM、真实模型已经走完各计划后的实测峰值。独立格式证明为完整紧凑 proof 给出 14,008 B 上界，低于 16,384 B 字段限额；完整 value 的 65,536 B 限额另计。

这些结果闭合了所声明 owner-and-wire 范围的存储可行性。将支配证明与真实五计划 native value 一起持久化、实际 producer / decoder 接线及剪枝选择器仍须后续独立实现和资格。本轮没有新的 W、生成质量、净值或端到端 CPU 优势。原 Copy15 四项完整净差为负的结果保持不变。

## 4. 实际资源、时间和费用

固定环境为 Python 3.12.3 / Torch 2.9.1+cpu / CUDA None。沿现有正式云观察得到的 Python 3.13.18 与本资格声明版本不匹配，因此按已审路线使用匹配 ROG；这不是对所有云资源不可用的断言，也没有重新探测或操作旧 UNKNOWN metric request。

实际入口读回单 CPU affinity、`cpu.max=100000 100000`、自身 PID 的 cgroup membership、`memory.max=2147483648`，以及逐进程 AS 16 GiB / FSIZE 4 MiB。本次真实 cgroup 证据与只提出资源请求是不同事实。Torch / BLAS 线程门为 1；child 的 BEFORE 环境记录位于原 codec 设置 interop 之前，AFTER 记录为 interop 1，原时序未被改写。

|原记录计时或计量|实际值|
|---|---:|
|科学入口 wall_seconds|2.9668149200006155 s|
|监督器 scientific_seconds|4.401585490006255 s|
|driver（含保留原件）|4.520094446008443 s|
|codec encode / decode 尝试与完成|各 6 次；失败 0 次|
|codec host_nanoseconds|5,515,527|
|Tensor bytes written|106,304 B|
|wire bytes written / read|190,380 B / 190,380 B|

这些计时范围不同，不能混称完整 H 服务端 wall time，也不能把“0 模型”写成“0 CPU 成本”。原 codec 真实 buffer、clone、finite、hash 与方法来源编译检查均是实际 host 工作。本轮没有模型 forward/backward、训练更新、native 调用或非线性根。

监督器和父进程都完成 owned-process 清理及 ECHILD 门，之后才 hash 与复制公开原件。全部 149 个运输与依据身份前后相同，主结果、完整 PARTIAL、资源、环境、stdout / stderr 和 cleanup 原件均保留。

## 5. 完整容量与私有边界

实际原目录（含自己的 RUN receipt）为 3,469,032 B。外层真实 stdout 为 460 B、stderr 为 0 B；合计 **3,469,492 B**，低于原 32 MiB 总原件门。最大文件及最大 JSON 均为 1,021,090 B，分别满足 4 MiB 与 2 MiB 门。收取目录中的 public_review 是之后的逐字副本，单独说明，不把它混进原工作目录的冻结容量。

公开 18 件原输出、外层日志、源、身份清单和审阅材料。14 个新 SQLite fixture 及其副本完整留在私有原始目录，不进 Git；本发布不加载 SQLite 或 Tensor，不复制媒体、权重或 provider 凭证。即使夹具为合成值，仍维持原私有白名单。

ROOT 曾有一次只读校验失败：审阅脚本未按原实现将已 ACK 的 outbox payload NULL 计作 0 retained bytes。原科学源码已正确处理；ROOT 更正审阅逻辑后核验通过。该先前失败的 job、原因与最终门保留，不写成科学失败或科学重试。

## 6. 源码、历史和复现身份

`frozen_source_v2/` 完整保存 46 个已冻结文件（23 个 active、23 个 V1 历史），另附 V2 freeze / locations / candidate。V1 有两个静态缺陷：错误拒绝原两处 no_grad 包装，以及 owner-only 初态检查未封闭额外 metadata。V1 未执行。V2 的完整差分与新增来源拒绝、完整初态字段门原字节保留；不把 V2 新增 15 例称为补跑。

`transport/` 保存原 driver、child、监督器、builder、route、RUN、preflight 与 invocation；`actual/` 保存公开原件与收取代码；`reviews/` 保存三个 ROOT 门及对应只读回读。`BASIS_REFERENCE_MAP_V1.json` 给出 91 项旧依据的原身份与已发表相同 Git blob 的位置：89 项既有源码 / 依据和 2 项 installed Torch 来源。旧依据不在本提交再次覆盖，原 B01 和后续主仓改动不回退。

这里的实际资格只针对冻结集合和固定 installed 来源。它不声称当前主仓未来任意依赖组合或任意 Torch 版本均已通过。发布清单逐项列原路径、字节、SHA256、Git blob 和小提交组；所有 Markdown / Python / patch 与显式手写 JSON 按完整行数计，`REVISION_V2.patch` 单独一组 499 行。
