# 可见二分支风险预算门：源码候选

一般门的五个u32参数符合现有ABI规模，但其u64乘法和u32右移不在当前独立safe-core机器证明集合内。一般门保持BLOCKED，不能用窄profile的成功代替。

本目录包含：
- risk_budget_general.hia：完整给定域的42-op公式候选，尚未import/编译/证明。
- risk_budget_half.hia：同五字ABI的36-op独立窄profile，只接受p=0、1/2、1和费用比1、2；未执行。
- gate_reference.py：整数与Fraction两种表达，以及保守向上/向下编码；不计算exp。
- qualification_cases.py：每profile固定504数值输入与24个host-only拒绝；目前未生成workload或运行参考。只为窄profile提供minimum_workload，须调用方先持久化每次返回。
- THEORY_ZH.md：可见性、输入、无溢出、保守舍入与范围。
- SAFE_CORE_EXTENSION_ZH.md：当前MUL/SHR缺口与需要单独实施的最小证明扩展。
- CAPABILITY_AUDIT.json：已存Git证据、确切范围及未读私有原件边界。

## 当前状态

没有实际executor或publication receipt，因此本目录没有授权首次数值/编译/原生运行的命令。所有代码只是待root审阅冻结的候选。不能把Python源码存在、手工语法审阅或opcode清单计数写成HIA准入成功。

未来若批准窄profile资格，必须先增加并审阅一个真实有界preparation/执行/完整保全入口，绑定此source manifest、当前正常服务身份、固定输入和每次实际终态。它须保留完整原字、实际模型/原生/求解器/控制/I/O费用，不能重用posterior16旧结果。PROTOCOL.json给出固定504+24矩阵和2016个完整same-artifact native/VM返回的计划，不是测量。

planned workload的ASCII compact JSON加一个LF为62040字节，这是从固定语法/数字长度推导的元数据；没有生成或评价输入。实际生成后还须重新核真实字节/65536 inline门。一般门没有可用的当前独立native资格路线，须先审读部署checker源码并建立新profile，不得跳过证明门。

## 参数语义不能从字格式推断

n+512d只复用格式。节点必须提供真实可见后继事件概率，不能把隐藏目标posterior当成实际可见分支。pure gate也不证明概率校准、费用exp上界、子条件矩上界、共同scale或state/owner绑定；这些由完整caller合同保证。

反事实预算数不是生产权限。0/1/2返回只表示当前整数不等式，未实现NDU求解、训练、全F64/full400运行或部署。
