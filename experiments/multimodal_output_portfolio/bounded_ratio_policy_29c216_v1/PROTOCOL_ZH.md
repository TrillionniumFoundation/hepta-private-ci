# 固定九组有界 ratio 控制资格：SOURCE_ONLY

## 执行状态

作者只编写源码、静态阅读、AST/compile 和字节封存；候选函数、Fraction 求解、幂、模型、梯度、FD、区间、exp/log、H 执行均为0。实际是否准入与唯一执行由 root 决定。新 namespace `ndu-bounded-ratio-policy-exact-nine-29c21622-v1`，旧 LP 14 项和 LR 9 组不重跑、不合并次数。

这是新的纯数学资格，不能称保存值只读或真实模型收益。输入是预声明 exact 有理指数系数与有限反例；没有把它们冒作旧 hard target 或真实 GC 系数。

## 固定矩阵与公共调用

| 组 | 固定内容 | 公共请求 |
|---|---|---:|
| B01 | 一行3动作 R=2，A=(1,2,3)，四冗余质量门；solve+独立 witness 核验 | 3 |
| B02 | 同输入 R=1，uniform 退化面 | 2 |
| B03 | 一行3动作，正系数质量门等价 p0≤3/8，产生三层概率交点 | 2 |
| B04 | 两行2动作，w=(1/3,2/3)，R=(2,2)，跨行质量门9/16 | 2 |
| B05 | 相同 visible features、两行相反动作成本；自由表/合并表/还原与9/8差距 | 5 |
| B06 | 两行5动作，R=(2,2)，保留原四质量下限；完整113560面交系统 | 3 |
| B07 | 一行2动作，R_real∈[2,3]，内/外严格有理组合 | 2 |
| B08 | 根旧表改善但未核 child 导致全图变坏的固定有理幂证据 | 2 |
| B09 | R<1、float ratio、第五全局门、反向ratio区间四预期拒绝 | 5 |

每组含一个 complete 公共返回。共26 request、22成功 return、4预期 failure、52完整frame、28个语义布尔检查。每个请求与API完整返回/异常先落盘；complete 再断言，首个非预期错误停止，不改变输入或补跑。内部消元、面枚举、可行性与对偶算术不逐项建立 journal；完整公共返回包含最优点、原始对偶 witness、计数与所选面。

成功路径共有9次实际 solve_ratio（B07内部两次单列），primal系统总113703：36+1+36+26+26+6+113560+12。最大单次113560个≤4维系统；dual search 单次最多12870个≤10维系统，9次总最多115830，可能更早找到 witness。每次 solve 内部一次 witness 核验，另有2次显式公共核验。没有在作者环境执行这些计数循环；这里是源码与组合公式静态上界。

B08 只做两个预声明有理整数幂（20、21）以及精确界比较，不计算 log、exp、fractional power 或 C0 根；其分数幂含义由主稿的单调证明给出。Q07/旧 LR 不参与本矩阵。

## 数学和实现门

每个输入有理数≤256bit；最多2行、同一固定支持1至5动作、4全局不等式、R∈[1,65536]。结果的独立 witness reader 拒绝 float，最多20000对象、单整数/Fraction≤32768bit。此返回门是额外有限接口约束，不宣称任意256bit极端输入均可在给定CPU内成功。

固定资格的原输入分子分母均很小；只有B08固定幂加大到有限数十位。一般 API 的 Fraction 中间值不以输入256bit冒称同界；CPU/AS/时间硬门始终保留。若超时或资源超门，不裁剪原返回、不降低质量门、不换近似算法。

完整 ratio 门不改变原费用或给 zero-probability 动作豁免费。R有限时每个支持动作严格正。新库没有采样器；offline 表求解、生成和部署费用仍需实际调用图独立记录。不同支持的状态不能用零概率 padding 冒作这里的公共矩形支持。

## 一次入口与资源

```text
ACTUAL_PYTHON -I -B -S SOURCE/source/run_qualification.py --source-sha ACTUAL_MF_SHA256 --output NEW_ABSOLUTE_DIRECTORY
```

运行入口显式 bootstrap 本包 source/dependencies，只导入标准库和同字继承的 `exact_policy_lp.py`。没有 NumPy、Torch、模型、网络、子进程或 target 输入。create-only 输出；root 必须补真实解释器、source、normal/request 与绝对路径，模板不构成实际准入。

单进程 work480/closing60/绝对540秒；normal600秒可作为外层门。CPU soft450/hard480秒，AS512MiB，单文件20MiB，输出卷free≥64MiB。work超时 handler 先武装 `min(entry+540,expiry+60)` 不可捕获关闭截止再raise；正常 print/flush仍在同一截止内并直接os._exit。CPU/绝对wall/存储硬终止只保证已有 durable prefix，不保证最后ZIP或receipt。

52×131072=6815744 B，低于8MiB journal cap；每控制文件≤512KiB、归档前最多16文件、全部raw≤16MiB；ZIP_STORED≤20MiB、最终外置receipt≤512KiB。完整public artifact可为ZIP+receipt，不超过20.5MiB；这是真实硬上限，不依赖压缩率，因此可供root评估public600/32MiB/1GiBwork接口。是否在CPU/wall内成功尚未测量，不能据纯Python或旧LP耗时预报通过。

source先全文SHA校核，结束同样校核；typed JSON保留 Fraction、tuple/list及有限F64字tag（只用于metadata/非法输入）。每frame同步，正常结束完整归档CRC/成员/SHA后再写不自引用receipt。无自动重试、调参或增加节点。

## 解释范围

通过只能支持这个有限有理实现与反例，不能推出共享115词网络实现了自由概率表、真实GC收益改善、encoder训练完成或多模态连续compute最优。当前既有数据曝光、actual源和目标定义都必须另绑定。四质量下限是可选规范任务，不是NDU理论的普遍必要条件。
