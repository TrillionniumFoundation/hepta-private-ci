# 原共享384任务头的最小构造接口（源稿，尚未拟合或构造参数）

## 输入与身份

输入固定为已接受FIT64的64个不同full384 Q24 packet及其精确标签计数。
每条含feature_q24[384]、count_by_side[2]、label_one_count_by_side[2]。
后两项只参与离线监督/证书，永远不是head或actor的运行时输入。
审计gid/world ID/side packet ID只能放provenance，不参与预测key或数值输入。
原graph、TASK_HEAD_left/right、task语义、encoder六项identity和归一化pin均需绑定。

先按整个384词向量跨side合并。每个key总label0和label1不能同时正，才允许声明full零误差硬目标。
若混合，返回该key的精确冲突质量；不把两个world标签当两个独立可拟合样本。
若单侧冲突但joint full384+384无冲突，另立联合task readout架构与预算，不能混入本接口。

已缓存结构事实：左右各32 full key且跨side无相同词，合并64×384矩阵首64列minor模65521非零。
这证明无界连续共享线性响应可插值，不证明定点模型已构造或原目标幅值可行。

## 原参数/导出/执行合同

- 一个共享W[384]和bias，左右导出系数完全相同。
- 原训练C：||W||_2 ≤ (1/8)*(65535/65536)，|bias|同界。
- 若直接输出Q24整数p和beta，精确内缩约束为Σp²≤2097120²、|beta|≤2097120。
- 原exporter还有|master coordinate|≤1/8、master L2≤1/8；
  typed p逐坐标≤Q24、Σ|p|≤3Q24、|beta|≤Q24/8。
- 原parameterization query=key=0、value=local=W；modality=text、attention=causal。
- 原head仍执行4个384投影loop；实际score等于clip8Q(RNE(Σp_j*x_j/Q)+beta)。
  在原typed L1范围内侧projection不触发8Q clip。
- 分类严格score>0为open，否则closed，不能把0分算正类。
- master取p/Q、beta/Q，都是精确二进制F64；原quantizer必须逐字回到同整数。
- 原两个task typed exports和原head reader均需实际调用；本源稿没有填这些结果。

新共享参数不增加输入维数、不增加projection、head调用或service。
因此沿现注册抽象profile每次head仍是1个task_reader资源和1个service unit；
逻辑收费仍为每次1/1024，原两prefix/Refine收费另计。无新的免费联合解析器或交互算术。

## 一次直接构造提案

以下是确定的算法接口，不在此执行：

1. 令X为64×384原整数Q24特征矩阵，z_i=+1(open)或−1(closed)，由纯净监督cell取得。
2. bias先固定0，保持合法原类；求G=XX^T，精确有理解Gv=z。
3. w_unit=X^T v。对于整数响应尺度M，W*=M*w_unit，
   因XW*=Mz，每个未量化head的目标响应为±M ticks。
4. 原数值域Q=2^24。对每个输入预取S_i=Σ_j|x_ij|，
   E_i=(S_i/Q+1)/2 ticks，界定系数RNE和一次head RNE的合计偏差。
   bias0无bias舍入项。取M0=floor(max_i E_i)+1即可严格大于所有E_i；
   可以用最小不小于M0的2幂作为预定单一尺度，而不是后验多尺度搜索。
5. p_j=RNE(Q*W*_j)，精确signed ties-to-even。检查Σp²、L1、坐标和bias整数边界。
6. 从同p/Q经原export，再对全部64公开full key运行原head，检查每条score符号。
   后续全64world按既有聚合计数给每侧精确错误质量。
7. 保存Gram残差、完整有理分母、整数p、F64 words、2 typed heads及原reader结果。

不以Gram解的浮点残差冒精确插值。可用精确有理求解，或带严格后验残差的数值方案；
本任务优先复用已接受的fraction-free Gram核。一次构造失败即明确返回，不自动启动第二fit。

## 可证明的充分条件和停止界

设beta_unit=||X^T G^-1 z||_2，R=(1/8)*(65535/65536)。
量化后||p/Q||_2≤M*beta_unit+sqrt(384)/(2Q)。
因此同时满足M>max_i E_i和M*beta_unit+sqrt(384)/(2Q)≤R，
即可预先证明原C内的一次整数构造；仍保留最终精确整数C和实际reader核验。

实际算法应优先检查精确整数p，范数上界过松不直接拒绝真实可行参数。
若M0构造违反C，不能说原共享head无解：
它只排除了本次“共同响应幅度、bias0、最小范数等式解”构造。
非均匀margin、可用bias或直接离散参数仍可能可行。
若原连续C-margin问题另经有效dual证实无解，也仍须区分该margin门槛与原native符号条件。
不以200步loss下降、未达到充分margin或工作限触顶作不可实现证明。

## 影响范围与最小重新评估

原start_next禁止paid后再query；query_input强制paid_mask=completed_mask=0。
EmitPair之后只有headL、headR和terminal，所以task score改变不会进入未来query_x32。
旧actor的所有pre-head输入/选择可沿同public路径复用，TASK输出不是critic特征。

但新score/bit会写入paid_head_return事件、state.outputs和terminal assessment；
原图pin、终端risk、utility、上游Riccati值和旧oracle最优值不能复用。
由于新head仍是已披露packet的确定性函数，head不会额外拆分或合并保留完整历史的可观察cell：
可保留同支撑拓扑并重新物化返回和终端；不得保留旧字节/值而称已更新。
先评估fixed_LR无需重新求policy最优；若要新最优policy，则在新terminal值上重做同law NDU与风险优化。

本接口只对full64输出提出零错误目标。
旧adaptive路径可能在某侧只用prefix，不能据full成绩继承其风险或价值。
若要求全图统一task catalogue，则还需原prefix32 key的监督计数、256原调用join和完整重新评估。
旧模型、原negative、旧最优actor及其科学证据保持原件。

## 当前状态

已完成：源语义审查、64full公开key结构与精确模秩、数学接口和闭式计数源码。
待Root：实际单侧/跨side标签计数聚合。
尚未执行：有监督Gram求解、任何新task参数、typed导出、head调用、重构图或NDU。

## Root后续实际统计与预定尺度（追加，未覆盖原作者时点）

Root随后报告已从原graph的full encoder_return[4]重新聚合：
左右各32个full key、合计128 side-observations，64个key全部标签纯净，跨side共享Bayes错误质量0。
另prefix32key、128 side-observations的min标签质量总和32，即合并两侧的32/128=25%，不是每侧各25%。
这些统计尚待Root正式capsule pin供本agent逐字核验，不能当本agent已读取原数据。

本agent仅用已缓存64full公开输入预定一次构造尺度：
max_i Σ|x_ij|=267106971；
max E_i=283884187/33554432 ticks；
最小严格整数尺度9，取其上的最小2幂M=16，bias=0。
若精确Gram→RNE参数通过原C，则整数head符号的保守理论margin
至少252986725/33554432 ticks >0；实际整数score仍必须完整核验。

完整384维Gram核复用原已核代码，唯一维数更改为ids.length<=48改成<=64；
不使用首64列右逆。预期一次64维fraction-free求解，
2080个Gram dot/798720项、64 pivots、258048精确整除和余数检查、4096残差乘、24576右逆乘。
MAX_BITS仍8192，每类计数帽仍10000000；任何超界或非整除失败直接保留失败，不自动第二求解。
这里记录的是源码静态预算，尚未实施有监督参数构造。
