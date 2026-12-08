# 已封共同方向的固定有限步联合门 v1

状态：协议与源码准备，**尚未执行**。本阶段仅准已封 K20 八起点和八 common 方向；执行须在完整 source packet / request 审查后单独开始。

## 1. 待检验命题

前一阶段按六个近似局部梯度找到八个共同下降方向，不能据此保证有限步同时保护所有项。
本阶段检验：在完全固定的方向、五个步长和原重拟合规则下，至少一个候选是否实际通过原总目标与五项保护门。
答案允许所有端点、所有候选均 HOLD；不会因 ordinary 的小下降斜率改容差、加密网格或放大半径。

四个 H 和四个 ordinary 使用相同程序与固定五格，分别完整报告实际 wall/CPU、分解/读写/标签访问。
同程序或同 fit 数不等于同实际 compute。结果不构成系统级收益、泛化收益、native CURRENT 或采用许可。

## 2. 不可变起点、方向与信息

八点顺序固定：seed 930823、930827；每个 seed 下 model 860201、860203；每对依次 HCSN、ordinary_linear。
起点仍为原 K20 完整 basis/heads/slow、原单位和原 TRAIN，**不是**上一 GN 联合步所选候选。
原共同方向源码为 bc019867839a0b7a8bba386a7160369a8f197312；完整 archive INDEX 为
`dcb72c5bfad121e2245579fcb8397eaa85414f263254c01d9e7806b592ec6930`。

COMMON_STEP_INPUTS.json 以精确 SHA 固定八个 final_direction 的完整 INTENT/RECORD/MANIFEST/POST、整个 NPZ 及三个数组：

- mapped_direction：28×3，使用原 75D 欧氏 Δ=1 规范后已映射的方向；不重新归一化。
- six_original_unit_directional_dots：六个原单位 dot；Armijo 仅用第一个 J dot。
- raw_machine_dot_guards：六个原机器负阈值；只复核旧诊断身份，不能充当真实导数证书。

读取原 common RESULTS 要求全部 63 支持原返回完成、无 unexpected stage failure、未被 UNKNOWN 输出目录隔离。
本轮不求新梯度、曲率、支持、方向、teacher 或 future。原 504 个 KKT 求解与其缓存成本全部继承，不能只给最终 mask 计费。

直接复用旧 JointStepReader 的 17 个 NPZ/130 个数组作为完整 baseline/原方向身份控制；额外读八个 common NPZ、24 个数组。
旧 GN mapped direction 仍在原样读取和留存账中，但本轮试探明确仅使用 `common_mapped_direction`；不会静默替换旧字段或旧合同。
这是显式保留的额外读取成本，不把它隐为零；不得调用旧 GN 方向生成器。

完整 NPZ 共 25 个、28,690,294 B；解码共 154 数组、7,905,664 B。
其中新 common 24 数组仅 6,144 B。原完整 TRAIN 的两个目标共 2,048 唯一 scalar 坐标，两个 dt 是同一物理轨迹视图，不增加独立 N。
preparation 只读 JSON/数组 descriptor；任何新 NPZ 解码和数值试探都留到唯一正式 run。

## 3. 每格实际运算

固定 α 序列为 **0.5、0.25、0.125、0.0625、0.03125**；α=1 不属于本轮。
上一 GN 的 40 格都是已揭晓历史对照，不能说是本轮新盲比较；这些 common 方向上的五格尚未执行。

每格独立从同一个原 K20 `(B,A,C)` 出发：

1. `B_raw = B + α × mapped_direction`，A/C 先复制原值。
2. 原 QR retraction 与 R 对 heads 的相应运输；完整 physical BA、slow 和原 ridge 定义不变。
3. 在运输后的 B 下，仅一次原 A/C augmented least squares 拟合；无新 λ/grid/restart。
4. 读取并保存完整 solver 原返回、谱/rank/residual、参数，实际求同一 J 的 data/mesh/ridge 和四项原单位 TRAIN 风险。
5. 所有实际返回与失败保存后才能做此格接纳；拒绝格付全部成本，不能用上一格作为下一格起点。

缓存 dot 并非精确 reduced gradient。即使其负号通过原机器门，本轮接纳仍只依赖实际完整目标和风险，不依靠斜率把某点提前排除。

## 4. 联合门与选择

令原历史 baseline 为 `J_old,h_old`，本轮从完整原参数重建的 baseline 为 `J_now,h_now`，h 包含 L0、N0、L1、N1、mesh。
候选实际返回须满足：

\[
J_c<J_{old},\quad J_c<J_{now},\quad
J_c\le\min(J_{old},J_{now})+10^{-4}\alpha\,g_J^Td,
\]

\[
h_{c,i}\le\min(h_{old,i},h_{now,i}),\quad i=1,\ldots,5.
\]

全部比较 **零正容差**。baseline 数组/指标重建仍使用原预冻身份误差门，该门不能成为候选风险的松弛量。
所有数值与 bound 必须 finite；完整 rank 不足、非有限、源身份改变等不产生候选。
每个端点完成全部五格的原件持久化和回读后，选择最大合格 α；没有合格格则明确 HOLD。
中途数值停止则本点不选前面已合格格，保留原点和所有 partial，不能拿早停当搜索捷径。

## 5. 明确操作上限

| 项目 | 完整八点最大值 |
| --- | ---: |
| 新 A/C fits / lstsq | 40 |
| 新 B fits、支持枚举、方向/梯度/曲率 | 0 |
| 显式 rank-SVD / QR | 40 / 40 |
| 完整 objective evaluate | 88 |
| BA products | 168 |
| objective 预测核心乘法 | 61,095,936 |
| BA 乘法 | 451,584 |
| solver RHS 标签方程 / design identity 标签项 / solver residual 标签项 | 各 81,920 |
| objective 标签残差项 | 180,224 |
| 新方向 admission scalar 比较位置 | 96 |
| 原 common direction postcheck 字节 | 6,144 |
| 解码数组/原 bytes | 154 / 7,905,664 |
| 初始/五试探/最终 checkpoint | 56 |
| 单 initial/trial raw 数组 / 单 final raw 数组 | 2 MiB / 1 MiB |
| 全部 raw checkpoint 数组上限 | 128 MiB |

40 次显式 rank-SVD 不代表所有底层分解；40 次 lstsq 内的 LAPACK 分解与原返回谱计入实耗。
指定乘法不是总硬件 FLOPs，元素操作、单位换算、源读/SHA、数据解码、原件编码/持久化/回读都另有原计数/总时钟。
原数学核部分失败子计时有边界，实际 trial/run wall+CPU 与失败数组必须保留，不能把子计时之和叫完整失败成本。

旧已命名 predictive fits 832、其中 block fits 424；若40格全部完成则分别872、464。
另有原共同方向 504 个目标相关 KKT solves，不能计成零成本，也不能伪称与 predictive fits 同一类别。
完整条件累计保留原曲率、QR 窄界、GN/BCD、上一40格、共同方向及所有列举 archive/sidecar。
同时报告纯增量与含缓存/搜索的条件成本，不作全项目或同预算支配声明。

## 6. 执行和失败封存

原 ROG Python3.14.4 / NumPy2.3.5，单 BLAS，CPU200%、2GiB、新 create-only run 身份。
Colab/Kaggle 当前原请求不可用，不创建或重发云请求。原 UNKNOWN `observability_train_v1` 使用 lexists 前后核验；存在即隔离 HOLD。
source packet、完整 argv、原 idempotency request 先封存。任何工具 UNKNOWN 只原 key 对账，不改身份重新跑。

只有本次实际创建的输出目录允许写 partial；拒绝已有目录时零写入。
source/read/I/O 异常保留已付成本、实际返回和当前数组，终止 run；数值停止使本点 HOLD并停止其余α，固定其余端点仍依同规则尝试。
最终 source 或 UNKNOWN guard 失败时整轮隔离；成功的部分数字不能被解释为干净合格结果。

## 7. 预先承诺的完整报告

全部八 baseline、40实际或未执行状态、每格 J 三项/四风险/mesh/严格 margin、最大合格α或HOLD、所留完整参数与字节身份。
与之前 GN 的同40格作描述比较，但明确方向已用同 TRAIN 信息设计，非新盲试验。
保留 absolute H/O 风险、原 H 个别 L 劣势、所有新旧失败与 UNKNOWN/MISSING；不凭通过率声称 H 优于 ordinary。
无新 cohort / future / native Dataset / authority / adoption，研究结果不推进 D/E 资格。
