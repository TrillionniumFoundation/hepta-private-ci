# 固定四 OOF 输出路径的精确方向协议 v1

## 原目标与样本

源于已完成 e4701ca599253db26b34f7dfadaaaed05634aeb8258cb6d68dc0c2c09c4f95b4 的四个固定 ridge λ=10^-6、10^-3、1、1000。四件 OOF.i.npy 是原保存的 binary64 post-tanh 输出。输入闭包固定8件、9,169,990 B，详见 INPUT_BINDINGS.json。逐件 bytes/SHA、NPY shape/dtype、实际 speaker/fold 行、完整 padded PCM hash 与有效 mask 都须核验。各16条 held 预测来自另48条训练的头；冻结 encoder 以前已见这些训练 speakers，OOF 也已用于原 λ 选择。已有 validation/test 已曝光，均不读其数值、不再选择参数。

原 atom 为 image 和 speech 各64个、每 atom 权重1/128。speech atom Y=-1/4-MSE/2；image 主支持固定[-4,0]，不读取或反推 image 数值。β 保持 exact F64(0.1)，a_H 保持 exact F64(1.02)，λ_NDU 保持 exact F64(.005)。四个 ridge λ 与 NDU λ 不是同一参数。F=E[Y]-β sqrt(1+Var[Y])；原隐式 U 的方向由 a_H±λ_NDU 包围，不调用逆根。资源工作单独记录，不默改 atom 的原固定费用。

## 唯一新路径

固定 p_k(α)=α P_k，其中 P_k 为保存的 OOF 输出。它不是 tanh(α z)，不是两 Tensor head 缩放。本任务不恢复 logits、不重跑 OOF，不写新输出、checkpoint 或权重，不选择 α/λ，不声称部署或未见数据收益。

每行有效长度 n，t=PCM/32768，精确形成 C=mean(t²)、A=mean(tP)、Q=mean(P²)。MSE(α)=C−2αA+α²Q，Y(0)=−1/4−C/2，Y'(0)=A。P 的 binary64 word 直接解码为 integer/2^1074；以 exact real 解释，不是 NumPy/Torch 重放。固定主支持用已审 bound_direction 数学核给四个零点方向各一个严格有理包围。此批不调用旧 tanh-head finite-step 函数、不自动作凸包全局最优推断。

## 工作与失败

正式一次运行只算四条 ray。完整输入词验证1,048,576个。共享 C 最多262,144个 PCM 平方；四输出有效词转换、target product、output square 各最多1,048,576。原 mask 实际值须与4×219,723对账。256个输出行、64个共享目标行，共320个科学 heartbeat。四支持报告、最多36个二次取点、32个区间商，0 sqrt/isqrt、0 tanh、0模型、0拟合/SVD、0逆根。

局部整数界：缩放输出≤1075bit，行 target 点积≤1102bit，行平方和≤2161bit；不把它们说成全部 Fraction 临时对象上界。I/O、哈希、解析、profile逐词比较与代数计数分开记录；失败保留已发生工作，不预填零。

任一 bytes/shape/speaker/fold/length/PCM hash/finite-unit-word、source、环境、费用、计数或时限门失败即拒绝，不放宽。原始控制、预检、失败和成功原件分别保存。四ray预先声明，不能依已看到的符号停用另一候选或回看 validation/test。

## 保全与复核

RESULT 保存四方向、源/输入身份、原费用/概率含义、计数和限制。私有 EXACT_OOF_RAYS 保存四套64行精确 C/A/Q/Y0/dY0、lengths与pins，以便独立聚合读回而不重做逐坐标点积。它不是生产采用凭据。源输出和开始/终末回执持久写入、fsync；整树 ECHILD 后才后验核身份、读取、归档。无自动重试。
