# 同一真实路径的受控 continuation 与 FINISH

本切片将已独立验证的进程内共享预算 owner 接到原 PrefixCursor 的合法推进动作。科学控制序列在观察任何新结果前固定为：从原始噪声、k=0 开始，continue 1 步到 k=1，再 continue 6 步到 k=7，随后执行旧 TerminalAction 的付费 FINISH。它补上连续决策路径的接线，不训练或声称求解 NDU 最优策略。

## 1. 原算法、状态与唯一预算

保持原 25 步 master grid、Euler sampler、CFG 两分支、输入、权重及原 CPU 精度路径。k=1、k=7 是这个同一 master grid 的中间状态；FINISH 从 k=7 的原状态做一次原端点 Euler 交付，u=1 输出与既有 k7-FINISH 参考比对。它不要求该粗端点输出等于完整 25 步基线输出。

仅注册一个 path_id，cap=16、terminal_reserve=2、verified_prefix_calls=0。两个 continuation 的 allowance 分别为 2、12，FINISH 为2。成功时全部16次 decoder batch调用都是本次实际进入和完成的调用；不存在14次旧前缀的重复继承。每次调用的sample batch为8，故新增128 sample NFE。

PrefixCursor 的原 total_nfe_budget=50 保持不变，原检查点文件里 remaining_nfe 也不改写。这个原游标字段仅维持旧算法/文件兼容性，**实际允许执行的预算始终来自共享owner cap=16**，并由 decoder gate 的动作allowance约束。恢复文件不能新建owner，也不能授予文件自述的剩余预算。

## 2. OwnedContinuation 的事务边界

构造时核对完整运行绑定与包含数组、k、grid clock、原游标budget的状态摘要，然后只接到已存在的当前owner。advance_to仅接受严格前进的非终端k<25；最终交付由FINISH处理。每个动作先通过owner.begin检查当前revision和state，再确认allowance+terminal_reserve不超过尚未进入的额度，之后才开放decoder路由。

动作调用原cursor.advance_to，接受其原状态检查，再核对注册旧prefix数组以及独立meter/owner进入和完成次数。成功提交的是完整新游标状态摘要；退出事务后才取得新checkpoint。成功后的owner依次为：revision2/open/entered2，revision4/open/entered14，revision6/closed/entered16。k=7时新增continue一步需要2次调用，会吃掉保留的2次终端额度，因此必须在首次decoder调用前拒绝。

失败路径不退款。若原游标推进、输出检查或事务提交失败，owner封闭为failed；原始最后物理张量、已进入和已完成次数、异常与部分文件保留。这里没有增加第二个故障注入情景；已通过真实模型的“完成后验证失败不退款”证据保留在相邻real_adapter_v1结果中，不以新路径成功替代它。

## 3. 跨恢复对象，保持同一预算

成功到k1后保存新PrefixCursor NPZ及当前owner checkpoint，构造全新游标并从该文件恢复，再用序列化的checkpoint接到同一live owner，然后合法推进到k7。k7也保存检查点，供终端alias使用。旧k0 alias、已消耗的k1 wrapper、旧revision检查点、试图花掉终端reserve的continue、已关闭后的终端alias、同path重新分配预算，六种拒绝都必须保持共享账本和真实调用计数不变。

检查点仅表明身份，预算owner不能从检查点重建。没有跨进程、崩溃journal、不可信Python或任意异步取消保证。

## 4. 独立工作量与轨迹核验

原LinearMeter在decoder入口及每个Linear层独立记账，原完成post-hook独立数返回；共享owner在被控制的原forward调用边界记进入/完成。三个路由必须分别得到2/12/2并完全一致。

独立audit.py作为科学进程退出后的第二个只读子进程运行，不导入Torch、owner、adapter或continuation。它读取完整原始账本、检查点、输出数组和固定旧参考，以12个注册审计组核对：

- 同一owner从零花费开始，三次操作的实际次数、revision、reserve、终态及分阶段文件。
- k1/k7的新数组和完整检查点metadata分别与既有原prefix逐字节相同；owner checkpoint与当前状态摘要一致。
- 全部16个decoder分支输入、时间、context和label字段与原参考前16项相同；这含k7-FINISH使用的那一对k7场。源中的固定动作顺序不读这些参考来选择动作。
- 原37个Linear层的维度与调用次数，用整数rows*in*out独立重算MAC。35个公共层各16次、2个context层各8次，共576次Linear调用、8,782,872,576 MAC。conditional与unconditional各8次batch调用，MAC分别4,429,185,024与4,353,687,552。
- k7-FINISH输出与注册旧端点摘要一致，六项拒绝无新增调用，75个参数张量不变、forward恢复、generation RNG不变。

独立审计保留每组成功或失败与完整fatal；不在失败后修改科学结果，不回填成功。科学或审计失败均保存事实，不自动重跑。

## 5. 冻结与执行

本目录提供continuation.py、run_continuation.py、audit.py及本设计与PROTOCOL.json。只复用原owner、fd41发布的adapter.py，以及最终63c8b发布的6个equal-NFE源；旧源均只读。adapter依赖的原TerminalAction与PrefixCursor由同一个已冻结admission校验。

先根发布完整源，再冻结唯一launcher/request。准入必须验证真实Linux Python3.12.3、原CPU venv/包、线程与全部源/旧参考；单独新namespace写sources，results作为其兄弟目录。一次正常HeptaRuntime请求，源端科学240秒、独立读者30秒、外层300秒、4GiB、单线程；未获得冻结执行授权前不调用模型。科学完成且源未漂移才启动独立读者；每阶段stdout/stderr、START/DISPATCH/END与源前后身份均完整保留。

后续仍需在这种受约束动作边界上接入经过标定的NDU/风险状态、状态依赖的联合law以及独立质量验证。本切片不使用目标图像、未来质量、训练、encoder/CLIP、新噪声或根据结果选择动作，也不构成多路同时Merton allocation。
