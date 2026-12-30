# 保留原门的后继资格合同（未执行）

## A. 现有保存词先行

入口为 `source/RUN_SAVED_DIAGNOSTIC.py`。只消费固定 SHA 的原 `QUALIFICATION.json` 与 `PARTIAL.jsonl`，不读取 PCM/checkpoint，不加载 Torch/NumPy，不导入旧项目。新输出位置必须绝对路径且不存在，文件用 `xb`，文件和父目录 fsync 后全文回读。原 source、两份 input 的全文身份前后核同；root review 需绑定完整四个新源码文件、CPU、输入和输出路径；其中 `renewal_partial.py` 仅做身份核验，本次不导入或调用。

固定四个 root-review 布尔值由 root 审读后填写；本包全 false。`no_new_model_execution_authorized=true` 的含义是明确本次只授权新的有理标量诊断，模型执行仍不在授权范围，不是反向双重否定的执行许可。

完整合同：8 pairs；16 新平方根包围；128 固定区间收紧；独立 verifier 不做 isqrt/exp/log/根求解；0 模型、0 Tensor 加载、0 AD、0 训练、0 native。单 CPU、AS256MiB、normal512MiB、工作30秒、关闭绝对45秒、外部60秒、CPU20/25秒、单文件4MiB、最多10输出文件、开始前可用磁盘至少64MiB。当前 source AST-only，actual 全 null。未来 NORMAL_DRAFT 的 CPU/路径/review SHA 未填写前不能 dispatch。工作软超时进入失败关闭；CPU硬限、关闭硬退出或外部杀进程可能没有最终RESULT，已fsync的REQUEST/pair前缀及外部原process/logs必须保留，不能假称所有终态都有完整RESULT。

输出必须保留所有原终端 gate、四项带符号 mean 差、risk 差、完整区间端点、原 AD 的区间内/外诊断以及三个恒 false 范围字段。结果只可称 `COMPLETED_SAVED_SCALAR_DIAGNOSTIC`，不得称原模型资格 PASS。

## B. 私有保存张量先核身份

`PRIVATE_DATA_READBACK_REQUEST.json` 列出 5 个原 speech/input 文件和全部53个语音 saved Tensor。先取得14个最小调查 Tensor（18,313,412字节），可核：原模型/head/方向、实际批次、两个模式 base、AD.head、AD.paths、LOCAL.head、LOCAL.paths。原 input manifest与PCM/checkpoint五件合计身份同清单。完整53个语音 Tensor合计65,648,546字节；重复内容允许同字节引用，但每个逻辑名称须保留映射。

只读运输必须先整 SHA/长度/EOF，不用文件名推断同一数据；Tensor 加载是后续独立授权，不在本包执行。原 source 里的 base artifact 没有完整每帧 rate/cache 与外部 stack seed，因此不能从这些旧文件恢复不存在的细节。重新捕获它们需要明确的新前向，不可叫纯保存读回。

## C. 可选择的新有限模型诊断

本节仅完整执行设计；尚未实现 model exporter/独立 Tensor reader，不能按现有 scalar normal 直接运行。

固定原四样本、原 checkpoint、原 learned 初始化 head、原 two modes、原 NDU 和原质量函数；不换语料，不训参数，不调 seeds。每模式的四个方向为：原 head.weight 预定方向、原 head.bias 预定方向、原保存 AD.head.weight 的单位方向、原保存 AD.head.bias 的单位方向。后两项明确为事后诊断方向；若其保存范数为零/非有限，报告该方向不可构造并整体不伪通过。

原方向保留 h=2^−10、2^−12；新对齐方向预先固定 h=2^−8、2^−7。不能看到结果后扩步、重采样方向或挑一项报告。参数正负扰动都以同一个原 W 为基，逐项保存实际位移而不是只保存理想 h·d；原 W/head 的完整恢复位词必须核对。

有限调用上界：

| 操作 | 最多次数 | 明确范围 |
|---|---:|---|
| 完整语音前向 | 36 | 每模式1baseline+16扰动端点+1恢复 |
| AD | 8 | 两模式各 terminal/explicit/local 三次，另至多一次外部 stack-seed捕获 |
| 原 NDU scalar forward | 36 | 仍原80轮，每次残差门不变 |
| scalar bisection | 2,880 | 36×80；无自适应追加 |
| 训练/native | 0 / 0 | 不调用优化器或native |
| 完整 block events | 18,432 | 36×原每次512 |
| dense MAC 计量 | 189,923,328 | 36×原每次5,275,648；非全部机器指令数 |
| 原计量输出 Tensor 字节 | 4,718,592 | 36×131,072；不是总证据存储 |

旧八项原门全部重验并单列：pair>8e−12、原机器 ulp 下限、相对误差≤0.002、原绝对门不变。新对齐方向也使用同门；新方向通过不能追溯改变旧八项失败。完整八个 head-group×mode directions 共16个pair、32个端点全部保存，包括未分辨和反号。若实际新增模型成本与固定计量不符，失败保全，不裁图。

此外每 baseline 捕获两层所有实际 dt/hit/保存 d_b,g,d_a、每帧 b/ready 和对堆叠状态的外部 seeds，明确它们与已传播 state adjoints 的区别。第一层 seed 包含第二层和 readout 的真实下游贡献。两模式×两层×四样本×32通道最多512个 channel，每channel最多64事件。`renewal_partial.py` 只对这些原词作固定系数有理组合，全部调用最多512×(12×64+16)=401,408个声明的标量算术上界项，另加导出/验证有限比较；可以给1,000,000硬帽，但必须将真实实现计数器接上后才准入。该上界不是CPU保证。

资源建议保持原单CPU/Torch单线程，whole model work≤180秒、whole tree≤240秒、close≤60秒、normal600秒；AS16GiB只表示单进程地址空间，不能伪作聚合RSS。根必须重新审当前环境和外部实际memory enforcement；内存/文件帽触发即保全失败。新每文件≤4MiB、证据总≤128MiB、output new key/root；若固定完整证据超过总帽，报告失败而不裁掉Tensor。

## D. 判断与后续修复的分流

1. 若新标量包围与原 U 差有明显偏差，但 y 的网络变化正常，优先研究原 scalar 数值消减；不改目标，不把根残差诊断当机器界。
2. 若逐帧保存矩阵/seed 明确显示长递推丢失初态，且对齐方向也无法在原门内测到，原模型资格仍失败。可以另注册持续上下文或记忆时间尺度的新模型，保留 state-only decoder 与全部质量/Stop语义；这不是旧源码 bug 的同字修复。
3. 若 scalar 和 recurrence 的独立保存关系暴露具体 wrong-parent、漏seed、状态接线错误，按精确差分修新 namespace；不能只去掉失败检查。
4. 若只有新对齐方向通过，结论限于那些新方向/两步长，不能声称全部方向合格或模型质量提升。

以上分流均是未执行前的条件；现有证据不选定其中某个未来结果。
