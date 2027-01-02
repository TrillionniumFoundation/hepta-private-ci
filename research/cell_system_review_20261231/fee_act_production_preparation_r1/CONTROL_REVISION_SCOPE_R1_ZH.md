# ACT 生产控制 R1 与独立准备任务

本版本用于准备实际可复核的格式、修复和构建产物。它保持原 79,438 B ACT Core、数学输入与正式资格的 8,633 条回归行、40 次 typed ACT 和 3 次真实 forecast 合同。原控制 R0 未执行；旧 hosted-direct 数值资格不被升级为生产 B3 或 typed 资格。正式 qualification R1 仍保持 UNBOUND，必须等本准备任务产出的实际源码经主审另行冻结。

本交付的 preparation-only 入口绑定生产 f9357e12607725ac29e957b7dc683a20b9009025、完整 tree 5ed8d3e28c275e4c5eafe3f0d786552c7adccc37，以及触发父提交 0294711298298ee0b8916fffa9efc39633e600d2。仅主审审定后对精确路径作一次 CAS push，原 attempt 1 才可执行；任何未绑定、错误父像、错误路径集合或重新运行均拒绝。源码构造时没有启动该任务。

## A：准备与资格分别绑定

原资格 worker 要求 fix/fmt/Bazel 不得改变候选，而候选尚无实际格式产物。因此新增独立 preparation-only 模式，复用已有 held-original 控制，不把正式 UNBOUND 控制当成准备入口。

九阶段依次为：完整初次 B3；限定两个 crate 的 just fix；全仓 just fmt；全仓 just bazel-lock-update；just fmt --check；just bazel-lock-check；完整最终 B3；限定两个 crate 的 just clippy；独立保存件 reader。初次 B3 提供 fix 所需链接产品；最终 B3 绑定实际准备后的源码。两次是不同预定阶段，各留完整命令、报告、B1/B2/B3 和所有产品，不能称为对失败的自动重试。

准备允许改变原 23 候选路径中的非 Core 文件、两个限定 harness，以及 Cargo.lock 与 MODULE.bazel.lock。每次 fix、fmt、锁更新后保存全源清单、改动原字节及 Git mode；保留初始完整 mutable 前像、最终 source proposal、harness 和完整 unified diff。Core 或其他未授权路径改变即拒绝。失败时只在原剩余预算内尝试保存实际部分源码，不重发命令。

若真实锁文件改变，最终 proposal 明确增加至 24 或 25 条，必须另立正式资格的 source-count 修订；不把原 23 条条件静默放宽。无新增 dependency 也不豁免冻结 AGENTS 所要求的 Bazel lock/check 门。准备不运行任何测试、ACT 或 forecast 应用；正式 4 Gaussian + 5 ACT 注册测试、5 纯 Rust 测试与完整数值调用仍未完成。

## B：完整树列表的有限输出

仅 source_base_tree / compiler_base_tree 两个精确 git ls-tree -r -z 调用允许各流 16 MiB，要求原七参数 argv、绝对源路径和固定 40 位提交。其余控制命令保持每流 4 MiB。两命令的 stdout/stderr 共四流，上限 64 MiB，均计入原 512 MiB evidence。

已有实际 f935 原清单为 58,207 文件、完整树输出 9,031,132 B；compact inventory 15,844,228 B 仍可放入 16 MiB JSON 门。该事实来自原件读取，并非本次重新运行仓库遍历。最终 source guard 同时检查 Git executable mode 与完整字节。

## C：完成保管必须有真实闭包

collector 只有在原完成 receipt 存在，且整个 ZIP 的 SHA、CRC、唯一成员集合、每个 payload、当前 native 产品和完整计数全部相符时，才省略 partial capture。COMPLETE_FORMAL_NATIVE.zip 的路径存在本身不代表完成。

未闭合的原 ZIP 不覆盖、不删除；partial 分支使用独立文件名，并受同一原墙钟、原始数据、ZIP 和 evidence 上限。保管失败或最后 source guard 失败仍是失败，不能仅靠 CLOSED 标记判成功。

## D：下载后 reader 的墙钟

下载后 reader 恢复 SIGALRM / SIGXCPU 默认动作、解除屏蔽并读取实际 mask；结果写入、fsync 后再次核对 180 秒门。原 90/95 秒 CPU、2 GiB 地址空间与原 artifact 规则保持。

## E：原失败终态只准用于清理

采用共享已冻结 helper 805779ef241f6c5ed6813c327c27970ec53c8e81 的 original_failed_terminal、identity 和 stop_original 三个函数全文。仅 stop_original 传 cleanup_failed=True；默认成功谓词 AST 与原实现完全一致。

空 ControlGroup 仍须绑定原 Id、Description、InvocationID、原 ExecMainPID、已观察退出的原 pidfd，以及原 held-cgroup 目录为空或被原样删除的证明。运行中缺失、权限不可读、目录替换、新 invocation 或新进程均不接受。实际 failed/failed 的明确非零退出、信号、core dump、timeout/watchdog/OOM 只可进入清理路径，不能变成 qualification 成功。

stop 后若 systemd 保留 failed 状态，必须与 stop 前完整终态身份和结果一致，且原持有 cgroup 已空或删除。若变成 inactive，仍核原 invocation / 无替代实例和持有目录。保留一次 stop 的真实返回；不发送第二次 stop，也不停止 foreign 服务。

## F：两份 B3 的原始数据与 ZIP 分别限额

原 193 模块加 2 平台组件的完整保存件共 2,368 个 B3 产品，逐成员 SHA/CRC 读取后总原始大小 253,917,751 B。已排除旧 worker 的 478,051,136 B 和 fault SO 的 15,704 B，未把压缩 ZIP 尺寸当作原始产品大小。

两份同规模基线为 507,835,502 B，加准确派生清单 659,169 B，合计 508,494,671 B。旧 256 MiB raw+manifest 门确定不足。经主审批准，仅准备任务修订为：

- 两份产品及完整 manifest 的原始总额 ≤ 536,870,912 B（512 MiB）。
- 实际完整 ZIP ≤ 268,435,456 B（256 MiB），独立检查。
- 全部 evidence ≤ 536,870,912 B（512 MiB）。
- initial/current 两份 native 工作树合计 ≤ 4,294,967,296 B（4 GiB）。
- 正式单 B3 qualification 的 raw+manifest 仍为 256 MiB。

写入与所有读取端分别核 raw_cap / archive_cap；只有实际 ZIP 大小满足才接受，不以预期压缩率代替检查。历史两份基线距新 raw 门余 28,376,241 B；新 194 模块加 2 平台组件的实际大小尚未观察，不能保证这段余量必够。

按最大 ZIP 256 MiB、四树流 64 MiB、六源清单 96 MiB、编译器清单 16 MiB扣除后，512 MiB evidence 尚有 80 MiB 给其他真实日志、源码差分、报告等。它们仍受实际总额守卫；这些数是独立上限，不是已预留空间。保留原初始 60 GiB / 剩余 8 GiB 磁盘门、worker 7185 秒 / systemd 7200 秒 / outer 7250 秒，以及各阶段从属上限。

## 实际父像与唯一源集合

canonical 095b02d7e6dd90dce74ed092c0882b721d0efab8 原本已有 Gaussian 两模块专用测试和 ACT 三模块测试。错误的 ec90a700…24 行/23 unique 稿保留为未执行拒绝，不参与本次构造。

主审已对全部 15 个真实 f935 父像和 8 个真实不存在的新路径核验并执行一次 git merge-file，原退出 0、stderr 为空。新 SOURCE_OVERLAY 为 698,297 B / SHA256 9b9e966af47af8bac9ed7a1c947552db1159af81fed3ef8b7aefb6f2d9e14a02，Git b8c52f81566628334e097d14663595c301f5981d。仅 lib.rs 保留已资格化 failure49 的 7 条模块/导出行，其他 22 候选逐字不变。运行前再核 canonical 全文、15 历史全文父像、真实父像和每条 reviewed merge 记录；不能只更换 base SHA。

未晋升的 source-pair/prior 不被默认为生产依赖。将来生产合并仍须以届时真实父像机械保留并发变化。

## 控制复用与机械检查的准确范围

原三个监督来源共有 33 个函数逐字保持：custody 14、retained-service 10、held-command 9。3 个既存函数经过修订：run_control 的两树列表 cap、identity 的明确 cleanup-only 扩展、stop_original 的同原失败终态清理。original_failed_terminal 为单列新增 helper。原数值 worker、read_saved、panel codec、两 Rust harness 与阶段入口保持原字节。

A–D 的一次普通文件/显式注入机械检查实际退出 0，共 94 检查；此前测试器的 256 MiB 地址空间与一次 256 MiB read 请求冲突导致 39 检查后 MemoryError，原件保留，后续仅将该小 fixture 的 archive cap 固定为 1 MiB，生产控制未变。

E/F 的独立一次机械检查实际退出 0，共 93 检查。它读取真实失败服务的原属性字符串，但原 pidfd/cgroup 观察明确注入；包含原身份替换拒绝、默认成功/cleanup 失败分离、一次 stop、终态变更拒绝和独立 raw/archive 边界。它不是实际 systemd、cgroup、pidfd 或 512 MiB 负载资格。首版测试器在 6 个静态检查后因函数片段末尾 LF 计数不一致退出 1；只修测试器的 LF 提取，所有控制原字节保持，失败和新原结果分别保存。

两组检查均无官方编译器调用、应用 native、模型、采样、拟合或 owner 操作。原 2,368 产品的容量读取另记一次只读工作、0 构建。所有首失败和原工具终态留私密原件；公共摘要不会冒称这些机械检查已证明实际清理或正式产品资格。
