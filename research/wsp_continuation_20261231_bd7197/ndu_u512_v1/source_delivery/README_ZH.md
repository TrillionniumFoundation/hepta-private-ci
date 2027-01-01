# NDU u512 固定算术资格源码包

本包是未来可派发的源码与请求候选，不含本轮 Hepta 编译、VM 或原生结果。Core 已以确定性文本作者程序构造并逐字保存；实际资格由 Root 在新任务、新 store、真实 metadata 成功和独立源审之后单次派发。

## 要验证什么

固定原 16 个请求：7 个合格算术、2 个 kappa 不足和7个宿主类型/域拒绝。只有9个请求进入真实 Core。正常 HIAAgentService 采用同一 ELF 作 baseline/candidate，9×2 次 VM 和9×2次 native；一 emit、一 encoding 重编译，共2编译/链接。没有 adopt、lease、模型、梯度、收益采样或候选优化。

Core 与独立 Fraction 参考的实现不同：前者为固定 u64 limb 算术，后者直接有理数代数。本包同时保存预期704字节和标准SDK实际返回的完整缓冲哈希；这条路径不回收实际 native 输出原字。实际 ELF、measurements、原SDK成本与日志会保留。有限输入一致性不构成全域后端证明。

## 不取得的权力

epsilon、eta、完整收益law、四-law方差上界、选择后的联合有效性均没有实测。整数严格余量只能作为条件事实；不能赋予新生产接受权，也不改变已有 AlwaysRestore、stage、CAS、restore。旧研究的 SDK store、released lease 和 UNKNOWN 不被打开或重入。

## 文件和执行顺序

1. PROTOCOL.json 固定病例、预算、计数与失败语义。
2. source/author_core.js 是源码作者；运行阶段仅消费已冻 Core，不再执行作者。
3. source/independent_reference.py 与 fixed_finite_cases.py 只在未来许可阶段各按冻结次数调用。
4. source/prepare_metadata.py 仅核原 source/runtime/linker 字节与Python AST，不导入SDK或病例模块。
5. source/run_supervisor.py 与 run_worker.py 拥有唯一次阶段生命周期。
6. source/qualification_phase.py 沿固定原 SDK 实际路径运行；source/task_open_guard.py 仅改变两个精确path-artifact的绑定集合，audit直接继承，不增加调用栈包装。
7. SOURCE_FREEZE.json 是源身份；未来 metadata 原结果与外部终态、独立review、Root admission 是另外的门。requests/ 的占位科学请求不可直接派发。

原编译器492文件、198已含静态资源、另绑pyproject marker、92运行库key与GNU ld均在原ROG既有路径读取。源码运输包不复制这些旧环境，也不读取其旧模型/数组。92 keys不是整机或全stdlib闭包。实际环境不符应失败，不替换profile、selector、解释器或编译器。

## 成本与失败

120秒成功、124秒绝对收尾、provider125秒；单CPU、MemoryMax1GiB，虚拟AS与物理限制分别声明。7个host拒绝不是native拒绝；异常计数只给已观测下界，未知调用不填零。SDK constructor的内部discovery parse/verify/assemble存在，不能把目标编译计数之外的HIA工作说成零。完整费用只能报告实测区间；前缀CPU和墙钟起点不同，不相加。

早期额外病例草稿和证明符号记号修正保留为未执行历史；active workload始终为原16输入。本包不包含本轮成功执行结果。Root需阅读源审与真实metadata之后另写真实admission。
