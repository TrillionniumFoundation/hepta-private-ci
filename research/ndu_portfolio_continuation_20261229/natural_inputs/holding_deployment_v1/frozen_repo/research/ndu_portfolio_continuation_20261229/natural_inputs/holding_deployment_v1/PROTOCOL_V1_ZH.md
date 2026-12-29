# 新持有费用目标下的实际部署对照 V1

## 阶段与固定问题

接续 holding_exchange V2 已完成的数学资格：source freeze `1900c12bb6b4a0bac626fd3af6afafae91e7563814e1a08ca31d01873219f54b`，qualification `d2090a6e0484af682b679c8755e0a386875b7fd25bbbeb05a6f9b891ee8a5bfe`。本阶段使用新目标，不改旧 completion、native 核、模型或未运行的 holding V1。三个预算与三个历史输入都已成为开发观察，本次不是新持出泛化证据。

固定执行全部九政策乘三预算，共 27 个完整实际轨迹：native_ndu；text-image-speech、text-speech-image、image-text-speech、image-speech-text、speech-text-image、speech-image-text 六 priority；greedy_completion_per_remaining_mac；all_wait。预算依次 1000000、1300000、1610000 MAC，其他三轴与 80 次 owner quota 不变。固定基线算法原字节继承，不根据新结果选择。问题是新目标是否消除满足原数值门的 native 策略中的 WAIT-A 逆序，以及完整计入规划费用后的九政策比较。任何基线胜出、数值门失败、运行失败均保留，不以 native 胜出为通过门。

## 精确目标与理论条件

S=10^10 ticks/CU，H=36，实际 binary64 参数 delta=1、rho=.02、lambda=.005、beta=.1、M=4、R=.02，原 generation gap 门 binary64 1e-8 不变。每个原声明阶段 j 的整数增量资源价格 c_j 对应 w_j=ceil(exact(delta) exact(rho)c_j)+256。h(p) 为所有声明剩余阶段权重之和，包含当前预算无法完成的阶段。每个生成 slot 开始收 dispatch+h(p)+该动作原增量价格；WAIT 增量为零。setup 和终端 cleanup 不另收 h。

七类权重为 text.initialize=2245409、text.advance=55025、text.readout=259、image.initialize=585185、image.readout=143265、speech.initialize=1458977、speech.readout=593697 ticks，按原阶段次数重复。初始 h=5856052 ticks；最坏 slot fee=119113652 ticks=.0119113652 CU，处于原 R 内。终端损失、cleanup、四轴物理费用和合法性不变。holding 是声明偏好，不是物理成本、真实耗时、自然质量或失败概率。

负域隐式逆 g=H^{-1}，H(u)=(1+delta rho)u+delta lambda logcosh(u)，满足 g'>=1/A，A=1+delta rho。共同成功轨迹、相同后继 continuation 与核、无新信息、合法相邻交换及开始状态收费下，WAIT-A 改 A-WAIT 的初值改善至少 (D-delta rho c)/(S A^(k+2))。V2 已证明旧图 quota 交换并核全 4628 合法 pair；256>S epsilon A^36，故任一相邻逆序违反 generation epsilon 最优性。新观察用 Fraction 从原价格表独立重算 ceil/余量，不把样本浮点差当证明。setup 前缀改变完整值，generation 结论不等于完整费用最优性。

## 源码与新绑定

`frozen_contract.py`、`exchange_core.py`、`holding_profile.py` 及元信息逐字继承。新 `contract.py` 显式复用原合法性/物理 API，只替换带 progress 的 slot fee、新 cost schema/objective，并绑定父目标摘要与 holding 源/实际资格身份。新旧目标不可混用。

`phase_graph.py`、`dispatcher.py`、`value_audit.py` 将 fee 接到实际开始 progress；value audit 另报告 generation intervals。`qualify_control.py` 增加 holding 观察与新 freeze/schema 门。`baselines.py`、`native_codec.py`、`native_runner.py`、`runtime_checks.py`、`validation.py`、`preservation.py` 均原字节继承。`DERIVATION.patch`、`INHERITED_IDENTITIES.json` 固定来源和差异。图拓扑预计仍为 248/521、971/2000、2187/5584 states/edges；新费用/绑定必须实际由新源生成，禁止使用旧 stdout。

## 执行、完整费用与实际门

每 run 建独立 shared owner/模型状态；先准入再实际调用。setup 只生成纯元数据图，native 只解 36-slot generation。原数值门未过则该 run 失败，不能偷偷换成 oracle/基线。全部 27 run 返回或失败后，才构造三个 38-layer 离线审计图。每个 audit 根的九条边各收一次已冻结 setup_fee=10000000+实际部署 completed_operations ticks；baseline W=0。后继各含该 policy 已提交的 36 个实际 slot 和原终端值。audit 自身 W/wall 独立计量，不反馈动作、不回收进 setup。

原 native 二进制 23645016 bytes，SHA `ca7ae31b490aa7e9cde54610768b0a061e97208f978778df01f3949c871e5321`；内部 30 s/10^7 累计工作单位、40 layers/128 states per layer/4096 total states/16384 edges 固定，M4/profile 不变。单次 host deadline45s；原整树 supervisor/subreaper/cgroup 门继承。不得因新目标超时、工作门或 residual 未过提高限额或重试科学。

先保存各 run 私有实际 payload/emission，再断言。公开保留实际 action/progress/fee、measured/reserved 四轴、owner frontier/binding、state/emission digest、原生 stdout/receipt。新 `holding_validation.py` 独立核全部图边和实际 slot 的开始状态费用、绑定、Fraction 余量；native 若有 WAIT-A 逆序，qualification=false，仍保留其余预声明 run。基线逆序不构成执行失败。无逆序不证明自然质量改善。

原 16 个绑定/格式/权限/工作门/最优-policy 矛盾坏输出探针保持，均不执行模型。原 admitted image first-linear failure fixture 只跑一次，保留报价预留、实际进入模型 1 次、owner 操作 3 次、poison 和 retry 前后 meter 不变。它不属于成功有限模型或 27-policy 比较，不退款、不重试物理调用。旧私有 codec 规范保留，含 timing 的 physical history 以有限 JSON 字符串保存。

## 资源、保存与固定解释

0 training；原历史 checkpoint/input。science 最多 2 CPU affinity，Torch2/interop1，2 GiB 每进程地址空间与整 cgroup 内存硬门，240s 整树期限。正常 Colab/Kaggle admission 优先；无合适 profile 时由唯一执行方按授权隔离 ROG 并保存真实 route，不把 CLI 拒绝称作云科学运行。transport/RUN_FREEZE 需独立冻结和根审，本 source candidate 不启动模型/native。

原输入、模型、PT/tensor/SQLite 留 private。公共只含白名单数值/源码/hash。源、输入和 native 在前后核身份；新输出目录拒绝覆盖。数值输出 DENY_ALL 不产生执行授权。异常、stdout/stderr、部分进度和已知状态先保存；失败不删样、不改目标。再执行需独立版本和审查。

功能通过要求 27 个执行、实际费用/共享预算/reference/输入不变/RNG/poison 门全对；三个成功 native 过原 gap 门且无 WAIT-A 逆序；完整九条 audit 值绑定一致。失败 run 不造合成成功值。每个 baseline 报 outward native-minus-baseline interval，分列 native-better、baseline-better、无法判定，无必须获胜门。完整 generation 和 setup-inclusive 值、最终 W、wall/hook 全部保存；累计费用和调用数不换算未测物理延迟。研究仍限三个独立历史请求，未加入共同语境 encoder、video、自然质量、随机 joint kernel、连续高维 NDU 或正式生产 policy。
