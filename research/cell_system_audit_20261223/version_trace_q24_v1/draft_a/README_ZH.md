# 八槽版本迹：静态源码候选 A

六源已由 root 和独立审阅者全文检查。这里发布的是原始 AST 静态冻结；截至此冻结没有 render、组装、编译、native 或数值资格。计划 220 f0 / 6 host 拒绝仍须等待完整名册与 runner 审阅后执行，不计为结果。

`generate_trace.py`、`generate_validation.py`、`emitter.py` 生成受限 HIA Core；`wire.py` 定义 832 B 帧、576 B 状态和 host 绑定；整数 oracle 核完整结构/返回码/字节，Fraction oracle 独立核数值和从真实 genesis 出发的连续历史。两者共享 wire，不是两个独立完整 ABI 验证器。

首版固定八槽，每版最多十六次 advance，总 tick 最多128；保留所有退休版本，无截断、祖先映射或参数更新。trace数值64 B，连元数据状态576 B，帧832 B；这些逻辑大小不等于进程RSS。Core身份字段只检查非零并回显，实际字节绑定与缓冲区重叠由host核验，不提供来源授权。

原始合同与补充另存；原件 SHA/bytes 以 `SOURCE_DRAFT_A_V1.json` 为准。后续执行结果须另外发布，不回写本静态冻结。
