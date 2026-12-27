# 当前在线 HIA 入口与 WSP 研究内核的接合状态

本轮重新调用实际 `hia_describe(manifest)` 并读取原manifest，再分别完整读取backend、compiler、target和validation四个profile。六个工具结果均完成，页尾均无next_cursor，返回内容全SHA与服务器声明身份一致。没有提交编译、求值、采用或回滚请求，也没有改installed provider。

此前一次在线入口因原venv路径不存在而失败；本次真实发现和读取成功，因此当前状态应更新为“发现接口可用，WSP所需profile仍待接入”，不能沿用“当前整个HIA入口不可访问”。

## 当前安装声明

| 项 | 完整身份或能力 |
|---|---|
| Catalog | `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8` |
| 安装backend | `929d12c5e99c8df5cc8c138aad7e9d527560b31dd8953126beec0a2920f0febe` |
| 安装worker | `7f767953145e722f4cf62cbb4e3617fa2f9b388f3940ad926b5bb9a7309ae642` |
| 语言catalog | `hepta.hia.program.v8`；backend列出v1到v8 |
| Target | Linux、x86_64、SysV AMD64 LP64 scalar entries、baseline-x86-64 |
| Compiler | HIA direct；无LLVM codegen、外部assembler和隐式profitability optimizer |
| 外部ABI | integer/bool scalar输入，最多一个scalar/unit输出 |
| Backend opcode表 | 包含整数、布尔、buffer、borrow、chain、call等；本profile没有列出F64算术opcode |
| 当前独立machine refinement | 单unsigned scalar、acyclic函数；≤64 operations、≤16 blocks、≤6 ABI参数字，`foreign_buffer_exports=[]` |
| Canonical Core→machine refinement | 当前profile明确为unsupported |

这些是本次返回profile的实际声明，不是对所有HIA源码、分支或研究内核的否定。`self_hosted=false`和`universal_backend_refinement_proved=false`也来自此profile。

## 与已执行WSP资格的关系

本轮方向修复后的Rust typed owner在隔离research root中已执行3次forward与2次inverse HIA参数补丁；完整回执收集与复核单独保存。该实验调用既有42664B研究F64补丁内核，并消费此前24张图的实际价值证据。它是实际研究运行，不是本次在线profile下新取得的F64或foreign-buffer准入。

当前live profile没有声明研究seq48 F64 head ABI、整个196字参数编辑buffer ABI或raw-mass多精度图入口的同等支持。不能仅把已保存ELF的hash塞入普通scalar context，便声称这些能力得到当前安装验证器支持；也不能扩大existing validation范围或把caller自报passed当成运行资格。

接合所需的具体工作是：核对repo中的weight_artifact入口是否已经注册到MCP；若有，冻结同完成事务的只读reconcile请求，以真实wire往返验证参数、owner/generation绑定及回执，而不新增native编辑；然后按实际入口增加所需artifact与数值profile，保留现有原件、预算和校验义务。协议发现恢复、研究本地事务通过、MCP transport资格、当前F64数值profile四件事分别记录。

本次发现不证明模型提高、冷启动学习收益或全权重规划完成。它消除了一个过时的入口状态判断，并把尚缺接口限定为具体合同。

## 完整原件

四份profile正文逐字保存为 `backend_MANIFEST_ORIGINAL.json`、`compiler_MANIFEST_ORIGINAL.json`、`target_MANIFEST_ORIGINAL.json`、`validation_MANIFEST_ORIGINAL.json`。含opaque artifact locator与request identity的工具原件保存在私有完整包；公开材料只给出不含这些locator的profile正文和完整SHA。
