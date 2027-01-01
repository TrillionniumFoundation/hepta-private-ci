# R1：完整与部分原始归档的真实区分

原 V1 树 `2c8417a78f004c4768957e05cf55726a98d6a368` 的 23 文件及 freeze `f3f50fe42e27719a3799e225ecd2671e1aa3aa1349d69aa1b34de27b6218d51e` 原样保留。该版本没有进行分词、模型、科学或资格执行。

独立静态审阅发现：最终 hash inventory 遇到超限、非许可文件或目录时会退出；此前收集的 records 子集仍可能被封存。原 manifest 固定宣称 `all_observed_outputs_retained_including_gate_failures=true`，因此可能把部分归档误称完整。

唯一 Python 修改在 `retention64_outer.py`：入口及每次最终 hash scan 开始时 `inventory_complete=false`；只有完整遍历结束且每个记录具有成功的 SHA 身份后才置 true。归档 manifest 直接使用该标志，并记录造成不完整的 inventory/hash 错误 stage 与 type。父进程成功条件也要求此标志。完整的负科学结果仍是 completed，保留全部原始数组；不完整归档只保留实际可收集的子集，不增加重试、不删除失败。

若某文件 hash 不可得，原有的全部身份门仍可能拒绝封存；本补丁不承诺操作系统故障后总能收齐所有原件。若 ZIP 写入本身失败，则 archive_work.completed 不会置 1。不得仅凭部分文件存在宣称全原始结果已保存。

三份数据、64 条文本、筛选规则、候选、旧 8 份依赖、driver/token/metrics/inputs、128 次调用及资源与验收门完全不变。新增本文及说明字段只解释失败留存，源 freeze 重新完整绑定。

历史 fixture 中 overlap_policy.check_scope 文字写有 152，但 fixture 原字节不改；实际排除输入及循环是两份固定来源的 240 条记录，逐条来源元数据已由独立静态审阅核对。不得把该旧文字当作实际循环上限。

RETENTION64_RESULTS.io 是生成结果快照时的已记录 I/O，不包含该结果自己的最后写入、flush/fsync 及 stdout。外层 wait4 全子进程成本包括它们；外层和 transport 的最终结果写入也按各自明确的快照截止说明，不冒充已测完发布后的全父成本。

本包仅 source-only。V1 曾完成的标准库源码 ZIP 字节封装不是科学执行，也不是 R1 的资格；新封装将另列元数据成本。没有导入科学模块、读取模型/原数组、重新求解或 tokenization。
