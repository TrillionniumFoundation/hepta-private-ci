# 冻结 B 阶段的分组选择

[先定方案](CONTRAST_GATE_PLAN.md) · [输入准备](contrast_gate_isolate.sh) · [HIA 调用](contrast_gate.py) · [逐组记录](contrast_gate.json)

两台机器各自建立新的空目录，只复制六份 GEPA 记录、六份补齐记录、三份 Python 源码、HIA 源文件与构建清单。用各自编译的库，校验摘要、只读密封和机器码后，完成六期选择。目录隔开了数据文件，没有给 Python 进程建立额外的操作系统权限隔离。C 成绩已经在项目中披露，这批选择只作开发用途。

每台实际运行 8,640 次分数计算、36,720 次候选对比较，加 2,592 次独立边界检查。所有 HIA 返回与整数预期相同，包含各参数取 0、1、上限减一、上限、上限加一、无符号 64 位最大值的笛卡尔积。两份 19,068 字节的完整输出 SHA-256 均为 01ef475260bd8d8886477e5064897c2afc654c5811061746495eeebeaed90ef9。下一个步骤单独读取重训后已有的 C 成绩，不更改此记录。

~~~bash
set -euo pipefail
bash contrast_gate_build.sh "$COMPILER" "$KERNEL"
cmp "$KERNEL/manifest.json" contrast_gate_kernel.json
bash contrast_gate_isolate.sh "$KERNEL" "$FRESH" | cmp - contrast_gate.json
~~~
