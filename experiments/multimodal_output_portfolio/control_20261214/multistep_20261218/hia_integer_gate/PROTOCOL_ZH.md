# HIA 整数动作门恢复实验 v3：先发布源码，再执行

这是工作区丢失后的新实验；不声称找回旧 v1/v2 的原始逐样本数据。
PRELOSS_OBSERVATION.json 只保留之前工具输出中确实观察到的结果与身份。
新实验的所有源码、协议和冻结清单必须先提交至 GitHub；取回精确提交后，
运行器逐字节比较该提交的全部冻结文件，才允许编译和执行。

## 明确接口

上游固定为 Hepta `e38e998b0a7c3cccc546a2867706134036081ccd`。
独立稀疏 checkout 只包含 hepta 包、pyproject、counter 示例及四份必需 ABI 文档，
共251个源文件，运行前逐一检查 SOURCE_SNAPSHOT.json 的 SHA256。

`select_action` 输入为 i32 budget、u32 remaining_steps、5个 i32 actor 排序分数。
五个分数的顺序为 emit、text、audio、image、video；它们不是 NDU Q 或 continuation utility。
返回 u32：动作0..4，或明确的 invalid=4294967295。

1. budget<1：必须返回 invalid，优先于其他条件。
2. 其余输入若 steps=0 或 budget=1：返回 emit。
3. 其余输入：返回最大排序分数的最早索引，固定平局顺序为0..4。

预算语义为一单位非终止动作成本，并为 emit 保留一单位资源。因此 budget>=2 且
steps>0 时五动作均合法。本门不包含模态特定成本。输入范围为各自完整的机器整数域；
调用者负责正确的 C ABI 整数类型，负 steps 不属于 u32 域。

源码有一个基本块、25个 const/compare/select 操作。严格大于才更新当前最大值，
归纳可知保存了已访问分数的最早最大值；最后的 invalid 覆盖保证预算不可行优先。
没有分数算术或指数/对数。这个源码理由与有限 native 证据不能升级为整个编译器证明。

## 冻结样本与接受条件

budget 网格为 [-2^31,-1,0,1,2,6,2^31-1]，steps 网格为 [0,1,5,2^32-1]。
五分数遍历 {-1,0,1}^5 得6804例；遍历有符号 i32 两端点得896例；固定 SHA256 标签
生成全宽分数及网格索引4096例。合计11796例，输入语料哈希固定为
`f40d3d5d88170b218fa80bb028e47fcc60f39025814e93ae3dca908ef5a42abd`。
这些样本保持此前公开于工具日志的输入规则，不据新执行结果调节样本。

每个输入分别执行独立 Python max 参考、公开 execute_core VM 和实际共享 ELF 原生函数。
以 verify_core / build_core(..., backend="native") 使用直接 x86-64 机器码后端；
GNU ld只链接该对象；ctypes实际加载调用，包括第七参数的 ABI 栈槽。
必须全部三方一致；VM必须正常返回、源身份一致、零存活 owner/loan。
每次 VM 上限64 ticks、0堆字节、1调用深度。

保存新的对象/ELF哈希、完整构建/链接器回执、canonical Core、产物hex、逐样本gzip和汇总。
结果目录必须新建，不能覆盖旧结果。构建回执原样保留其未执行声明；执行证据单独记录。
需要改协议或运行器时必须重新冻结并发布源提交，不能修改已运行的旧记录。

## 边界

仅建立有限语料上的整数资源/动作门实现一致性。没有原生 MLP、量化保真证明、CE/NDU
求解器、训练、真实生成器连接、完整后端 refinement 或速度优势的结论。
此步骤不更改原 science/RESULTS。Colab/Kaggle 通路此前查证受阻，本任务由父代理明确
指定现有本地 CPU 完成这个小型实现验证；不使用长期作业代替研究。
