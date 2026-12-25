# 固定 1103 的单次 selected-leaf root-moment 训练候选

## 范围与当前状态

本包只新增一次 joint / seed 1103 / 600×64 的训练候选。原 mean-utility、完整 root-moment 两次对照及其实际结果不改、不重跑；它们的完整 PAIR_RESULT 原字节作为身份输入。新训练尚未执行，结果、速度与物理接受结论均未知。
原 selected_leaf.py 和实际十二项测试保持原字节。该实际 H 为 1a2ac4f9fa0-d253-24b20，正常退出 0，12 个预先固定测试通过；它不是本 fit 的 600 步资格，也不覆盖任意改形模型。
本包不新增训练数据、不用外部 USPS、不择种子、不择步数、不依据结果调 proposal。512 cohort 仅用于核对原 1078 训练表的完整 x/target/label/id 前缀，并非 holdout。
原三 NPZ、原模型/训练/common 源、原 Adam 参数、归一化和叶成本逐项复用。原两次对照的批次 SHA 为 a2e6554ac42e14a717424757aa9cdae593bdb6251eb8a1beca990f10a25dab32，进入 fit 前及结束时核同。

## 估计量及实际调用图

对当前固定 batch 的每个输入、每条路线 r，独立抽一个合法叶 L，使用 frozen core 的整数计数 q_r(L)=count/2^20。五条路线各一抽，路线结果相加，不能再除以 5。
记 h_l=p_l exp[-5(g_l−5e−6 c_l)]。每输入估计量为 Σ_r h_L/q_r(L)；loss 是 64 个输入的均值。给定当前参数和 batch，若抽样按该全支持 q 进行，理想实数算术下 E[估计量]=完整 M_batch。
proposal 为固定 balanced_counts(64)，无自适应/额外 pilot，分母无梯度。叶随机流单独为 CPU torch.Generator(seed=1401103)；batch 仍由原 NumPy seed 1201103 产生，且完整原字节相同；程序也核全局 Torch RNG 未被改动。
路径概率与 reward 全图保留：∇h_l=exp(-5R_l)[∇p_l−5p_l∇g_l]，叶成本 c_l 固定，但成本仍通过 p_l 贡献梯度。各访问节点的 token/action softmax 保留该节点全部合法选项；不能只对选中叶归一化。
每次更新直接访问选择叶的依赖，不调用 model.tree/objective/draft 后再筛叶。draft encoder/head 在该 batch 内共享；五路线的后续网络按实际选中 token/context 计算，25 个线性算子逐一记 attempted/returned MAC。
完整树只在训练开始与固定第 600 步结束时由原 train.score_training 计算，作为完整初末评分；这些值不用于选择 proposal、叶种子、训练步数或候选。
这里的无偏等式是有限和/自动微分图的实数公式。F64 算子形状与舍入可以不同；十二项测试仅给冻结有限例的值/梯度数值对照，不证明每个浮点梯度等于完整树的机器期望，也不假设 Torch/libm 正确舍入。
固定一次 seed 的实测轨迹不保证抽样频率精确均匀、每步改善或最终结果优于全枚举。对预先固定的 batch，只主张叶抽样相对该 batch 的条件等式，不把这一条固定记录当作对完整 1078 输入梯度无偏的统计实证。

## 形状缺口与本训练的单独门

peer 发现公共 v1 API 的真实预算缺口：同一 JointLowCost 实例若将 encoder.0 参数替换为 CPU F64 的 (262144,128)/(262144)，原 _model 没有形状门，B=1/五路线各一的 32768-MAC plan 不能阻止首个 linear 执行 33554432 MAC，随后下一层才因不匹配失败。这是静态可触发的反例，不是十二项实际测试失败。
该公共 API 修复及独立回归由另一个新版本处理。本包不修改旧 selected_leaf.py，不以十二项已通过来抹去此缺口。
新增 training_shape.py 仅用于这个封闭 fit：精确 JointLowCost、精确 ParameterDict/Parameter/Tensor 类型、18 个完整命名参数集合及每个形状、三 buffer 和两节点模块树必须一致。首次前向前核，600 次 Adam 返回后各核，最终完整评分前再核，共 602 次。
模型由原 common.initial 从全 SHA 固定的三原 NPZ 新建；原 constructor 已按 GENERATOR_SHAPES 及 alpha=(96,3)/beta=(3,) 验证。参数和模块不会作为外部可变对象交出。原 Adam 只更新这些 Parameter 的值，源中没有替换参数/模块的操作；每步形状门再次确认这一不变量。
新 fit 的 18 组初始参数字节也与两个已完成对照逐项相同，固定 buffers 在末尾逐 Tensor 相同。训练专用 guard 不声称修复任意外部调用公共 sampler 的所有情况。
selected_train.py 是保留的前置草稿冻结 blob；实际仅装配 selected_train_checked.py。FIT_GUARD_DELTA.patch 逐字记录新增门，前置版本和原实际十二项从不回写。

## 工作量与限额

| 范围 | 预先固定成功工作量 |
| --- | ---: |
| selected 更新 | 600 次；每次 64 输入、5 路各一叶、25 个线性算子 |
| selected 线性前向 MAC | 1,258,291,200 |
| 原完整初末评分线性 MAC | 1,393,707,392 |
| 本新增一次 fit 总线性前向 MAC | 2,651,998,592 |
| 同原完整 root-M fit 对照 | 26,216,696,192 MAC |
| 新显式 moment exp | 192,000 更新 + 689,920 评分 = 881,920 |
| 反向 / Adam | 各 600 次，不冒称免费 |
| 形状门 / 全量评分调用 | 602 / 34；全量评分覆盖两次 1078 输入 |

表中的 MAC 是训练计算，不是每条物理生成路径的成本。原路径成本 6080/9568/14496/11296/14496、物理预算 18000 与 fee 均不变。既有两个对照耗费仍属于完整研究记录，不因新增候选而扣除。
MAC 不包含反向、非线性、归约、参数检查、Adam、复制或 I/O。运行会保存实际 wall/CPU/峰值 RSS；源阶段不报告实测加速。
工作截止 7200 秒、收尾 7260 秒、外层 H 7320 秒，2 GiB、CPU 200%，2 Torch threads/1 interop。单次调用中尚未返回的 native 工作由 H 限制，不能假称逐 Python 截止可中断全部 native 算子。
复用原 recovered_runtime.Reader：14 个关键文件首末完整 SHA/stat/link 核验，实际结构预算为 28 opens / 1002 read calls / 998606496 returned bytes；原三个 primary 文件的首末读取另保留。703 文件/全安装树并未在此重新资格。
入口具名 source/input/证据检查正常 46 次，最多 64 次、32 MiB 预约；AUTH ≤65536B 时实际返回上界 17818464B。两类明确计量的读取合计上界 1016424960B。原 common.arrays 的 ZIP/解码和原输出 manifest 读取不属于这两个计数器，保持单独范围；不能将它们写成零成本。
selected_work.jsonl 最多 600 行、每行 32768B、总 19660800B，逐行写后 flush/fsync。外层 RESULT 上限 4 MiB。原 NPZ、updates/attempts、manifest 继续原函数；没有声称新增了通用磁盘/总输出 owner。

## 失败、来源与执行边界

先锁首错和已发生费用，再保存有界失败信息。caller 从调用前持有 fit_work；未返回 fit 也保留 sampler、逐算子、反向/Adam、当前 step、已完成更新、未完成日志及 shape 门的 attempted/returned。
原 updates.jsonl/attempts.jsonl、原失败梯度或 checkpoint 文件保留；新 selected 日志另含已返回 sampler 的完整随机 words 和 64 个 moment 估计值。sampler 若内部中断，只保存该 API attempted/returned 与已知字段，内部部分 draws 数量保持未知，不能补成零。输出路径全新，禁止自动重试、覆盖失败目录或复用失败结果。
完整评分只在调用外记录计划量及返回，不捏造失败全树内部已完成算子数。numerical_completed 只表示内部计数/评分已返回，不代表 RESULT/manifest/末次来源或 H 成功。
入口首末核所有具名源、三原 NPZ/cohort、完整旧 PAIR_RESULT、实际十二项 RESULT、AUTH、自身、profile；本次 14 关键运行库也首末核验。形状/费用门、源变更、日志/收尾失败全部导致实际非零。
外层 H 的整数退出码、complete/durable/terminal 和双 EOF 是最后必要门；即使保存 RESULT 后 stdout/截止失败，也不得将早先 saved passed 改读为完整成功。
SOURCE_FREEZE 是 Root 的固定物化/发表清单；入口依据固定 profile 和 AUTH entry pin 逐名核全部 payload，并不额外将 freeze 文件本身作为运行时 gate。REFERENCE_PAIR 为已有原件的原字节别名，MF 提供原正常引用，不要求重复发表 938 行历史正文。
新请求只有一个 fixed fit。Root 填入已存在的三 NPZ 目录、cohort 和新 AUTH SHA 后独占派发；本包没有 H、host、import、AST 或训练执行。后续物理 q+、认证 CE、ε 鲁棒/外部评价另立真实结果，不由 F64 训练 loss 或十二项资格追认。
