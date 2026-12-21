# HIA 当前托管发现：原生代码路径已可读，数值闭环仍需逐层验收

本次 hia_describe(manifest) 正常完成，并按服务端给出的完整 artifact URI 读取了 manifest、backend、target、compiler、lowering、validation 六份原件。每份均完整返回、没有下一页，正文 SHA256 与服务端 artifact 相同。此处只报告发现与合同读取，没有执行新的 HIA Core、机器码或 NDU 算例。

当前 catalog 为 `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`。服务报告的安装 backend SHA256 为 `929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe`，worker 为 `7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642`。这些是本次接口返回的身份，不替代一次实际模型执行。

## 已明确的可用路径

- Core schema v1–v8；直接 x86-64 Linux 后端，SysV AMD64 LP64。外部 ABI 为整数或 bool 标量输入，至多一个标量或 unit 返回。
- 机器对象直接生成，不调用外部 assembler 或 LLVM；共享产物由 GNU ld 链接。canonical lowering 使用固定栈槽、固定 scratch registers、原 block 顺序与显式控制转移；没有隐含的收益优化器。
- 后端提供整数、比较、选择、缓冲区、借用及 call 等公开 opcode。当前清单不据此证明 F32 研究模型、decoder 或完整 VJP 已能载入执行。

## 必须准确区分的范围

独立 native refinement profile 限定一个 unsigned scalar acyclic function、至多六个 ABI 输入词、64 个 operation、16 个 block；它读取已保留的同一 Core、object、最终 ELF，验证明确 profile 下的返回/abort、内存界限、保存寄存器和终止义务。清单同时明确 canonical_core_to_machine_refinement 为 unsupported。不能把64个 operation说成整个HIA语言或所有直接代码生成的上限，也不能把一般direct build成功说成通过这一独立验证。

现有284-operation Q16 NDU Core不自动落入这个独立profile；其原式为9u/8+u^3/32，当前实际研究式为9u/8+u^3/64，数值范围也不同。完整公共图、Q32终端、真实媒体与827123个F32参数的互操作仍须专门实现和验收。

之前 failed127 和另一原生UNKNOWN作业是两条历史记录，本次正常发现不消除任一记录。没有通过改key、改输入、创建原作业目录或替换受限profile绕过旧状态。下一步应按实际消费者拆出明确算子和ABI，再按对应合同验证；本次不把计划或接口清单当作原生运行成绩。
