# 当前保存 H 的固定 50 个状态：实际 head 读回结果

唯一执行已完成，supervisor 和科学 child 均 exit 0，无超时。物理执行地点为当前 executor；不是 Colab 或 ROG 结果。原 14 输入 1,373,051 字节及原 BP4 参数、50 状态顺序、原标量运算源码保持不变。Colab/Kaggle 先前正常通道的具体阻塞及执行地点修订保留在 EXECUTION_VENUE_AMENDMENT.md；原 unknown 云任务未重试。

## 实际工作与观测

- 50 次四输出 row head、50 次原 sigmoid、100 条原 terminal 表达式完整完成。
- 300 个原保存 Q 字比较中 56 字不同；50 行中 46 行匹配既有请求 label。此处是固定支持子集读回，不是模型改进或全状态准确率。
- 50 行两条 terminal 表达式全部数值反对称，且本次实际保存字也全部 bitwise 反对称。
- 原 99 比较 / 98 支持状态身份核对完成，未重新筛选或计算 λ。
- 新 H / tanh / represent / Actor / DP / 反传 / solver / 标签 / 权重候选 / 证书回放均为 0。

科学 worker CPU 1.933381963 秒、wall 2.000441189 秒、最大 RSS 62,864 KiB。supervisor wall 2.951791795 秒；唯一 child 总 CPU 2.619056 秒。执行前后的实际 profile 完全相同：NumPy 2.3.5、OpenBLAS 0.3.30、SkylakeX、实际 1 线程、Linux x86_64 little-endian、FE_TONEAREST。单 CPU affinity、nice 15 和原 45/46 CPU / 60 wall / 1 GiB / 4 MiB / NOFILE 64 限制均通过真实读回。

完整原字、50 状态映射、逐调用 journal、原输入和运行封套保存在私有 Library 归档中。仓库目录保留源码、协议、修订、有限结果、profile 与完整原件 manifest。没有覆盖旧 LP H，没有宣称历史平台等价或全候选浮点误差前提成立，也没有 NDU 全域验证或部署资格。

后续可在独立冻结协议中，利用原 99 λ、当前保存 H 和本次实际 terminal 做精确条件性分离裕量 / 误差预算回放；这不在本次 50-head 执行内。
