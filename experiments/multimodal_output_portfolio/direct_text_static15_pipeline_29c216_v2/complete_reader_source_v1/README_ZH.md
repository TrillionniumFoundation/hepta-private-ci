# Static15 Text V2：独立只读验收器

## 当前交付

本包已冻结源码，没有启动H作业或调用新验收器；模型、codec、CE、smooth provider、quantizer、Core及参考重算均为0。根是唯一远端安装、实际只读normal和Git操作者。

源MF：`74871c64fc660ce511e6358d6e7cd29a819c48b37294ea579c9064deaacd2c2b`；12源成员含5个Python。安装器另1个Python仅AST。767项本地静态检查通过，范围是源身份、原小文件schema/索引和安装包，不是完整59MB科学归档/458图已验收。作者runtime_hia明确未读本版reader，不记额外peer通过；根仍需独立全文审。

## 根可直接使用的两个请求

1. `NORMAL_SOURCE_PREPARATION_REQUEST.json` 自含固定`PREPARE_SOURCE.py`和stdin wire，无需逐件上传。wire只含源、已公开normal/publication/authorization原件和绑定，没有模型/媒体/目标正文。唯一key为`ndu-direct-text-static15-readonly-sourceprep-29c21622-v1`。create-only安装19件（source12、inputs6、binding1）、逐字读回、5模块AST；不import NumPy/reader，不读科学归档。CPU30/35秒、wall45秒、normal60秒、512MiB。正常归档预期27成员，最终receipt另存；必须结合实际normal及完整两流。
2. 安装与根全文审阅通过后，使用`NORMAL_READONLY_REQUEST.json`唯一运行。key为`ndu-direct-text-static15-complete-readonly-29c21622-v1`。CPU360/390秒、工作360秒、normal480秒、2GiB、1CPU、nice15、单线程。该资源是从实际458图索引推定的未实测上限。达到门即保留失败，不跳过图、放宽门或换key重跑。

独立远端root：`/home/qian-qi/work/ndu-direct-text-static15-readonly-29c21622-v1`。
安装结果：`SOURCE_PREPARATION.RECEIPT.json`、`SOURCE_PREPARATION.original.zip`、`source_preparation_v1/PROCESS.json`以及源前后清单。
实际只读输出：`first_readback_v1/`、其同级`first_readback_v1.RECEIPT.json`和`first_readback_v1.original.zip`。

## 原实际绑定

原科学job `1a2b9622f20-49c7-1475`，源MF `833209d18a4bf208cf06927b6f628b3f45d599d7ec9fae65278ccec1d43d048c`；原648/0完整normal原文及publication/authorization均逐字保存在inputs，不经JS Number重编码。

原路径 `/home/qian-qi/work/ndu-direct-text-static15-29c21622-20261227-v2/first_pipeline_v2/`：

- science.original.zip：59128195 B/1865成员，SHA `f02871153bb9b9281ce0a0025ab6abfe39beba90771a5fccb706c264e991dd85`。
- outer.original.zip：159333 B/11成员，SHA `c075e2be0de3f119cfc39ecf2b29e3371cff06475c410cbbe12cd9b0080af690`。

两档以同一O_NOFOLLOW只读fd做wholeSHA、完整成员SHA/CRC/EOF/namespace，终结再核fd和路径wholeSHA；旧源和数据不写入，59MB留ROG。outer实际为裸顶层11成员。root曾误猜control前缀的小元数据失败保持在其原目录，本包不覆盖。

## 全量检查范围

- 全149旧源、source before/after、环境锁、完整child/outer过程、原normal、receipt和两归档联合门。
- 1230 CAS原压缩/解压长度/SHA/EOF，458 entries及27类registry、所有原数组/bytes、tuple/list/order/alias。只读GraphView保留原12函数AST，删除live restore、encoder、constructor及候选import；每图返回先写事件流，再比原返回并释放。
- 201 named request/return共402 ACK，加56额外快照；phase/reservation/returned work逐项关联。
- 原23base/829287词、kernel、旧after11、新T6392词与不变nontext；不调用任何owner构造器。
- 2行static15/8payload全原字；完整图、行/队列封存及through339读回先于3旧export正文；旧128门既不调用也不放宽。
- 752保存logit F64词逐一对已保存8×94参考、8保存预测、6旧IAV完整SHA；不重新计算affine或argmax。
- 保存export raw/parsed/target-law/terminal关联，只访问本science归档已保留字节，不打开原目标路径。新compact不含target/export/terminal正文或CAS/payload。
- visible count由Memory保存values/missing长度计算；费用保留名义Fraction与实际F64词，核完整16菜单及static15扣费。hard/smooth provider、净值、context输入/输出/后验关联，只作保存Fraction关系与字节核对，不重新计算CE、codec或provider。

成功必须同时满足body、原档后验、reader源后验、compact全成员读回、最终receipt passed及新的normal成功/完整流。单独READBACK_RESULT不代替这些条件。

## 紧凑回传与范围

根可下载新`first_readback_v1.RECEIPT.json`及`first_readback_v1.original.zip`（压缩≤32MiB、实际大小未知），先读RESULT/PROCESS/FAILURE亦可。compact含全部公开小控制、完整成员/图索引和检查流、752词、费用/结果、验收器源；不重复下载59MB主档。旧197MB Direct和原128payload仅依本次冻结来源继承，不声称重新扫描。

原两行P18_08/P31_06为历史曝光development，非N7或holdout。执行通过不自动等于质量提升，8字正确不替代完整联合质量；普通F64结果不升级为全IEEE误差证明。Q13既有peer和文本V2差分peer保持原字。本新reader若首次实际遇格式失败，完整保留本包和前缀，修订另建身份。
