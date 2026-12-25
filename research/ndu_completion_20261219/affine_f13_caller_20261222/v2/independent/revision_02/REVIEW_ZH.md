# f13 revision_02：F1 解码接线修复窄审

原 A/B/C 的 F1 是确定静态误拒：四参数窗口89B/13条交给旧75B/11条decoder。本报告保留原发现，只检查新修订，不执行任何候选、AST、SMT、Native、H 或 Git。

新根为 `/home/qian-qi/.cache/ndu-affine-f13-caller-checker-source-282018167c22-v1/revision_02`。11件73,302B已首末全文回读相同；REVISION_02_MANIFEST.json1904B / `44012d3ca39091ab765f802c766366b0be4fe236281b7c72de28606f7ec45ce6`。唯一运行源码变更是 hia_affine_f13_binding.py8183B / `c291b7f829dc00ebf8789006c56f6a68f334b4de564e5f294f6d728b44801e58`。

REVISION_02.patch8542B / `41c903b6cb43f47cab069128eac2f1922e775b32a22326d5280aa3764356c0e1` 的1hunk、13增2删已用原文逐行精确重建旧新全文；其余7个Python核从新目录完整读回，逐字等同已审A/B/C。

## 修复结论

F1在源码层闭合，窄改未发现新确定阻断。

bind_f13在模块初始化完成后延迟导入已有decode_f13；该decoder依赖binding常量，不在导入时反调bind，未引入初始化循环。完整固定2512B body仍受原decoder全部opcode、指令界、唯一E8、四IMUL位置和DAG门约束。

decoder返回相对函数PC。新窗口将键转换为START+pc，截取绝对[29202,29291)，检查固定89B、13条；从lo开始逐条要求当前位置相等、指令不越hi，最后恰到hi。随后完整Instruction列表与原四对load/store、两LEA、E8、结果load/store相等，E8绝对目标与local2470对应仍由原decode与expected共同检查。没有仅靠长度或SHA跳过语义对应。

旧call-capsule decode_call_window和其75B/11条profile不调用、不修改；原全image/source/callee SHA、frame分离、任意ZF、五义务和条件化证据范围保持。新LIMITS两项是该固定窗口身份，不是泛化旧profile。

## 费用与范围

binding增加一次完整decode；machine仍独立decode。现有decode统计是机器模型的那次观察，不应被报告成全程序只有一次解码。两次均受固定2512B与768条上限，仍在原总截止内；本报告未测性能、计数或SMT结果，已告作者保留实际范围。

实际f12三metadata/21原件、最终SOURCE_FREEZE、有限资格与H请求不在本窄审；不能用本报告补出尚未执行的通过。原整个affine/public lowering_refinement/硬件ISA/生产准入结论保持未闭合。完整原审阅保留于父目录REVIEW_ZH.md。
