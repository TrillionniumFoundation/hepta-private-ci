# HIA finite12 V2 方法与容量补充

原数学、ABI、固定12案与完整缓冲参考方法逐字保留在
history_v1/METHOD_AND_CAPACITY_V1_ZH.md 和 history_v1/basis/hia_renderer_source_v2/CONTRACT_V2_ZH.md。
V2 仅修 prepare 的 R1；该补充覆盖原文关于“原异常保留”和“末期限”的具体实现说明。

## 完整数值范围保持

image 784、speech4096，Q=2^127，八正常与四拒绝；同一独立整数oracle累计12次。
全输出比较包含header、有效词数、commit、Q−k、最后rounded/error/magnitude scratch、max error及全部保留/尾零。
拒绝的旧commit1输出仍须完整不变。候选VM/native的实际raw字节不可用expected原件冒充。

纸面计数保持19520 rounded words、48800 domain checks、最多585600搜索比较。
原reference单次10M门/heap16MiB/depth256不变；整体85,774,288手证VM上界不叫一次10M或实测时间。
同artifact baseline/candidate各12 VM/12 native；独立Python oracle12另计。

## 数据保留与期限

正常52数据文件；byte/文件帽与原全部数字不变。
partial新字段是异常/traceback原对象引用和有界secondary引用，不写进原52数据文件，也不触发重新计算。
诊断对象最多保守4条；任意外部异常消息/traceback的持久化大小不由此算术断言保证。
Runtime已有总64MiB/256件/单件8MiB收取帽仍适用，超帽须保留已收原件和缺口，不能丢错后宣称完整。

全部实际工作继续使用同一caller checkpoint绝对截止。
末check前保留preparation_receipt与provisional；末check失败保留它们且completed=False。
成功的两个本地时间字段只表示该末check之前的观测。最终外层完整返回/期限/原件成功仍需Runtime自己复核。
该修订没有增加候选、参考、checkpoint或服务调用。

## 源接口与身份

唯一活动Python路径为source/四模块。实际候选文本位于
history_v1/basis/hia_renderer_source_v2/program/exact_dyadic_is_renderer_v2.hia。
RUNTIME_BINDING_TEMPLATE_V2.json完整继承原固定数值、预算和待绑定null，仅同步活动源码generation及R1字段。
源generation不是安装认证，作者零执行，ROOT独立delta接受仍待完成。
