# ProgramCell 既有消费者的新 HIA 整数后端接线与资格回执

## 结论与范围

固定基线为 `TrillionniumFoundation/hepta-private-ci@bf1a28e55f85c57cb66e2a0e67466d51baaa8568`。原 `qualify.py`、`cold_consumer.py`、`cold_validation.py` 仍依赖仓库缺失的 `hia_specialized` / `hia_kernel`。本候选只修改这三个消费者，明确使用已发布的 `object_tasks/hia_integer.py::NativeIntegerCell`，并将实际执行后端加入冷加载及运行前后的源码身份检查。

这不是旧历史 ABI 的恢复，不改变 HIA 编译器、后端生成器、numeric 算术、显式程序编译器、修复算法、冻结场景或独立任务参考实现。没有 GPU、梯度或优化器调用，也没有新增设备操作权限。修复的是既有有限 ProgramCell 的真实原生资格入口，不能据此声称已完成通用 foundation model 或 RSI。

固定源：[三个消费者所在目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/bf1a28e55f85c57cb66e2a0e67466d51baaa8568/tools/hcsn/program_cell_20261231)；[既有 HIA 后端](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bf1a28e55f85c57cb66e2a0e67466d51baaa8568/tools/hcsn/program_cell_20261231/object_tasks/hia_integer.py)。

## 具体合同

- 四个原变体 parent、child_a、child_b、merged 均为 state=8、event=15、output=8、rules=14，参数数 560。打包长度 8+8+2×14=44，满足已发布后端 ≤63 位的限制。
- 完整 native 构建映射必须覆盖每一个变体，且目录为非空字符串；拒绝夹带 None 的部分 native 模式。单独纯数字模式仍使用全 None 构建列表。
- 纯数字冷消费者精确接受 numeric.py 和 cold_consumer.py 两份源身份；native 冷消费者精确接受这两份及 object_tasks/hia_integer.py。缺少、额外、替换路径或错误哈希均拒绝。
- 源码哈希在重放前核对，在成功完成时再次核对；完整资格的 SOURCE_IDENTITY / SOURCE_IDENTITY_AFTER 也纳入真实后端。原始 .weights.json 必须字节身份一致且规范编码。
- 新后端自己的 generator、numeric、权重、生成 HIA 文本及 program.so 身份检查保持原实现。错误变体的合法构建可以通过加载，但 forward 在任何 FFI 调用前拒绝不匹配权重；不会静默改用 Python。
- 本检查是受控运行内的文件身份核验，并非对敌意并发文件替换建立原子文件系统证明。

## 实际执行证据

ROG durable job 为 `1a2d43a4877-5600-388d`，exit 0，stdout/stderr 均完整保存。根目录为 `/home/qian-qi/work/hcsn-rsi-20270101-26aed7e827ca/program-native-repair-v1`。原工具启动、编译与比较命令在 operation_receipts 及 native_gate_v1 内保存。

Hepta 编译器仅只读复用 `dc7c2d68440cc030426054e19665b6f20a85290a`，位置为既有 `/home/qian-qi/work/hcsn-rsi-20270101-3d881259/hia-phase-static-v1/compiler`。执行前后 HEAD、tracked clean 状态、assembler 与 backend 文件身份一致。四个 native 构建全部在本任务新 builds/ 子目录生成，每个构建都保存 HIA 源、规范权重、program.so 和完整 build.json。

| 实际检查 | 结果 |
|---|---:|
| 四变体 HIA 新编译 | 4/4 成功 |
| 原完整资格检查 | 552/552 通过 |
| 全状态域 | 每变体 256×15=3,840 行，合计 15,360 行 |
| 原冻结轨迹 | 84 条脚本，每变体共 9,608 步，合计 38,432 行 |
| warm native forward | 53,792 次，全部逐完整 Step 与 numeric 相等 |
| warm 每变体 FFI 次数 | 13,448 次 |
| 独立冷进程完整逐行比较 | 38,432 行，0 差异 |
| 独立冷进程 native forward | 38,432 次尝试及完成 |
| 新冷消费合同进程 | 15 个：1 个正控制、14 个预期拒绝 |
| 冷合同正控制 | 36 行，36 次 native FFI，逐 Step 相等 |
| 代码/编译器前后身份 | 全部相同 |

完整 warm 面板仍使用原 evaluation：state、output、guards、active 的全部 numeric Step 与 HIA 比对；独立 symbolic_reference 仍负责原任务语义。cold_validation 比较每一行的序列、权重变体、事件、先前状态、完整 numeric Step 和完整 native Step。没有缩减为只看终态。

总原生计算门 wall 13.927494272997137 秒，child user+system CPU 13.778805 秒；四次编译分别约 0.203、0.204、0.216、0.181 秒，完整资格子进程约 11.947 秒，额外冷合同约 1.157 秒。计数来自实际调用及回执，不表示持续研究时长。

原任务面板未改变：4 development、64 heldout composition、16 long loop。64 条 heldout 是 32 个镜像种子对，不是 64 个独立真实用户任务。保留原父模型故意不清空 cancellation pending 的缺陷；两个子模型各修改一个已有系数，merged 合并两处。观测到的原有改进仍是有限显式控制语义，不能归因为本次更换后端学到了新知识。

## 权重与产物身份

| 变体 | 规范权重 SHA256 | program.so SHA256 |
|---|---|---|
| parent | 66c973c77d1eb89a9d1b13a27cb0fb7b3cd64ae3b66a6201b0627916392fd122 | 77d115eb939af7de9dc19e5f2891d6fbe8e8dfaa6c9b6c8e46f1b92b57a540f5 |
| child_a | e7dee859fa0b81628f55103ac1c1b5e9699e329facfe3e0acbd0820a3628fd03 | e21471fbd9a9c46fcee4ba84483182abf578739ef823a537f53dcd73acc98a7c |
| child_b | 4844733d7355ef292115dc009d3c4288646e6c2a3d383934bf5c01757a02429d | 5956937e664fa10cf5a1de6d8600e9566415f0fc6172018e2b25ab7057438e2a |
| merged | cbdde7b3f637aa5d1d5e05018cfe3aabde66eec5431570526b386ed953b53688 | 2ed9a7230196063ad63198f50adf0e015f70c16f15d13ab97d0d666719200743 |

后端 generator SHA256 为 `6dd7b318ed520799602ce286494d916d506209282c031fa73947a7e343676c4d`，numeric SHA256 为 `e3994c2d358685c922520b721c6e8ce4944f5a3501270920898fc8128d87bf52`，均为已有发布原件。

## 失败、拒绝和本地证据丢失

native 四编译、完整资格、完整冷重放及冷合同检查没有非预期计算失败。14 个冷合同拒绝是明确的负控制：逐个缺少三份源、逐个错误哈希、额外源码/目录逃逸/历史模块名、权重错误哈希/目录逃逸/非规范编码、部分 native 回退以及错权重 native 后端。其 request、receipt、stdout 和 traceback 全部保留；不把这些预期拒绝隐藏成零错误记录。

传输前首次工具启动使用 python3，被工具参数校验拒绝，要求绝对可执行路径；该次未创建 job、未执行源码。改用 /usr/bin/python3 后建立新的明确操作身份。原工具拒绝文本保留在 operation_receipts。

本地曾实际观测纯数字原完整资格 212 checks 通过、38,432 行 cold 一致、numeric_forward_entries=57,646、symbolic_step_entries=28,808、native=0，wall=55.19150305700896 秒；另 11 个纯数字冷合同进程通过。随后执行环境重建，未备份的 /tmp 原始文件被清空。这些本地门只保留对话中的工具观测，不能假称仍持有原始回执或 hash。没有重造旧日志、原始时间或身份，也未为掩盖丢失而重跑。ROG 完整 native 原始证据早已独立持久化，未受本地环境重建影响。

## 可复现与交付

candidate.patch 和 SOURCE_READY.json 描述三文件补丁；BASELINE.json 描述固定 bf1 原件。source/ 保存参与本次运行的完整最小 Python 闭包，constructed_weights/ 保存原构造结果，builds/ 保存四份原生产物，native_gate_v1/ 保存每条实际命令与日志，native_qualification_v1/ 保存原完整面板原始 gzip 行、比较与冷重放；cold_native_contract_v1/ 保存独立冷拒绝与正控制。run_native_gate.py 和 check_cold_contract.py 是本次独立复现驱动，不进入 numerical kernel。

复现时将目录复制到新的独占位置，使用同一个只读固定 Hepta 编译器，并给所有 output/build 目录新名字。完整 cold 消费仅需已验证 program.so 和 Python source，不需要在冷进程导入任务源、修复器或 Hepta 编译器。正式主分支发布由根代理另行 CAS，本文的通过状态指上述候选字节。
