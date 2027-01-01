# T6 静态数学结果：可移植只读复核 CLI

日期：2026-12-27。

## 已完成的交付

新增独立 CLI `hepta-cell-222d-t6-verify-static-portable.py`，接受显式仓库、原局部结果、原全域结果、保留 AD 模块和输出路径。输入结果支持 `.json` 或 `.json.gz`。

实际验证在另一目录的精简冻结源树上完成；AD 辅助模块改名保存，局部及全域结果均以 gzip 输入。全部 **1,089 个最终全域叶区间**重新求值，另完成 **66 次端点、局部曲率、根区间、收紧及一格邻步求值**，总计 **1,155 次 / 13,860 个既有 world 求值**。40,266项检查通过，其中3,360项是保存包围对新算区间的包含检查。

完整数值复核进程 exit0，CPU **62.349109秒**、wall **101.869194759秒**。三个损坏负例均以 exit2 拒绝，全部发生在模型求值之前。原执行源码、原数值、24个冻结源文件以及验证副本的全部31个输入文件均保持不变。

本 CLI 的实际运行验证已完成。新增 CLI 的验证由实现者执行；此前独立审查覆盖原数学证明，两项审查范围分别记录。

## 1. 使用方法

环境为 POSIX 上的 Python 3.10或更新版本，只用标准库。需要仓库中保留原 T6 源锁指向的24个文件，包括相邻的 T4 source 文件；不会执行其中的 native 文件或训练 runner。

```bash
python3 -B /path/to/hepta-cell-222d-t6-verify-static-portable.py \
  --repo /path/to/hepta-private-ci \
  --local-result /path/to/evidence/local_result.json.gz \
  --global-result /path/to/evidence/global_result.json.gz \
  --ad-helper /path/to/evidence/retained_second_order_ad.py \
  --output /path/to/new_static_verification.json
```

`--ad-helper` 必须是保留的、字节未变的原 `hepta-cell-222d-t6-stationarity-review.py`；它可以放在任何明确给定的位置，文件名可以改变。CLI 在导入前验证其 SHA256，再正常导入原模块。它使用原模块的定向 Decimal 运算和数据注册方法，并在新增 CLI 中执行显式的固定模型递推。

原辅助模块里的历史路径常量保持原样；CLI 不用这些常量定位输入，也不做源码字符串替换、路径 monkey-patch 或改写后执行。真实训练输入只从 `--repo` 下冻结的 `REGRESSION_INPUTS.json` 加载。历史结果 JSON 中的绝对路径仅用作来源身份标签。

输出父目录应已存在，输出文件必须尚不存在。CLI 禁用字节码缓存，主动创建的唯一文件是 `--output`；进度通过 stdout 给出。调用方可以自行保存 stdout。

### 身份与 gzip

这是针对本轮已登记结果的固定复核器。它校验原辅助模块、冻结源锁及原局部/全域结果的身份。

对于 `.json.gz`，固定身份校验针对**解压后的原始字节**；输出同时记录压缩文件和解压内容的 SHA256。不同 gzip 元数据或压缩级别可以改变压缩文件字节，但解压内容必须保持原样。重新排版或重新序列化 JSON 会改变原结果身份并被拒绝。

仓库可以是后续 checkout，只要这24个冻结文件的内容及尺寸保持一致；额外报告和其他项目文件不会影响这项检查。

## 2. 实际重算内容

程序首先验证源锁、24个文件、结果之间的输入绑定、三个旧族和全部叶引用，并用准确 Fraction 端点检查完整覆盖。之后按固定集合重新求值：

| 范围 | 重算数量 | 核验内容 |
| --- | ---: | --- |
| 全域最终叶 | 1,089 | utility、一阶/二阶导数的保存包围包含新算区间；二阶上界严格为负 |
| 三个保存端点 | 3 | utility、一阶/二阶导数及严格非零 tied 残差 |
| 局部曲率覆盖 | 48 | 每族16个区间的负曲率及其包围 |
| 局部根区间端点 | 6 | 左导数严格为正、右导数严格为负 |
| 收紧区间 | 3 | 按原距离上界向外 Q32 取整，保留同一个根并重算曲率 |
| 一格邻步 | 6 | 每族两个方向，准确增益及一格真实改善 |
| **合计** | **1,155** | 每次处理该族全部12个保存 world |

根的存在性、严格凹性、收紧半径、距离界和 gap 都重新串联。全域覆盖加负曲率证明唯一连续极大点，原局部根与之相同；再核对全域余量严格小于精确 `1e-12` floor。

原2,175个搜索节点只用于核对保存记录和叶引用。程序没有重新执行自适应二分搜索，也没有生成新 world、训练参数或 native 调用。

完整结果记录每个重算叶的二阶导数区间，以及三个端点、根括号、余量和邻步结果，便于后续逐项检查。

## 3. 拒绝行为的真实负例

在独立副本上制作三个明确的损坏样例；原始文件保持不变。对应错误均在固定身份终检之前命中相应结构/绑定检查，避免仅靠最终整文件哈希遮蔽具体拒绝规则。

| 损坏样例 | 具体修改 | 实际错误码 | exit | 模型求值 |
| --- | --- | --- | ---: | ---: |
| 曲率上界 | 将第一个最终叶及其对应节点的 Hessian 上界改为0 | `negative_curvature` | 2 | 0 |
| 覆盖 | 将第一个叶及对应节点左端向内移一格 Q32，留下覆盖缺口 | `coverage` | 2 | 0 |
| 输入哈希 | 将全域结果记录的 `REGRESSION_INPUTS.json` 身份改为全0 | `input_binding` | 2 | 0 |

三个负例合计 CPU0.704944秒、wall1.594235948秒。没有重复完整数值复核来制造负例。

程序另外固定原结果的解压字节身份，因此对保存结果的其他内容修改也会触发身份不符。结果身份通过后，所有最终叶仍要实际重新计算并满足包含及严格负曲率检查。

## 4. 预算与运行记录

计算前冻结上限：最多1,200次点/区间求值、14,400个既有 world 求值、CPU180秒、wall300秒。内部在 CPU170秒或 wall280秒停止继续求值并保留输出余量；POSIX 进程限制和外层300秒有界调用同时存在。

只进行一次完整数值复核和三个计划内损坏检查。完整复核实际使用1,155次，未使用剩余45次容量。

| 计量范围 | CPU秒 | wall秒 |
| --- | ---: | ---: |
| CLI内部计算与检查，最终 JSON 序列化之前 | 62.209641336 | 101.559372706 |
| 完整数值复核子进程，含启动和输出保存 | 62.349109000 | 101.869194759 |
| 三个负例子进程合计 | 0.704944000 | 1.594235948 |

这些是新增复核成本，与原 T6 训练、先前局部静态诊断和全域静态证明各自分开记录。

验证副本位于 `/tmp/hepta-cell-222d/portable-static-validation`。它是保留全部锁定文件的精简源树副本，没有复制整个仓库的其他文件；因此实际验证说明的是该 CLI 对输入目录布局的可移植性，不声称另建并测试过完整 Git 工作树。

运行前后逐项比较31个输入文件的名称及 SHA256，全部一致，未产生辅助模块缓存文件。原辅助模块、原局部结果、原全域结果以及新增 CLI/冻结计划的身份也均未变化。

## 5. 输出解释与数学范围

exit0 且输出 `status=passed` 表示本轮要求的全部叶及端点数学核验完成。exit2 表示拒绝或运行错误；输出记录错误码、已完成的求值数和成本。若指定输出已存在，程序直接拒绝覆盖。

结果针对三个已保存训练目标和共同标量策略。它保留“端点仍有非零残差及一格微小改善”的事实，同时证明连续全域最优值余量低于原接受 floor。没有声称唯一 Q32 argmax，也没有将结论推广到独立二维策略、assessment、新任务、agent 系统或 RSI。

## 6. 文件与身份

- [hepta-cell-222d-t6-verify-static-portable.py](sandbox:/tmp/hepta-cell-222d-t6-verify-static-portable.py)：可移植 CLI。
- [hepta-cell-222d-t6-verify-static-portable.result.json](sandbox:/tmp/hepta-cell-222d-t6-verify-static-portable.result.json)：完整正例复核输出，含1,089个重算叶。
- [hepta-cell-222d-t6-verify-static-portable.validation.json](sandbox:/tmp/hepta-cell-222d-t6-verify-static-portable.validation.json)：唯一完整复核及三个负例的执行、成本和身份汇总。
- [hepta-cell-222d-t6-verify-static-portable.negative-records.json](sandbox:/tmp/hepta-cell-222d-t6-verify-static-portable.negative-records.json)：三个真实拒绝输出。
- [hepta-cell-222d-t6-verify-static-portable.plan.json](sandbox:/tmp/hepta-cell-222d-t6-verify-static-portable.plan.json)：执行前冻结的预算和文件身份。
- [hepta-cell-222d-t6-verify-static-portable.validation-driver.py](sandbox:/tmp/hepta-cell-222d-t6-verify-static-portable.validation-driver.py)：本次临时目录验证驱动；用户复核使用上方可移植 CLI。
- [hepta-cell-222d-t6-verify-static-portable.run.log](sandbox:/tmp/hepta-cell-222d-t6-verify-static-portable.run.log)：本次有界执行的完成记录。

CLI SHA256：`664f6e86e6aae37870be866d3772263c55a6dbac713fb8a265aa13e4315ebd0d`。

冻结计划 SHA256：`7ec3d43099cf6d1bfa7a1edfaaadaff481f437828202f1319d94d95f0cac963a`。

完整正例输出 SHA256：`c32400b837320d6d4bbebf1f12086333059f09da32ade06c50239bf3922b8091`。

原 AD 模块 SHA256：`5370e2060e6a1b40457537d53f4cc748d38bee56f0240a15a65883a4daa1187f`。
