# 共享 policy 的首次完整参考训练：正常完成，候选质量未过门

## 实际结论

本次独立本地 profile 完成固定 115 参数的两组训练，各 96 次 Adam 更新。八项完整共享链方向导数检查通过，最大绝对差为 3.264402311832504e-12。两组的所有 97 个已保存迭代均未满足原数值可行门，故按原先固定规则保留最后一次作为诊断候选；两个候选都未采用。完成训练程序不等于闭合质量约束。

正常启动 bf8128 / session 88188，正常终态 cfce85、exit 0；总 CPU 3.438799784 秒、从实际 Linux 进程出生计算 wall 3.496654666003451 秒。五件原件共 934508 B，均已全文读取、核对原进程所报大小/SHA，并正常 Git 创建与全文回读。检查计数 77662 不是独立样本数。累计 227 cohort、16488 policy-node forwards、1888 recursive-root evaluations、16 finite-difference evaluations、192 Adam updates、6144 dual-row updates 和 144 整数 node allocations。

## 执行身份与方法

固定 d4d4e146ae36ed46f63f2a5f906c1d1e66a6c19a 数学源码原字，SHA256 9a806729d083dd515509f4477aedb7e7110fb2471f07b82e439a8be3ba0c7f95；固定 670503 B 原 ZIP，SHA256 74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d。修复前 Colab 在观察域准入失败，0 梯度、0 优化的历史原样保留。

本次实际为 Linux / CPython 3.12.16 的明确本地 profile。没有调用云环境准入，也没有伪造 Colab attestation。原数学函数未修改，唯一预算全局赋值为真实 Linux 进程出生时间。工作门为全进程 CPU 32 秒 / wall 45 秒；实际硬限制 CPU 45/46 秒、AS 1 GiB、FSIZE 4 MiB、NOFILE 64、CORE 0、单 CPU affinity、nice 15，alarm 58 秒。未声明专属 cgroup 或整体账户资源限额。独立静态审阅完整比对入口与冻结 main 后才由 ROOT 执行一次。

八训练根、每根九决策节点与 73 叶；完整公开历史用于递归分组，22 个 F32 actor 特征按自身域核对。原 32 条 κ、常量质量/精确支持门、数值余量 1e-10、两组相同初始化、Adam/dual/box/cap、训练内候选选择均保持。没有开发数据、额外迭代、整数后验重选、Torch/生成器/codec 调用、完整 checkpoint 创建或部署。

## 实际目标值

下表均是同一保存物理目录上的八输入平均。新候选的整数行由“参考 binary64 forward → p 的 F32 表示 → 原 Hamilton 16 票”所得，不是新一次 Torch 运行。

| 法则/候选 | mean | recursive mean−Var/4 | implicit cubic | 原质量门 |
|---|---:|---:|---:|---|
| 保存的真实原 NN D16 baseline | 0.7223275422202278 | 0.7213766511425809 | 0.5935079128068687 | 32/32 |
| mean 训练后参考整数候选 | 0.7574842711110534 | 0.7567912948039753 | 0.6410850103675865 | 29/32 |
| implicit 训练后参考整数候选 | 0.7574843351312666 | 0.7567913608908132 | 0.6410850621123358 | 29/32 |

连续参考初值为 mean 0.7213413622399509、implicit 0.5922500560964971，均数值不可行；它和已保存真实 D16 baseline 是不同 law。mean 训练第96步的自身连续目标 0.7588132702434057；implicit 训练第96步的自身连续目标 0.6430067222878808，也均不可行。不能用提高的目标值抵销质量底线违反。

## 精确违反行

context 索引仅用于审计，训练 actor 不获得这个私有索引。模态顺序为 text/image/audio/video。

| context / mode | mean 候选的精确 margin | implicit 候选的精确 margin | 原 baseline margin |
|---|---|---|---|
| 1 / video | -7919/40910192640 | -1471/12032409600 | 0 |
| 2 / video | -253583/136367308800 | -734153/409101926400 | 0 |
| 3 / image | -2911/8522956800 | -2911/8522956800 | 0 |

每个新候选的三项违反约在 1e-7 至 1.9e-6。其他 29 项通过，包含原八个 text 常量支持行。对于这些 baseline 恰活跃的行，按整段 episode 混合 baseline 与任一新候选，margin 等于候选权重乘负 margin；任何正候选权重仍不可行。这是精确线性期望结论，不能靠把混合权重调小宣称闭合。

## 方法学诊断与下一项

两个末迭代最大 dual 约 6.27e-4，远未触碰 cap 128。因此本次证据不支持“cap 已饱和造成失败”。当前原质量差只有微小量级，直接用 raw margin 更新 dual，且 raw 质量梯度也处于相同微小尺度，可能使约束在固定计算预算内作用不足；这一解释仍需新的受控比较。它不证明当前共享策略类存在可行连续参数，也不证明增大迭代数能解决问题。

拟议下一方法使用每条原质量行的完整 73 叶范围 s=max Q−min Q。s>0 时用 C/s 作对偶预条件、先以精确有理数形成 (Q_i−κ)/s 再进入浮点，以减轻接近1的数值相减；s=0 的精确支持行保持。正数缩放保留原可行集合。仍按原 raw κ 和原质量门判定候选，旧失败保持独立。此举改变优化几何、dual 单位及 cap 的 raw 含义，是新方法而非同轨迹重放；本报告时尚未执行。真实 Torch、全生成、开发泛化和共同 encoder/decoder/stem 训练仍是后续独立门。

原件：ADMISSION.json / GRADIENT_CHECK.json / TRACE.json / CANDIDATES.json / RESULT.json；正常完整回执 ROOT_NORMAL.json。源码 run_local_reference.py 与 CONTRACT.json 共同固定了本次入口。
