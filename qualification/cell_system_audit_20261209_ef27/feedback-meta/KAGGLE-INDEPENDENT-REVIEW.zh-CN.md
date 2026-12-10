# 新反馈预算元改进预检：Kaggle 原件独立核验

日期：2026-12-09。结论来自冻结程序的一次 Kaggle 执行及收集原件的只读核验。没有补跑 owner、重新选择 seed、调整阈值或启动确认性 campaign。

## 结论

**本轮应按事前规则关闭当前元改进候选。** 原程序真实完成了两代自应用，但 `M0 = M1 = M2 = (0, 0, 0)`；在三个已登记的新 family 中，M2 与 M0、M1 以及普通七候选 grid 的每一条枚举轨迹都相同。行为差异门不通过，原程序给出的终态为 `CLOSE_CURRENT_META_CANDIDATE_NO_CONFIRMATION_CAMPAIGN`。

两份事前封存的独立核验器全部通过：原件、receipt、有限决策树核验 **35,410 项**；策略公式及嵌套 callback 绑定核验 **9,810 项**；合计 **45,220 项，零失败**。这说明本轮负结果及其账目与封存程序和原件一致；核验通过不表示元改进候选通过。

`(0,0,0)` 是原 `meta_fit.search` 的搜索器配置，决定候选的坐标和步长。它不是下层查询策略的 θ。各 family 实际选中的 θ 见下表。由于本轮生成的三个搜索器配置逐项相同，固定原 `search` 源码、相同 initial 和相同 objective 状态时，三个搜索器本身就是同一个确定性过程；不必把每一代改名视作方法更新。

## 原件、源码与事前登记

| 对象 | 核实值 |
|---|---|
| 完整 tar | 639,050 bytes；SHA-256 `c25006f4dcd68ec0aa3140f63a7ab958ae706cc4813eb67f8f079b0ac83d834d` |
| tar 成员 | 1,513 个成员，其中 894 个 regular files、894 个唯一 regular paths |
| 解压原件 | 全部 894 个 regular files 与 tar 内字节相同，无额外或缺失 regular file |
| 实际 job | SHA-256 `8bfa8f25d53cbf7762240905ac8d0394afcfc51f74e8538b9a33531eb7d1a0b0` |
| 实际 launcher | SHA-256 `3a7910c8cb27aa40ba3550280f4d877eb84ae3599c10c50d3f6206a22aae1278` |
| 启动终态 | `subprocess_status=returned`、`job_returncode=0`、job stderr 0 bytes |
| 冻结 protocol 文件 | 原始字节 SHA-256 `f86ce37262ef5320b59756a35799c671ee50b5f5ac45268646ae026086a3175c` |
| 登记 protocol | 解析后与本地冻结对象完全相等；规范 JSON 编码 SHA-256 为 `dd8ca728f42897639617e05fef7623f06f3f9b77de1d5e797115a225d20ed583` |
| seed commitment | `3aab983141cfe5081ec3fe5a2d6c5a5c995fd9604f4a34f18d27cbb4416af0b3`；与归档 `SEED.bin` 一致 |
| 实际 vendor 源码 | `run.py`、`common.py`、`child.py`、`meta_fit.py` 全部与 Git commit `9994424c0ce73c07d70d6733930e86e60acbf222` 的登记路径字节相等 |

原始 protocol 文件哈希与规范 JSON 哈希不同，是编码格式不同；已比较解析后的完整对象，未发现规则变更。源码核验同时比较了 Git commit:path 的内容、Git blob SHA-1 和登记 SHA-256，未执行这些源程序。

## 实际执行、回放与精确枚举分别计数

| 项目 | 数量 | 含义 |
|---|---:|---|
| 真实 owner 操作 | 450 | 45 个实际 fixture world，每个 10 次 backend 调用；逐条核验退出码、输出、receipt 哈希 |
| 真实 Git fixture setup | 90 | 30 个 Git fixture，每个三次 setup subprocess；额外计入 setup |
| 合计 backend/setup 子进程 | 540 | 450 + 90；不是 540 个独立科学样本 |
| 原 `meta_fit.search` 调用 | 53 | 44 次 development 阶段，9 次 transfer 阶段 |
| 原 search objective callbacks | 371 | 每次 search 七次 callback，包括初始候选及两轮提案 |
| 外层元目标评估 | 14 | 两阶段，各七个外层候选 |
| 下层 policy objective records | 420 | development 336 + transfer 84；逐项绑定 θ、worlds、tag、callback 和外层目标 |
| 已付 receipt 回放动作/查表 | 1,934 | 从已归档真实输出回放，不新增 owner 调用 |
| 精确策略 profiles | 24 | 三个 family × 八个已登记策略 |
| 每 profile 的枚举世界 | 120 | 五元素 permutation 的完整有限空间；不是重新生成 120 个独立真实任务 |
| 枚举 profile 动作 | 6,466 | 已存有限轨迹的数学复核，不是 6,466 次真实 backend 操作 |
| 新确认性 outcome/owner 调用 | 0 / 0 | 事前规则关闭候选后未启动确认性实验 |
| 独立科学确认样本量 | 0 | 原件字段 `independent_science_n=0` |

两份核验器自身的 `source_imports`、`model_fits/training_calls`、`native_owner_calls`、`artifact_mutations` 都为零。验证器运行不是第二次实验。

## 新 family 的完整有限比较

每行都枚举该 family 的全部 120 个 permutation；效用含已登记的抽象查询费用。分数来自精确有理数，不是抽样估计或置信区间。

| Family | M2 选中 θ | M2 与普通 grid 的轨迹差异世界数 | M2 效用 | VOI 效用 | 同信息 Bayes 效用 | M2 的 Bayes regret |
|---|---|---:|---:|---:|---:|---:|
| fresh-family-0-git | `(3,1,1)` | 0 / 120 | `53/75` ≈ 0.706667 | `2617/3200` = 0.8178125 | `2617/3200` = 0.8178125 | `1067/9600` ≈ 0.111146 |
| fresh-family-1-zip | `(1,1,1)` | 0 / 120 | `2691/3200` = 0.8409375 | `181/200` = 0.905 | `35309/38400` ≈ 0.919505 | `3017/38400` ≈ 0.078568 |
| fresh-family-2-decimal | `(1,1,1)` | 0 / 120 | `579/800` = 0.72375 | `579/800` = 0.72375 | `579/800` = 0.72375 | 0 |

| Family | M2 平均查询数 | VOI 平均查询数 | Bayes 平均查询数 | 与 M2 完整轨迹相同的相关普通对照 |
|---|---:|---:|---:|---|
| git | 0 | `109/100` = 1.09 | `109/100` = 1.09 | 普通 grid、zero；M0、M1 也相同 |
| zip | 1 | `104/75` ≈ 1.386667 | `523/300` ≈ 1.743333 | 普通 grid；M0、M1 也相同 |
| decimal | 1 | 1 | 1 | 普通 grid、VOI、Bayes；M0、M1 也相同 |

需要保持两个不同命题：M2 在**所有三个 family** 上与普通 grid 相同；但不存在某一个固定的 zero/full/VOI/Bayes 策略在这三个 family 的全部轨迹上都与它相同。后者并不挽救候选，因为事前门要求它同时区别于 M0、M1 和普通 grid；这三项均未满足。不能把“并非全局等价于固定 VOI”改写成“取得了元改进”。

普通 VOI 的预注册期望效用在前两个 family 严格高于 M2，在第三个相等。Bayes 在同一个可见信息和行动空间下给出精确上界。当前候选没有显示超越这些普通控制的收益。

## 已核实成本及计时覆盖范围

worker 在结果落盘前记录自身 CPU **4.874087455 s**、全部已回收 backend/setup 子进程 CPU **14.568642 s**，该时点合计 **19.442729455 CPU s**，从 imports 后起算 wall **21.572117682 s**。其中 owner 子进程 CPU **14.202741 s** 是上述子进程总数的子集；factory CPU 汇总 **14.568642 s** 又覆盖 owner 和 setup。三者不能相加。

launcher 等待整个 job 完成后、创建 tar 前，记录自身 CPU **0.312875321 s**、已回收 job 及其后代的完整 CPU **19.579571 s**，该时点合计 **19.892446321 CPU s**，wall **21.932264278 s**。这些 launcher child 数字已经包含 worker 及 owner/setup；再次加 worker 数字会重复计费。

后续取得同一次运行的 provider 原始末行 `kaggle-provider-log-0.json`：1,500 bytes，SHA-256 `ff3187cc0214e3d571b33b8a86dc764f8f159b82b3c1c4afbe7cd1a1f00de5f6`。末行的 job、launcher、tar SHA 和 tar 大小均与上述原件相符。压包完成后的 launcher 自身 CPU 为 **0.777768195 s**，其已回收 job 与后代 CPU 为 **19.579571 s**；不重复相加任何嵌套记录，合计 **20.357339195 CPU s**。含压包 wall 为 **22.418076893 s**。

这补齐了该 launcher 计时范围内的 job、子进程与打包成本，没有重跑实验。provider 日志还显示其后进行 notebook HTML 转换；这段后处理，以及平台分配、上传、等待、inspect/collect、传输和本地独立核验，都不在上述 launcher 时段内。因此，22.418 秒不能冒称云端分配到最终取回的全部端到端时长，CPU 数也不是这些外部服务的合计。独立绑定见 `INDEPENDENT_KAGGLE_FINAL_COST_BINDING.json`；初版报告保留在 `review_revisions`。

平均查询数是给定未来 world 的策略反事实成本。本轮为取得可复核的全量答案，已经支付全部 450 次 owner 操作；重复回放或策略少查询并未使这些既有物理调用消失，也未实证证明部署后的云费用减少。抽象查询价格以 `1/256` 为单位，与 CPU 秒、金额不自动等价。

## 科学边界与下一步判断

这是新定义的有限反馈调度模型，调用了仓库既有真实 backend 与元搜索源码。它没有重新使用旧 479-commit final 来作新的确认性证据，也不能冒充此前 receipts 的跨域泛化。

Git、ZIP、decimal 的物理操作不同，但通过公共输出 decoder 后，共享同一个“五个 alias 对五种 outcome 的未知 permutation”抽象问题。三个 backend 不等于三个独立开放领域的智能泛化证明。原始程序也明确没有 cold-private-consumer 操作系统隔离；有限决策树论证采用登记接口的信息限制，不能提升成抵抗任意秘密读取的隔离保证。

Bellman 最优性只覆盖已声明的 prior、费用、观测、动作和有限 horizon。它说明在这些共同条件下任何随机或自改写策略的期望效用都不能超过该值；不说明所有真实任务都被此模型解决，也不说明一般 RSI 不可能。完整理论限定见 `THEORY_LIMITS.zh-CN.md`。

本轮产生了足够关闭这个具体候选的新信息：两代配置未变化，下层行为没有超出普通七候选 grid，且强普通控制已给出更优或相等效用。因此，不值得基于同一候选再消耗确认性大 campaign。若继续提出新研究，需先说明哪项信息、表示、搜索过程或任务族发生了可观察改变，并事前冻结新的比较与数据划分；不能把本轮的 family 再作为未看过的确认集。

当前关闭的是一个失败候选及其核验任务，**RSI 成立、跨域迁移、持续收益与完整工程部署等目标没有因此关闭。**

## 独立核验产物

- `INDEPENDENT_KAGGLE_VERIFICATION.json`：35,410 项，零失败；SHA-256 `2bc681d59af2be6cf2605080264cf7a147a67c243d84cc2e8aa6fe0780170cb5`。
- `INDEPENDENT_KAGGLE_BINDING_VERIFICATION.json`：9,810 项，零失败；SHA-256 `63b2dce57f0d15a41458a698a64ae645220e8e8c98b9a5cdbff938023f5889b1`。
- `INDEPENDENT_KAGGLE_ORIGINAL_BINDING.json`：tar 与全部解压原件的逐文件字节绑定、入口源码及 protocol 比较。
- `INDEPENDENT_KAGGLE_SOURCE_MEMBERSHIP.json`：四个 vendor 文件与固定 Git commit:path 的逐字节成员关系。
- `INDEPENDENT_KAGGLE_FINAL_COST_BINDING.json`：provider 原始末行与同一 tar/job/launcher 的绑定，含压包最终 CPU 和 wall；明确后续平台处理范围。

上述文件均写在 `kaggle_collected` 原件目录之外；封存程序、protocol、阈值和原件保持不变。
