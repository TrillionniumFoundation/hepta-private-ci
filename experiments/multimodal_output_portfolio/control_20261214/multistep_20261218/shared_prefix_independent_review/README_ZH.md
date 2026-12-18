# Shared-prefix 独立结果核对

本读者只读取已完成的 `independent_v2` 原始结果 ZIP 与 Natural36 历史原件，不导入任何 producer、Torch 或模型，不生成新噪声，不训练，也不重跑推理。它是事后数据一致性审计；不把同进程恢复等价于崩溃恢复，不评估中间态的终端质量。

固定源：controlled-generation commit `afff73a9b9a4eae58c8c0f760f164f1694b3e6c2`。ZIP 1,243,496 B / SHA256 `59cbbde5704301c34c62e7b6b447912e20e20cf9cdb57c8d8e941e68f4f591d8`。独立输入清单 `INPUTS.json` 的 Git blob 为 `45d98e99fe1eedea7f3591c6f6da469b1b96bd0a`；读者启动时自行重算该对象身份，拒绝任意替换 pins。

## 实际执行以前的验收合同

1. 49 个 ZIP 成员逐 size、SHA256、CRC 与已发表 transfer 清单核对，并核 inner scientific manifest 的完整42件集合。
2. 对原11文件逐 SHA 核冻结协议，完整读4个旧 NPZ，读38个新 NPZ的唯一成员，检查NPY真实字节长度与无对象数组。
3. 36个checkpoint复核实际状态数组、runtime/source/model/context/noise/grid/label binding、严格时钟与不可退还预算；24个非终点checkpoint分别接上下一条conditional/unconditional原始输入哈希，共48条连接。
4. 12个最终数组与各自checkpoint25及历史连续25步数组三向逐字节比较；600条新旧trace比较六个规定字段，共3600字段比较，并核call次序、共享clock和成对条件分支输入。
5. 37个Linear层以实际保存的batch8、in/out维度独立重算 MAC，再核context、case、global总账。该值仍只是Linear数学MAC，不是全硬件FLOP或算力收益。
6. 75个保存的 before/after/历史 tensor-hash记录对齐，并核aggregate/AST identity。没有权重payload；不能将此写成对实际模型buffer的独立重新哈希。
7. 验证保存的负例checkpoint确有一个状态元素改变，而元数据哈希未改变；18条boundary receipts只做记录一致性核对，不声称重新执行18项行为测试。
8. 最后重哈希全部原件和ZIP/pins，保存全部结果或失败。没有“必须有改善”的门。

`audit_prefix.py --archive ORIGINAL_RESULTS.zip --pins INPUTS.json --original <原11件目录> --output <全新结果目录>`。需要Python3与NumPy。局部body计时从imports之后开始；完整进程时间必须由外层receipt给出。推荐独立监督上限60秒wall、单CPU、1GiB；这些是运行计划，尚未由本次源码自动证明达成。源码/输入先固定，ROOT审阅后只执行一次；此README本身不宣称已经运行。
