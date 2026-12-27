# main 7719608 → beab161：T8 Colab 预执行增量独立审阅

## 结论

本次固定增量的 16 个变更正文全部取得并核实 Git blob 与 SHA256，全文阅读新增协议、CLI 原回执及外层执行源码；对长 base64 字面量另作无执行解包，核对全部 24 个封装成员。584 项独立保存元数据检查通过。没有导入或运行候选、保存 checker、Rust、模型、H、CI 或云作业，没有更新 Git ref/index。

这批提交带来一条真实、正面的 **Colab CPU readiness** 观测，以及一次失败的 plan 参数解析和随后取得的实际 help。它没有交付 T8 云端复现的成功 plan、allocation、runtime、run、collect 或 release 回执。源码/协议预冻结已成立；资源资格观测不能提升成已分配或已完成第二次科学运行。

两提交分别为 `e54fa2ec00e1fa05414bf454603a54627334dcd7` 与 `beab161a409ec0c621d016065c632a7af905cae3`，线性承接 `7719608ac61ad748381e56485fe8544000b9e02e`；头 tree 为 `68451fcd6a311fed474b059566fb7e74953cff9e`。原 compare 完整列出 16 项，低于 300 项上限。全部路径在 `research/cell_system_review_20261227`：14 新增、2 修改，没有生产 Rust、B2、N7 或 HIA 数值源码变化。

## 实际 readiness 与仍缺的执行证据

`preexecution/READINESS.stdout` 是 2,330 B 的原 CRLF 文本，SHA256 `fc5b5cab1ba9b6e08092038d5565038388a5058a9d88b96d014a6b62cf8625e9`，与 `READINESS_RECEIPT.json` 内完整 hex、text、offset、字节数和 chunk SHA 一致。对应 PTY exit 0，输出完整、无捕获错误。

原件记录的观测结束时间为 **2026-12-27T15:29:51.260759+00:00**。qiqian 的 Colab 行含 authenticated、ready、profile_binding_ready 均为 true，active_runtime_count=0，allocation_blockers 为空；资源是 **cpu**，资格证据为 `public_runtime_specs_eligible_true`。固定账户身份 SHA 与复现协议一致。另两 Colab 账户也返回 CPU ready；三个 Kaggle 行都是 HTTP_ERROR/未认证/ready=false。原件还明确 automatic_account_rotation=false、quota_is_allocation_guarantee=false。

因此它比单纯的文档计划多了一次真实只读资格观测，但只支持该观测时刻的 CPU 可申请性。它不证明 T4/GPU 可用，不证明既有 UNKNOWN 请求已核销，也不是当前时刻可用性的持续保证。本审阅没有新增账户、登录、探测或分配。

根代理随后另报 H 镜像恢复成功及 N7 源安装作业已启动；那些是本次 main 固定快照之后的独立实际记录。本包没有读取或验收它们，不将它们计入 T8 跨主机复现。

## CLI correction 的真实含义

`FIRST_PLAN_ARGUMENT_REJECTION.json` 保留 564 B 完整输出，exit 2。已安装 `bootstrap_fixed.py` 的 parser 将 `/home/qian-qi/.local/state/hepta-compute` 判为无效 command，发生在 plan dispatch 前。`CLI_ADDENDUM.json` 将它记为 definitive argument refusal，未造 plan/allocation；这是有原输出支撑的失败，不是 UNKNOWN launch。

随后 `PLAN_HELP_RECEIPT.json` 保存实际 `plan --help`，exit 0、2,710 B，完整 hex/text/SHA 相符。help 暴露 provider、account、cpu/T4、request-id、source、artifact、timeout，以及命名的 `public-ml-600s-work1g-art32m-v1` 等 profile；没有接受原来的全局 `--state-dir` 覆盖方式。addendum 的 help session/SHA 与原回执逐字一致。

修正后的参数仍使用逻辑 request ID `cell222d-t8-crosshost-colab-20261227-v1`、qiqian、Colab CPU、timeout 360 和原三个 artifact；换的是明确 parser 拒绝之后的本地 PTY 调用 key。它移除未被接受的 state-dir 参数，使用已安装 launcher 的固定状态和上述 public profile。原 `REPLICATION_PROTOCOL.json` 中 proposed router_state_dir 没有被静默重写；消费时应把 addendum 的实际 CLI 合同一起读取，不能重新沿用被拒参数。

修正后的 `plan_args` 是待执行请求，不是已成功 plan 的返回。命名 profile 出现在真实 help，只证明该 CLI 接口声明了此 profile；它不替代 profile 安装身份、实际 runtime 资源回执或后续 allocation 成功证据。

## 云脚本和原科学来源

`cloud_entry_t8.py` 为 80,211 B，SHA256 `f1dd0cdc6e52b378cfc48a4f85a95d9522ee07eb683f9df85dd7ca814be98966`。完整外层逻辑与锁定的原 `cloud_template.py.in` 按三个固定字面量替换后逐字相等；没有执行原 builder。嵌入 gzip 为 53,402 B，SHA `e18611c74c3fe5f034c379b7c1ff074b32f0932c50b0626cfbc9901fbe616f7d`。独立无执行展开确认 24 个成员：23 个锁定源/工件加 PAYLOAD_MANIFEST，全部大小/SHA 正确、路径安全且无重复。

22 项 SOURCE_LOCK 条目、SOURCE_LOCK 自身、原 PROTOCOL 与上一版 main 清单的同名身份逐项相同；原实际 T8 归档中的 `run_online_guard.py`、`PROTOCOL.json` 和 `SOURCE_LOCK.json` 也直接逐字相等。13,800 B 原 ELF 只核字节身份，不执行、不反汇编。24 个内嵌成员并不代表 24 个新算法，本片没有重做全部继承数值源码的语义证明。

执行链为固定源码校验/解包 → Python child 运行原 `run_online_guard.py` → 原源后验 → 保存外层结果与 child 两流 → 归档当前输出 → 保存含归档 SHA 的 finalization。已有输出路径会拒绝复用；child timeout 杀该 child 的进程组并保留失败。成功标志要求 child_started、exit 0、未超时、源未变且 RESULT 存在。它不是原科学内容独立复核的替代，复现协议仍要求逐项检查 72 fits、候选/接受轨迹、native journal、guard 证明与三臂成本。

固定范围保持 24 构造族、3 臂、72 fits，每 fit 最多 48 个候选，最大 3,456 候选、6,912 次 scalar native 调用。原 child CPU 240 s、wall 300 s、AS 1 GiB、单文件 32 MiB，router timeout 360 s；没有因为新主机放宽科学预算。原主实验的 2,680 次 native 只是 reference，不是对新执行的强制成功计数。训练全部保存后才生成 assessment 的原顺序不变。

外层 finalization 明确区分 child/launcher/归档/远端收集的时间边界；不能把嵌套时间相加，也不能把未来跨主机成本照抄主实验。只对同一构造目录的第二主机可重复性作检验，不增加独立任务族。原固定门更便宜的对照保留，不能因复制环境而删掉。

## V4/V5、owner 和发布边界

`admission_cleanup/v5/PUBLISH_RECEIPT.json` 新增的是原 V5 发布回执：固定 commit 7719608、nonforce/readback 成功的声明、new_rust_executions=0、production_source_modified=false。该增量没有 V4/V5 源修补或标准 Rust 门运行，所以不改变上一包对 owner/admission/ordinary-learning 的边界判断。原 JUnit 修补也不在这 16 个 main 变更中。

总 DELIVERY_MANIFEST 从 433 增至 447 条。独立比较核实：恰好增加 14 项；其余 432 项身份不变，旧 README 仅追加预执行章节并更新身份。447 是该研究交付清单条数，不是本片 447 个新正文审阅或实际执行数。全部 16 项的原字与逐文件语义覆盖另列 `SEMANTIC_COVERAGE.json`。

## 原件取得、限制和交接

13 个新增正文直接从根保存的完整 Git compare patch 按行提取并核 Git blob。READINESS 的 CRLF 不可经 diff 行重建冒充原字：初次 LF 投影 SHA 不符已保留，随后从固定 commit 的只读 API 取得精确 base64。README 与 DELIVERY_MANIFEST 同样用固定 commit API 完整读取，16 个最终正文全部与 compare 的 blob 相符。

一次本地 `git cat-file -t` 只读请求先无返回、后返回 commit；随后禁用 lazy-fetch 的 blob batch 报 missing，因此停止本地取 blob，保存该读取失败并改用正式只读 API。没有 fetch、checkout、ref 或 index 写命令。原比较工具输出、API 原输出、字节取得失败/更正均保留，不将初次投影失败算作原 Git 数据损坏。

`METADATA_REVIEW.json` 记录本次 584 个身份/关系检查；它没有调用被审源码中的任何函数。`EMBEDDED_PAYLOAD_REVIEW.json` 记录全部内嵌成员。此包没有实际云 T8 结果，也没有执行当前主仓候选或更新生产状态。根可据完整原 readiness 与 CLI 合同继续调度，新的实际调用必须用其自己的原始身份和终态证据。
