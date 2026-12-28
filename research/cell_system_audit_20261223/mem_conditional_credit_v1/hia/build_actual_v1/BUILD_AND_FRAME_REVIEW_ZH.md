# Direct-quarter：实际构建、完整原件与机器栈审阅

本目录保存已结束的唯一 Colab 构建原件。实际 request 为 `cell-fcf2-mem-direct-quarter-build-v1`，正常 plan digest 为 `eb69b8b4dd26cf26e08abd8b1e289c79f09587e4df6bd420bf46afddfe52bb90`。原字段不匹配的失败 plan 与唯一字段修正见相邻 cloud_build_v1；没有修改 SDK、资源门或科学源来通过。

## 实际执行与收齐

- h execute `1a2a6ff0aa9-d253-1984a`：权威 exit0，完整 stdout18,147B、stderr0；SDK 原 provider job `aef9eff5-9a34-4fd9-a41c-c2a8ecf8441a`、submit_attempts1、REMOTE_TERMINAL、succeeded。
- h collect `1a2a705f6a3-d253-19969`：权威 exit0，原 stdout24,637B完整；SDK COLLECTED。13 请求产物全齐、逐件大小/SHA与execute相同，总2,839,864B；原云运行时于2026-12-24 07:49:04.430330 UTC确认释放。
- 原gzip为2,772,287B，SHA `3dee106168542a1fb61e7e6fe6698a2e735d89a98586a42054fe284b27598218`，按原8个连续分片完整保存，不能把8个分片分别当作gzip。
- root全文审阅只读收档脚本后唯一执行 h `1a2a70a9394-d253-19a44`，权威exit0。324成员、8,343,286B全部逐成员校验和读回；23候选源、254原编译器源、B3 image和完整u64返回均一致。该检查没有导入候选或加载库，没有新编译/应用调用。

## 构建事实

新源仍为 `25326d9b008939fc615848ed321fe169b742fe6d87c823da6bd82beda255c51e`；原R1 program与prepared源不变。原B3编译器实际调用区间为[1,1]，返回完整u64=8016，ABI高32位为0，输出前8016B与object一致；应用调用0。

| 原件 | 字节 | SHA256 |
|---|---:|---|
| object | 8,016 | d4d54fbfc7dffae146e0f5f375c52260ea0044fe58b27c8141e81f4223fb1b11 |
| libmem_direct_quarter.so | 17,256 | aeeeaf8824a93a13626c59d3bc26d91c7485c9111919a6049e0f19c052830571 |
| 原build/BUILD_RESULT.json | 3,625 | 6d648b23bfa7a50c6e126fac4265ae47a066501a1d26fe8e9380934694f79509 |
| .text | 7,438 | 441bc3a012848adbd69c89768e2756c6446155df14452844650b35ead74ffd48 |

编译器调用观测16,626,866ns包含在原build记录的512,334,139ns中；该阶段又包含在云包装收档前2,714,575,150ns及含归档3,912,962,726ns中，不能相加。提供方分配、传输、收集和本地只读审阅分别另计。两个进程RSS峰值也不是同时进程树RSS。

## 实际机器栈

root审阅check_actual_frame_v2的完整源码，并绑定实际object、library、原disassembly、program和build五件原件后，唯一执行 h `1a2a70b834f-d253-19a75`，权威exit0。该步骤只读，不调用objdump、不dlopen、不执行f0。

原disassembly覆盖全部1,449条机器指令，逐条字节与object .text匹配，object与linked library .text完全相同。实际入口78B；入口frame64B，Core f0 frame4400B（4096+304），调用图只有入口→f0，没有helper或递归。RBP保存恢复平衡，其他callee-saved寄存器未使用，所有调用位16字节对齐，DT_NEEDED为空，linked stack不可执行。

最大生成库增量栈为 **64+16+4400+16=4,496B**，已包含两个活动frame保存的RBP及入站返回地址。这不是整个Python/ctypes进程的栈峰值。输入指针仍要求调用方提供实际映射且不重叠的borrowed buffers；静态栈检查不代替数值、Core拒绝优先序及零写验证。

实际FRAME_CHECK为3,681B，SHA `fe01ddf650d2fbb5591a0b2d7c5b09646fc4df6e20e4539af614d53dcdbc44c8`；root绑定ELF_ADMISSION为1,704B，SHA `75282a3d0d66d4466a6a1c3103b5901e2ed2b17c9899f8304ef3c281434eff76`。第一次读取admission遇到工具内部错误，仅重试读取；原writer只执行一次。

## 下一出口

固定33 native（10成功、23实际Core拒绝）+6 host资格仍未派发。本目录不报告Rust测试通过、真实MEM/trace信用闭环、训练收益或RSI。后续应用包装仅允许实际云Python身份及本次新输出路径的受限GO派生，其他科学源、ELF、名册和预算须绑定本轮原件。
