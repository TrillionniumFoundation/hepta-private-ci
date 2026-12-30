# 冻结后范围精确说明

不修改 SOURCE_MANIFEST `267832c406aa24cb5730e6ba2110959f664ec1262fdd1b4e77e4f05da0348fe0` 的原字。

README 中“没有新 RNG、law 多项式、模型或 codec 调用”按 producer 的 fixture 消费路线理解；它不应被用来声称 saved reader 不做任何 law 算术。原字继承的 `minimum_source.saved_consumer.verify_cdf` 会对两份保存输入分别调用同文件 `law_weights`，独立重建一次225和一次340的精确整数权重/CDF，以核保存阈值。这是两次显式的保存整数公式检查，没有调用原作者 checker、随机源、模型、codec 或 HIA，也不声称权重原生构造。当前作者未运行这些函数。

资源合同中的 37 workload cases 是四核合计17+6+8+6；两侧资格共74 VM、74 native observations，加77 retained native entry，目标native entry合计151。它不是每核37，更不是identity/journal/ledger内部native调用总数。

模板中的producer/saved实际normal含 `stdin:null`，仅是明确待final metadata生成的模板，不能直接作为已批准请求派发。四份metadata模板flags均false；final只有根提供完整flags/证据后可成功。三stage和source install normals只进行源码运输/AST，仍由根另行授权派发。
