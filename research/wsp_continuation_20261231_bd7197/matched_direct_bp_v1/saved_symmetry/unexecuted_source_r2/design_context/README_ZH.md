# 匹配 BP 的候选设计（尚未冻结实际训练）

这里保留源码审查阶段的四格候选设计、参数/目标映射。saved symmetry audit须先完成；若精确对称通过，以12域同目标 DIRECT/BP 为主，24只可另冻数值负对照。若不通过，先保存原缺陷，不能据已暴露64流选参。没有训练owner、投影器资格或实际BP实现；这些文件不授予科学执行许可。

PARAMETER_AND_SOURCE_AUDIT_ZH.md 给96/48/24/12的物理映射及current保护/parent预算。SHARED_OBJECTIVE_AND_DOMAINS_ZH.md定义候选共同目标。PREREG_PROTOCOL.json明确实际训练未就绪、所有arms只是候选；history保存进入对称性审查前的草案，不作为当前授权。无现成source/domain_reference.py、bp_kernel_draft.py或protocol_gate.py，不能把接口设想冒成可执行实现。
