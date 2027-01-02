# D5 精确 selector：实际 native 结果与交付失败分层记录

## 已取得的结果

这次固定输入资格实际完成了 **138 次 native 调用：110 个正例、28 个拒绝例**。数值子进程退出 0，监督外层实际进程退出 0，原进程组已停止；provider 最终状态仍是 **`failed / artifact_contract_failed`**。不能把这次任务的整体交付状态写成成功。

交付失败的原因已经从同一个 provider 原记录中只读查明：请求把 `D5_BOOTSTRAP_FAILURE.json` 和 `D5_OUTER_FAILURE.json` 两个仅在失败时生成的文件声明为必需 artifact。数值和外层成功路径没有生成它们，因此原 artifact manifest 分别记录 `FileNotFoundError`。另外两个实际产物已完整取回，内外归档的 CRC、成员哈希和字节均核对成功。此次整理没有更改原请求、provider 状态、缺件记录或数值结果，没有为修复交付而重跑 native。

在这次执行之前，R0 的过大控制入口被 `code_size_invalid` 拒绝，控制器退出 2、没有取得 provider UUID。R1 只把大清单的传输改为读取此前已观察并核验过的原文件；最终 15 项输入、7 份科学源码、协议和 binding 保持原字节。R0 拒绝及两版准备原件均保存在私密检查点中。

## 精确数值问题和实现边界

输入是 1–32 行 `(u, v, n, t)`，其中 `1 ≤ u,v ≤ D5 = 7,372,800`，`0 ≤ t ≤ 5`，每行正整数 multiplicity，合计不超过 256。网格 `Q = 2^bits`，`2 ≤ bits ≤ 24`；选择区间是 `[Q/4, 3Q/4]`。Fraction 适配器要求约分后的分母整除 D5，超域直接拒绝，不使用浮点近似或舍入替代。

对网格点 `j`，每行正整数分子是

\[
N_i(j)=(Q-j)u_i+jv_i.
\]

候选目标比较使用完整整数 `∏ N_i(j)^{n_i}`；公共正分母 `(Q D5)^{Σn_i}` 消去。导数符号使用独立的有符号整数和，最多 25 次查询后只比较相邻两个候选。平坦目标保留 incumbent；精确同分先取离 incumbent 最近者，再取较小网格点。

实现采用 16 位 limb、每个 limb 放在一个 u64 槽中。证明界为：导数乘积分母小于 `2^1504`，有符号和的幅度小于 `2^1488`，目标乘积小于 `2^12032`，三对角乘法单列中间量小于 `2^34`。目标缓冲区保留完整 752 个 limb，没有截断到低位。输入、输出、工作区分别是 **1,088 / 512 / 22,336 字节**。

本次使用固定 `TrillionniumFoundation/Hepta` 提交 `dc7c2d68440cc030426054e19665b6f20a85290a` 的正式 direct parser / emitter / linker 和 borrowed-buffer ABI。原 canonical 程序包含 14 个函数、92 个块、677 个含终结符的操作。原验证回执明确没有宣称 backend refinement 或整门语言健全性证明。本次也没有 Rust 集成或 selfhost 固定点资格主张。

声明的 `t` 和 D5 数值域检查只检查输入格式及数学范围，不认证真实 episode 来源、独立性或当前 owner 权限。任意合法行不能因此被视为真实轨迹。一般 Q4 / Q24 的 `±2^-200` 浮点临界反例在 D5 域外，本次作为 4 个适配器拒绝例保留，未混入合法域正例。

## 实际覆盖

| 检查层 | 实际数量与结果 |
|---|---|
| 所有长度 0–5 的符号历史 | 63 histories、126 component values、1,366 次原隐路径访问（含 seed） |
| Python limb 基础算术参考 | 120 乘法、20 加法、20 减法记录；不是 160 次额外 native 调用 |
| 原完整小网格目标 | 2,637 个精确目标值 |
| 精确 Fraction 适配器拒绝 | 12 项 |
| native 正例 | 110 项；全部 512 输出字节、查询字和符号、两侧完整 752-limb 乘积符合原精确参考 |
| native 拒绝 | 27 个结构／域／长度输入，加 1 个真实 source-output alias；原 source、mutable 和保护区保持原字节 |
| 正式编译接口观察 | assemble 1、emit 2、compile 1、verify 5；entered 与 returned 相等；另有 linker 版本查询与实际链接两条原命令 |

正例的真实网格分布是：Q4 77 项、Q6 12 项、Q8 12 项、Q24 9 项。真实决策分支为：平坦保留 18、下边界 37、上边界 52、相邻候选比较 3。最长 25 次导数查询由 `maximum_balanced` 实际覆盖；最大已保存目标乘积为 11,985 位，小于 12,032 位容量。

保留原 fixture 名称不等于接受其名称暗示：`interior_half_q24`、`interior_off_grid_q24` 这两个原 ID 的实际最优点均是下边界。本报告按保存的真实结果分类，未把它们宣称为额外内部根用例。两个 Q4 同分例和 Q24 `maximum_balanced` 才是本面板实际进入相邻候选比较的三个例子。

输入格式／长度拒绝通常返回 ABI 0、Core `0xffffffff`；超出 foreign extent 的工作区由原 ABI 返回 1，真实 alias 由原 ABI 返回 4。拒绝验证覆盖完整初始字节及两端保护区。内部算术溢出的通用运行故障分支没有单独触发资格；合法域容量证明和本次边界实例不能替代所有未来输入的机器级形式验证。

## 时间、资源与状态截点

原 driver 在写 RESULT 之前记录 14.328568996 秒墙钟、7.233087354 秒自身 CPU；包含原内部闭合 ZIP 回读为 14.901595788 秒。监督外层观察到子进程持续 19.304656132 秒；外层完整归档回读截点为 20.035633135 秒。provider 原 started-to-finished 差值为 20.225656271 秒。外层 CPU 记录为自身累计 1.7355071 秒、子进程累计 12.073753 秒。

这些区间截点不同，不合并成一个模糊的“端到端”指标，也不作为算法加速对照。原冻结限制为 main 240 秒、outer 300 秒、单进程 CPU soft/hard 180/190 秒、地址空间 1 GiB、raw 输出 16 MiB / 1,024 件、closed ZIP 32 MiB。native 不受 VM step fuel 限制；静态 62,300,172 操作上界不是实际指令数或测量结果。外层没有宣称逃逸后代隔离或总进程树 CPU 硬限额资格。

## 原件和公开保存件

| 对象 | 字节 | SHA-256 |
|---|---:|---|
| 原内部闭合归档：839 成员／838 payload | 448,876 | `616eb4d76393c5807e8c718e47881794a2feb32c4978796e676382dc48124530` |
| 原监督外层归档：29 成员／28 payload | 1,884,656 | `ef48195f51b8eff377e3ebab970b5a6ef3328b901fb29f37933ab60e5be4c430` |
| 私密完整 custody：12 成员／11 payload | 2,951,758 | `2bf46f2f50d93fcb04e60570d91ae60895197dd74e9c224f20474b5c22e2ade7` |
| 公开科学保存件：835 成员／834 原 payload | 422,735 | `f8a9a0bdf57ec0daf6a8f565fa1c67f20e7e265004de3a8fa2265a3371ddce85` |

`PUBLIC_NUMERIC_RAW.zip` 保留 138 次调用的全部 828 件原输入、输出、工作区、保护区和调用 JSON，以及原 RESULT、NATIVE_RESULT、REFERENCE_RESULT、canonical Core、验证回执和 TERMINAL。每个保留成员与原归档逐字相等。新增的 `PUBLIC_MEMBER_INDEX.json` 说明来源与每件哈希。公开 ZIP 是去除操作私密材料后的独立包装，不冒称原闭合 ZIP。

完整请求、账户／runtime／kernel／主机路径、环境和原工具回执留在已成功保存的私密 Library 检查点中。公开源码快照 15 件共 147,831 字节，原 authored 状态文档、未执行协议快照和零计数均原样保留；实际运行事实由本报告和 `ACTUAL_LAYERED_SUMMARY_R1.json` 追加记录，不倒改历史。

## 独立保存件复核

`read_saved_d5_r1.py` 已在这些闭合保存件上实际执行一次并退出 0，共 **14,976 项读取／字节／整数／Fraction 检查**。它不导入候选、原 oracle、编译器或 native 库，没有重跑模型、隐路径模拟或 native。其结果是 `INDEPENDENT_SAVED_REVIEW_R1.json`，不是第二次数值资格。

读取器核完整 ZIP 成员集合、CRC 和哈希；15 源身份及原运行 7 源前后绑定；全部原输入／输出／工作区和保护区；每个保存的导数符号及精确 Fraction 值；候选乘积、同分规则、小网格全部目标与最优点；两侧 752-limb 乘积；完整拒绝字节；计数和 canonical 回执绑定。对 63 histories 的检查只重核保存身份、长度集合、访问数与 D5 精确换算，没有重新生成原模型证据。

只读复核命令示例：

```sh
python3 -I -S -B read_saved_d5_r1.py \
  --archive PUBLIC_NUMERIC_RAW.zip \
  --source-directory ../../../tools/hcsn/hazard_d5_selector_20270101 \
  --source-index SOURCE_SNAPSHOT_IDENTITY.json \
  --output NEW_SAVED_REVIEW.json
```

`--source-directory` 应按实际仓库位置填写。读取器只消费保存件；不能凭输出把原 provider 失败改为成功。此次证据支持受限 D5 数值 selector 的原 native 比较结果，不支持真实任务收益、IID episode 资格、训练效果、参数采用、owner 接线或 RSI 完成。
