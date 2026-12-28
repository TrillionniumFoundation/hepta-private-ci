# HIA 固定整数行检查的本轮状态

## 精确对象

- 已安装catalog：`61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`。
- HIA源718B：`87cad0914f4273e281ae47f6657d76c0d018feb8e2ef8ac44f9887217209b5a0`。
- Core1706B：`a0c49d8495534e9debb710fee188b7d4909de543aa35a7ac9b4c5d29f3cfceca`。
- object1368B：`00258c7ca45982b3fc2b760898ecf1733394e28914547291ce72c5636a9ff4c7`。
- 最终共享ELF13712B：`fe382a1a0296779b2e2110aa10ce5c68cddca3ffef33b324ebbae5312a97853a`。
- 冻结35例workload：`0c1cf3e40616719491a46119334144b1c6411cb551aa60ea40359c26e65c2294`。

检查函数row_gain(a:u32,b:u32,row:u8)计算u64的2a+b，仅row0/1合法，界分别12/6。它是v=(2,1)、q=3/4、非负系数以1/8编码的两行充分条件检查，不是任意Cell、真实网络增益或学习过程的证明。

## 新执行与原件

旧context已经过期；在旧context执行新的verify得到E_HIA_BUDGET，保留在initial_records.json。随后为完全相同源、目标、objective和workload创建独立30分钟研究context，未修改旧context。

| 步骤 | durable job | 已观察结果 |
|---|---|---|
| 新context | `1a25da78a1b-e37d-24beb` | 成功；ctx-b370d72ed49d4bc389fe53926b414d13 |
| 同源candidate | `1a25da7ef0b-e37d-24bf5` | 相同Core SHA，未采用 |
| Core验证 | `1a25da870e8-e37d-24bff` | core_admission真实proved |
| 原生emit | `1a25da90afd-e37d-24c0e` | hia-direct，相同ELF SHA，未用LLVM/外部assembler；使用linker |
| native编码检查 | `1a25da9e405-e37d-24c1f` | core_admission和encoding_check真实proved |
| 私有Z3完整wheel恢复 | `1a25da9b94e-e37d-24c1b` | 下载仅缺失501344B并拼接完整固定wheel成功；准备脚本末尾内部属性探针报错，exit1，保留 |
| 修正只读solver探针 | `1a25daab9a9-e37d-24c2f` | 已提交原job；process_read遇全局MCP超时，最终状态仍未知，未重新launch |

完整请求/响应见initial_records.json、build_records.json及private_ready_records.json。准备脚本原件complete_private_z3.py保留失败，不覆写成成功历史。

## 没有关闭的门

冻结objective仍要求core_admission、encoding_check、lowering_refinement三项。没有删除第三项，也没有通过修改objective或用普通hash匹配替代其语义证明。既有服务lowering证明受Python Z3绑定与系统lib版本不匹配影响。

本轮按官方固定SHA `7e103a6f203f505b8b8b8e5c931cc407c95b61556512d4921c1ddc0b3f41b08e` 恢复完整29268352B z3-solver4.15.4.0 wheel，只写任务私有目录 `/home/qian/hepta-circuit-stability-4379076-20261210/z3-private`，未改系统、共享venv或HIA分支。原prepare脚本已导入4.15.4，末尾使用z3core._lib内部属性导致AttributeError；修正的只读探针按照真实checker的Z3_get_version函数对象定位native library，但其原job结果尚未读回。

因此不能写成全部HIA验证通过。独立精确ELF SMT、原生35例执行、正式服务lowering收据与evaluate仍未完成。即使后续独立SMT通过，也必须标明是standalone exact-byte研究验证，不能伪造成服务签发收据。已安装checker的信任域本来就限于有限Safe Core、独立Python Core/x86/ELF模型、固定Z3及SysV/loader假设；不证明完整硬件ISA、整个HIA语言或并发安全。

这条工作没有模型训练、未见语义效果评价或速度优势结论。源算术的证明与新的softmax增益推导分别是数学结果；它们不能填平当前原生proof/evaluate缺口。
