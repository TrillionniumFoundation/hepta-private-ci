# 实际 ELF 链接依赖

完整解析固定 1728 B ELF 原件：ELF64 little-endian、ET_REL、EM_X86_64；public next64 是 section 1 内的全局函数（offset 884、size 67），内部 __hia_native_fn_0 是局部函数（offset 0、size 884）。另有一个具名未定义符号 abort，由正常 gcc 链接的 host C runtime 提供。因此本包不称该对象 freestanding，也不把此失败依赖当作浮点/邻数 host fallback。

首次纯元数据脚本误要求“无具名未定义符号”，因此断言失败；原返回完整保留在交付。随后的完整 symbol table 读回明确了 abort。没有编译、链接或 native 调用，也没有修改原 ELF。最终检查应要求这个确切依赖集合，而非放宽成任意动态依赖。

原边界实际 compile.PROCESS 原字已保留，显示同对象通过 /usr/bin/gcc -no-pie 的历史链接。它是本次最小编译 argv 的来源；新 hybrid 仍须由 root 保存新的真实编译器身份、完整链接原件与 binary pin。
