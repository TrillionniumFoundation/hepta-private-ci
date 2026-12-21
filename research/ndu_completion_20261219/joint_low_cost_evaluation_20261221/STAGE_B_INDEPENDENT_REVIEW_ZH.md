# 联合评估实际路径模块：独立静态审阅

## 结论

已逐行审阅 `paths.py` 共 227 行，独立核对 15,392 字节及 SHA256 `bfab4aab41cebead80f7c5c7ed937cba0a4c320029f8bce93e1017c40b5dfca7`，并仅作一次 AST 解析；未发现确定错误。作者与父代理给定的身份和实际源码一致。本轮没有 import、打开 validation 或训练参数、运行模型、调用路径或消耗随机数。

本报告承接 A 组独立审阅，清单 SHA256 为 `7b25cad64e9696fc12b1725b31b38d2475690a2736aa5a976b9743359369bc7f`。A 四源及协议未改；依赖的实际身份保存在 AUDIT。评分模块尚未纳入本报告，静态结论不代表任何 6,462 条正式路径已经运行或通过。

## 1. 实际生成只调用所选分支

`run_path` 接收一个公开输入、固定 seed/id、一个 generator 和 raw actor tuple；static 模式不使用 actor。初始执行 encoder 两层、text head 和 image head，随后只在实际选中 T 或 I 时调用对应的两层 refiner。函数没有调用完整 tree，也不读取 labels/targets、完整枚举的中间结果或评分。

每个 dynamic 决策先用当前 h、当前 token、当前 image 构造 context，再附加 used、实际 spent 对应的剩余预算、当前 token 概率和两项 confidence。T 后更新文本 logits 和 token，I 后只更新 image logits。每个 refiner 最多一次；STOP 立即退出，两个 refiner 都用过则不再调用 actor。static_T 第一次循环执行 T，下一次以零 actor 费用保存 STOP 载荷。

初始 image head 的实际 Linear 输出被复制为 candidate；仅当真正调用 image_refiner.2 时增加实际残差。返回图像必须与该 candidate 的 sigmoid 数组精确相同。这是对已执行路径的检查，不运行未选择的生成分支。

## 2. 实际调用记录与恢复

generator.linear 的局部 observer 在调用原绑定方法后，记录层名、输入/权重/输出形状和 MAC；要求真实输入始终为 batch-one，输出形状和有限性正确。actor raw dot 在实际完成 `feature @ weight + bias` 后独立记录为 96×3、288 MAC。`linear_calls_scope` 明确区分这两种记录来源，没有把 actor 记录冒充 generator 的 observer 事件。

进入观察前保存原 bound method、实例是否原本持有 linear 属性，以及该属性原值。finally 对原本存在的实例属性原样恢复；原本只通过类方法解析时删除临时实例属性。因此同一 generator 的后续路径不会继承本次 observer；异常也走同一恢复分支。

父层 export 为完整 law 和实际 path 各创建不同 generator。完整树先算出的数据只在 `run_path` 返回后传入 `check_path`，不会影响前面的 action 或 token 选择。

## 3. 预算、STOP 与费用

固定 B=18,000 下，actor 的 legal mask 只排除已经使用的 refiner；执行前断言整个剩余合法菜单都有足够预算。若选中第一个 refiner，额外预留下一次 288-MAC STOP 决策；若两个 refiner随后都已使用，则最终 forced STOP 没有第三次 actor。

| 路线 | actor 次数 | 生成器 MAC | 总 MAC |
|---|---:|---:|---:|
| dynamic STOP | 1 | 5,792 | 6,080 |
| dynamic T | 2 | 8,992 | 9,568 |
| dynamic I | 2 | 10,720 | 11,296 |
| dynamic TI/IT | 2 | 13,920 | 14,496 |
| static_T | 0 | 8,992 | 8,992 |

源码在路径结束时要求 spent 等于实际 Linear 记录之和、等于对应固定路线费用，并且不超过 B。actor_macs 与 generator_macs 分开保存。STOP 记录必须保留当前 token 和当前图像；forced_stop 只应出现在 TI/IT，两者不能混称一次实际 actor STOP。

## 4. 随机序列与索引

每条路径新建 `Generator(PCG64(SeedSequence([20261221, seed, input_id])))`。actor 使用首索引 argmax，不抽样；只有初始文本及实际执行 T 时调用一次 choice。文本抽样数量使用路线枚举 `T/TI/IT` 判断，未把字符串 STOP 中的 T 误计为一次 refinement。

每次文本抽样保存精确 F64 little-endian 概率字节、JSON 数值、token 和前后完整 PCG64 状态；最终另存整体状态。后置检查按相同配方重建 RNG，再仅用原保存概率重放所需 choice，比较每个 token 及完整前后状态。这里的代码接线已审，随机重放本身尚未执行；同 seed 的不同策略使用同配方也不意味着不同概率分布会抽到同一 token。

后置 tree 索引与实际过程一致：root 为初始 token i；T 后为 `(i,j)`；I 后仍为 i；IT 的第二次文本分布使用 pit[i]。TI 终图使用完整树 `[i,j]` 和 packed 的 `[j]`；I/IT 终图使用 `[i]`。这保留了 A 组已经核对的图像压缩关系。

## 5. 后置核对和解释边界

`check_path` 不运行模型。它逐个检查三类可能决策状态、used/合法动作、spent、96 个特征、完整 action 概率、首索引选择、层次顺序、随机记录、最终 token/image 与费用。概率/特征/图像分别使用固定绝对容差；实际和完整树的 greedy 首索引还必须精确相同。因此不能仅因概率接近就把不同动作判为通过。

全部实际路径只有返回且通过这些检查后才会被 export 纳入 samples 和完整计数。首次异常应保留 started/returned 等已经写出的原件并终止后继，不自动更换种子或数据。本静态审阅没有验证实际函数被执行了多少次，也不提供标签质量或性能结论；这些必须由后续真实退出、完整原件和独立评分阶段建立。

此报告和身份清单封存后停止写入。评分模块须在作者定版后单独审阅，不能由当前路径审核提前放行。
