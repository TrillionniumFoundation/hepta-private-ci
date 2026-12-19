# 三根视图线性诊断 V1：独立 IO、来源与资源静审
审阅者：repo_audit_v2。结论：以下固定范围未见静态执行阻断；实际时限、RSS、重建一致性与输出完整性均待正常运行和收件，不填 PASS。
## 固定范围
- 最终准备包：39aba789249c26e47653709344cf09df62c2314b。
- 源码：d2db303fbf2bdc110d13a2f47b3bf86eaf6720da，725 行、38,338 B，SHA256 28058690430286611d50f2b0b96bfd681a3d635bfccb45656a31c985d7227968。
- INPUT 7352830b2ac722618beb082ad4c3447a38b5e3d0；PROCESS 37f34182c7e7e14ae51a4737b2e547a355c32852；CREATE 254800ddcade1611f21e3ddb582f3751a23f6f8a。
- 合同 026db6f71d36dce13035a30d7b3e5b60d9caead4；预算 17778da8eb8ff0ef604f954b1f1725a67d2a178a；闭包 ca69319a87b1caffd6bee2ed2550a4429f867ceb。
- 全文读取 725 行源及合同、预算、输入、请求、CREATE、闭包、诊断说明、接收清单与五处精确差分；包内 11 件独算完整 UTF-8 bytes/SHA256/Git blob。
- 独立纯数据核共 144 项最终通过。首次检查误将 CREATE 的 create-only 哨兵设为 null，实际为 absent；保留原失败谓词与明确修正，候选未变。没有借作者 STATIC_CHECKS 当独立核。
## 原件与执行接线
- CREATE 的 base64 完整解回 38,338 B 同源；PROCESS stdin 逐字为 8,854 B INPUT；两个 SHA 参数和固定解释器路径相同。五替换正反完整恢复已取回 f5b21449035b8071acb480b8569187ab44ea6900。
- 重新核原 parent/proposal/decision/runtime_lock；已收 run/manifest/verification/bank/model/codec 原字与 INPUT 各针独立同。原 parent 的 plan、verification、485 件、group_absent 及成功声明只用于限定旧来源，不代替新 H 终态。
- joint_gated round 01 的 proposal 实际报告 applied=false、unchanged soft candidate；manifest 及 decision 精确绑定 initial 与 proposed 的两份 3,308,492 B 原 checkpoint。因此本次把该 proposed 当 soft 有此实际前提，不给缺失历史 F64 伪造原件身份。
- 固定 08..15 八个 train packet 的 embedding、text target、顺序、video_id 与完整 bank 相同。无 eval payload 读取；完整 bank manifest 本身仍含 eval 身份。八个目标长度合 115 B，16 份输入共 98,419 B。
- canonical、O_NOFOLLOW、regular/nlink=1、准确长度与完整 SHA、七项 lstat/fstat 前后同一性，及结束后全部输入重核在实际读取路径上。它们是逐文件观察，不是同时原子快照、来源认证或未来 lease。
## 有界计算及结果含义
- 只加载已针 model/codec；不加载 worker/tree，不调用训练、policy、CE、encoder 或非文本 decoder。checkpoint 按冻结 SHAPES 原字装载并逐参数反编码；没有初始化 RNG 或 autograd。
- 16 次 initial、48 个 private feature、72 个完整 F32 text head/解码、52 次小矩阵 SVD、48 次 F64 矩阵向量调用及 109,225 个词的精确范数比较，均有固定位置与计数上界。统计已完成工作不能补成中断时的全部成本。
- 唯一 sparse_text_candidate 仍是原 64 sweeps、4 CPU 秒、8 wall 秒，并共享外层 work deadline；没有重试、换种子、增加扫描或搜寻能匹配的 trial。旧限额在当前宿主可能先停止，允许产生保留前缀的失败。
- 重建必须匹配完整 text 参数 SHA、非时间 solver 字段、精确 F32 edit-norm 整数及 24 条 after 的完整 head/bytes/margin。源码先保存 reconstruction 信息再校验返回值；不匹配不能冒充旧 trial。
- 生成 F64 参数、舍入 F32 后重新提升的参数点积、原实际 F32 head 分开保存。F64 重建不是旧 F64 原字认证；数值 rank 不是不等式不可行证明，点诊断不当严格实数区间。只导出前 25 slots；完整 greedy 回放仍要求在此前缀遇到 EOS。
## IO 与资源闭合
- 独算 30 个输入路径，共 15,119,783 B，小于 16 MiB；全成功重核同一集合使文件 IO 共 30,239,566 B，另加 8,854 B stdin。此口径不含解释器动态加载的标准库/Torch 文件。
- 输出 33 件含 RESULT；上限 48 件，每件 4 MiB、总 8 MiB。逐形状独算 tensor 6,506,388 B；33 个 exact/cap 合 7,708,505 B，余 680,103 B。两件 F64 logits 各 1,233,600 B，明确不能沿旧单件 1 MiB 接收器。
- PROCESS 为 60 秒、1 GiB、CPU100、nice15；单 allowed CPU、Torch/interop=1，CPU 55/56、FSIZE4MiB、CORE0 仅收紧，AS 不提高。work 从原起点 50 秒，publication 到同起点 58 秒；不是重置计算时钟。
- 外层 H 资源由 ROOT 正常请求施加；脚本明确未独立重验 cgroup MemoryMax。包版本及可执行文件哈希不等于完整原生安装闭包。序列化上界不证明 1 GiB RSS 或 60 秒可完成，实际可行性仍 null。
- 新目录 create-only；有界写、fsync 后独立全读身份核；旧输入只读。任何重建/读取/写入/回读失败保留已存在前缀，无自动后继、删除、HTTP 或上传。硬杀及 publication 失败仍可能没有完整 RESULT，不以磁盘残留替代正常终态。
## 未执行范围
没有候选 import/AST/运行、Torch 计算、SVD、模型/数组重算、H 调用、Git tree/commit/ref。本次未重读两份 checkpoint 或16个 train payload 正文，未重验全部 installed RECORD。新执行与接收由 ROOT 按原固定请求负责。
