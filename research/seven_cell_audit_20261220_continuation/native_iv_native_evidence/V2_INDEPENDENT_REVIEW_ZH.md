# IV-W192 V2 最终独立源码审查

结论为 **PASS_READONLY_SOURCE_REVIEW**。14 份最终源已逐文件核对作者 V2 清单，保存原字节快照，并再次核对工作源未变。V2 清单 SHA256 为 `537533bab7269edd99951a8a04ee33546ab2fe0e891ba3c48f5ea5a0d56e1c9d`。本审查没有构建、没有调用 native、没有调用 fixture factory，也没有生成研究样本。

此前核心审查保留在相邻 `core-v1`；本轮收口完整 V2，并实读固定 compiler driver 的 invoke/compile_stage 路径以确认 receipt 字段语义。

## 数值和 ABI

26 字节行中的 U 只进入真实 drive 残差，W 进入四个投影矩和工具能量。完整 frame 校验及 A/B 高低 32 位只读累加发生在首个输出 store 之前。跨行完全抵消也返回 HOLD，不能用“某行非零”代替整体信息检查。

12 个 u16 limbs 的 signed-magnitude 累加、Comba 乘法和符号比较与合同一致。中间 i64 只承担已证明受界的小乘、dot、carry/borrow；大分子由宽运算形成。最终平方/乘积的无丢位依赖本 IV 输入域的位宽证明，不能推广到任意 192×192 乘法。

量化条件 `2N >= (2k−1)D` 的等号方向及盒边界正确。全部 output 字段覆盖 240 字节，signed zero 规范化。拒绝与 HOLD 均要求所有 payload 不变；实际 runtime 还保存并检查六段邻接 canary。库调用使用三个独立拥有的 buffer，不对重叠 alias 作资格声明。

生成 HIA 的 SHA 与 V1 完全相同。这里核了 emitter 算法及固定文本身份，没有重新 render；真正 build 仍必须将已核内存源重新生成并逐字节等于已发布 HIA。

## V2 异常与成本修订

runtime 在 FFI 前保留原始调用意图；尝试次数、观测到的返回、返回码类别和通过 ABI 校验的结果分别记账。`finally` 累计调用区间，Python/FFI 异常仍保留原异常与可读取的返回后 payload；记录失败与原调用失败同时发生时用异常组保留二者。通过 ABI 校验后的有效输入行数和 candidate fold 行数独立累计，HOLD 不冒记 candidate fold。

一个过程被硬终止时无法保证有 after 行；只有 before 意图的执行必须记为未知。被拒绝 frame 可能已经验证前缀，ABI 未暴露精确前缀工作量，因此只能保留整次实际调用耗时，不能把它解释成零工作。这里的 native_ns 包含 ctypes 与紧接返回的记账时间，并非纯指令周期。

build 在调用固定 B3 driver 前写 COMPILER_INTENT，成功、失败和可读的部分输出均进入 COMPILER_OUTCOME。固定 compiler child 的真实路径、Git blob、字节 SHA 与 driver 返回的 runner_sha256 相互核对。link 同样保留 argv、终态、stdout/stderr、超时及父子 CPU。阶段时间属于整个 build 的子区间，汇总时不能再加到整个 build 成本上。

source helper 在执行前先核外部 manifest 和自身字节，之后核全源；compiler 实际导入路径与固定 Git blob 在 assembly 后和 compile 后检查，lazy imports 也进入清单。完成/失败路径均检查来源与库，原异常及 postcheck 错误写入结果，不将来源失败报告为 PASS。验证器先核两个完整 source capsule 和外部 build/library pin，再产生固定 frame；native 返回后才计算 Fraction 期望。

## 资格边界

本结论允许进入由 root 发布、封存后的真实构建和固定 58-frame 数值资格过程。它不是已发生的 native PASS。参考夹具的 host PASS 与 native PASS 必须分别保留。

算术正确不证明 W 的统计外生性、充分激励、有限样本质量、自由 rollout 改善、owner 准入或 RSI。候选恰好等于 prior 仍是数值 candidate，不能计为一次模型进步。
