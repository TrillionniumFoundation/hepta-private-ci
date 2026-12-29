# 固定策略区间收紧：预声明协议 V1

## 1. 范围与不可回写历史

仅在冻结的18个四状态/两动作已知NDU模型上，对原54个baseline配置执行新算法。
旧 guard 的54案全部零替换、旧 stationary 的48个 SciPy status 失败均保留。
这些模型已成为开发观察，不能称新持出、自然模态质量或高维全局最优证据。
本阶段0训练；不重跑旧 probe，不重算576个策略参考根，不修改已有冻结源码。

## 2. 固定算法和资源

从`L=−M, U=0`同步更新固定基线；不接受来自oracle的初值。
固定最大512轮、目标宽度F64 `1e−10`、严格正余量F64 `1e−12`。
先检查目标宽度，再检查端点停滞，再检查轮数上限。后两者不能称精度已达标。
每个case的所有点解、区间、轮边界、最终非基线候选评价共用一个counter，
上限2,000,000单位、2,000ms；错误不返回部分策略。完整probe子进程90s硬限，
整个Python资格及其子进程1CPU affinity/1thread、512MiB AS、120s硬限，执行前回读。
计数器不是物理指令计价；总资源门覆盖解析、构造、序列化及独立参考对照。
不在生产生成过程中免费占用基线资源，不触发生产策略激活。

## 3. 固定输入身份与oracle时序

绑定stage5 freeze `497db097dd2d9dfce12fcaafebeb8a933a9ec025ec7726dcb4df017fe4342c95`，
原INPUTS SHA `2fd6a1f7c3a524fbaecc0e1d388de10cb0c774692da97a33f22433293467cd0e`。
沿用guard的INPUT_MANIFEST所列四原件及原probe身份，只读并前后核hash。
旧RUST_OUTPUT只取id/case及baseline索引作为新输入，锚点不传入新API。
新probe只接收每行52字段：id/case、6参数、8组reward+4counts、4个baseline索引。
旧normal与zero-anchor共享相同基线，必须得到相同区间/策略/计数，仅耗时可不同；
54案只含36个不同model/policy组合，不能把重复配置当独立样本。

完整新probe输出和54个决策先保存并SEAL，之后才解析原576条Decimal策略根。
独立参考源固定为decimal_stationary_reference.py，SHA
`e3c07486df76400ce11f5b2c7d00685465407bcf396068acb7359d8b84a2803c`。
复用原全部16策略×18模型×双初值参考；原48条Fraction线性身份仍需核对。
新后验对照仅对36个不同基线的4个非基线动作各做300步/100位Decimal标量二分，
共144次，全部发生在SEAL之后；不把这些值喂给算法。

## 4. 输出schema与检查

新probe每行46列：0id/1case/2status/3sweeps/4operations/5elapsed_ns；
6C/7width；8:12 baseline；12:16 proposed；16:20 gains；20:28四组基线根区间；
28:44八组优势区间；44宽度history、45端点备份宽度和上界history（逗号分隔）。
检查全部有限、合法策略、严格门判断、基线优势精确[0,0]、宽度单调/计数一致、
全域合法及返回区间包含独立基线值、全部优势区间包含独立动作优势、值不下降、
返回gain不超过实际策略值改进。独立Decimal对照容差固定`1e−65`，仅用于比较，
不得挪入Rust替换门。576原参考残差≤`1e−80`且双初值一致，48个exact flag完整。
输出同时区分`passed`（数值/身份/不劣性检查）、`precision_target_met`与
`nontrivial_improvement_observed`。目标是获得真实非零替换；若仍0则研究目标未达。
保留每案真实替换数、逐状态值改进、实际sweeps/operations/时间，不把正常最优
基线的零替换当失败，不用平均正值掩盖任一不劣性失败。

## 5. 必须保留的边界资格

6个Rust测试覆盖精确dyadic线性正例、等于门槛保留基线、单轮上限有效包围、
零目标的F64端点停滞、跨轮与候选评价共享counter及取消、非法策略/选项拒绝。
编译/test/fix及独立资格均由唯一runtime执行；本源码审查阶段不运行。
所有stdout/stderr、超时残片、退出码、FAILED完整trace、决策seal、逐参考与
比较partial、完整JSON及资源回读保留。目录已存在就拒绝，不覆盖、调门或补训。

## 6. 隔离接入

在全新candidate继承已审stage5源。新增stationary_ndu_policy_interval.rs及tests，
作为stationary_ndu.rs的child module；只新增导出，不改原point/enclosure行为。
公开Options/Status/Estimate及improve_stationary_policy_interval_controlled_v1四项。
新增examples/stationary_policy_interval_probe.rs；三份研究文件命名为
POLICY_INTERVAL_THEORY_V1.md、POLICY_INTERVAL_PROTOCOL_V1.md、qualify_policy_interval.py。
继承reference源只读。先独立准备/just fmt，固定完整source freeze后根审再gate。
使用独立Cargo target，不清理或复用旧缓存失败产物。
