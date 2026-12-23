# 一次 Stateful joint update 的私有云封装

本目录只连接已冻结的数值与原始输出模块。它不会重新运行旧资格、旧模型实验或大型 encoder，不增加模型选择、目标置换或第二次优化步骤。输入是已按原字节提取的完整 head8 检查点和 train8..15 的 37 成员私有包；实际仍执行原小 adapter 与持续 F64 phase。

执行顺序固定为：输入与来源准入、完整 before 模型、before actual 八树及 8×8 内容配对、一次 joint 数值提议、完整 after 回装、同一 TargetPanel 对象和价格下的一次 no_grad 软评分、after actual 八树及配对、全部后置身份核验。actual 每个阶段都先生成完八树再读取目标评分。目标只进入离线质量/损失，不能进入 actor、head、状态驱动或模型选择。

原16块 base 与原24 phase 坐标全部保留。phase 从 F32 原字精确升为 F64，新增 U0 四项均为1/16，新增公共驱动投影45项均为正零。全部22块 before/after 参数是各自独立叶张量，requires_grad=True；其中原四块 flow 不被当前 Stateful 前向使用，不在18块梯度或更新集合内。after 全22块必须逐字等于唯一提议，且与 before 参数存储不共享。两者共享同一个固定物理引擎。完整模型保持检查不只覆盖活跃子集。

数值模块保留201个软训练/更新后文件，其中78个二进制原数组共103,043,248字节。原actual consumer 加薄panel保留1378个原件：16棵树、1216个序列化payload、1168个叶及完整640个内容配对单元/9344个叶目标配对。连接层另留6个身份/时间/完成记录。原codec质量与归一化训练代理分别报告，不能互相冒称；任何零值、负差或动作变化都原样保留。

## 容量与真实资源

上述二进制本身已超过96MiB，不能承诺普通无压缩打包成功。封装把完整 science 与 provenance 原件流式压成一个 ZIP_DEFLATED level6，分成24个最大4MiB卷；所有原成员字节可逆恢复，归档后逐成员复核 CRC/SHA/namespace。没有保存结果后删字段、减少上下文或更换目标的分支。完整压缩ZIP限95MiB；原生全部30原件（24卷、index、status、2自动attestation、2原provider日志）仍须另核96MiB总门。压缩率和600秒内完成均没有静态保证。

固定private CPU600合同为单child wall600秒、CPU soft550/hard560、AS16GiB、FSIZE4MiB、NOFILE64、nice至少15、单CPU affinity；它不是cgroup总内存/总CPU保证。数值写件边界在510秒协作检查，归档边界在576秒检查。长单个算子仍由原生限额终止。science raw208MiB、完整raw240MiB、工作目录观测空闲至少512MiB。真实RSS、CPU累计量、墙钟、实际限额和环境原件全部保存。源码形状算出的305,070,080字节非文字残差矩阵只是已知内存项，不是峰值预测。

## 保全与运行资格

ENTRY首先核对完整嵌入源，再核两个私有输入与原生before attestation。已安装合同只在输入目录放声明文件，不放manifest.json；ENTRY不改原生attestation。源码、原输入、环境入口身份在后置逐项核对。首次原件只存一次；若后置身份变化，另留变化后的原字并置HOLD。完整原stdio、异常和已写前缀在外层保留；尚留在RAM而未写出的值不宣称已保存。

独立收件门必须在ordinary collect/release之前核原request/native终态、唯一科学submit、全30件原SHA、原生after输入及资源attestation、完整ZIP与两份耐久原件回读。缺件、超限、身份变化或未知状态保持本次owned runtime，不自动重跑，也不接管其它运行时。完整失败包可保全，但不能把进程完成或归档完整当作数值PASS。

来源中带有旧检查脚本的文件只作lineage保留；本次modules列表不导入它们。唯一执行范围是已发布35bbe训练、6ff0actual、b2d016panel以及相同Stateful/Carry/递归DAG依赖。新封装当前仅source-only，最终准确ENTRY与请求经root审阅/发布/明确GO后才能启动。独立reader另读完整原件，不继承旧实验的PASS。
