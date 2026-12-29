# 完整 fast 基线加可选 memory 残差：下一版设计门

状态：设计与证明，未训练、未推理、未选择新确认数据。本文件不是执行协议；实际实现、数据身份、训练步数、阈值与资源预算仍须单独冻结后复核。旧 PG12 确认结果已成为开发观察，不能再次充当新确认收益。

## 1. 保留的基线与新增成本

每个 seed 独立保留 useful_memory 中对应的完整 32-wide、2-layer fast checkpoint，embedding/body/readout 共 25,088 参数，全部冻结。三者均保留，不按 PG12 选择种子。基线 metadata、checkpoint SHA、HCSN model/config pin 随新协议重新绑定。

候选可选分支是独立的 16-wide、2-layer HCSN：256×16 embedding 为 4,096 参数，两层各四个 16×16+bias 投影为 2,176 参数，16→256 logits head 为 4,352 参数，合计 10,624。完整模型为 35,712，加控制器另行实际计数的参数；不能沿用旧 hybrid 的 25,088 同参数比较。该分支还增加 recurrent state、缓存/读写、前向/反向、可能的历史重编码与加载成本。这里的数目是指定结构的设计算式，仍须实际实例化计数验证；不把参数数目当作墙钟或能耗。

BASE 必须直接进入原 fast callable 并直接返回其 logits/state，分支不求值、不分配其临时激活、不乘零残差。MEMORY 动作才执行新增分支，并用预先定义的 residual/gating 规则修改 logits。gating 参数可学习与否尚待新协议冻结；BASE 的存在不依赖 gate 的 sigmoid 能否取得零。

不靠把残差 head 初始化为零来证明嵌套；显式 BASE 动作已给出精确的函数路径。如果采用零 head 初始化，首步 memory embedding/body 梯度为零是可解释的结构结果，不能继续套用旧实验“第一步三组梯度均非零”的门。若初始化改成小的非零 head，则其尺度、seed 和梯度门必须提前固定，不能看新确认结果后调整。

## 2. 可行资源与历史状态

账本至少包含已花预算、剩余 token/截止义务、fast cache、memory cache、输入历史标识和采样 RNG 身份。资源守卫先保留完成 BASE 轨迹所需的可证明上界，再向可选 memory 分支开放剩余预算。没有足够余量时动作 mask 只容许 BASE；不能先消耗 memory 预算再发现基线 fallback 已不可执行。

基线比较在同一个声明成本模型/执行入口中进行。若新增 dispatcher 自身不可旁路，就须把它在 baseline 和增强策略中的成本都计入，并说明比较的是这个共同入口中的 baseline，而非声称原独立程序的每一纳秒成本完全相同。若要比较原 standalone baseline，必须给出保留其真实资源可行性的额外余量与独立测量。禁止免费计入 controller、world-model 采样或 memory preload。

fast 状态只被原 fast 模块按实际已选择的 token 更新；memory 不能写入 fast cache。整条始终 BASE 的自由生成与原程序在同一输入/seed 下逐步比较。由 MEMORY 改变了历史后返回 BASE，不标成恢复了原反事实序列。需要原反事实轨迹时另存其 history/cache/RNG，并显式支付第二条轨迹的计算与内存；默认实验不作这个承诺。

memory 首次启用时，要么用声明的冷启动状态，只消费随后可见输入；要么重新编码已可见历史并完整收费。不能假装关闭期间的记忆状态免费持续更新。长输入 encoder、外部 memory 和观测反馈必须只读当时可见信息。

## 3. 先关闭结构风险，再评估是否有用

第一阶段仅检查嵌套与资源接线，不训练。用原三个 fast checkpoints，在固定短序列和固定自由生成上逐 token 比较 BASE logits/cache/RNG、停止位置与输出字节。另把 optional memory 变为一旦调用就抛错的 sentinel，并放入 NaN 状态；BASE 应完全不触碰它。这是验证控制流的故障注入，不允许把 active MEMORY 的无效数值悄悄删掉。

对几条预声明的 BASE/MEMORY 切换历史检查独立 cache、剩余额和失败账本；从已消耗状态返回 BASE 也必须合法。所有真实 optional 调用、失败、fallback 与预算消耗记录完整。预算证明采用明确计数单位，墙钟、峰值内存另测并报告，不以其中一项替代另一项。

第二阶段才考虑训练新增分支和 controller，fast 权重保持冻结以隔离“完整 baseline 加可选资源”的贡献。旧训练书可以作为固定训练来源，但旧验证/新书观察都已知；新的质量确认数据须在模型/控制策略封存前固定身份，且封存后才让科学程序打开。训练目标必须明确区分 ordinary next-byte loss、条件预测收益和递归 NDU 控制；仅用 next-byte loss 不能称已训练 NDU-optimal policy。

新协议至少保留 pure BASE、固定强制 MEMORY、可学习合法 controller 三种执行策略，以及成本和超时。比较的共同 objective 同时包含交付质量与约定资源项。收益门必须针对新数据固定，不能只要求状态非零、优于错误前缀或优于一个较差神经臂。正确/错误/无前缀仍分别统计；完整生成质量与 teacher-forced 指标分开。更多参数、可关闭分支和理论不劣都不保证实际策略收益为正。

## 4. 数值控制界的使用顺序

先确认 BASE 的真实轨迹合法及整数动作保真，再验证估计模型的受控 law/奖励/终值误差；不能只看 encoder reconstruction。控制器输出经动作 mask 与精确预算转换后执行。若具备统一误差上界，可用 THEORY 的
\[V_M^{\rm deployed}-V_M^{\rm base}\ge-(D_{\rm ctl}+R_Q+E_Q+E_b).\]
自然 decoder 尚没有固定四流的全局凹性和显式 \(g\) 导数界，因此既有 \(\Gamma\) 与 floor 常数不能原样套用。离散的 BASE/MEMORY 计数若已经是整数，可用恒等转换；连续资源份额则必须重新证明动作误差界。只有 F64 观测或样本误差时，报告其观察性质，不把它标成统一性能保证。
