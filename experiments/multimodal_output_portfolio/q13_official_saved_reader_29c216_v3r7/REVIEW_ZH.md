# Q13 R7 最小 custody 修订：源码准入

结论：**SOURCE-ONLY ADMIT，等待 root 独立审阅及唯一只读执行。**
本包没有执行新 reader、候选 helper 或任何 H/native/Core/模型/科学计算。

## 实际失败与完整元数据范围

原 R6 source MF `f1e11b87bf4ecd6310e7ef810b4519211ab19221a8177b967104dab3612bf31a`；原实际 binding `e455a51e2808651e49e60eb8c1a9798fb7ea80b5b002349853f8af2eef2c79c7`，965934 字节。
R6 唯一完整 reader exit 1，仅完成 1 个检查，在 batch 00 WORKLOAD_ARTIFACT
遇到 `no terminal history discarded`。原失败 RESULT 和完整 binding 原字随包；
原 21579005 字节 / 80 member 失败 ZIP 仅作明确来源引用，不改状态或覆盖。

独立 stdlib 保存数据审查一次读取 168 服务链、743 artifact page 链及 2981
引用原件，并核 48 份 proof/evaluate normal 的已保存 metadata/完整 stdout 绑定。
99 条链含重复 completed；每条重复的完整原响应、解包正文、解析对象均同字。
发现 0 个不同终态/逆序状态/未绑定 poll。报告是元数据关系核对，未复算数值、
MAP 或完整执行新 reader，不代替未来 R7 全读验收。

## 变更与严格拒绝范围

仅改 `q13_custody.operation_response` 和协议附注。其余 10 个 Python 源逐字相同；
custody 其它函数/导入 AST 完全相同；run_reader 的所有时间/CPU/AS/字节/文件上限、
hard-exit、失败前缀、归档门及所有数学/normal/EOF 合取原字继承。

accepted/pending 或原有限 UNKNOWN 可以出现在终态之前；一旦出现 completed，
其后只能是完整原字相同的 completed。任何非终态回退、failed、不同 completed
均拒绝。新门先保存所有原 response 再解析/比较，不删除重复、不改历史次序。
独立 completed 文件在有重复时也要求完整原字同最后终态。无重复的旧分支保持
原对象同一门；同步 completed 仍不允许额外 poll。operation 有值时仍核三元组；
没有值不伪造，dispatch request ID 与 backend request ID 不强行等同。

每条重复链新增一份很小的原索引/pin 记录；当前最多 99 份。没有扩大原输出门。
保存重复不是证明多次服务执行；48 proof/evaluate normal 的原强门保留。

## 原绑定原字适配与执行界面

新 source MF `2581a4b8530081f285880b0f08cb27ac0dd41589e6930541bfdf9fd8ef3e71ce`。独立 `controls/prepare_binding.py` 先核完整新源与固定
R6 binding SHA，只替换唯一 source SHA 的 64 个 ASCII 字节；不 JSON 重编码。
因此 96 artifact、168 stage 链、743 page 链、24 history 和所有顺序/数值字保持原字。
适配器本轮只 AST/compile，没有执行。预期新 binding SHA `d6bec3542d0b5292ac48002718251366f574d6fe61fd47f12d4b34867af7dcad`。

root 先执行 ROOT_PREPARE_BINDING_REQUEST，再核 ADAPTATION/ROOT_READER_REQUEST 后
唯一运行 R7。适配器输出与 actual R7 都为独立新目录；已有目录一律拒绝覆盖。
适配器不是服务恢复器，不能派发 H 或删除/调整任何原请求；旧 R6 failure 不重标。

来源跟踪以完整 SOURCE_DELTA、R6_TO_R7.patch、静态报告、原诊断和全部源包为准。
本次资格只限元数据/源码条件可执行性；尚无 R7 actual success 声明。
