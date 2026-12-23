# C1：固定输入、V3 两元素编辑与原严格下界
SOURCE ONLY；两 Python 源只做 AST/身份，不解 NPZ、不读 PROPOSAL 全值或生成新数学结果。原 A/B 停写。
pinned_inputs 只消费冻结明确路径。每次 NPZ 打开前后 hash+stat 检查，事件先登记尝试/耗时；模型三份每 seed 完整解码，STEP600 的全部参数逐字相同、每 buffer 的 shape/dtype/SHA 相同后才返回。
公开 x/id 与 target/label 从同一固定 data.npz 分两次选读。target_rows 强制先有30个成功路径；512旧训练输入不称holdout。checkpoint 中 optimizer 等未使用数组仍被完整读取，不宣称未解码。
Arms 从固定 PROPOSAL.json 取 c，并按三 seed 原 c_hex 严格核；仅沿原 no_grad 两元素算式修改。每次切换/恢复都重核所有参数和 buffer；非 actor 身份恒定，baseline 必须全身份等初始，edited 每次身份等首次结果。B 的 arm_restore_observed 只在此真实验证返回后成立。
48 个 V3 BATCH 各只选28成员。任何 counts 转 int 前先核 np.int64、完整shape、范围和用过的非法动作位恰零；probability/logits 为 np.float64，原valid二维端点/律标志全真。只读取原保存数据，不调用旧 body/proposal。
saved_anchor 从固定 seed RESULT 取实际 transferred_LB_q，检查完整512行/原八门/同模型/同 c；复用未改 interval_math 的有界十进制 reader，绝不改变 Python 全局整数解析限制。
精确 n/d 向下取 floor(n*2^160/d)/2^160；代码以 Fraction 验证余量非负且严格小于2^-160，保存原字段长度/SHA、floor与余量位数。完整原 n/d 仍在已pin旧文件，输出不复制百万位记录。
原 paired_mean_intervals.qplus_gain 独立读取，保留旧均值下端是否确认旧LB，若旧上端与LB矛盾则失败。C2 再单独与新直接均值区间比较。所有原结果和 c_accept 原样保留。

