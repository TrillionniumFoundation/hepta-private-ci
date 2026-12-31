# ROG → Colab → 独立保存回读的正式流程

本文件是 source-only 执行合同。作者没有启动安装、plan、execute、allocation、utility 或 saved reader。所有未来 actual=null；root 独占正式调度和最终准入。准备程序只生成请求，不调用 CLI。

## 固定路径和公开接口

ROG 新任务目录：

`/home/qian-qi/HeptaRuntimeTasks/ndu-objective-clock-colab-29c21622-tomas-v1`

SOURCE 为该目录的 `source_package`；任务 KEY 为 `ndu-objective-clock-colab-29c21622-tomas-v1`。原有 UNKNOWN 作业、锁、账本和失败输出不动。安装创建独立新目录，存在即拒绝。

正式 CLI 为 `/home/qian-qi/.local/bin/hepta-compute`，470 B，SHA256 `26bb41693eac8fafa188d1eb737efb6bedc63b1a3b9e11af7e43ce4f95a73dd8`。原 wrapper 固定解释器 `/home/qian-qi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/venv/bin/python`，以 `-I -B` 调 `/home/qian-qi/.hepta-kaggle-adoption-releases/v24-cpu600-current-contract-282018-v2/bootstrap_fixed.py compute`。本流程不用 wrapper 的其他诊断分支。

账号明确 `colab/tomas`，accelerator=cpu，timeout=600，resource profile=`private-ml-cpu600-as16g-art96m-v1`，并提供 `--colab-private-inputs-cpu600-v1`。不借用 Kaggle adoption grant 流程，也不改任何正式 profile。

## 1. 元数据安装

root 完整审阅本源/MF/ZIP/installer 后，发送交付的 NORMAL_INSTALL_REQUEST.json 原字；其 stdin 是完整 INSTALL_PACKET.json，使用当前 H process_start 的 `stdin` 字段，不能改名为 stdin_text。此步仅标准库读取 ZIP/完整 SHA/CRC/AST，不 import utility 或载体模块。

成功记录 INSTALL_RESULT.json；还需 root 保存真实 H normal/start/status/两完整流及原 content text。H exit0 本身不等于 utility 执行通过。未知启动不得新 key 重放；保留历史并以正式同 key 状态观察处理。

## 2. root 事前批准唯一机械规则

交付 ROOT_PLAN.ready.template.json 已填本版本 source/MF/entry/父 utility 身份，approved 与四 flags 均 false。root 按实际审阅独立填写 true；不填未来 run id/PASS。正式 ROOT_PLAN.json 完整原字上传到任务 `review_staging`，并保全全文 SHA。H binary_write 可能留下 .hepta-lock-*；不得删除。

PREPARE_INPUTS.py 将遍历该 staging 的至多17件；只接受登记的 ROOT_PLAN.json 和空、正规、单链接、当前 owner、私有模式的 provider lock。所有未知其他文件拒绝。记录锁 pin/token，原地不改。canonical `prepared_inputs` 仅新建并 O_EXCL 复制两项：
- CARRIER_SOURCE.zip：本版本完整源码原ZIP。
- ROOT_PLAN.json：实际 root 预批准原文。

PREPARE normal 中 review SHA 必须由实际 root 文件计算；模板 null 不可发。固定 source MF/ZIP SHA 已填。准备步全 source-before/after 接安装目录，生成完整 PRIVATE_INPUT_MANIFEST.json 和五份 normal，输出 RESULT；没有云调用。

## 3. 唯一 plan 和 execute

PREPARE 生成的 plan argv 精确为：

```text
plan --request-id ndu-objective-clock-colab-29c21622-tomas-v1
 --source /home/qian-qi/HeptaRuntimeTasks/ndu-objective-clock-colab-29c21622-tomas-v1/source_package/COLAB_ENTRY.py
 --provider colab --account tomas --accelerator cpu --timeout 600
 --colab-resource-profile private-ml-cpu600-as16g-art96m-v1
 --colab-private-inputs-cpu600-v1
 --private-input-manifest /home/qian-qi/HeptaRuntimeTasks/ndu-objective-clock-colab-29c21622-tomas-v1/prepared_inputs/PRIVATE_INPUT_MANIFEST.json
```

再按顺序添加12个 UTILITY.part00..11、UTILITY.manifest.json、UTILITY.STATE.json 的14个 `--artifact`。不能显式添加平台保留的 hepta-input-attestation.json 或 hepta-process-resources.json；router 自动补齐，最终16项。

root 先读实际 plan 原件，再对同一 request-id 执行：

```text
execute --request-id ndu-objective-clock-colab-29c21622-tomas-v1
```

运行中/未知观察用官方 `inspect --request-id ...`。不能将 exit0 控制响应直接当科学成功，必须核 router state/outcome/effects 与原完整内容；UNKNOWN 不换 request-id 绕过、不再次 create。H control timeout1800不是扩大云科学600或本载体120秒上限。

云 entry 的 cwd/input root 由官方协议设置；从 HEPTA_PRIVATE_INPUT_ROOT 与 HEPTA_PRIVATE_INPUT_ATTESTATION 读取。不会假设尚未知的 job/kernel/session/endpoint。先核完整 source/input 和两个平台绑定，再运行两个独立原角色。root 预批准固定 producer→reader 规则，机械生成两份 derived review，明确不冒称未来人工观察。

## 4. collect、原 owned runtime release 与完整保存

正式：

```text
collect --request-id ndu-objective-clock-colab-29c21622-tomas-v1 --max-bytes 100663296
```

保存实际 H normal/start/status/logs 全原字以及 CLI 原输出。正式 router 完整拉回每个已登记 artifact 和 stdout/stderr，按原 provision key release owned runtime；COLLECTED 与全部确认的 allocate/bind/submit_local/run/release 才能交成功回读。RELEASE_PENDING/RECONCILIATION_REQUIRED 不是成功，root 按正式原 key 观察，不由新程序越权修复或释放。

输出路径源自实际 Store.job_dir 实现：
`/home/qian-qi/.local/state/hepta-compute/jobs/<sha256(UTF8 request-id)>/outputs`。
PREPARE 逐字生成该确定路径，不通过全盘扫描猜路径。outputs/artifacts 有16完整文件；outputs/logs/stdout.log、stderr.log；outputs/router-receipt.json 是完整原router记录。H collect900是有限控制等待，不保证网络/16次fetch一定完成；不完整保留原状态。

## 5. 独立只读 collector

发送生成的 NORMAL_READ_COLLECTED.json。使用本安装同一 MF 的 READ_COLLECTED.py，不导入 carrier、utility 或数学。完整16 artifacts/每片含空尾、whole logical SHA/全部ZIP CRC/每成员pin、源闭包和当前 collector before/after均核；两完整原角色、精确 argv/来源、producer原输入、机械gate、reader自己的完整关系表、原owned runtime和release相接。

数学本身由云内原 read_saved.py 独立检查；collector只查已保存字节与来源，不重新求根/运行数学。其 RESULT 保留 root_actual_admission=null、root_h_process_admission=null；root最后独立审 H 原件并形成实际准入，不把源审或机械门替代这一步。

下载到本地Library时保留每个 artifact/原H封套与 content text；u64交给Python整数读取，不使用JavaScript重序列化后冒认原文。若需要打包回传，可在已保存目录做独立 metadata 归档；不删除16原件或生成未核数学结果。

## 失败与有限范围

普通异常尽力保存所有已产生完整原件和失败prefix，关闭同一原absolute deadline；超出预算/关闭失败/不可捕获外因时可能只有部分产物。12个分片在archive开始时均独占创建，未写尾片也必须保全。collector只对完整成功namespace准入；失败原件仍由root完整回收，不能补造缺失成员。

本次仅原14正例/16变异/3root/30逐角色检查。没有真实媒体模型、Q4 forward、训练或NDU一般最优声称。新的 fresh-forward 需另一个任务/source/root 合同，不能借本utility actual。

