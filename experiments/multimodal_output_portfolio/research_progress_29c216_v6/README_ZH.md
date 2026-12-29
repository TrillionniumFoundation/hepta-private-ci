# 连续研究进展 v6

接续提交245986275712e9f0b4569b3c73021657a0c40b03，保留原输入、偏好、费用和N7结果。

## 文本原流水线的真实改善

ROG作业1a2b9622f20-49c7-1475成功退出0，完整stdout648 B/stderr0，外层wall47.184128 s；201命名调用、458逻辑捕获全部返回并ACK。

| 两个固定development context | 原Direct-after | 新文本读出 |
|---|---:|---:|
| 原费用下hard context value | 0.8171203397496236 | 0.9067922397560976 |
| 原smooth context value | 0.41625306637618303 | 0.6978193375947664 |
| P18_08全文字符质量 | 11/19 | 15/19 |
| P31_06全文字符质量 | 1 | 1 |

仅替换6392个T_weight/T_bias词。752真实logit与保存F64参考逐字一致，八个指定位置正确，六份I/A/V payload原字不变。两个完整smooth输出梯度已返回。未训练encoder、反传参数或做新样本测试，首行仍有4/19字符未匹配。

科学ZIP59128195 B/f02871153bb9b9281ce0a0025ab6abfe39beba90771a5fccb706c264e991dd85留ROG，1865成员；控制ZIP159333 B/c075e2be0de3f119cfc39ecf2b29e3371cff06475c410cbbe12cd9b0080af690的11成员及七份结果/图索引已根完整读回。全科学图的独立只读验收仍在准备。

## Q13与正式HIA

Q13实际作业1a2b958b133-49c7-13ea的完整4244045 B原ZIP及2408成员已被根与独立审计器全量SHA/CRC/EOF读回。原763请求/返回，752类、744严格竞争margin、26320舍入返回；八组赢家均保留。独立只读30433检查通过，0重跑。736个expected u64超过JavaScript安全整数，原字未丢失。四份188-case工作负载传输已实际完成。

正式HIA已接纳canonical Core 6d15fec15ba8afc5d6148e18e9f6ed053213eeff1c9b5f81eaccd2a87dad0c24，并以hia-direct四次生成相同ELF ba32b6385fd213b4777fb873433c356c6bd12bf53cfde3809d11e0a13ba2d7c1。

独立lowering_refinement全部unsupported：int.shr.checked不在当前scalar-call白名单。与部署同SHA的Hepta验证器原文已取得，原错误完整保留，未调用evaluate或旁路native。初版180秒context过期另存；第二版仅增加总编排预算到3600000 ms，native仍60000 ms，四份Core admission通过。等价无shift组合正在源审。

## 连续控制推进

吸收Poisson理论给出存在唯一性、不变盒、可测最优控制、比较门、interval Euler和持有策略损失界。使用a=E[G-u]与非中心v=E[(G-u)^2]，费用只扣一次。最优盒与全策略盒分开；零速率等待不等于即时Stop；效用坐标平移必须同步平移耗散。

局部adapter27 payload+MF已冻结并经根/独立源审，五继承源和旧B2原件相同。源码准备1a2b972d4c1-49c7-157f成功、458/0、0数学调用；首次局部科学待本批发布。有限时域实现并行推进。新Poisson模型不冒称原Brownian/C0等价。

## 尚待闭合

文本完整图独审；HIA组合的全输入证明与实际执行；有限时域反馈；以可观测状态估计替代目标侧oracle；可变长度文本和新样本评估；全encoder训练、跨模态语义及硬件成本验证。

既有N7 Joint CE .7092975779241191低于Direct .7167445333863063，差-.00744695546218721，结果保留。Colab已有分配尝试为COLAB_RUNTIME_NOT_TASK_OWNED未派发，Kaggle为HTTP_ERROR；标准库CPU工作使用ROG，正式HIA使用x230。未创建周期续研任务，未用实验wall time替代方法推进。

