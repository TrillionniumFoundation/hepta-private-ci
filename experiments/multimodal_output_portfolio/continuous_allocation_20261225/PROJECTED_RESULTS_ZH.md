# 连续份额投影训练：首次资格结果

源码先以 `3a04ace24b5454bb671b511b638f5969fd0c62ab` 发布，然后于 2026-12-25 11:18:48 UTC 启动唯一首次资格。结果通过，脚本内部 wall 3.814962645 秒，外层进程 wall 4.060232573 秒。只使用原三行合成输入；没有读取或运行 benchmark 样本。

## 实际验证

五个固定物理份额 AA、AB、BA、BB、half 分别检查全部十个参数块，每块用两个中央差分步长，共 100 项。最大 scaled error 为 **4.373941963828343e−12**，分母为 `max(1, abs(analytic), abs(numeric))`。五个独立固定执行与原 forced-shares 前向逐项一致，最大 logit 差为 0；它们实际没有调用 allocator，收费为 35，而 feedback 收费为 37。

实际执行四次合成参数更新，并独立执行两次、保存 NPZ、读取、再执行两次。最终数组的 dtype、shape 和 bytes 完全相同，完整 proposal history 的规范 JSON 相同。固定初态 bias 保持不变，损失从 −0.4867231049967819 到 −0.5044522266483403。这里的变化是合成输入上的连续目标变化，不能当作真实数据训练收益。

高曲率二次例在第 12 个 proposal 接受，前 11 个拒绝保留。边界零位移、非有限 merit、耗尽后保持原参数、非法 mask/gradient、非零位移平方下溢、损坏 history 末次摘要均走了各自预定分支。零可表示位移和回溯耗尽没有被标为驻点或全局最优。

候选管线实际写入并读取 **111 张 PNG**，覆盖 37 个合成候选及固定排序规则。该检查验证序列化与选择管线；没有候选性能排名结论。

## 原件与下一步

完整原件 `continuous_projected_qualification_20261225.original.zip` 为 119102 字节，33 个 payload 加一份清单；SHA256 为 `d9688d18e69a5351221543f22948835c1acd5e928544baf45bcc212ed2ca6c94`。每个 ZIP entry 都和源文件逐字核对。资格 JSON SHA256 为 `c2c4cd8bbd7767ede1ab11a67ca63d497b299c793d7e979a469e3b266fd7d8e0`。原件及 Library 保存收据在 `results/projected_qualification_v1`；审查原始发现和修复复核在 `results/projected_review_v1`。

这使已冻结的两 seed、六训练臂、最多 240 次接受更新的真实研究具备执行资格。源 direct 的既有 240 次更新、所有新梯度/提案 forward、拒绝开销、每个停止状态、37 个 validation 候选都必须完整保留。当前文件不报告尚未执行的真实研究结果，也不提前读取 confirmation。
