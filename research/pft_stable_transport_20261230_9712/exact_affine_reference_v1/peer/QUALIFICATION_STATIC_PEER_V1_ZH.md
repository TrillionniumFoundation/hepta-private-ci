# Exact affine-lift 新资格与 outer 独立静态审阅 V1

## 判定与版本

对冻结 `77601e98cfe681aa39145ca6567e1b3de9a15eba763ad445b2703576035b878b` 的新增资格与 outer，静态审阅未发现需要先修正的数学或入口阻断。此结论只接受准备源的限定设计，不是资格通过记录；本审阅没有 import 核心、运行控制、读取真实参数或执行任何模型/云任务。

三核心与 API 延续此前独立静态报告 `c8fc3f927dfb71a8aa071f29629a904e85ddaa4b35431612d4dd69ef7e01718f` 的版本。本轮完整阅读新 helper 61 行、test 356 行、operator 268 行、protocol 89 行及 6174 B 差异文件。新四源、freeze 和 diff 的完整工具读取缓存经过严格去除行号/外层标记、保留原终止 LF，UTF-8 长度与原公布 SHA-256 六项全部匹配。没有补写缺失行。最终本地重新哈希与重生成 diff 的命令被 executor 在创建进程前拒绝；没有把该未执行命令记为成功，也没有改写原文件。

## 数学控制的独立性

手算控制正确区分了：

- 一般非零先验：最优点 (2,3)，Y 的最小可行修正得到 (2,8)；可行不代表最优，目标差为 25/2。
- 约束列分片的 cross terms：K=(1,1) 时 G 的四项均为 1，不能去掉交叉项。物理参数坐标分块则可以平方和合并，目标配对只计一次。
- rank 0：B=0 时最优为先验而修正为零；非零 B 不可达。不可达见证由独立直接矩阵求和检查全部列和非零 RHS 配对。
- 陈旧行块：Y=(1,0) 已满足和为 1，但相对最优 (1/2,1/2) 的差为 1/4。
- 3 输出行 / 6 RHS：同一个 singular Gram 的 free-zero 解、全部原约束检查数、第三 RHS 的不可达均有明确手算预期。
- 实际 F32 位值：0x3eaaaaab 等于 11184811/33554432，3x−1=2^-25；不精确可行时 gap 为 null，cast/native verified 均为 false。负零身份、最大有限 F32 和 Inf/NaN 拒绝也与逐位语义一致。

数学 expected 是小例常量与独立求和，不从生产核返回的解生成。helper 的 problem hash 是公布输入格式的独立编码；这验证格式绑定，不证明真实模型来源。测试不是全尺寸或全输入域的完整验证。

## 调用与失败账本

逐函数检查得到：33 次公开 API，10 次返回、23 次预期拒绝；另 1 次内部 Work.add 故障入口并预期拒绝。合计 34 入口、10 返回、24 拒绝，与 freeze/protocol/outer 门一致。不能写成 34 次公开 solver 调用。

observe 在调用前登记 attempted，正常返回后、后续断言前登记 returned。拒绝控制核对明确错误码；不以任意异常当预期拒绝。后续组继续执行，但任一组失败会保留失败状态，不能因汇总计数而变为通过。

13×1 晚期位长例是实际 Fraction Gram 运算：13 个互异质数 p≤41，输入 1/p^360，各分母满足 2048 位准入。平方和约分后的分母为各 p^720 的乘积，逐质数模运算排除了消去；最终超过 32768 位。它不改生产常量，失败应在 Gram 阶段，returned 比 validated 多 1，且不应进入求解。

工作 cap 例明确注入 work_admitted=1500000，再尝试一次 add；真实增量仅 attempted=1，其余为 0。汇总只加 delta，不把注入基线当已做运算。生产全局常量保持原值。规范结果位长 cap 不是所有 Python 临时整数/GCD 的 cap；显式算术账本不等于完整机器操作数。

非空 caller trace 控制确认入口拒绝且原对象不变。各输入错误路径的优先门与当前 core 顺序相符，包括 m45/d129/k4、float/bool、摘要、物理覆盖、版本、stored 长度/SHA/非有限字。

## Outer、资源与成本范围

当前 operator 完整源保留已审 R1 的读取累计位置和 no-handle 规则。单次 Popen；10/12 s child CPU、256 MiB AS、单 CPU affinity、30 s 主等待及 5 s owned cleanup。终态观察在 deadline 之后仍记超时；日志超限也阻止接受。create-only 输出目录不覆盖旧结果。

已尝试 Popen 但未返回 handle 时，terminal_unknown=true、完整 child CPU/RSS=null，已观测成本保留；未尝试时才允许明确零 child CPU。不能借“没有 handle”推断没有执行。只有获得的 owned PID 交给原 cleanup，未改变进程或权限边界。

成功门要求固定九源前后相同、12 组通过、精确调用账本、无 accumulated errors、owned exit0、已知完整 child 成本及无预算超限。所有控制失败、source 后读失败、工件读取失败均阻止通过。最终 receipt 写失败有 stdout fallback；进程级故障、序列化前不可恢复故障仍须由调用方保留实际外部终态，不能凭缺文件补造成功。

完整 child 成本包含解释器/导入/fixture/计算/trace/输出；test body 只是其中子范围。parent CPU/wall 截止 cleanup 和来源/工件后读之后、最终 JSON 序列化与写入之前；parent cleanup CPU 不算 child CPU。audit hook 在模块导入后安装，只禁止额外进程和网络，并非完整文件系统或 OS 沙箱。已读源码自身只用合成对象与控制输出，不把该事实说成恶意 Python 隔离保证。

## 接受范围与后续

这份静态意见支持 root 按原 freeze 决定一次有限资格；不授权重跑旧 472、旧 suite、真实数组或模型。本轮没有执行最大 128×44×3 实例，不能声称最大规模完成或已有吞吐量。stored bytes 仅核提供位值的精确残差，不核 cast 关系或原生前向。未来实际结果应另行保存，原未执行准备状态不得就地改成实验成功。
