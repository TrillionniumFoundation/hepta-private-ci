# Ordinary26 HIA 原生数值切片：独立只读复核

## 结论与范围

**PASS：固定 24 个 ordinary26 模型在保留的 6,144 行输入上，通过现有 HIA Q12 dot 入口的有限数值资格复核。未发现需要修改或重跑本切片的阻断问题。**

本复核使用另写的 CHECK.py，读取原数组、模型、校准系数、逐行 Fraction 记录和 native 调用字节轨迹；没有导入项目计算模块，没有调用 native 入口，没有训练、重新校准或生成面板。它是执行后独立核验，不是又一次独立确认实验。

复核任务 ID 为 `1a296580b74-d253-1aae`，ROG 退出码 0，复核主体耗时 1.492636024 秒。原研究、切片源码、build 与 evidence 四棵目录的全部文件在复核前后指纹一致。复核源与结果保存于 `/home/qian-qi/hepta-seven-cell-4f93-ordinary26/ordinary26_native_independent_review_v1/`。

## 固定证据

| 工件 | SHA256 |
|---|---|
| native qualification RESULT.json | `2592840e1449df18ef0e4e4b579585ce3eed111ada7eac6e33457b868d0f40d1` |
| qualification SOURCE_MANIFEST.json | `0abce0d5bb704a05f0d1dcbbf50851501bf1cfa40ea7bf30edd0cdc87a30b971` |
| BUILD_RESULT.json | `83863749820d1549dc6f0a2edd8390da7876b664adfb61e370f729b4e1d1c0f5` |
| 原 product kernel | `1a23bff0c3f29894794950cae4b3f4bd0257ac400059103c90cd079b9e33430d` |
| 原生 library | `5d7e375080f093cb2c78e2f37ca299bec438f97bf6c93ff90de5206486a38075` |
| 本复核 REVIEW_RESULT.json | `8a85a8c678099b2b54326da7e38ef12257651541983d283736a49bce7ac1ff5c` |

源码目录是 ordinary26_hia_native；作者执行目录是 ordinary26_native_build_v1、ordinary26_native_evidence_v1，均位于上述 ROG 项目根目录。核对了 7 个冻结源文件、build source_snapshot、原生库与调用证据的一致性。

上游是此前已执行并看过结果后的固定协议确定性复现，原 141 文件 source pin 是 `5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331`。本次绑定的 fit / calibration / confirm pins 为：

- `11d982ca4adb9de48da51f8dc002a72499979deb9e4d47a86d590d876c34d0b0`
- `840325df70508471c5128acf7acf387cf0cbe727e10510b0377d19a0e40bb5d3`
- `28ec8a398350b1fd1e1ca5a34e9fdf9b37be0e8a979e98d7014170cbd6752546`

这里没有新增独立样本或新的有效 seed 数；原学习结论的证据等级没有因原生移植而提升。

## 数学与数值合同核验

固定 n=26、Q=4096、R=16。每一行必须有限且每个特征绝对值不超过 16；否则在调用 native 前 HOLD。R 是看过原研究后的工程选择，不能描述为研究前预注册的全分布范围；Gaussian 输入没有此全局有限界。

每个冻结 beta 取覆盖最大绝对值的最小二次幂 W，全零头取 W=1。独立复核从原模型数组重算 W 的最小性、每个量化整数和 ties-to-even 舍入；从原 episodes 自行构造分 task 的 26 维特征，并核对保存的原始与校准 margin。

若特征和系数均按最近整数舍入且不 clipping，则有：

```text
delta_phi <= R/(2Q)
delta_beta <= W/(2Q)
epsilon = R/(2Q) * sum(abs(beta))
        + W/(2Q) * sum(abs(phi))
        + 26*R*W/(4*Q^2)
```

逐项展开乘积并用三角不等式，精确实数点积误差不超过 epsilon。6,144 行的 epsilon、点积、量化误差及比较界均由独立 Fraction 实现重新得到，分子分母与作者保留值逐项相同。

入口仍为 product 的 memory_cell_q12_dot.hepta:f0，没有替换原 kernel 算法；仅编译用模块头改变。原源码尾部与 prepared 输入指纹对应。B3 build receipt 固定为 `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a`。

f0 返回 u32，wrapper 使用 ctypes.c_uint32；六个 ABI 参数是三个 pointer/length 对。权重和特征各 52 字节，输出 16 字节，内容为 [2^40+S, 0]，S=sum(F_i*Y_i)。入口没有额外输出 shift 或 hard-tanh clipping。

本域满足 |S|<=26*4096^2=436207616<2^29。比例 RW/Q^2 是二次幂；代码作保守指数限制，避免非正规缩放和溢出。6,144 行均独立验证 Fraction(float(S)*scale)==S*R*W/Q^2，二进制反量化没有额外舍入。

### saved NumPy 点积、alpha 与评分

不能把 saved NumPy margin 当作数学精确点积。复核分别核对精确点积与 saved raw margin 的差异、native margin 的量化误差、原 alpha 与 native margin 相乘后的舍入，以及 saved calibrated margin 相对 alpha 乘精确点积的总差异。

raw 比较界使用 epsilon 加 saved dot error；calibrated 比较界使用 alpha*epsilon 加 native calibration rounding 与 saved calibration total error。保留的 alpha 被逐模型核对，未重新拟合。

理想实数下，二元 logistic NLL 对 margin 为 1-Lipschitz，概率为 1/4-Lipschitz，Brier 使用保守的 1/2-Lipschitz 界。数值实现另加明示的 64-ULP 评分容差；该容差是本次验收约定，**不是对任意 libm、平台或输入的完整舍入误差定理**。此限制不影响已用精确有理数验证的逐行 margin 界。

## 实际结果及统计口径

| task / profile | saved mean NLL | native mean NLL | 实际分类翻转 | 未取得符号界证明的行 |
|---|---:|---:|---:|---:|
| task0 / raw | 0.5674909724725262 | 0.5674906672287262 | 0 | 20 |
| task0 / calibrated | 0.5708246418196562 | 0.5708268712463801 | 0 | 20 |
| task1 / raw | 0.6042748911547723 | 0.6042806069197267 | 0 | 26 |
| task1 / calibrated | 0.5995205059508476 | 0.5995255957736864 | 0 | 26 |

每个 task 有 48 个等大小面板、3,072 行；本表按面板平均用于数值资格说明。与原研究先在 seed 内平均再对 8 个 seed 平均的数学权重相同，但浮点求和顺序可造成最后一位差别；没有把 48 面板当作 48 个独立统计单元。

raw 与 calibrated 的未认证集合完全相同，并集是 **46 个原科学行**；不是 92 个新样本。其余 6,098 行满足 saved margin 绝对值严格大于比较界，获得符号保持证明。46 行仅实测没有翻转，不应写成全部行都取得符号证明。

其他核验值：

- 最大实际特征绝对值 11.541622800964287，全部 6,144 行接纳，科学数据 HOLD 为 0。
- 最大系数绝对值 0.7564394010296421。
- 最大量化误差 0.003694201360461569；最大 epsilon 的向上显示值 0.014894429010517012。这两个最大值不必来自同一行。
- 最大 saved dot error 为 1.4592142805461366e-15。
- 最大 native calibration rounding 为 2.204377834240899e-16。
- 全部 raw/calibrated 面板的 NLL、Brier、error、误差界和汇总已独立复算；详见 REVIEW_RESULT.json 的差异统计。

## ABI、完整性与成本

保留轨迹覆盖 6,148 次 native 调用：6,144 次科学 dot，加 4 次 shape/range 正常拒绝控制。独立核对每次输入字节、输入与边界 guard 不变；成功返回 16，整数 oracle 相等、输出尾字为 0；4 次控制返回 0xffffffff 且所有缓冲区保持原值。另有 10 个 Python 层 HOLD 案例，它们不产生 native 调用。

科学 dot 的整数 MAC 是 6144*26=159744。6,148 次保留调用的 elapsed_ns 求和为 12,124,763 ns，中位数 1,894 ns，p95 2,204 ns；包含 ctypes 边界和控制调用，不能作独立性能基准。

作者 qualification wall 为 1.982119698 秒，process CPU 为 1.847768130 秒，peak RSS 为 51,880 KiB。build wall 为 0.147606175 秒。固定 120 字节只统计三个有效 tensor buffer，未包含 96 字节 guard、Python 对象、库映射或进程常驻内存。编译器恢复、原协议复现和本独立复核成本均应分别保留。

本复核没有全面重建每一项 host scalar 操作账本；它核对了 retained call 计数、逐调用时间汇总、科学 MAC 公式以及评分行数，作者的完整 host scoring ledger 仍应一并归档。

## 可以关闭和仍开放的事项

可关闭的是：现有 HIA dot 可在该声明域内消费冻结 ordinary26 系数；ABI、整数结果、量化误差、原 alpha 应用与保存的有限输入评分一致，证据链可读且未改变上游研究。

仍开放的是：域外输入策略的产品接线、完整 cell parameter/state backend、native 学习或 optimizer、持久化 candidate/attempt journal、选择与采用、跨任务长期收益、开放式递归改进。本切片不证明新的学习收益、神经模型普遍劣势、完整 agent 生命周期或 RSI。
