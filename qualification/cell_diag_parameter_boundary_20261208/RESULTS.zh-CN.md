# 跨参数版本的导数状态：单次 Colab 结果

## 结论及其范围

三个冻结案例全部完成并通过。一般不能在 encoder 更新后直接续用旧 eligibility，并把它称为新固定参数对完整历史的梯度。我们实现并区分了三种研究接口：完整历史重放、保留历史状态并显式 stop-gradient、实际 encoder 字节不变时的 readout-only 重绑定。

这是一项真实算子与生命周期正确性研究。只有两次原 Model.fit_step，独立任务 N=0；没有独立持续任务收益、EVAL、采用或 RSI 证据。旧 #8211/#8217 原件没有改写。

## 冻结与执行

- PLAN SHA256：`67252bdf742c194c12039b0dd3dabfbff8ae33ddedaa902a304c365b02619e7d`。
- 实际 Model SHA256：`bbf3ead13ed5eb96cafa64be1a71bf253881ab4497d7133417f5fc4bb4b33a2b`；这是上游 norm 修复经验证的 as-run 字节，不由日后 formatter 产物替换。
- 15 个源码/输入文件在首次 Model import 和构造前冻结；16 成员输入 archive 的 SHA256 为 `bfc1c08fa03c8f112683630fbcb661e89208860794981fcfb2eaacf5fac0f11a`。
- 唯一请求：`hepta-diag-parameter-boundary-043f-20261208-colab-v1`，Colab CPU/tomas，安装好的 NumPy，无依赖下载、GPU 或自动重试。
- 原 campaign 于 2026-12-08 21:36:48 UTC 开始；已 COLLECTED，资源 release receipt 为 21:40:32.588769 UTC。
- cloud evidence：95,855 bytes，100 个普通文件成员，SHA256 `97471bd6668744b20047de2fdcd3cdbdb5d0439a9fd2cf837f31dc3e1493134f`。
- 科学 campaign 用时 0.705267885 s；bootstrap 用时 0.874854501 s。两者不包含云申请、排队、结果读取及资源释放耗时。

## 三个案例

| 预设案例 | 实际更新及身份门 | 完整重放对原 BPTT 最大误差 | 直接沿用旧 E 对完整目标最大误差 |
| --- | --- | ---: | ---: |
| 解析 encoder 切换 | 显式将 w 改为0，0次 fit | 0 | 0.1568707350942703 |
| 真实 readout-only fit | 1次原 fit；encoder 原字节相同、head 实际改变 | 0 | 0；此时允许明确重绑定 |
| 真实完整 fit | 1次原 fit；encoder/head 都实际改变 | 1.3877787807814457e-17 | 0.0014259507869271992 |

每例 batch=1，10个参数，前缀/后缀各1步；并非随机筛选的任务或模型规模。两个实际 fit 均保留更新前后全参数、Adam m/v、step 计数与损失。三例训练前 m/v 为0，这是 readout-only 正控的显式条件，而不是任意 Adam 状态都成立的承诺。

解析例由真实 diag kernel 给出 h_old=1/4、E_old,w=3/8。更新到 w=0 后，保留状态路径的 h=1/8；stale E_w=11/16，正确 detached E_w=1/2，完整新参数重放则 h=0、E_w=3/4。真实读出下三个 w 梯度分别为：

| 目标/做法 | w 梯度 |
| --- | ---: |
| 旧 E 直接续接 | -0.5931292649057297 |
| 固定旧 h 的条件目标 | -0.431366738113258 |
| 新参数完整历史目标 | -0.75 |

同一保留状态路径的独立恒等式 `E_stale-E_detach=alpha_new*E_old` 在三个案例均通过。它不比较不同状态轨迹的 full replay；只有另得统一 alpha≤rho<1，才能推导跨多步衰减界。浮点 alpha 饱和为1的情形不在此一般保证内。

readout-only 正控中，重绑定与完整 replay 的 h/E 逐字相同，所有梯度与原 BPTT 相等。该例 detached w 梯度为 -0.0011169654864557031，full 为 -0.0016754482296835547：显式截断仍是不同目标，不因为参数更新只涉及 head 就自动等价。

## 独立对照与拒绝门

完整 replay 使用原 Model.loss_and_grads。原 forward 不支持外部初态，因此 detached 的独立 oracle 是固定同一旧 h 字节的真实 _step/_head/loss 组合和中心差分，并未声称直接调用原 full-BPTT API 得到了 detached 梯度。

两个目标、每例10个全参数均在三档预定扰动上逐坐标过门，共360次 FD 正负目标求值。解析/BPTT容差 atol=5e-12、rtol=5e-11；FD atol=5e-7、rtol=2e-5。最大 FD 误差为 3.906402312736645e-9；没有择优挑步长。

9个错误前置检查全部给出预期错误码，旧 origin/checkpoint 不变，新增原 Model 方法调用数为0：错误 origin 承诺、错误新版本、缺少模式、缺失历史、历史字节替换、与旧 origin 不一致的历史前缀、两种 encoder 改变后的 readout 重绑定、旧 pending ticket。旧 pending 仍属于旧 checkpoint，拒绝不等于删掉或重新标注它。

只读 QA 验证了15个冻结文件、79个结果 artifact；逐项从360条 FD 求值日志重建所有差分向量，并复核参数身份、状态边界、两次实际 optimizer step 及全部调用计数。QA 没有 import Model，也没有新 forward、BPTT、fit 或 FD 目标求值。

## 实际调用和资源成本

| 原 Model 方法 | attempted / returned |
| --- | ---: |
| __init__ | 6 / 6 |
| initial_state | 195 / 195 |
| _step | 564 / 564 |
| _head | 375 / 375 |
| _coarsened_loss_and_gradient | 375 / 375 |
| forward | 185 / 185 |
| loss_and_grads | 5 / 5 |
| fit_step | 2 / 2 |

5次 loss_and_grads 包含3次显式 full-BPTT 与2次 fit 内部调用；185次 forward 还包含180次 replay FD。Detached 的180次 FD直接调用 suffix算子，不被隐去。另有每次身份校验的源码读取、完整参数序列化/哈希、快照和日志成本；方法计数不等于整体最优复杂度。

环境为 Python3.13.18、NumPy2.4.6、Linux6.6.159、x86_64/glibc2.39。Child user/system CPU 为0.802576/0.040738 s；science maxRSS为40,300 KiB，bootstrap所见child maxRSS为40,544 KiB。provider 没有提供货币账单；不据此填写“成本为零”。

## 已闭合与尚未闭合

已闭合的是：用实际参数版本和旧联合 h/E 快照声明单次 cutover 的目标；强制读出重绑定的真实 encoder 身份；固定历史重放的前缀绑定；将保留数值记忆与保留梯度责任分开；输出明确目标下的原始梯度 proposal。

尚未实现链式 cutover、新 wrapper 冷恢复、多版本 pending 调度、可信外部 custody/anti-rollback、Rust owner 接线或 Q32。外部固定 SHA 只证明字节承诺；相同维度不证明表示语义兼容。对已记录输入的条件梯度也不等于新策略会产生相同环境历史，更不包含穿透 Adam 更新算子的元梯度。

下一步应在明确目标和真实预算下比较 replay 与 truncation 的持续任务收益，并先补 owner 的版本/历史/待教 ticket 生命周期。不能将本次等价性证明当作新学习优势，也不应强制所有有用记忆回路收缩。


## 根线程独立原件复核

另保留 root_review.py 与 ROOT_READONLY_REVIEW.json：独立核验15源/79输出，重建180对/360次FD符号求值，逐个encoder坐标复核 stale−detach=teacher·alpha·oldE（最坏误差2.7755575615628914e−17），并用闭式独立核对解析的3/8、11/16、1/2、3/4及真实head教学系数。新增模型调用为0；这是对原件的复核，不是第二次campaign。
