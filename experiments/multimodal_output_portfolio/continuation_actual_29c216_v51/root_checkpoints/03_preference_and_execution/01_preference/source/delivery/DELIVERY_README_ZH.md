# 两个偏好切口执行交接

科学源码已经冻结，MF `8826d74d632c047107f61909e1ca0b78a9c287e5fed0712a2a5dead893918673`。源包59 payload、60 ZIP成员、32 Python AST；作者仅做原字/ZIP/AST检查，构造器、evaluator、consumer、H调用均为0。新实际结果、两个新区间均为null。

## 根可立即审查的入口

`NORMAL_INSTALL_REQUEST.json` 是完整正式 h_process_start 请求，inline脚本与 `INSTALL_SOURCE.py` 原字相等，`stdin` 与 `SOURCE_PACKET.json` 原字相等；529,999 B，低于1 MiB。它只在 `/home/qian-qi/HeptaRuntimeTasks/ndu-state-preference-two-cut-29c21622-v1` 建新源码，不运行计算。源码、所有依赖与历史小原档已完整嵌入，不需手工拷贝旧角点配置。

安装成功后，根用 `ROOT_REVIEW.template.json` 形成真实 `ROOT_REVIEW.actual.json`。本包只预填已冻结source SHA，其余五项审阅flag仍false、origin_originals仍为空。引用1–8个真实source/origin审阅原件，保留其完整bytes/SHA；未完成的审阅不能填true。

`NORMAL_METADATA_REQUEST.template.json` 是带dispatchable=false包装的模板，review SHA为null。填入根的真实review SHA后，仅发送request字段；BUILD_REQUEST的真实输出将生成最终 `metadata_once_v1/NORMAL_REQUEST.json`。执行时使用这一实际生成的完整请求，不自行把科学运行模板中的null猜成未来值。

科学运行固定只构造2个新输入并执行2次原Q192 literal5（每次300记录/320 MiB/单2 MiB/600s/480CPU，原20M ops）。不重算三个旧角；每次正常136条、两次272条。总work1200+close240、CPU960/1200、AS1536MiB，外层1500s/2GiB/单CPU。既有费用、原精度、旧接受规则保持；新偏好是明确反事实。

## 结果与保存字读回

实际首批小件为 `first_two_cuts_v1/RECEIPT.json`、`run/PROCESS.json`、`run/RESULT.json`、两个cut目录的 RESULT.original/RECORD_INDEX。完整 `ORIGINALS.zip` 上限660MiB；不能依据预期压缩率跳过完整读取。保存四份normal原文和receipt后可填 `SAVED_INPUT.template.json`，根审阅 READ_SAVED.py 后按相应模板运行；该入口不调用Q192 evaluator，只全档核验并重做精确有理区间consumer。

两条新strict结果与三个旧结果的原字引用均进入结果。P0/P1/interaction使用Fraction区间；区间未分离报unknown。四H负对照同时保留结构零差、原区间宽度及实际端点是否同字，不以五标量反演NDU-only图，不更改旧ACCEPT/HOLD。

## 当前验收范围

完整源码自查完成，独立peer尚未针对本新outer封审。已有方法、核和旧实际归档来源全部带入；本包源级自查不得替代根实际source/origin审阅或未来normal/全原档验收。所有未来actual slots保持null。作者没有启动H、安装、模型、native、codec、目标、Q192或saved reader。
