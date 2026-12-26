# 必要外域源码与实际输入的对应

状态：source-only；没有导入或运行新worker，没有新backup、DP、BFS、head、native、阈值或候选。唯一执行仍须root读完整冻结包后决定。

## 模块对应

`outer_domain.py` 全字绑定原12件和catalog V3已完成资格8件。输入mask的全部true项构成A0；原R3两个VALUES各只解析一次。原baseline两份实际记录与R3值作字串一致性检查，不调用旧verify_baseline。原COMMON只用于新增A_in⊆A*后验检查，绝不用作初始动作域。

新问题类型为 `fixed_law_all_legal_action_floor_necessary_outer`，原catalog digest只是来源身份。旧 `catalog_contracts.DomainIdentity` 不被实例化或绕改；新问题对象有独立固定schema和完整input digest。每条law同时保存原catalog语义identity及新outer问题identity，以便后继判断同环境又不混淆资格域。

`outer_law.py` 只调用完整原 `frozen_value_core.prepare_law` 与 `_row`，不导入旧完整evaluate。原mass一次正规化、非负fee和全部终止支付保持。每次原函数调用有intent/completed；内部算术计数仅从成功返回的原源码结构与边数推导。异常函数内部未知已做工作不被计成零。

`necessary_outer.py` 按318→0一次处理。每动作计算两law全部backup、逐项比较floor、保存全部严格失败law及其首索引；共同保留后逐law取最大，等值保留较小原动作编号。不同law的maximizer不是共同候选策略。核心能表示1或2条law的数学路径，但本次入口严格2；没有单law试跑。

成功状态额外检验R3动作保留、403个既有内域成员包含、U≥F、argmax值相等以及保留backup≤U。首次空集停止、不填祖先值；由于本实际问题已有完整合格R3基线，空集必须判为前提/实现矛盾与资格失败，不能宣称原世界不可行。一般数学的空集排除定理与本次实际分类分开。

`outer_worker.py` 每32完成状态一个JSONL页，最多10页。实际131072字节行门包含JSON引号/转义和换行；每次追加完成状态后fsync，页完整后全字读回。首空集和全部不利动作都保留。若写入/CPU/AS/墙钟等失败，保持完整已写前缀、未完成页以及原失败状态，不补算、不改key。

页最多4MiB、worker48MiB、单件8MiB；其他JSON与event另有实际小件上限。两条固定law的完整U保存在状态页；A*集合导出按全部319状态，只有完整递推与所有新增检查通过时才标qualified。没有新增共同策略或共享权重点资格。

## 入口与资源

原已通过的真实origin源码加载器和父控制器仅改新schema、8模块固定顺序、worker名及新任务路径。原非扩权资源检查仍在claim/Popen之前。child7/8 CPU≤parent硬10、合作CPU6、child wall45/AS512MiB、parent8/10 CPU/wall75/AS1GiB，不增加任何资源或权限。该新独立任务不携带一个虚假的旧失败续跑状态；旧catalog V2/V3原件保持各自历史。

同原解释器完整SHA、源码/20输入/协议的前后读回、NPROC0/NOFILE64/CPU0/nice15和audit0denials保留。结束guard不能由worker_passed替代。成本继续用Popen等待后的RUSAGE_CHILDREN差值，绝不改称显式wait4。

## 验收与后继接口

完整成功要求全319状态、全部1173动作、2346新backup和floor比较、638floor值及原源规定的其他固定计数相等；依赖A*大小的计数用精确关系检查。新结果必须明确“必要动作外包围”，不能当作充分安全集。

后继单Q接口可以在另一个协议里同时消费原A_in和新A*，但不能把本次0参数查询升级为28或54次查询资格。新的F32区间、真实checkpoint/H、seq48数值前提、完整gzip承诺、原46686/R4/box、NumPy Actor一致性及NDU硬门仍分别待绑定。已有未知iid17请求的fence不变。

没有新增合成试跑或重复旧catalog资格。准备阶段只运行源文本变换、AST解析、文件SHA和封包元数据脚本；其结果不算科学验收。
