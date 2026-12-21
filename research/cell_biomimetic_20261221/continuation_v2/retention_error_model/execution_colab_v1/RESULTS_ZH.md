# 门控误差与长期记忆：实际 Colab 精确核验

本轮条件误差与成本推导已通过一次真实 Colab 执行。完整前提、闭式和证明见 [RETENTION_ERROR_ZH.md](../RETENTION_ERROR_ZH.md)，所有原始执行字节保存在本目录归档。

## 1. 实际结果

| 检查 | 结果 |
|---|---:|
| 40 个参数/期限案例内完整动作与 ±1 payload 路径 | 24880 |
| 独立三状态矩阵与闭式比较 | 2056 |
| RESET 非单调反例及其独立矩阵终点 | 1 个反例、2 个参数点 |
| 无效参数拒绝 | 9 |
| 完整 trace 行 | 2097 |
| 算法内 wall / process CPU | 1179805409 / 1171751080 ns |
| 新拟合 / RNG / HIA native 调用 | 0 / 0 / 0 |

事件枚举逐动作维护槽、cue 身份和数值，并允许不同 cue 数值偶然相同。它不调用闭式函数生成答案。矩阵方法独立递推 C/E/W 概率，并从动作前的空概率累计调用成本。有限检查不代替证明，也不是 24,880 个真实用户任务。

## 2. 对 MEM 和 CTRL 的实质结论

初始正确 cue 已写入两个槽，后面 T 个真实事件全部要求 HOLD。门控相互独立，误 WRITE 概率 q、误 RESET 概率 r；门控与独立零均值 payload 独立。在这些条件下，first 的原 cue 保留概率是 (1−r)^T，latest 是 (1−q−r)^T。为了期限增长时保持相同保留概率，破坏性事件率大致需按 1/T 降低。

![原 trace 的条件模型曲线](retention_error_curves.png)

三列分别隔离误写、误清除及二者共同存在。曲线来自保存的精确有理数，不是拟合曲线、置信带或学习门控实验。只有误写时，first 在这个保持任务中不丢原 cue；清除会影响两个槽。这不能外推到必须跟踪新的真实写入的任务。

图源、771 行显示 CSV、PNG/SVG/PDF 和校验一并发布。首次图版的坐标标签重叠，最终版仅缩短三处标签；两版 CSV 字节相同，原科学输入未变，见 RENDER_LAYOUT_REPAIR.json。

固定 q=1/4、T=64，将 r 从 1/16 增加到 1/2，原 trace 给出：

| 量 | r=1/16 | r=1/2 |
|---|---:|---:|
| first MSE / payload 方差 | 1.7678492073 | 1.3333333333 |
| first 原 cue 身份保留概率 | 0.01607539635 | 5.421010862e-20 |
| 期望 native 调用数 | 48.04000000 | 111.44444444 |
| 期望逻辑 work | 162.08000000 | 288.88888889 |

更多清除把错误 payload 变为空槽，所以 MSE 可能下降，但原 cue 保留更差、动作成本更高。CTRL 应同时衡量保留、误清除、任务误差和总成本。MSE 对 r 非全局单调，不能简单把 r 的统计上界代入并称为保守误差界。

调用数是条件模型期望，包含初始写入3次与最终读出2次，不是本轮新的 HIA 实测。跨事件共享干扰、门控读取 payload/history、真实事件标签改变或学习参数不确定性都需另行分析。共享干扰下应先求条件结果再积分，不能对总体平均 q/r 套非线性闭式。学习门控实验保持独立协议。

## 3. 同一原任务从短暂 unknown 恢复

原 cloud job：6201dd0e-3a4a-428d-adf0-1506802465ba。最终 succeeded / exit 0，submit_attempts=1，cloud process group 已停止。source commit 为 530760a86414b1cd28c7e1b0d389270d46cf6b21，runner commit 为 dd121683b4d211d056e6eb012769a785c4396476，均早于 dispatch。

首次 run 返回 unknown / FileNotFoundError，其观测时间早于实际云端 started_at。随后仅用官方 inventory 和同一 job 的 status 就读回终态与原件；没有换 key、重新派发、补造日志或改 ledger。原 run.stdout 保留未知观测，CLOUD_JOB_COMPLETION.json 保留成功终态。

ARTIFACT_VERIFICATION.json 中沿用的 original_old_job_status 字段指更早的另一 coupling-theory job 8f779c7a-b378-450c-8d18-8b4f639b2b94；FIELD_SCOPE_NOTE.json 明确其归属。它不表示本次 retention job 仍未知，也没有用本次成功改写那个旧任务。

## 4. 原件与重建

原 archive 为543,536 B，SHA256：

~~~text
b13967fa51f6de18a8cb0ea14b39a5c23db7745de86b1328f9069f116425b135
~~~

10 个成员均验证 size/SHA，6 份冻结源与审阅和发布字节匹配。原 TRACE.json.gz SHA256：

~~~text
643cf09b91d42828034dfab56b1e4f81c51eb8ad0aa0ae5950dc74c4e4c39590
~~~

两片原 archive 的顺序、长度和逐片 identity 在 ARCHIVE_INDEX.json。连接后先核对整体 SHA，再解出 retention_evidence/TRACE.json.gz。有理数分子分母保存为十进制字符串，不经浮点重写。完整源、trace、RESULT、cloud 回执与成员清单都在归档中。

本切片闭合条件误差/成本公式与精确参考实现资格；学习门控、普通任务采用、七族可塑模块比较和 RSI 改进器仍分别验证。
