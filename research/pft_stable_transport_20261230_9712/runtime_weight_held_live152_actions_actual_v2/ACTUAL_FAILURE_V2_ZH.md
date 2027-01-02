# Live held152 Actions V2：启动前拒绝的完整原件

## 结论

唯一push提交6c574fbfc553b21b01690b4d43226b1b79084a65对应run53226904043、job164830565355，attempt1，已知completed failure。checkout与官方精确Python设置成功；入口在首次读取admission时触发CANONICAL_FILE。供给阶段列表为空，模型owner未请求，解释器权限normalizer未调用：本次0供给child、0模型forward、0helper/native。原34控制结果和原科学源不受改写。

完整两artifact及原joblog均保全。sealer.complete=true只确认已知失败前缀完整，model_completed=false、raw_model_archive_complete=false；不能把上传步骤成功称模型验收成功。

## 确定的错误

实际workflow将--admission传为相对值"$PACKAGE/MODEL_ACTIONS_ADMISSION_V2.json"；PACKAGE本身是research/...相对路径。entry第207行直接将Path(args.admission)交给common.read_exact；common第51行先要求p.is_absolute()，再要求resolve严格相等。前一项已不成立，所以在文件打开、source/proof检查、权限部署和任何供给之前拒绝。

这一定位由实际traceback、运行提交的完整workflow、entry25865B和common6449B原文共同支持，不是猜测runner属性。两源与准备原件全字节相同。common严格门无需放宽。后续R3应使用由既有规范GITHUB_WORKSPACE构造的绝对admission参数，并静态逐项核查其它CLI路径。R3尚未执行；本次不rerun。

## 原件身份

| 原件 | 字节数 | SHA256 |
| --- | ---: | --- |
| 主artifact ZIP，ID18436496767 | 4179 | 22381872d12d707ae4047b800b266e6ac485619478743d2788b1f24b33547230 |
| launcher ZIP，ID18436253696 | 4867 | 102b514824fdc8055e47ff6fa9782f3de3d508b83e918c502b76776a2c10ede7 |
| RUN_RECEIPT.json / shell stdout | 2422 | 544ef6dee3f08d02468448f2ff8a5870255188d8dcae2de2713b204a664c6536 |
| DELIVERY_SEAL.json，两份相同 | 1445 | 68137ab9599bedb2ed88bffbcce1e6f99dbac08f2c533aa52de7d56a3976fe07 |
| 完整UTF8 job log | 35156 | 7656d015eceffdb2050bd28c82d2a5e956d6baebde1482dc24f3cd7ce81a4653 |
| 独立saved-byte审查结果 | 6666 | 193745790e184ae8aad4ec67183d98a6e187ba3902228f977002bce2937507a9 |

两ZIP的长度/SHA匹配GitHub artifacts metadata；全部6个成员已CRC检验、逐个SHA与本地完整读回。主receipt与shell stdout及完整joblog中的唯一同schema JSON相同。shell exit为1换行，stderr为空。所有原始文件不作修正。

## 独立保存记录审查

仅运行一次标准库read/hash/JSON审查，48/48谓词通过。检查run/commit/attempt/job/steps、两个artifact身份、全部成员、receipt/stdout/seal重复副本、精确失败trace、空phase/未进入normalizer与model、实际workflow/admission和原source身份。未导入任何producer、控制、Torch、helper或ELF；没有重演模型或新数值构造。

原receipt的source_unchanged=false和inventory_complete=false出现在检查尚未到达的前缀，不能解释成已观测到source改变或科学raw丢失。此时不存在应当生成的模型输出。

## 成本范围

entry main wall prefix为0.014418764000001971秒。getrusage记录user0.056956秒、system0.025889秒，累计0.082845秒，peak RSS19532KiB。这是进程累计CPU，包含imports；原receipt字段统称excludes_imports，不能据此声称CPU也扣除了导入。wall prefix从main开始，确实不含导入；最终编码/写入在取样之后。setup-python、checkout及平台成本没有独立CPU/RSS，因此未知，不能写成0。

下载/CRC/hash保全自身为独立元数据过程，2次签名file URI GET，无重试。其费用单列ARTIFACT_BYTE_CUSTODY_V1.json，不混入原模型费用。

## 保全边界与失败历史

临时签名URL未写入任何公开文件。原正常GitHub下载工具的artifact ID与正式digest被保留。先有一次只读workflow路径GET404：当时请求了准备说明中的建议文件名，后按run实际path取得精确5057B/603034b2...文件；404原响应保留，不影响实际运行。另一次本地大命令在CreateProcess之前因ARG_MAX拒绝，0文件写入；之后仅分块物化相同原字节，记录保留。没有科学重试、没有ref变更。

本包是已知失败的完整原件，不是新admission。Root独占后续修复准入、发布和实际调度。
