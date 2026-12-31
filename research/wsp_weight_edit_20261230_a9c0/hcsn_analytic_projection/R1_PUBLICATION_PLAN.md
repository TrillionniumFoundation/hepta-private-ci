# Projection R1 公开源发布清单

新增可执行源共707行，逐字保留实际执行版本：analytic_projection.py 362行、native_selected.py 229行、make_report.py 116行。
附依赖 CSV、METHOD 和完整公开结果，按下述独立阶段发布；每阶段逻辑代码少于 500 行、总改动少于 800 行。
不把已有运行时/编译器/模型实现重新复制为新增源；以下为必须显式提供的依赖边界，不代表少发布这些依赖即可独立运行。

## 新增文件职责

- analytic_projection.py：prepare固定输入/预算；fit只TRAIN构造、VAL选择并真实HIA物化；evaluate仅冻结后的历史回放。
- native_selected.py：原真实161×10 Q28规划一次调用，冻结参考owner，保留实际拒绝；它依赖analytic_projection.py的原模型加载辅助函数。
- make_report.py：读取既有结果生成公开摘要，无拟合、前向或重新选择；其历史输入目录约定为源目录上一级的v6_recovered/neuron。

## 需要复用的已固定实现

- 模型：pen.py的features/logits；weight_edit_core.py的design/absorb/quality/choose_validation。数据、父工件与历史比较工件单独保存在授权证据包，不纳入公开源提交。
- 写入：native_chunks.py、runtime_identity.py、RUNTIME_DEPENDENCIES.v2.json、F64 HIA源和对应ELF；复用已发布runtime实现。
- 规划：ridge_q28_packed161.hepta、dense_reference.py、qualify_packed.py、cases_packed.py，以及review_build核对的生成器、Core、object、ELF、构建收据。全部具体SHA见CSV。
- Loader：hia_agent_runner.py与hia_program_selfhost.py、native_mapping_identity.py、hia_agent_buffers.py；另外review_build核对hia_program_native.py。不是完整Python/libc/内核依赖闭包。
- Python标准库、NumPy、SciPy；BLAS三个线程环境变量固定为1。入口需Linux x86_64及既有borrowed-bytes sealed loader。

## 路径与可重现性

新R1 driver通过prepare的--inputs、--native、--packed、--compiler接收本地bundle位置；输出目录是driver所在目录。
native_selected.py和make_report.py随后在同目录读取冻结协议，不应对已执行目录重复写入。
旧qualify_packed.py的COMPILER常量仍是历史构建工作区约定；发布必须注明这一限制。若为可移植性改成参数，需要新source SHA和独立验证，不能把改版伪称已执行原件。
依赖CSV使用逻辑角色、相对文件名与摘要，不包含实际私有绝对路径、权重值、逐样本输出或凭据。

## 提交顺序（本次发布修订）

| 阶段 | 文件 | 代码行数上界 |
|---|---|---:|
| H1 | analytic_projection.py、METHOD_ZH.md、依赖 CSV、本清单 | 362 |
| H2 | native_selected.py、make_report.py | 345 |
| H3 | REPORT.public.zh.md、RESULT.public.json | 0 |

H3 的 68 行报告与 481 行 JSON 共 549 行。各阶段先核对源码摘要和实际 diff，再以 expected_sha lease、force=false 更新研究分支。此处修订旧的 707 行逻辑放一个提交的建议；三份实际执行源码、依赖 CSV 和 R1 科学结果逐字保留。

R2 对角合同变换与后续交替投影各有独立协议和报告，不写进 R1 原始收据。
