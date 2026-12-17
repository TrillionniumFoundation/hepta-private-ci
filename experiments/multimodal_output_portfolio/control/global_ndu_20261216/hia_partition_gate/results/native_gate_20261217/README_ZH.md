# HIA 预算/停止判定：实际原生结果

原 Core 和40个唯一输入在执行前固定。新 context 为
ctx-1320c17bbf9c4b51918b7f825b68abb0，canonical Core SHA-256为
e299a958476f1cc6d734de3762d826576dbb0e05d0fca45ecfaf5f888d10047c。

## 实际输出

原133312字节 measurement 的完整内容已恢复，SHA-256为
3fac0aacc3445a19156934abe0b1bb2a0055ef9ba5e08dcd200f728fc541a63c。
[measurements.json](measurements.json) 保留原始字节，u64数值没有经binary64重写。

[独立复核](measurement_review.json) 使用十进制词法与BigInt检查全部40个输入，
包括2^63两侧、u64最大值、空动作集、非法flag、零下界与相等界。
每臂40次native和40次VM，合计80 native calls / 80 VM evaluations，
四个runner均确认终止。各臂状态码0/1/2/3/4数量分别为8/6/10/10/6，全部一致。
root另按精确BigInt重算这40行的判定公式，保存在root_arithmetic_review.json；
这次复核没有重新执行native或VM。

两臂使用同一份13728字节ELF，比较指标是artifact_bytes，outcome=unchanged。
FFI内记录的124649ns和114696ns只是原观测，不支持加速结论。
没有adopt，没有共享slot变更，没有净收益结论。

## 最终机器码与独立模型检查

保留的[budget_partition_gate.so](budget_partition_gate.so) SHA-256为
a9452adb88ff512a7a13b3dd30a87b2aacbc5278b6d81a2f20b7ef59054d436b。

[lowering_refinement.json](lowering_refinement.json) 绑定这份最终ELF及原Core/object，
而非重新发射出的替代文件。实际checker使用Z3 4.15.4：
caller前提可满足为sat；内存边界、SysV状态/栈、
所有输入的模型终止、Core到final image的return/abort/caller bytes对应四项为unsat。
检查内部耗时0.228840598秒。

该结果的范围是一个无符号标量、无环、六参数、无借用/外部入口的程序。
Python Core/x86/ELF模型、solver、实际caller与loader仍属于明确的信任/前提。
它没有给整门HIA语言、完整硬件ISA、并发、侧信道或任意caller建立安全定理。

## 控制语义与成本

STOP判定仍依赖[原合同](../../CONTRACT_ZH.md)要求的同一目标、状态、模型、
公共量化步长和覆盖全部合法后续策略的sound partition bounds。
valid=1不自行证明这些外部事实。budget与reserve必须已经包含真实必要工作。

完整费用账本和若干小收据仍在按原请求恢复；本目录的已保留measurement、
最终ELF和refinement结果均来自原执行，没有因为读取失败重放实验。
最终总成本报告将使用同一原账本，缺失的外部模型/发现成本不会默认为零。
