# 快速反演：独立静审与失败留证回归

本目录只记录独立源码审阅、输入准入和合成故障测试。**这里没有运行真实金融观察、HIA 原生函数或快速反演科学面板。** 原始协议和数学保证在父目录；真实科学结果由独立运行另行发布。

## 审阅对象与结论

初审固定源为 `159b88bd54503181d5640b0de5bbf794928bc53e`，修订源为 `4174ad8c08018d41f873abb4448fe2b29d6d7a56`。修订模型 SHA256 为 `d841fbc86237813f3855f8aedd9a8e2c119478bee1a493e37d09a20fcb78cee1`，资格驱动器为 `5218d7d82afe72c59ebfb42bc1250fe627d7ef99423d0584c6c710e74bfc4a7e`。全部固定依赖在测试前后保持相同字节。

静审确认：快速两步提议使用 binary64 的参数、矩阵和观察值，但其误差不会被冒充为严格误差界。目标存在性门仍来自原来的全盒收缩证明；终点再次将实际候选按其精确 binary64 数值转成十进制输入，用原目标和严格点值区间计算 \(r/(1-q)\)。只有这个终端界允许通过。HIA 只替代 CDF 值通路，log-CDF 仍使用宿主 log；无参数切向量、无隐蔽宿主 CDF 回退。

初审发现并要求修正两项：一是整个模式完成前没有把结果挂入总报告，中途异常可能丢失当前模式的已完成行和调用日志；二是偏置输入直接转 float 可能静默丢弃 NumPy 复数虚部。4174ad8 将模式、目标和负控记录提前挂入，增加尝试状态日志，并在初始化原生服务之前执行原严格输入合同。详见 [STATIC_REVIEW.json](STATIC_REVIEW.json)。

## 必要的故障注入

使用真实冻结 `qualify.main`、`HybridInverse`、`StrictOracle` 和 FastObserver 的失败包装。仅替换严格点观察、严格求解器以及快速观察器的数值内容；其中快速观察使用合成返回值。它们不是原金融模型，内部出现的 accepted/converged 是替身驱动记录，不能拿来证明金融资格通过。

| 场景 | 已完成记录 | 失败状态与候选 | 尝试与完成账目 |
| --- | --- | --- | --- |
| 第二个模式的第二目标在严格终端查询失败 | 第一模式 7 行及第二模式首行均保留 | 活跃目标、两步候选 trace、实际失败请求坐标均保留 | strict 9 次尝试/8 次完成；fast 3/3 |
| 负控已被严格门拒绝后，额外终点诊断失败 | 三个模式共 21 行均保留 | 原 rejected candidate、applied=false、原坐标均保留 | strict 20/20；fast 15 次尝试/14 次完成 |
| 真实 FastObserver 在金融构造入口前被替身抛错 | 没有成功观察 | failed 尝试日志保留 | 1 次尝试/0 次完成，CDF 与 log-CDF 调用均为 0 |

两个驱动场景各 9 项检查通过。另有 6 个非法偏置变体：complex64、complex128、零维复数组、bool、非有限值和形状错误；均在原生初始化之前拒绝，没有警告或查询。float32、float64 和整数向量继续接受。

最终回归执行 ID 为 `1577f39f-e817-4d13-826f-ea1116d8d55a`，5 个汇总门全部通过；脚本 SHA256 为 `a2f73bd3ec714518a9850dc4225d9568ebd91bc174a523f39f381aeb269fabf5`。实际环境为 Python 3.12.16、NumPy 2.3.5、mpmath 1.3.0。结果见 [FAILURE_INJECTION_REVIEW.json](FAILURE_INJECTION_REVIEW.json)，可复跑脚本为 [failure_review.py](../failure_review.py)。

## 首轮测试断言修正的保留

首轮回归 `7a169485-83f5-45d1-ab33-3e19364b38ab` 的一个测试断言错误地假设第二目标的候选为零。真实 HybridInverse 会复用第一个目标的快速中心，所以这个断言不成立。实际候选及日志当时已经保留。

修正后的断言要求“保存的最后候选等于实际失败终端请求坐标，并且仍在盒内”，直接检验原本要验证的留证合同。只修改了独立测试脚本，没有修改生产模型、资格源、预算或科学接受门。首轮失败结果、两版脚本和两轮各场景原始输出均在 [FAILURE_REVIEW_ARTIFACTS.zip](FAILURE_REVIEW_ARTIFACTS.zip)，其逐文件身份见 [ARTIFACTS.json](ARTIFACTS.json)。没有把第二轮结果冒称首轮通过。

## 复跑与边界

~~~bash
python3 -B tools/hcsn/feature_fast_inverse_20261230_r2/failure_review.py \
  --source-root /path/to/repository \
  --output-dir /new/output/directory
~~~

输出目录必须尚不存在。脚本依照冻结 FROZEN_INPUTS 检查源和依赖，但不调用被替换的金融观察或原生函数。

这些测试验证 Python 异常路径的留证，不能保证进程被强杀、native 崩溃或文件系统丢失时仍能写出最终 JSON。外部进程记录仍然必要。静审和故障回归不提供速度、真实正目标成功率或模型精度结论。无保护快速残差只是诊断量；它与严格参数距离界相差 \(1/(1-q)\) 的归一化，不能混用。
