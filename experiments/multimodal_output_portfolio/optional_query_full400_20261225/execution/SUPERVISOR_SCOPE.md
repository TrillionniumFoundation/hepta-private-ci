# 实际执行器范围

`execute_once.py` 是从已资格的 observation42d4监督器同字节复制后，仅将科学子入口改为 `run_optional_qualification.py`。完整差分另存。它实际创建新进程组，执行一次，0自动重试，并保留源快照、全stdio、终态与完整前缀ZIP。

它从 `PLAN_FIXED.json` 读取实际源 SHA 和解释器身份；执行器自己的成员也按 `EXECUTOR_MANIFEST.json` 验证。root必须在整体发布后提供真实不可变commit。此处没有创建任何已运行结果。

120s是准入及等待deadline accounting。Popen前在所有意图/stream I/O之后重查；子wait限制90s；终止宽限最多两次2s。归档、父I/O和调度不承诺硬实时上界。外层仍可能遭OS故障，所有能保全的原件保持，不凭文档补全缺失输出。

固定科学：29新完整图+1新static prefix、28双目标中央比较、6遗漏、18拒绝、180完整原子；0旧37图重放、0训练、0旧fit/select/eval、0HIA或native。只有完整真实返回并满足32MiB传输门才返回整体0。

