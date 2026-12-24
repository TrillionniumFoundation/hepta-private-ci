# 固定三候选 actual-quality backtracking 的云执行封装

该目录是 source-only 的最小封装。科学规则来自上级目录的 PROTOCOL.json 和三个 backtrack_*.py。当前没有新增 forward、梯度、encoder 或 provider 调用。

## 数据和函数边界

build_backtrack.py 只使用 Python 标准库进行字节、ZIP 和 AST 操作。它验证原 98,448,793 字节科学 ZIP 的完整 SHA，再原样提取 before.words、gradient_recursive.words、两份布局、八个 before SCORES、原 PROPOSAL 和环境。原 embedding/target 输入 ZIP 作为完整不透明字节保留；原独立读取审计的三份证据也原样保留。三份 native 输入的每件上限为 4 MiB，总上限为 8 MiB。

ENTRY_TEMPLATE.py 保留原600秒 Colab 私有输入资源机制与 joint_io 的完整归档机制。它在科学模块导入和任何 forward 之前逐字段记录原环境与新环境的差异；Python 完整版本、包版本及 init 文件身份、Torch 两种线程数不符即停止。安装、升级包和重试均不在该入口内。模块路径和解释器路径差异单独记录，不自动等同数值变化；本检查不证明底层所有编译库或硬件相同。

生成和评分只调用原 stateful_actual、stateful_actual_records 与实际模型恢复接口。旧 soft update、梯度计算、梯度范数重算、原 before forward、encoder 和旧交叉目标 panel 均无调用。预先固定的科学 namespace 为 1,890 文件，含24棵完整 actual 树、1,824个原始输出 payload、1,752个叶评分和三份完整22块候选 checkpoint。每档先完成全部八棵树，再读该档的四模态目标评分。全部三档完成后才按最大步长优先做 first-pass。

## 原件和完成判据

输出仍采用原 lossless ZIP 分24件、每件最多4 MiB的原始 IO schema，加 index/status、两份 native attestation、完整 stdout/stderr，总共30份 native 原件，上限96 MiB。原科学失败或无候选通过都应照实保留。失败、缺失或截断不等于 none-pass。

VERIFY_ORIGINALS.py 从 frozen ENTRY envelope 重建整个源码绑定，验证新请求与三份输入的 before/after attestation、原始 before/grad/metadata 字节、完整1,890文件集合及三份9,927,228字节 checkpoint、全部 ZIP CRC/SHA，再写入两份完整持久副本。两副本在同一主机，不声称独立故障域。该工具只做原件与生产者状态核验，不能继承旧数值独审资格。

FETCH_ORIGINALS_READONLY.py 仅在明确终态和单次 submit 后读取当前任务自己的30份原件。它不重新执行科学过程，不自行 collect 或 release；外层仍须完成全部原件门后才能释放运行时。新科学执行必须等主代理发布具体 frozen source 并给单次 GO。
