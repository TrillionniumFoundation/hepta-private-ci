# 同一实际 image 的最小调用组合片 A

本片是 SOURCE ONLY。没有 import、AST、SMT、Native、编译、模型或 H 进程。R2 局部资格的实际完整结果仍由 Root 核验；本片没有把三叶子预填为通过。
原 image 35798 B / 01f1c51157ff814e95eca3cc13c80cd35fe8a9fdba7bb1e162924cb36b701742 不改。新模块仅消费原六文件、原 Core parser 和固定 d3 源身份。

## 固定三调用点

|调用|源位置|image 半开范围|CALL PC|参数数/完整指令数|
|---|---|---:|---:|---:|
|f0→f4|bInputs: v68=call(v66)|[3737,3784)|3765|1 / 7|
|f8→f6|b11: v120=call(v118,v119)|[18888,18949)|18930|2 / 9|
|f12→f11|b8: v64=call(v53,v54,v63)|[25305,25380)|25361|3 / 11|

这是事前选择每个目标的第一个调用点，不按新 SMT 结果挑选。除 f0 循环与 f7 的规范化循环、f10 的 bit-length 循环之外，当前闭包仍有其余未证明函数；本片没有把 caller 可达性、循环不变量、buffer 或 whole-affine 纳入已证范围。

## 实际源码到字节绑定

现有 assemble_program 完整验证原 Core；新 binder 只选原 call 的参数名、返回名、类型和 block。固定 d3 先遇到的 SSA 名得到顺序索引；不能把 v118 当第118槽。f8 的 v118/v119/v120 实为76/77/78槽。三个 caller 共174/92/105个名称，frame=(名称数+1)×16+576。
实际解码只有 REX.W、RBP+disp32 的 MOV/LEA 和一个 E8，完整覆盖47/61/75B，逐条同源码映射比较。E8 的 signed rel32 指向 R2 已固定叶子起点。原 generator、names、multi_results 三源身份同时须在原 actual build 的1080文件闭包内。
这些是当前调用窗口的对应；从公共 entry 到该窗口的 control-flow/活跃变量关系仍是调用方前提。

## 参数、返回与 frame 摘要

设 caller RBP=B，RSP=B−F，B mod16=0。参数表从 B−F 起，16B槽仅写低8B；结果从 B−F+512 起，仅8B。CALL 实际将 C+PC+5 写入 B−F−8 的8B返回槽；callee entry RSP=B−F−8。
每个叶子摘要允许私有 [calleeSP−4096,calleeSP) 字节任意改变，保护返回槽、所有参数字节和其他 caller bytes。正常返回写8B结果并恢复 RSP 与 RBX/RBP/R12–R15；RAX/RCX/RDX/RSI/RDI/R8–R11和flags均任意毁坏。abort 不返回、不写结果，不执行 caller 后两条 MOV。
上述 callee 事实是显式条件，当前模块没有模拟 callee body 或把其证明结果伪造成硬件事实。结果/abort为共享的任意函数，机器实际读取的参数与源的原槽参数同时送入该函数；不存在以 producer passed 为真值的判断。

## 可观察字节

模型以任意64位地址q跟踪一个字节，所有8B读写仍按小端真实地址展开；q为未限制的符号变量，因此反例查询涵盖每个可能可观察地址。callee-private区允许任意字节；该区外须精确等于源调用关系规定的参数副本、真实返回地址、正常返回结果及目标槽，其余所有字节保持初始值。特别包括高8B槽填充、未选 SSA、保存的 RBP/父返回地址和全部外部字节。
源与机器都保留 abort 之前的私有参数副本与 CALL 压栈；没有错误声称 abort 后整个栈未改变。正常/abort 两路径的 capsule 指令前缀分别为2n+5/2n+3；symbolic模型构造可处理后两条的表达式但其写入有非abort条件，计数明确不是硬件执行量。

## 未验证的环境条件

真实loader必须执行固定 text，执行期间text不可变，与全部可写 caller/child frame分离。模型显式施加非回绕/地址分离的算术条件，但没有读取或证明实际虚拟映射权限。栈须映射、初始化且具相应访问权；异步信号、硬件故障、并发修改和自修改代码不在合同。
本片不改变 installed runtime、原 compiler、Final Native、旧 R2 源或 public lowering_refinement 门。即使未来本片查询满足预期，只能称条件化调用窗口通过；callee 完整证据、其余 body、公共入口三buffer和whole-affine仍分别证明。
