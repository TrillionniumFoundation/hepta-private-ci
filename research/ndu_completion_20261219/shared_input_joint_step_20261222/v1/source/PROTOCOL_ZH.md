# SOURCE ONLY：共享外部输入批次执行合同

## 固定科学范围

入口是 run_batch.run(ledger, absolute_deadline)。当前五核没有自行启动进程或创建资源的入口；其管理封套须在实际执行前完成独立源冻结、运行时身份和真实发布回执绑定。当前只做 AST / 字节落盘，不 import 候选、不求解、不运行三步。

原六依赖逐字保留：finite_ndu、joint_history_graph、joint_global_bounds、joint_interval_primitives、interval_math、step_math。源路径 / SHA 由 SOURCE_BINDINGS 指定；新 input adapter 不 patch 或 monkeypatch 原模块。

固定公开输入为 negative=-1、half=1/2、default=1，权重各 1/3、预算各 3。三个输入都使用同一共享七维 theta；初始化固定为旧第一向量 [.35,.1,-.15,.4,.2,.5,-.1]。这不是独立 holdout，也不是从真实数据学习的泛化证明。

主更新 mask=(1,1,1,1,0,0,0)，rho=1/64。最多三次顺序尝试，每次仅一个 dyadic 提案；首 NULL、stored identity 或非正 transfer margin 即保留原研究状态并停止。不得更换输入、改变权重、减小半径重试、改偏好或回溯。

## 完整批次与接受

每次先用全部三个固定输入的旧点产生 Float 梯度、七坐标区间、完整政策及共同域界；三输入尚未全部完成时不能计算提案。梯度通过 Axi transpose 变换，误差通过 abs(Axi) transpose，曲率通过谱范数平方。

输入映射必须在每次原 Float 调用前精确：实际 local_phi 的 Fraction ratio 等于 shared_phi * xi。默认 xi=1 的参数逐位保持原入口；其余六个局部参数永远与共享参数相同。新点还核全部域像和 frozen preference 位。

新点全部输入完成后才计算 LB−delta_bar0−delta_bar1。只有真实参数变化且该有理数严格正才替换研究内存中的 theta 与实际 policy tuple。整个批次 mean 的改进不保证每输入改善；每输入负增益、全部 delta 和独立区间必须保存，不能筛交集。

新结果的策略只是在有限研究进程内被采用，没有任何生产 prepare / commit / adopt 动作。来源错误、数值拒绝、I/O 失败、取消或 timeout 都保留部分原件且返回真实失败；不能把前几次成功记录当完整实验通过。

## 记录与费用

每个实际输入 / 迭代保存 old_float、old_bounds、new_float、new_bounds 四类原件；NULL 后没有执行的 new 两件不得伪造。另有 DECLARED_BATCH、每迭代 proposal/outcome 与最终 BATCH_RESULT。完整三次尝试最多 45 个科学 JSON 工件。

旧实际 policy/value 沿同 theta 缓存时，只复用前次已接受点原件，记录逐输入复用、完整政策再验证和精确聚合费用。它不等于未执行的 solver 被算作已执行。

全部工作上界见 WORK_PLAN。每次求解 / 反向 / graph / fold / 输入变换 / 聚合 / artifact 写出均计实际调用和 wall/CPU。primitive 和 interval 原计数器保存实际全量。最终 summary 前的时间快照明确不含自身末次写出；完整外层 OS/H 退出和双 EOF 另保存，窗口不可相加。

Fraction 只用原 bounded hex 编码，不更改全局 4300 位十进制转换限制。无 FD、RNG、样本筛选、模型 forward、训练数据下载或资源新分配。

## 执行就绪与失败出口

完成运行时 / 预算冻结及源码资格后执行，不需要再次向用户要求任务授权。必须先固定本批全部源、六引用、输入字面表、继承 NumPy / stdlib 运行时文档和发布回执，再由管理入口在导入候选前核闭包。

拟复用已完成联合资格的正常 ROG Python 3.14.4 / NumPy 2.3.5；仅复用其已有元数据，不据版本号冒称当前身份检查已完成。正式请求使用 -I -S -B、新空 cache、512 MiB、CPU100、nice10；候选科学绝对 120 秒、清理 5+5 秒、外部 H 180 秒。具体唯一 key 和正式 argv 在源发布后冻结，当前没有提交请求。

若执行前或最终 I/O 早于 / 晚于内部结果收口，真实外层退出与原 stderr/partial 是权威依据。任何 timeout、未确认终态或输出缺失都不能写成功；仅观察同一已启动身份，不自动重跑。

本阶段不重复已完成 17/193 基础资格，不把它计入新的批次检查数。预算 1/2 的默认入口兼容面可作独立后继附加回归，当前主实验仍是三个显式外部特征、budget3 的同参数训练目标。

## V2 默认输入的保存记录回归

首轮 default 输入本已必须执行的 old Float solve/reverse 完成后，与旧成功资格的 case_1.old_float.json 五字段逐项比较：trace、policy、七维 gradient、reverse_leaves、reverse_visits。全部 JSON 类型和结构精确匹配，每个 Float 以 hex 逐位比较；fixture 固定为 26159 B / d73921b4eb568bfad71a5293abf116058353b40dc9b972fd5ef82ef2ed4a700b，首末字节相同。新增一次比较和一个 default_face 工件，不增加 solver/reverse 调用；旧 17/193 不重跑。

Git 六个依赖仍由固定 66f6d3b1… 的原路径消费；执行 stage 可机械复制，未在新 Git 目录重复发布引用。V1 全部原件保留，V2 没有修改数学、输入、主接受门或预算。运行时与发布门之后的完整入口另交审阅。
