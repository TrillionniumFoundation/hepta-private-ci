# 344 分域材料和证据窗口交付检查

以下步骤重组并校验压缩包。原始说明附后。

~~~sh
sha256sum -c SHA256SUMS
cat part*.b64 | base64 -d > intake344.zip
echo "c2166c7ba42bbb28812e8cef7336f85b5c25696d8c00bbea3f12b4f3d83ec738  intake344.zip" | sha256sum -c -
~~~

# 联合清单的离线材料核对

## 实测范围

[已验证] 两次固定源码快照有相同的 18 个空参数和 13 个未结义务。两份原清单只在 source_sha256 映射中不同，23 条锚点中变动 2 条。两份原检查器的字面声明分别核对，13 项义务链接 8 份不同的原文。8 份文档在两个快照间字节相同。对应的 Git blob、长度和 SHA-256 在 source-index.json 中。这里重新读取两份清单、两份检查器及八份文档。23 条原生源码只复核索引和源映射，完整的源码重读另见第 341 轮。

- main 快照为 660e56ddb933c9a30740599d86ea932d07dc6f5e。
- 独立分支快照为 2881e99bc7ba822ef4abeb30efca517dcc3b97b7。
- 清单自身 reviewed_native_source_commit 均为 2d9baf313e54e49a4507c5057578e89ddbe7a1b6。三个标识的含义各异。
- 来源第 341 轮 units341.zip 的 SHA-256 为 4f6a6ccb97c8c929628f7cc1a764db996524a7bd5494f20d8603d0d875618e58。source-index.json、roles.json 保留原字节。references.zb64 是按 Git blob 键控的 UTF-8 文本字典，外层依次为 JSON、zlib 和 Base64。脚本只解析检查器的常量声明，不执行附件。

[已实现] 上游检查器读取项目内清单，核对原生源码映射及开发状态。这里增加独立、只读的运营域交付物核对器。它沿用原始标识，检查文件身份、声明的计量字段、对照范围和前置材料。新增代码未接入节点或修改原清单。

[理论可行] roles.json 的三类解释和 terms.json 的单位、采集前置关系是本轮审阅建议。程序可复验这些关系的引用完整性和无环性。它们不构成协议公理、证明推理或监管要求。

[未解决 / 纯概念] 本包收到的真实运营环境交付为零。没有提交的材料不作零值。所有 18 个参数保留 null，13 项义务保持 open。HOLD_NO_GO、production_activation=false、未校准、无生命周期数值均保留。就算每项都附上文件，也不会授予任何资格或推算概率。

## 本地复验

在解压目录中运行。使用标准库。程序不用网络、不加载模型、不导入第三方输入代码。tests.py 只在临时目录中建立占位字符串文件，不构造生产数据。runs.json 是两个解释器模式下的本地回执。

```sh
sha256sum -c SHA256SUMS
python3 -IB intake.py | cmp - verified.json
python3 -IBO intake.py --contract | cmp - contract.json
python3 -IBO intake.py --template | cmp - blank.json
python3 -IB tests.py
python3 -IBO tests.py
```

## 逐项阅读

contract.json 的 slots 以项目的 31 个原始标识为键。pointer 指向 main.json 和 review.json 的原始 JSON 位置。义务的原文保留在这两份清单的 required 字段，contract 和 reference 对应引用的项目文档。原始参数仍为 null。三种分析角色分别为 3 项约定、10 项系统假设、5 项推导。13 个义务另列。它们与下面的材料类别是不同的分组。

| 材料类别 | 数量 | 可提交的元数据 |
|---|---:|---|
| convention | 3 | 资源各分量与单位字典、明确时钟映射、分析期限与启动口径 |
| observations | 8 | 已指定时间窗和端点的观测摘要，保留计量字段与原始记录索引 |
| document | 7 | 提供者已出具的说明文件标识，未定义量纲的项只收文档指针 |
| obligation-note | 13 | 对应义务的新增说明、映射或材料定位，原文链接不能抵作新增结果 |

units 给出元数据内应分别声明的量纲标签。例子包括偏移 s 与漂移 s/s、吞吐 B/s 与 items/s、排队 items、按来源定义的模型时标及已接纳信用。document-sha256 是材料指针标记，没有物理量纲。脚本不解析实验值、不做隐式换算、不验证所声称的观测准确度。任何数值与来源转换应由提供者在脱敏说明中另行保存。观察到的历史序列不建立尾部结论。requires 仅定义同份清单内审阅材料的核对次序，引用的是完整原始标识。

## 真实材料的接收界面

1. 从独立、获授权的协调方取得预期交付目录及其字节级 SHA-256。以 blank.json 的 inventory 为根对象，每个预期提供者在 deliveries 中有一行。不要把带 null 的整个模板当成一次交付。外部未登记的参与者不在可核对的分母中。
2. 每行的 source_commit 必须是上述两个快照之一。operator_domain_sha256 使用外部已登记的匿名域标识摘要，不上传真实名字、地址或账户。plan_sha256 绑定事先约定的采集规范与总体，window_sha256 绑定窗口和时钟定义，environment_sha256 绑定具体平台、运行版本与计量口径。三份说明各用不同文件。目录中某域尚未提交时，其 manifest_sha256 可留 null，已知的其他字段仍须齐备。
3. 每个提交者使用 blank.json 的 manifest 根对象。填入和目录逐字段相同的五个上下文字段。records 中没有材料的项可以省略或留 null。已提交项严格复制 record_shapes 中相应标识的 kind 和 units，填入 source_descriptor_sha256 和 artifact_sha256。前者指一次采集的脱敏出处说明，后者指对应的实际材料摘要文件，两者必须分离。不要填分数、原始参数、证明状态、用户记录、密钥或路径。由独立协调方确认收到的清单字节摘要并固定在目录内后再交付，不使用接收端现场重算的值代替预期值。
4. 在独立只读对象目录放入环境、计划、窗口、清单、说明和产物元数据文件。各文件名是自身完整字节的 64 位小写十六进制 SHA-256，没有扩展名。域标识只作标签，不要求提交其原像。每个附件必须是本地非空普通文件，上限 8 MiB，仅为这个工具的元数据读入限制。目录和清单使用 UTF-8 JSON。不扫描无关文件，不接受外部路径或链接。

```sh
python3 -IBO intake.py --inventory "$INDEX" --sha256 "$EXTERNAL_INDEX_SHA256" --objects "$LOCAL_METADATA_DIR"
```

## 解释接收结果

- 退出码 0 表示可以生成材料盘点。缺少交付、缺附件或前置项时也可为 0。退出码 2 表示输入不能按声明读取或校验，例如固定摘要不符、声明与目录冲突、计量字段不匹配、重复登记或多余资格字段。
- deliveries 依外部目录顺序从 0 编号。unsubmitted 是没有条目的项。record_objects 列出已经声明的附件、缺失指针和排除原因。对于未提供的整份清单，manifest_found 为 false。missing_context 另列缺失的环境说明。已知静态上游文件即便字节无误也不会被计作新材料。
- metadata_present 表示上下文和材料文件的摘要齐备。metadata_missing_or_excluded 包含未交付、文件不全、静态原文或重复占用上下文字段。outstanding_for_present 列出同一交付内缺少的直接或间接前置材料。metadata_with_prerequisites 只表示前置附件覆盖。程序不判断文件内容能否支撑声明，也不判定时间先后真实性。
- comparison_scopes 仅在提交、计划、窗口相同时并列显示。每个域在同一组只登记一次。环境摘要分别保存。any_metadata 是并集，common_metadata 是交集，不从其他域补齐本域缺项。各标识列出缺少材料的交付编号、不同产物和不同出处文件数量。repeated_artifact_claims 另列跨域、跨槽位和跨批次的相同产物。不同摘要仍可能源于同一原始实验。
- 格式测试覆盖材料标签全部到齐、缺失、重复和错配。它们没有运营样本。目录摘要只能固定收到的字节，域的实际控制关系、出处真实性、文件语义、独立性和资格都需外部核验。程序不写入任何原始证据或协议状态。
