# ba1f 完整失败原件的字节打包协议

## 固定范围

本候选只准备源码，不执行打包或科学任务。INPUT_BINDINGS.json 冻结原326成员、完整 archive、原 FETCH/EXTRACT 与三个取回产物身份。原科学失败、旧A34、原provider环境和源码保持不变。后续唯一实际字节任务由根代理在全文审阅与源码发表后派发。

目标输出是全新 /home/qian-qi/.cache/ndu-omni-ba1f-complete-evidence-delivery-282018167c22-v1。目录已存在即拒绝，不覆盖、续跑、换 key 重放或清理未知路径。源码所在目录精确匹配 SOURCE_FREEZE.json；采用 Python -I -S -B，拒绝 -O。

## 原始 archive 与成员

先核完整 archive SHA，再用标准库 LZMA 解码器完整消费一个 XZ 流；128 MiB解码内存上限，TAR解码长度最多32 MiB。只读TAR；不调用 extractall、不在磁盘执行或加载成员。每个成员必须是固定名单中的唯一普通文件，大小与完整SHA一致，且与已解包原件逐字节相同；拒绝软/硬链接与sparse成员。326件总内容必须恰为26,587,735 B，结束后只有完整零TAR尾部。

保留原 archive 完整副本，不重压。分片固定196,608字节；20片，尾片47,172字节。每片完整写入后读回、保存 SHA256/Git blob，再按序完整拼接核原 archive SHA。所有原件在结束前再次全读核身份与SHA，不能只看清单或只核选中核心。

完整公开内容在 public/。完整 archive 副本在输出根，保留但不重复推Git；其全部字节都由 public/parts 保留。core 是12件完整原件子集：9件归档核心，加外部bootstrap、summary和EXTRACT原文。全部326成员始终留在归档和完整成员清单里，不过滤失败记录。

## 根提供的实际控制公共投影

根在真正派发前提供 --public-control 的绝对文件路径及 --public-control-sha256。该文件必须是已经脱敏的JSON对象，顶层 provider_job_id 为 ba1f583c-63e4-4ce7-b696-0690e808472f，最大32 KiB。它可以保留真实H/provider状态、退出码、完整性、EOF、字节数与哈希等结构化标量。

投影不能含原request、args/argv/command/env/stdin、原text/bytes_hex/data_base64、credential/session/endpoint/cookie/authorization/bearer/secret/ledger/api-key字段或值，不能含URL或 .private 路径。程序执行的是有界形状检查与根绑定的完整SHA；这不是泛用秘密发现器。根仍负责根据真实私有控制原件正确制作公共投影。未给真实公共输入前，模板不可执行，不生成假H/假终态。

原 FETCH_RESULT.json 只读取；公开 FETCH_PUBLIC 仅投影固定 artifact、identity、passed、returncode、stdout/stderr字节数与wall_seconds。原CLI参数和private stdout/stderr文件绝不复制。完整科学JSON/源码archive按用户已授权原件保留；程序不扫描相邻私人目录。

## 有界资源与失败处理

外层H预算180秒、MemoryMax512 MiB、CPUQuota100%；内部合作截止150秒。单文件与全部新增输出上限均64 MiB；启动前至少1 GiB可用，运行中至少保留512 MiB。source-only阶段不声称这些实际限制已经执行。

原archive3.8 MB、解码TAR约27 MB、最大成员7,939,043 B；解码块累计与合并、单成员和原件比较留在上述内存范围。冻结32 MiB展开上限、8 MiB单成员上限不随结果扩大。输出约为原archive副本、20片和完整core/清单；不额外复制整个26.6 MB展开目录。

每次读取检查普通单硬链接文件、完整长度、前后stat和SHA；写入全部create-only并fsync、完整回读。资源检查贯穿字节循环、结果写盘后和stdout刷新后；若末尾越界，保留结果与部分输出但实际H非零。失败不删除或覆盖原件，不自动补跑任何任务。

CPU/wall与logical_IO保存到独立最终RESULT；计数只描述明确Python字节读写/解码，不能称为所有内核IO或科学推理成本。最终RESULT的费用快照在它自身写入前取得，末尾资源门与外层完整H另行证明。原科学费用在SCALAR_RESULT中单独保留，嵌套wall不相加。

## 发表与验证

PUBLICATION_PLAN.json 覆盖所有公开文件，包括自身和MANIFEST，按实际文本行/首8000字节NUL检测给出小分组；这只是离线字节计划。根发表时仍必须核真实git numstat<500，之后对正常ref做全内容/SHA/blob回读并重组20片archive。不能把字节计划当成Git已执行。

仅 public/ 与根明确选择的源码文件可发表；SOURCE_FREEZE、原私有控制记录、输出根完整archive副本和最终H私有envelope的职责不同。不得把整个父目录递归推送。完整科学原件、负行与null计数保留；模型、LP、provider、门和阈值均无修改。
