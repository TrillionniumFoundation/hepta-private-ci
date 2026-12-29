# 视频 V2：时间状态、复制基线与新采集片段

本版本针对 V1 的两个实际问题：HCSN 的行序列把4帧变成128个状态事件，较早帧的影响几乎消失；直接解码整帧使选中 step0 的模型仍大幅劣于复制最后一帧。V1 的选中状态、测试误差和资格失败全部保留。V2 是有明确对照的结构改进试验。

## 1. 数据在新像素读取之前冻结

`CAPTURE_SELECTION_V2.json` SHA `6c9cda520387a7a0e9e26514c40f86b78808a029ba1d9150cf47a3984c6fcbf3`；远端完整816个ZIP成员身份、offset和CRC计划 SHA `7f4c7374e69d1c1e17c8f84763542c64691ff40c20672941fcb36e89c61f066f`。取官方 DAVIS2016 剩余21个 train capture；剩余13个官方 val capture 按名称排序，偶数索引7个作validation、奇数索引6个作test。排除 V1 用过的8个 capture 和已确定的8个第三方 capture。每个取前24帧，只下载JPEG。许可与源发布者身份沿用已核验原材料，数据留私有研究区。

每帧 RGB、Pillow BILINEAR 到32×32，float32除255。每个capture取起点0至16的17个8帧窗口：前4帧输入，后4帧目标。因此 train、validation、test 分别357、119、102窗口。统计单位是 capture，重叠窗口不当作独立重复；每个capture窗口数一致，故总体MSE与等权capture均值相同。测试capture在协议冻结前未读取新像素；在checkpoint和所有算法选择冻结之后才做模型预测与指标计算。不声称不同capture必定来自不同实体或不同场景。

## 2. 原生HCSN状态与显式基线

把32×32帧划分为64个4×4 RGB patch。每个patch对应一个共享参数的HCSN cell，输入为48个中心化像素与固定二维位置。4帧只产生4个真实时间事件；同一空间位置逐帧更新自己的两层 `(b,ready)`。使用冻结原生 HCSN model `3e9df1af…` / config `82686f88…`，width16、layers2、parallel scan、原 dt 与 renewal channel 参数，不冒称修改了原解析动力学。

这64个cell共享参数，但本版不交换相邻patch的状态。帧是观测事件，HCSN内部学习的duration仍是潜在时间单位，不能当作视频帧率对应的物理秒。跨patch运动与空间通信是后续结构问题。

初始化状态包含64个cell的实际状态和最后一帧。读出拼接两层的64维 `(b,ready)`，用64→32→48 GELU head产生每patch残差：

\[
\widehat x_{k+1}=\operatorname{clip}_{[0,1]}\{\widehat x_k+0.1\tanh D_\theta(h_k)\}.
\]

第一步的 \(\widehat x_0\) 是最后一帧；后3次状态更新只输入自己的预测。无教师强制、未来目标、外部输入或重新编码原始context。第4帧输出后不执行无消费者的第4次advance。head最后一层的权重和bias严格零初始化，确保起点是复制最后一帧。

对照 causal patch MLP：4帧patch展平加位置194维→20维GELU初态；每次自己的预测patch加位置50维与20维旧状态，经70→20 GELU更新；20→48零初始化head，与HCSN完全相同的残差规则。参数规模 HCSN6656 allocated、6112 active；MLP6328 active，接近但不完全匹配。HCSN末层gate/out仍实际执行但不连接到状态head，544参数无任务梯度，必须如实记录。状态大小不同，不声称匹配状态容量、MAC或时间。

两条无训练控制为 `copy_last` 和 `clipped_constant_velocity`：后者取最后两帧差并外推1至4步后clip。它们没有神经矩阵乘加，但数据读取、预处理和张量操作并非免费。HCSN已经支付初始化后再选copy不会回收已支付成本。

## 3. 固定训练与选择

预声明两个seed：2993、2995。每seed分别训练HCSN与MLP，400步、batch8，AdamW lr0.001、betas=(0.9,0.999)、eps1e−8、weight_decay0、clip_grad_norm1。训练目标为4未来帧原像素MSE。两个arm使用相同seed派生的独立批次generator和相同训练窗口序列；初始化generator独立，不改变采样顺序。不搜索架构、学习率、seed或损失。

检查点仅0、50、100、200、400；对每arm、seed按validation capture等权MSE选最小值，完全相等选较早step。允许选0，不能为满足训练资格强制选非零。最终保存所有5个真实checkpoint，不根据test覆写选择。科学程序先完成全部训练和validation，再封存选择文件，之后只读test做一次完整评估。任何失败或timeout保留实际已完成步数、日志、checkpoint与部分结果。

主要指标为选中模型与copy的逐capture MSE差；另列恒速度与MLP、每未来步误差、两个seed和六个test capture的原始结果。对两个seed先在capture内平均，不把12项当12个独立capture。报告训练、推理实际墙钟、RSS、全部已分配/有效参数、执行MAC、神经调用、cell事件和持久state字节；不以参数匹配推断速度优势。

## 4. 资格、误差和停止条件

首次训练前在固定4个train capture的起点0窗口检查：patch拆合逐位相等，零head四步输出严格等于copy，状态实际shape、有限性与MAC hooks。零head时前部梯度为零是结构必然；训练后的梯度、参数变化和因果性另测，不能把初始化时梯度门错误当成模型失败。

选中checkpoint独立重新加载，要求与训练对象输出最大绝对差≤1e−6。同一固定train批次上分别报告每context帧的输入梯度绝对和；较早3帧保持末帧不变的reverse和batch swap，以及移除实际neural state的变化。trained availability门为selected_step>0、有效参数组改变、四帧梯度均>1e−12、past reverse与past swap的输出最大差均>1e−8、重载与状态恢复一致。这些是有限样本功能门，不是预测质量保证。

完整推理与第一输出后state-only恢复比较；恢复函数不接收原context。本版在同一OS进程内建立新模型对象并加载序列化状态，不能称新OS进程恢复；外部owner、预算和epoch接线需要随后的视频adapter阶段。选中checkpoint是否通过与质量指标分开报告：模型可以功能通过却劣于copy，也可以选中step0而明确无已训练模型可用。全局效用未校准前，MSE改善不能直接写成全局NDU改善。

首轮固定CPU2、Torch线程2/interop1、每进程RLIMIT_AS2GiB、科学上限480秒、完整Colab/Kaggle合同600秒。源文件、训练协议、数据、数值门在运行前冻结。若正常云准入失败，保留原云结果并使用已授权ROG相同CPU profile；不在共享环境安装或替换Torch。时间上限是资源约束，不是研究目标时长。

## 5. 可证明的基线包含性质

对任何有效context，零输出head使第一步残差精确为零。假设前k步均复制初始末帧，则第k+1步即使neural state变化，零head仍给零残差；clip对[0,1]输入为恒等。因此有限归纳得到整个四步轨迹严格等于copy，HCSN和MLP假设类都包含copy。

于是，在相同训练样本及纯MSE目标下，假设类的经验全局最小值不大于copy经验损失。但400步AdamW是否达到该值、validation选择是否迁移到test、付费神经调用后的NDU是否超过零神经调用基线，均不能由包含关系推出。带正计算成本的目标下，零head模型仍有已执行神经成本，必须把真正不调用模型的copy作为独立合法动作保留。

固定策略不劣性需要同一legal-action集合、真实动作价值区间与已计入的执行成本。全局NDU策略guard的证明可以用于后续接入；本实验不把测试目标或参考解交给部署策略。
