# 从已接受 owner 开始的两次全局 J 单步迭代

## 1. 冻结范围

本包是独立新实验族 `ndu.shared-W.iterative-J.two-proposals.v1`。只写源码，尚无实际运行。旧三臂、58b6 同点、V5 两 F、V6 十 R 和所有旧失败均保持原字。根线程完成独立源码审、真实资源与输入复核后，才可启动唯一的新 normal。

“全局 J”指当前固定两开发行、每行 Stop 加八个 paid child 的完整递归目标，不表示所有参数、任意输入、任意时域的全局最优。没有新的 held-out 数据、foundation 模型训练或外部模型部署。

起点是 NDU-only 已真实接受的本地 W 文件，而不是外部系统已经采用该 W：

| 原件 | 完整字节及 SHA256 |
|---|---|
| 原 TRIAL RESULT | 8664；`a764eacf2685aa9c55ee7e88a21eb7b2e2a47524b7f14d5479c7ece40faa04c5` |
| 选中 W，F32 little-endian，768×512 | 1572864；`4418e8d455b108077c6b60a1da05ab8fe8573012f4e45176ab1df0b4e4fb3433` |
| 独立 TRIAL reader RESULT | 5996；`55b570567911c10da1645f5b180ae5c4fa9d49029260642cebf792ccd8c1bc2a` |
| 原 PROJECT RESULT | 13100；`1819b5e7a233001ea2cc244c1c3821cb4d4a42d907d6982ac4a1bffc993348a4` |

原件在 `provenance/accepted_origin/`；完整 normal 封套保留 u64 原文本。起点生产者 job `1a2be255b14-49c7-bfe9`，独立 reader `1a2bea0e895-49c7-d3af`。新程序核实际成功、全流 EOF、收据和保存的独立读回关系；不声称重读所有旧大型 archive。根 review 必须另给它已核过的完整来源记录。

## 2. 固定输入与唯一可训练对象

观测、两行顺序、原23块base、kernel、原11块downstream owner/control、native binary、旧已曝光三份export、外部效用与原费用固定。绑定从实际已接受 TRIAL 逐项继承，不替换同形状数据。

唯一新 owner 是 `language_model.embedding_projection.weight` 的393216个F32词。固定塔 H/mask 来自两次实际成功V5 F完整journal，核原ticket、共享旧W、每模式完整tensor及packet。新W经过真正八次Linear、八次pool生成新ticket；原F ticket不重发、原Torch图不反序列化。

F来源仍为 `08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a`；V6精确缓存删除转移来源为 `3e7cd4b459033deaa4e36bbb0fe4515db5c2812b175ae1559b289a74458a0553`。准备环境来自实际V4。新程序不执行旧R，不借旧embedding bar。

## 3. 一轮实际顺序

1. 当前W产生两个新的cached projection值，八输出共享一个真实Torch Parameter。
2. 当前raw/unit词须等于上一已接受端点。随后新值生成完整N2；初始化、400state、raw/output carry、actor/event、paid branch、cache与预算沿原GC函数。
3. 实际输出组成18 bundles/72 payload；全typed/word readback通过后，才由新endpoint scope读取原三份已曝光export。它们仍是监督开发目标。
4. 原hard codec/reward、native C0、费用、raw J和normalized gross H完整重算。当前五个scalar词须等于上一接受端点，在反向前不符即失败。第二轮还核上一新trial的完整output identity及payload pins。
5. 当前点原五列GC reverse只消费一次，全部原件保留；仅J的两行embedding bar进入W训练。一个新Torch VJP消费八unit输出，无额外除二。
6. 固定dyadic20 J-only proxy、固定步1/16、F32落点。精确原J-bar词点积实际F32位移须严格正。零proxy、无词变化或非正点积均HOLD并停止；不改步、方向、精度，不重试。
7. 当前scope全关闭后，候选W重新八Linear、八pool及完整新N2。72seal、旧target释放、五列值、native QUIT、数量门和全typed关闭成功后，才允许写选择记录。
8. F64词作精确有理解释，仅候选J严格大于当前J才接受。四H全部差异报告，不设floor。拒绝保留当前owner并结束。

最多两轮、两个proposal、两个owner更新。第二轮只在第一轮接受后发生；不重启旧native handle或重复消费旧tape。

## 4. 导数及目标边界

GC reverse是当次hard payoff held-fixed的条件伴随，穿过actor、event、state-dependent固定ψ、物理状态和input/initial两个embedding分支；没有hard codec路径导数。Torch为新F32图VJP，F64 seed转F32明确保全，不是完整IEEE或硬输出函数导数。

proxy正点积只是候选过滤，完整实际硬端点决定改善。状态变化造成ψ评估变化不自动表示外部质量或偏好校准成功。定义与一次ψ链见 `THEORY_ZH.md`。

## 5. 失败与采用

完整HOLD是非改善结果。域门、环境、再现、native、codec、资源或保全失败不能改称HOLD/成功；保留已耐久前缀，无自动重跑。第一轮已接受而第二轮失败时，已完整关闭的第一份SELECTION是局部事实；整个normal仍失败，根须独审，不能自动外部采用。

RESULT的 `normal_and_independent_saved_archive_admission_pending=true` 如实限定生产阶段。根另核normal、全ZIP及独立保存图。任何情况下不修改原模型checkpoint、旧包或外部配置。

## 6. 入口

科学入口 `source/run_once.py`；`controls/INSTALL_SOURCE.py` 只安装源；`controls/BUILD_METADATA.py` 只生成草稿/请求。具体路径和缺失门见 `ROOT_EXECUTION_ZH.md`。本包不执行历史词资格、FD或额外优化器验证。
