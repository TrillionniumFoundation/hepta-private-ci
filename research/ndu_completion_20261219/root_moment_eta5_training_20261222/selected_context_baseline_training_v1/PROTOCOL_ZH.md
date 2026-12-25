# 固定上下文 baseline 的 n1/n2 训练候选

## 状态
仅不可变源码，未执行新 fit；CV10 的实际资格字段保持 null，由 Root 取得完整终态和结果后填新 AUTH。Root 唯一发布 ref、物化和派 H。已完成 raw selected/full-root/mean 三对照保留，不重跑。本包只训练原同一 1078 输入的连续 F64 root moment 代理，未接外部、物理 q+、鲁棒端点或认证 CE。

## 固定两配置
顺序 cv_n1、cv_n2，分别每上下文每路线抽 1、2 叶。各自从同一 1103 初始 18 参数 SHA 和原 Adam 开始，恰 600×64 更新；原 theta/actor 学习率、betas、epsilon、weight decay 和 602 私有形状门保持。五路线、完整概率/reward 图和固定成本通过概率的梯度均沿已冻核。
原 600×64 批次 SHA 不变；每配置重置独立 CPU 叶 RNG seed 1401103，批次仍 1201103，不用全局 Torch RNG。相同 seed 不保证 n1 的逐路线样本是 n2 的子集，不同形状会消耗不同流位置；全部 words 留日志。
只报告每配置预定第 600 步终点，初末完整评分各一次；不选胜者/种子/中间 checkpoint。第一配置失败则第二 not_started，无自动重试或替代。

## baseline 与梯度
从各自已经支付的 initial1078 完整评分取 root_moment_eta5 向量，核 f64/(1078,) 与 id 对齐后复制并 detach。没有 baseline 额外模型、全树、exp、AD 或 pilot。
同一上下文的同一个 b 用于全部路线，按原 batch indices gather，不随参数更新、不从当前样本估计。保存 context_baseline.npz；work 首末实际 pin 8624 B 值与 8624 B IDs，逐批再 pin 512 B baseline 值。每配置 604 哈希/341696 B、38400 gather 元素；初始 pin 不可重设。
唯一估计量 raw_M_hat+b(x)*(1-P_hat)。保存 raw/CV/mass 逐上下文值、全部核心与 CV 费用。合法负估计原样 mean 再 backward，不裁剪、不取 log、不因负号拒绝。最终 M 来自原完整评分，不将负随机值当 CE。
条件于历史及同一 theta，固定满支持 q/b/n，独立路线样本时，理想有限概率公式给无偏目标/梯度。F64 舍入/归一化差不假定为零。b=M0 非最优 baseline；CV10 保留标量与梯度方差反例。n2 只减半相同 theta/context/q/b 下的条件叶噪声，不能保证 600 步 Adam 更优。

## 来源门
显式复用公共形状修订 selected_leaf.py（f75077cf…）和 CV 包装（4a1d87d7…），不改原 raw fit 的 v1 核。model/train/common/training_shape、完整评分与 14-critical runtime 原字节不变。
入口核实际 CV10 RESULT 的十个精确名称、完整返回/拒绝/计费汇总、源首末和 freeze。Root 经 AUTH 提供 H 八键及 RESULT pin；这是授权者提供的终态证明，不声称 runner 查询了 H 服务。资格缺失则不能启动。
每配置对 model/selected_leaf/selected_context_baseline 首末实际全读，先记录返回 pin/错误再比较。全部命名输入和关键14库仍在整个进程首末核；不冒703文件资格或整安装树证明。SOURCE_FREEZE 是 Root 物化清单；实际加载由 AUTH→entry→profile 命名 pins 闭合，不声称运行时遍历未列额外目录。

## 成本与失败
全两配置共用原 work/final/H=7200/7260/7320 秒、2 GiB、CPU200、2线程/1interop，不重置时钟。
64 次普通读 = 2 admission + 2×22命名项 + 6原主库 + 12配置内API；返回上界25090026 B、预约25090090 B，仍原32 MiB/64读。另关键库28 opens/1002 reads，返回998606496 B、预约998606552 B；合并预约1023696642 B。底层 NumPy 六次 archive 解码/复制及原保存函数另列，不冒充全部落入该读账。
每配置600条 selected 日志，单行32768 B、累计19660800 B；外层 RESULT 4 MiB。原有限数组 NPZ/dump/manifest 保持，没有新增通用输出 owner，不声称这些写入已计入 journal 帽。正常预期34文件，各配置15 payload+manifest，另批次表和外层结果。
n1：训练1258291200+评分1393707392=2651998592 forward MAC，exp881920，CV scalar1075200。
n2：训练2294169600+评分1393707392=3687876992 forward MAC，exp1073920，CV scalar1843200。
两配置共6339875584 forward MAC、1955840 exp、1200 backward/Adam、2918400 CV scalar。reverse/Adam、验证、复制/gather/hash/JSON/IO 不混为 forward MAC；无免费逆向假设。每配置34原完整评分调用，602私有形状门，公共 selected 入口门另在每次调用中执行。
失败首错和部分账由 caller 保留；结束仍尝试 baseline/API 观测，后错附 cleanup，不替换首错。只有这些完成才写该 fit RESULT/MANIFEST；外层末次源/runtime/截止失败仍实际非零。第一 fit 保存不表示整个两配置任务通过。
原 fit 测时含初始评分/更新/保存/终点评分，设置与最终身份收尾范围另记；同进程固定先后，单次 wall 差异不证明统计速度收益。peak RSS 是累计进程值。
FIT_DELTA 与 ENTRY_DELTA 均对原父源正反逐字重构。新增 cv_baseline 只管理这一张已支付表的身份，不运行模型。所有新增文件仅 create_blob+全文回读，旧源码/结果不改；各实际 H、数值与文件大小待 Root。
