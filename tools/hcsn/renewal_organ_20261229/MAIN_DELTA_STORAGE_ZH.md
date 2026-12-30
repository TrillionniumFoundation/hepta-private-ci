# 主线增量核对与基座存储边界

91a97a6da6c117432035baf10b6a0a8ffdcd7e55 至 d055b89b582a6d303f315ab3dfe557a8c530f313 的 18 条提交。[净新增](main_delta_storage.json) 98 个路径，83 个不同 Git 对象共 3842754 字节。逐个核验对象并解码，解析 36 个 Python 语法树、48 个 JSON，保留 6 项日志、6 份正文及 2 份补丁。复查命令为 `python3 -I -B main_delta_storage.py "$REPO"`。主线差分按提交区间与[上一批](MAIN_DELTA_FINITE_ZH.md)相接，不计入早期历史对象的覆盖进度。

[实际报告](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d055b89b582a6d303f315ab3dfe557a8c530f313/research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_copy_retained_storage_v1)冻结了 Copy15 的有限类型树、F32 往返与所有者账本。210 项由 166 正例、44 预期拒绝构成，含三份真实 JointOwner 夹具与六次真实 Torch 往返。V1 的 195 项没有执行。作者原始记录与后续只读审阅分开，不能将不同快照上的运行计数相加。没有本次端到端重跑声明。

可借鉴的是分化前固定格式和来源、逐前缀记录实时内存上界、跨所有者传递时逐字节回读。这里只给专用存储格式提供资格。原 producer guard、decoder execution 和五计划剪枝选择器仍未取得资格。不能从 F32 位往返推断神经前向一致、编辑通过验收或跨任务递归提升。
