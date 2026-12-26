# 一般风险门所需的最小 safe-core 扩展

状态：静态实施设计；没有更改任何运行服务、checker、catalog或既有证明，没有HIA调用。一般门当前保持 native-refinement BLOCKED。窄profile不是本节扩展的替代完成。

## 已定位的边界

冻结53ff686b保存的machine_validation.txt列出unsigned add/sub、位/布尔、比较、wrap casts、select等白名单，排除MUL和shift；backend.txt则明确包含int.mul.wrap/int.shr.checked。直接发射能力与独立机器语义能力不同。

risk_budget_general.hia只增加两类已存在Core操作的证明需求：5处u64 int.mul.wrap，以及2处u32 int.shr.checked，count为常量9/16。总42ops、3blocks、1function、5个u32 ABI参数仍低于原64/16/1/6限制。无需扩大这些资源或引入F64。

公开规范定位到hepta/hia_safe_core.py、hepta/hia_safe_core_x64.py、hepta/hia_safe_core_elf.py，以及Agent lowering_refinement消费路径和test_hia_agent_native_machine_validation等验证入口。本轮正常Git搜索没有找到前两个实现文件，只找到保留指南、协议和回执。下表是按规范定位的职责设计，**不是声称读过部署源码后的可直接应用补丁**，不编造函数签名或行号。编码前须从正常授权源码分发取得并固定与部署worker对应的完整文件身份。

| 层 | 最小职责 | 不变条件 |
|---|---|---|
| 独立Core模型 | 新profile加入u64 wrap multiply和u32 checked logical right shift | 独立于producer VM/emitter，不把host expected数值当符号结果 |
| x86解码/执行模型 | 建模实际发射的机器形式及寄存器/flags | 先读新实际object/ELF，不猜MUL/IMUL/SHR形式 |
| Core/profile | 明确增加两个opcode与位宽 | 旧profile不变，unknown/unsupported不得变proved |
| Agent消费 | 新checker/profile/catalog身份和完整five obligations | 旧posterior证明不认证新checker或新程序 |
| ABI/ELF | 五参数、一u32返回、空foreign exports | 原ELF/loader约束不变，不新增buffer或adoption |
| 资格 | 正控、同时修改object+ELF的负控、实际native/VM | 保留首次失败；encoding与独立语义分别报告 |

新的worker/checker文件会改变完整身份；须新冻结安装/验证身份，不能复用原7f7679… worker回执声称扩展已部署。本设计不执行服务更新。

## 1. Core位向量语义

u64乘法结果为(a·b) mod2^64。符号模型可用64位bitvector multiplication，或128位零扩展乘积取低64位；须核两者等价，不能signed比较或错误截断32位。wrap操作对全u64域定义，包括回绕输入；风险门另有有效路径<2^56证明，不能据此省掉一般word语义。

checked logical right shift先按原始完整count判断0≤count<width；u32宽32。有效时为unsigned LShR，无效时按原Core trap合同处理。x86低5位count masking不能代替Core准入，否则count32/33被错接纳。当前程序只用9/16常量，但扩展声明域必须与实现一致。

允许进一步选“仅u32且count是静态0…31常量”的新profile，前提是验证器真的检查、名称与范围准确。不能靠作者注释假定count安全，也不能以signed算术右移替代。

## 2. 机器语义不只是加入allowed-opcode

若实际机器用unsigned MUL，须建模RDX:RAX完整乘积及CF/OF；若用IMUL取低64位，低乘积与无符号wrap一致，但flags不自动相同。须保守处理架构未定义flags，不能未经证明将后续分支固定。实际发射形式在读取新对象前是未知项。

SHR须核指令宽度、REX、CL或立即数count、x86 mask及零count保持flags。32位寄存器写在x86-64上清零上半32位；不能用64位SHR或SAR替代。继续逐字解码保留text，包括不可达区域，拒绝unknown字节。object与ELF被一致修改仍须通过独立语义。链接、立即绑定abort、section/PT_LOAD/relocation、返回栈、callee-saved与16KiB stack假设不变。

## 3. 五字ABI与功能证明

当前SysV AMD64容许六个扩展参数字，新函数只有五个u32：probability、fee、q0、q1、qp。需验证五个参数位置及narrow normalization，不能只复用原两个u8案例。第五参数与第四/第三互换须被负控识别。

raw argument-register的未用上位字与P的18…31位不同：前者按u32 ABI规范化；后者是实际u32值，须由profile guard返回2。机器模型从任意raw寄存器字开始，不假定其上位已经清零。

Core等于ELF不自动证明Core实现了目标不等式。功能证明还需要：完整解包与保留位/零分母拒绝；0≤n≤d≤256和正费用两分量≤65535；先扩u64且两边<2^56；<=包含等号；0/1/2与整数/Fraction参考一致。

真实可见分支概率、公共scale、子预算上界、当期费用上界和owner身份仍来自单独合同，不能从五个整数证明。校准、exp包络、NDU求解与full400保留各自边界。

## 4. 新扩展资格必须另行冻结

至少保留以下预定义务，不能把它们写成已通过：

- u64 wrap乘法的0、1、最大字、2^32/2^63附近以及高64位非零情况；不能仅测试本门<2^56输入。
- u32 logical shift的0、1、9、16、31与32/33/最大count拒绝；高bit置1区分SHR/SAR。
- 五参数ABI交换、dirty upper words、u32返回宽度。
- 一般门固定504数值cases及24个host-only原类型拒绝，仍待生成/执行。
- object与ELF同时改MUL为ADD、乘法窄化32位、SHR改SAR、漏count guard、<=改<、去掉P高位guard、交换费用分量或第五参数的错误产物。

错误产物应得到真实反例或明确拒绝，不能只凭producer重导出不等。独立profile保持nonvacuity SAT与四个violation UNSAT；unknown/超时/unsupported均未证明。原64ops/16blocks/6words无需扩大。

本文件没有部署补丁，没有新数值资格或执行授权。已有整数ABI说明存在具体接口入口；一般风险门的独立native闭合仍待真实扩展和全新资格。
