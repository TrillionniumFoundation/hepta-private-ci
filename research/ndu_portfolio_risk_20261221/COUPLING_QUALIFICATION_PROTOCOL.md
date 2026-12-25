# Coupled selected OCE：执行前资格候选

此组只有源码和静态 AST 检查。只有 root 完成全文审阅、发布回读、来源冻结及独立执行授权后才可运行。没有读取数组、导入 Torch、执行枚举或模型；不修改已发布 Stage A 五源。

## 1. 来源与顺序

`qualify_coupled.py` 依次执行独立 `coupling_fraction.py`、原 38 项回归、新 7 项 selected-only 资格。首次失败停止后续组，保留 stdout/stderr、失败 traceback、已写输出与实际外层退出。内部 `passed` 不代替真实进程退出；训练须另行授权。
原四测试及 `gradient_moments.py` 从固定 `ff0e5fa370c4b22dd374ea56ee904e658d8d8f58` 逐字复制，身份见私有 `REGRESSION_BINDINGS.json`；它们不作为新的科学源修改提交。
未来 `SOURCE_FREEZE.json` schema 为 `hepta.ndu.coupled-selected.freeze.v1`，`sources` 与 `inputs` 各映射文件名至 `{bytes,sha256}`。包含完整 Python 依赖闭包、全部新文稿、原三 NPZ；禁止额外同目录 Python 模块。开始导入前及结束后逐字核对。目标解释器/Torch/NumPy/线程等运行环境由独立外层绑定，不在本候选中伪造当前版本。
输入只用原已存在的 `data.npz`、`generator.npz`、`actor.npz`；新增实际路径资格使用同一训练文件前 8 行，五路线资格使用前 5 行，不打开 validation/test。

## 2. 纯 Fraction 参考：320 原子、204 命名检查

Q=4、K=2、D=2。每坐标两种排列、各 lane 两种格内单元，形成 64 个等概率 LHS 原子；IID 独立枚举四个格点变量，形成 256 个原子。
204 个检查 = 2 支持规模 + 64 个逐 lane/二维格点边际 + 128 个逐 LHS 原子/坐标分层 + 8 个梯度/方差矩 + 2 个有限格点偏差。全部原子、概率及 Fraction 结果写入，不用 Torch 或候选 sampler/oracle。
三项保留的负结论：相关 LOO 的均值 1，零额外 baseline 的均值 1/2；二维 parity 的 LHS 均值方差 1/4 大于 IID 的 1/8；p=1/3 在该有限格点上的质量是 1/4，偏差 −1/12。
这里对 OCE 分数系数 `(0,1/2)` 的代数枚举不运行模型；其可实现解释采用理论中的 gamma=1 特例，不改变正式训练 gamma=5。

## 3. 原回归与新资格的范围分开

原 38 项为 selected 8、adversarial 6、state 6、moments 18。原测试包括完整树参照、原优化器/恢复行为和有限矩计算；不能把这一组称为无完整树或零更新。既有测试不放宽、不删、不改。
新 7 项依次覆盖：14 个 K/scheme 表配置及各两次 RNG 恢复（28 次表构造）；CDF 边界与无格点正区间；非法/非有限输入及正 CDF 区间消失；uniform 模式互斥和布局；五路线语义坐标；两个实际 sampler 的 target-blind/同叶梯度；零 baseline 形状拒绝。
新组所有模型实例的 `tree` 与 `action_probabilities` 均替换为立即失败函数，不调用 `forced_menu` 或枚举完整 320 叶。五路线仅选 STOP/T/TI/I/IT 各一条合法历史；balanced actor 只用于这一定位资格，不训练、不替换实际参数资格。
五路线先用独立模型的 forced 路径概率构造各语义坐标的区间中点，再由另一模型 quantile 执行。它验证活动子行与先 I 后 T 的坐标接线；不把这五条定向路径当成随机样本。
两个实际 sampler 各在原参数上生成 8×4 条路径，再恢复完全相同 RNG 状态并改动 target/label，要求路径、原 logp、费用及结束 RNG 逐字相同。目标只在路径完成后评分。
第三个独立计算图对每条已采样历史 forced replay；逐项奖励/logp/费用与叶编号一致。新组总 202 条完成路径 = 10 条语义定位 + 2×(32 实际 +32 target-blind +32 forced)，另有拒绝测试的 2 行共享 draft。
梯度参照直接写 `−mean(exp(−5(R−c))·R − expm1(−5(R−c))·logp/5)` 的 detached 模型系数，以及独立 critic 目标。没有调用原 `oce_from_paths` 作参照；样本侧使用已冻结 flatten adapter。
三对图分别核对全部 18 模型与 4 critic 张量，共 66 对。独立模型/critic 对象及计算图，未访问分量显式记零且记录 unused。容差预先固定为 `atol=rtol=2e−11`，继承原资格尺度；不是逐字梯度恒等声明，失败后不调阈值。
全部梯度向量在比较前写 NPZ，保存实际采样 cell/reward/logp/leaf/cost/RNG；失败保留已有部分。新组优化器更新数为 0。

## 4. 数值与交付边界

最小正式 midpoint 是 2^-53，而 p=2^-54 的首 CDF 区间可以非空却没有格点。此例作为预声明缺支持记录，不能称 sampler 精确无偏于原 softmax law。
非法动作的零质量不是错误；原合法动作 softmax 下溢、非有限和正概率累计区间消失仍明确失败。选择返回原 log-softmax，不用归一 CDF 的质量替换其梯度。正式 LHS 不加 IID LOO。
输出为 `fraction/RESULT.json`、`selected_only/*.npz`、`SELECTED_RECORDS.json`、`PARTIAL.json`、`RESULT.json`、逐文件 `MANIFEST.json`，失败另存 `FAILED.txt`/部分记录。外层需另收真实 wait/退出、完整 stdout/stderr、冻结输入首末身份。
这次资格不证明真实模型的方差下降或训练收益。600 步、三 seed、三 arm 的训练成本、所有负结果和统计比较另由正式训练协议预声明，不由资格选择训练种子或臂。

