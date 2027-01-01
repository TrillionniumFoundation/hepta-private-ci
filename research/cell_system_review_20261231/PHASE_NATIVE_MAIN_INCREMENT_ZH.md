# 主树Phase HIA接入增量：源码状态与合并影响

从本轮publication20提交 `5965ebe7f99e8214a2352b40e2cf7920cd7c9d06` 到 `fa4b030e0c4b46272140bdfe12559604f1ac183c`，主树新增三次提交、18个活动路径变化。完整路径与blob身份见 `PHASE_NATIVE_MAIN_INCREMENT_READSET.json`。本审阅读取了生产配置、数值adapter、clone/forecast和构建增量；没有执行这些新增测试，不把测试文件里的179例断言或旧Mixed的516通过替代新运行证据。

## 已进入源码的具体机制

`PhaseBeliefConfigV1` 新增显式 `NumericalBackend`：旧 `parse_numeric` 仍选RustP32；启用feature后可用 `parse_numeric_hia` 选择HiaP32B3。模型身份可以相同，但配置身份加入实际被Cargo接收的静态archive摘要和HIA域标签，因此旧Rust checkpoint/journal不能直接改名成HIA状态。clone与forecast谱系也绑定后端。

host继续持有u64绝对时钟及checkpoint身份。ABI传入的是精确elapsed/horizon整数、四项原F64状态、锁定F32参数及两个观测符号；不把可能超过2^53的绝对时间转成浮点。输入200B、输出72B、workspace为空。一个数值step由明确的原生调用产生完整posterior/evidence/forecast；decoder拒绝非有限值、负号值、超过1的质量及非单位总质量，不请求Rust静默fallback。

生产loader默认选择未被静默改变。新增源码包含数值oracle对照、形状/参数拒绝、后端身份、journal重开、dedup、clone及forecast用例。源码存在说明相关路径已写出；实际通过的范围仍须由它自己的原执行结果决定。本记录只评估源码与接口，不追加调用数。

## 对当前Gaussian工作与框架判断的影响

Gaussian独立资格基于更早的明确树继续运行，但其待发布改动与此次Phase接入在六个父文件相交：两库的Cargo/BUILD文件，以及 `utils/hia-native` 的build.rs/lib.rs。发布必须三方保留两个feature、链接入口和fixture声明；不能用旧整文件覆盖这18路径。合并后的组合资格须单独记录。

这项增量进一步说明，现有Cell/owner框架能够承载多个有明确版本身份的数值后端。后端切换仍是一次真实状态/谱系变更，不能靠共享模型摘要绕过旧状态恢复限制。它也不自动闭合任务收益、自动采用、无限时域运行或所有目标架构。
