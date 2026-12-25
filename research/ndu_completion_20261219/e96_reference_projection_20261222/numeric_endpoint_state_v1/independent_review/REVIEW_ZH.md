# Robust word 端点状态与 baseline cache：限定独立静态审阅

## 结论与范围

限定范围未发现确定阻断。候选位于 `/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_endpoint_state_review_v1`。14 件共 105,057 字节，完整初读与末读的内容、长度及 SHA256 相同。SOURCE_MANIFEST.json 为 1,730 字节，SHA256 `60685431e952c2c934cb394545f72a0353d81ad45e81a2306e489edf5e14409c`。

本审阅只读源码、核对字节和手工检查控制路径。没有运行 Python、AST、有限例、状态机、字值形成、模型、NPZ、LP、exp/log、H 作业或 Git。10 个有限状态例仍是计划。实际 word H 终态、完整保存字值来源与最终端点装配不在本包；本结论不能代替这些准入门。

## 搜索及原五门

e96_search 保留三个固定 seed、每 seed 八槽及 k-major/seed-ascending 顺序。每槽只允许 qualified、rejected、bounds_unresolved 三种参考状态；qualified 必须为严格 bool，并且只对应第一种。2048 行检查声明存在，但该声明不能替代外部来源验证。

仅 qualified 进入 reserved/running。另两类直接保存，不启动模型，也不记作真实 q+ 端点失败。首个实际五门通过后，后继同 seed 槽为 not_run_after_first_accept，并保留其原参考状态。技术失败锁存首错、阻止 resume，未完整收尾的选择仍是 provisional。

complete 继续要求参数恢复与证据关闭，并调用原 decision 验证器；cheap 拒绝的 CE/Armijo 为 None，不能成为接受。最终未接受状态区分：全部参考拒绝、含参考未决、实际已试端点全部拒绝。它们均不证明连续或离散问题不可行。

## 实际启动集合与缓存

BaselineReuse.begin 在原 trial 开始时记录 started。唯一 origin 仍须满足 512 行、16 卷、参数与 observer 恢复、梯度状态干净、证据关闭，再核全部 34 件来源才 ready。科学拒绝可以形成完整 origin；异常或尾部恢复失败不行。

finish 要求 origins.keys、started 与 closed_trials 的 seed 集合相等，且位于原三个 seed 内。只回读实际 started 的来源，无 recomputation fallback。全部三模型及 21 roles、原输入和固定模式/RNG 身份仍按原 admission 加载核对；零 forward 不等于零总成本。

缓存消费前预约、完整卷字节、semantic-state 比较和主错/cleanup 分离未改。命中继续逐行绑定原 physical bits、来源语义和候选前状态，没有以均值替代来源，也没有改变 fresh-pair CE 计算图。

## 父端独立重建与计量

e96_saved_control 从固定表按完整 24 槽重建 trial 顺序、首过选择、非执行状态、持久 reservation 和事件；保存 SEARCH_RESULT、子结果及完整 SEARCH_EVENTS 必须相等。

baseline_saved 从真实 trials 独立取得 started，核子 cache 的 started 与 origins，再逐 origin/hit 对照原行和数组。令 n 为完整 trial 数、o 为实际启动 seed 数，父端要求 origin_rows=512o、hit_rows=512(n−o)，并与子 Work、来源 IO 和引用节点独立重折叠。未启动 seed 不能伪造 origin；固定三 origin 公式已移除。

原每 trial 的数组、整数 law/payload、路径 MAC、两块参数角色/复制与五门继续逐项核查。本包没有修改这些数值门。

## 零试验及失败边界

沿已读源码手核 n=o=0：搜索走完 24 槽；缓存保留两次 SOURCE_FREEZE 完整读取；父端 origin/hit、NPZ、参数复制、forward、CE 为零；SEARCH_EVENTS 仍有 admission 事件。父数组 checker 仍创建、关闭并回读空 gzip，不跳过收尾身份。

SavedWork 三个 phase 的全字段以零返回；staged_work 的动态 o 公式与零 reservation 相容。缓存父核的 max 文件字节仍有两次 source 事件，不会对空列表求 max。已独审 e96_saved_roles.finish 对空 trials 要求零记录和零复制。额外完整读取的 e96_work.py 仅扩展 report 的上游 9216 reverse 与两参数块字段，reserve/check 原样继承 staged_work。

begin 后、launch 前或 trial 中的失败仍是 incomplete；active、failure、cleanup 条件阻止伪完成。原 close_checks 保留主异常并单列 cleanup，未被修改。这些是源码路径结论，不是实际零试验或失败注入结果。

## 字节差异与证据边界

七个 parent/candidate 文件的 18 个 hunk 已用完整父字节精确重构：+66/−32；所有输出与候选全文相等。四组声明与实际行数一致：486、410、465、274，每组小于 500。

本轮补读 staged_work、saved_hard_mac_arrays、saved_work、e96_saved_rows 四个完整依赖，以及 e96_work 包装器；role 零试验收尾沿用前一份完整核心审阅。未把未来 e96_endpoint_inputs、完整 owner 或最终 assembly 计为已审通过。

原最多 24 trial、512 contexts、资源上限与上游 reverse 账本不变。本包随实际 n/o 减少费用，不扩容量。实际 word 来源准入仍须绑定真实 H、每份 form/verify 与所有固定原字值，不能用搜索保存的 bool 声明替代。

## 关键身份

| 文件 | 字节 | SHA256 |
|---|---:|---|
| e96_search.py | 6426 | 05ac890ec9cdda04f75b7f9849c8c7d4bf863a756033360c719b066af9a6b1cc |
| e96_saved_control.py | 8580 | 73e7c86a3564a2c57d3390b68de31043ceb39315619c422f56bfe68f9d78a6b6 |
| e96_saved_registry.py | 5273 | 9b746bd6a73f236791a8330536689166486a9bfd4a43359ce7ef01bcd079f055 |
| baseline_reuse.py | 14125 | 8d5a20d8dca18f260c9a7af7c61b557b3e89a8dde20cc20bd5eaa29a64e5e617 |
| baseline_saved.py | 16085 | 60234d7a02f9db59e3208cc9857900509f46714c2b2f128bc8850a77f3fb55e6 |
| PARENT_TO_STARTED.patch | 18211 | 4b0b25d33ad9ebdc631ad1d03c59a1be94446849fe5f43650707fe791f97c038 |
| 原 e96_work.py | 625 | 990cc8b81e768a7186507f481f6e8cfa8e280a801f7eb022c5ecf0aa9c5cf612 |

其余完整原件、父来源、依赖与重构记录见 READ_IDENTITIES.json。结论限定于上述已读源码，不代表新端点收益、硬件可用性、真实鲁棒门或整体任务成功。
