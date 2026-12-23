# B 组：原模型/输入加载与返回后独立比较

仅 SOURCE ONLY；本组没有导入候选/数值库、打开 NPZ 或执行 Fraction/PRNG/model。A 组原件保持不变。后继 worker、严格首次导入门、执行时限与发布身份仍由 C 组闭合。

## 加载及身份

`model_inputs.py` 只读固定已存文件。每个 NPZ 解码前后重新核同 bytes/SHA，保存实际解出的每个 array 的 name/shape/dtype/bytes，包括 STEP600 中可能未参与本路径的 critic/optimizer 数组；不写成只解所需参数。

每 seed 读取旧 generator/actor/STEP600 三 NPZ，构造原 `JointLowCost` 并关闭梯度、设置 eval；核 generator 完整 16 项、STEP600 的全部 model parameter 集合及逐字值、mean/scale/cost 三 buffer。metadata schema/seed/step=600 全部固定。没有 optimizer step 或 critic forward。

每 arm 使用原标准坐标两元素 c 编辑公式，其余 alpha/beta 字节检查；worker 另核全部未编辑参数/缓冲首末，并在 seed 完成或失败时恢复 baseline。c=-10/-8/-8 来自已有 posthoc 选择，仅为本轮固定实验 arm；本轮不声称其在未见样本的收益。

public inputs 整体解码一次，选择固定行 0..31，id 必为 2000000..2000031，x 从原 float32 精确提升为 CPU float64。mask 二值、隐藏像素 0、范围/有限性均核。路径执行函数不收到 target/label。

222 路径全部完成之后才解 target 与三份旧第一批导出 NPZ；因此离线数组在任何本轮推理选择前不被解码。只核真实被访问的节点和一个交付图像，不进行新全树 forward。计划模型 NPZ 9 次、input 1 次、target 1 次、保存批次 3 次，共 14 次完整 NPZ 解码；来源字节 hash/I/O 另记，且解码和源检查都不混入每路径窗口。

## 前置失败边界

`attempt_path` 在调用 A 之前开始计时，保存独立 attempt 记录；A 的入参/模型检查、QSampler 构造、observer install 的异常也进入该层 except/finally。A 内 `observer_restored` 缺失保留 null，不补成 true。

attempt 的 finally 实际观察 model 实例原 `linear` 属性是否恢复；若有残留，仅恢复此前属性并记录恢复尝试/结果，同时该 attempt 仍失败。原异常保留 type/message/traceback，不因恢复成功改成完成。worker 必须在调用前登记 attempt，并在失败收尾保存其现有内容；first failure 后不运行下一个路径。

文件/模型初始化也需要 worker 层 try/finally 与实际外层退出覆盖；`read_arrays` 的局部计时并不包住其前置文件 hash。不能将本组局部记录器称作完整进程所有权封套。

## 独立保存值比较

`saved_compare.py` 不 import 原模型、q+ compiler 或 path_law，不能执行模型。它按 Fraction 精确归一化 binary64 向量，用 `ceil((Q-K)*cumulative-1/2)` 单独重建每类 cell 数；用线性累计查找检验已选 cell。每实际访问节点做两次此独立算术（actual/saved），最多 1740 次，全部属于返回后审计开销。

保存参考按实际访问前缀索引：p0[row]、pt/pit[row,initial_i]、actor0[row,initial_i]、actorT[row,initial_i,current_j]、actorI[row,initial_i]。它不把同 cell 下第一处分歧之后的这些比较说成另一策略的完整 counterfactual 路径重放。

每节点保存 probability 字差/最大误差、q+ counts 差及 L1、相同 cell 下 actual/saved 选择；概率绝对差须≤2e-13，但离散 counts 或选择差允许被保留并明确报告，不以浮点容差消除。actual 的完整 counts 和实际 choice 必须通过独立 Fraction 检查。

特征只核公开结构：所有访问处 h 一致、token onehot、当前 image 字、used/remaining、来自当前已执行 physical node 的 selected probability/max/gap。旧导出没有完整 h/x0/xt/xi 数组，不能将这写成与保存全部 96 个特征逐字段独立等价。

最终 image 依 STOP/T、I/IT、TI 分别对照 image0、image_i[initial_i]、image_ti[final_j]，绝对差须≤2e-11；F64 字差仍保存。目标只在返回后按原 `1+3*target` 权重评分，保留 actual/saved 叶 quality 差、全部负 reward 和实际 MAC。

审计记录在检查开始就置 complete=false，并逐项保存已知差异；任何拒绝都保留该 partial record，首失败停止。后继 summary 将自然 192 与定向 30 分开，没有新的 CE 收益/部署加速结论。
