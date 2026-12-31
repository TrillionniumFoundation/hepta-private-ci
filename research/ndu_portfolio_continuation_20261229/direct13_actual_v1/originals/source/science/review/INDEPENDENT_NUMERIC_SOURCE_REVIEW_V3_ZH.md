# Direct-NDU 数值核 V3 独立窄差分审阅

状态：PASS_SOURCE_WITH_DIAGNOSTIC_SCOPE。审阅者 /root/restart_ledger；被审作者 ROOT。仅文本、原件身份与差分重建，未导入、解析 AST、构造 fixture、运行 candidate/reference、调用模型/provider 或修改 Git refs。

## 绑定

本审阅补充已冻结 V2 独审 acc3d4efb17422fa0ec494cfcebed933974884f2，不重新标记作者自己的资格源码为独审。V3 完整六原件 packet 为 e7594e513e6ade9f493066d0d25462172e705a5e，55855 B，SHA256 fccb20488dd73151f0fc62162dbe334e6af3b66b3a87d8b5639c5ca13d5006b6。逐件从 Git 读回，六件正文、bytes、SHA256 均与 packet 相同。

| 文件 | V3 Git blob | 行数 |
| --- | --- | ---: |
| contract.py | d05381bcd49e74620a31df145b3baa7f5d672773 | 211 |
| objective.py | c9d28276b0b1dbfb9b42857cea6a9e68496c9993 | 199 |
| optimizer.py | e1b4d3658c4197a16d33061e624387ec90d86ac1 | 165 |
| __init__.py | 68955d6e348d2f1e0b5d2f4b7730e79e681f1f73 | 7 |
| METHOD_RUNTIME_F64_V1_ZH.md | 4c8a2f78e4df9c712f914a55c1d00486dfdfad6c | 74 |
| reference/independent_decimal.py | bd9ab82a170085b172ac5111ed9d2f4ef7520ae1 | 279 |

## 差分与结果

objective 的 11 个机械 LCS 编辑块对应新增 partial 容器、入口附带、状态位置和结果引用；optimizer 为单行 evaluation_partial 传递；方法文档追加第 7 节。完整 before/after 重建逐字命中。contract、__init__ 与 Decimal reference 三件逐字不变。这里的机械块数不等于作者所述逻辑组数。

1. 每次 evaluate 创建独立 partial；没有共享跨调用的可变诊断历史。work.enter 移入既有异常附带 try，预算拒绝仍原对象原 traceback 重抛，未增加尝试或完成计数。
2. probabilities 是本次 q 列表。每个 np.exp(lp) 正常完成后才加入；失败前已完成的模态不会丢失，未完成模态没有占位伪值。没有再次 evaluate、einsum、softmax 或反向计算。
3. node_values 仅在当前叶或备份的全部校验成功后追加。一个节点若已临时写 values[i]、但后续系数门失败，不会被误报为完整节点。current_node 指向该失败节点，前缀含义明确。
4. 反向开始前梯度为 null；完成分配并挂入 partial 后，theta_gradient 和 weight_gradient 引用原反向累加数组。当前代码不承诺保存尚未挂入 partial 的分配临时对象，也不承诺保存每个局部算术量。部分梯度不得用于采用决策。
5. reverse 的 current_node 按实际反向位置更新。gradient_complete 仅在原有限性门通过后置 true；最终 work.check 拒绝时可以保留完整数学结果，但 work.completed 不增加。完整数学中间结果与成功公开返回因此仍可区分。
6. 异常保持 ndu_work 与 ndu_partial。optimizer 的 evaluation_failure 在原始错误基础上把同一 partial 交给既有 record。原 primary/secondary 留存异常和 retention_failure 重抛逻辑逐字保持。
7. 数值公式、float64 阈值、64 次逆根、固定模型/联合律、方向和 Armijo/真目标读回、单头 K=1 限制、局部 cap 与不退费规则均未改；当前结果继续只称 BINARY64_DIAGNOSTIC。严格全局 gap、真实律校准、增量费用与净效用仍为 null。

没有发现必须修复的新数学或接线问题。V3 的有限失败路径仍须实际资格，文本通过不等于实际通过。

## 资格接线和受界保存

后续独立资格作者将把 exception.ndu_partial 原对象交给完整字节编码器；正常域拒绝从 evaluation_failure.evaluation_partial 保存，不从 proposal 参数重新计算概率。C07/C11 的失败发生在首叶域门：已完成 q 的 shape 为 (2,1,2)，32 B；节点前缀空、两种梯度 null。C13 在 state 门拒绝：q 与节点前缀空，梯度 null。C11 还检查 error.ndu_partial 与已保存失败事件的原对象相同。

在冻结的 14 次小输入范围，任意本次 evaluate 已挂载 partial 的最大数值负载出现在双模态配对案：q 64 B、theta_gradient 64 B、weight_gradient 16 B、node_values 24 B，总计 168 B，不包括结构键和数组形状/摘要。另一最大节点案是 32+32+8+40=112 B。这里是实际小输入的上限，不外推到生产允许的 4 模态、256 标签等范围。编码仍保存完整 binary64 字；原总容量及失败 reserve 不因本补充放宽。

资格必须保留 13 组 / 14 公共调用、成功预期 24 entered / 21 completed、硬 cap 总和 79，以及 13 次独立参考。若真实数量或固定采用条件不符，原样失败；不得为迎合结果改门或重跑。全部 candidate 原件封存并复核后才加载参考。本报告没有执行这些路径。
