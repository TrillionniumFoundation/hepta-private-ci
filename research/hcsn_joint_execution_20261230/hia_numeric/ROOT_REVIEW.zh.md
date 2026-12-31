# Joint9 原生数值核与固定官方编译器：执行前复核

复核对象为 SOURCE_FREEZE 的 a09db35c05e7b9d9d8a71a199aba1e4a1bc035433e5c24762d31aa94d98edaeb，及 COMPILER_SOURCE_FREEZE 的 b6f2bd4d3d61db6d962c601434de41a267e8ea4d933f752b08d9b68f9f06b8e1。本文写于这两个阶段的首次新编译和数值执行之前。

## 证明与源码对应

逐项读过 core_source.py、reference.py、journal.py、native.py、freeze.py、qualify.py 和 portable_compiler.py，核对了协议和 SEMANTICS 的数学边界。源码先检查长度、概率坐标及质量、矩阵坐标及行质量，合法域内才运算，所有结果算完后才开始写回。每个非负部分乘积和均不超过 S²=2^62；域检查中的和最多 9S，故不需要依赖有符号溢出或回绕。点积也使用这个已证明的上界。

保质量舍入的排序参考与 Core 成对 rank 实现不同。总余数为 rS、r∈{0,…,8}；最大 r 项余数之和至少 r²S/9，因此一步 L1 误差至多 2r(9−r)/(9S)≤40/(9S)。零分子不会被赋予正质量。连续递推的误差累积使用随机核的 L1 非扩张性；外层 CTMC 必须另计初态量化、核量化与 Poisson 尾。这里的整数舍入没有被当成可微算子。

原生接口保持完整 u64 返回，ABI 状态处于高 32 位，不能截断后误判成功。资格协议包括 130 次实际调用，覆盖非对齐地址、输入和红区完整性、错误长度/数值域、64 步递推；输入先落盘，全部返回与字节结果落盘后才能进入下一调用。Python 参考只承担独立规格，不承担原生回退。

## 编译器与发布边界

固定 Hepta@809f3523b585a33f2229db941de052cce9b35be8 的上游源码包保留全部原始 Git blob 字节和原有许可。独立脚本先核对外部冻结 SHA、分块、整体归档和全部源文件，再通过原 verify_program、emit_program_machine 和 compile_program_machine 入口工作。它不改 verifier、emitter、借用 ABI 或已有 runtime 的配置。若进程已有 HIA selector 或已加载 HIA，直接拒绝。

官方构建结果必须含真实 canonical Core、ELF、构建回执及真实导出清单。源码图、准入图、ELF 和身份链逐一绑定。RUN_FREEZE 的生成只固定构建身份；父任务还须收回、审阅并推送真实构建结果，之后才安排新目标 ELF 的首次资格调用。独立官方编译器构建通过也不等于已恢复当前 H 服务或 installed runtime 已采用。

本轮已先尝试 HeptaRuntime：Colab 只读容量观察有 3 个 ready 的 CPU 候选；随后新请求统一报 request audit unavailable; dispatch refused。已发布的 joint_flow/COMPUTE_ROUTE.json 保留该事实。构建通过预先声明的 GitHub Actions fallback 执行，平台凭据和 private input 都不进入本包；不经过绕过审核的 SSH 或自建远端入口。

新增 hcsn-joint9-hia-build.yml 只在固定源码冻结或构建 workflow 变化时触发一次；普通后续提交不触发重建。构建阶段上限 600 秒、链接上限 60 秒、无自动重试，所有现有构建/失败文件保留。构建 workflow 不调用 joint9 ELF，也不运行数学实验。目标数值资格和全联合流分别在实际二进制冻结后执行 130 与 4052 次调用，尚不能在此记为通过。

## 接受结论

批准以上冻结版本进入独立官方编译阶段。实际准入、机器码发射、ABI、数值资格和连续神经模型联系分别判定；此次源码审阅不替代这些结果。有限联合态的数值实现成立后，原连续首次通过过程的参数识别、全模态模型收益与任意知识直接赋权仍需各自证据。
