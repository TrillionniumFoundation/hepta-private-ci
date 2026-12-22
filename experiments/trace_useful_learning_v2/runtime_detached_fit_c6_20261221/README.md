# 同一实际 owner 的 detached readout 拟合

C6 实现固定 g1、实际 g2、候选 g3 的 prepare → owned compute → revalidated complete。数值 worker 已进入时，同一 registered owner 可以继续 readout；完成后的候选沿已有 C4/C5 发布、冷载、签名选择和实际采用。

- [完整实现与功能结果](package/C6_DETACHED_FIT_REPORT_20261221_ZH.md)
- [封包入口](package/README.md)
- [最终八份源码身份](package/final-source-v1/FREEZE.json)
- [生产接口补丁](package/final-source-v1/stage1-production.patch)与[测试补丁](package/final-source-v1/stage2-tests.patch)
- [root 独立审阅](root/C6_ROOT_REVIEW_20261221_ZH.md)与[实际核对结果](root/ROOT_C6_FINAL_CHECK.json)
- [作者最终交付回执](root/FINAL_DELIVERY_RECEIPT_V1.json)

真实资格为 V1 84 PASS / 1 FAIL 与修正 fixture 后的 V2 定向 1 PASS；两阶段最后通过覆盖 85 个不同用例。首轮原生 JUnit 已被覆盖，原失败、完整日志及明确标记的派生清单全部保留。scoped fix/fmt exit 0；root 核对五个完整树、13,632 实际源码路径、130 个归档普通文件并实际重放机械格式化与补丁应用。这个有限实现不提供 g4、跨进程总配额或训练吞吐增益结论。
