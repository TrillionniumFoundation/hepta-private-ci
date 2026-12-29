# 根唯一执行顺序

1. 全文审本包 METHOD原文、PROTOCOL、新 ENTRY/pc_*、原字 preference_cut 与原核门。独立 `delivery/INSTALL_SOURCE.py` 的源安装 normal 可直接用：formal `stdin` 是完整 source ZIP 包；新root create-only，逐文件 fsync，所有目录批量完成后各同步一次，再全字读回/AST。不导入候选。
2. 已确认安装成功后，把模板复制成真实 root review，在新 root 的 `ROOT_REVIEW.actual.json` 保存。填写本次 MF、五个已完成审阅flag及1–8个完整实际来源审阅文件 descriptor；不得将模板直接true化。历史来源小原件已随源码封存，不要求手抄三套normal或重读/重跑三个旧角。
3. 用 `/usr/bin/python3 -I -B -S -u <source_package>/BUILD_REQUEST.py --source-sha <本包MF> --review <root>/ROOT_REVIEW.actual.json --review-sha <实际SHA> --output <root>/metadata_once_v1`。该步60s绝对、AS256MiB、CPU45/55，只有源/metadata读取和create-only保存。
4. 完整读取 `metadata_once_v1/{RESULT,BINDING.original,ROOT_REVIEW.original,NORMAL_REQUEST}.json`。根按该真实 NORMAL_REQUEST 唯一 START。固定normal为desktop `/usr/bin/python3`、timeout1500s、memory2GiB、cpu_quota100、nice15、new `...-first` key；新输出 `first_two_cuts_v1`。
5. 不论成功或失败，保留原 START/status/完整两流，以及 output 的 `RECEIPT.json` 与整个 `ORIGINALS.zip`。成功还需核 receipt/normal、完整 archive和 RESULT；不得仅凭 exit0 或两个小区间宣称完整验收。
6. 若做独立 saved-byte admission，在 `templates/SAVED_INPUT.template.json` 填五类实际原件路径/bytes/SHA；每个缺项保持null则拒绝。按 `READ_SAVED.py --source-sha <本MF> --input <actual json> --input-sha <actualSHA> --output <root>/saved_readback_once_v1`。内限300work+60close、CPU240/300、AS512MiB，建议normal timeout420、memory768MiB、cpu100/nice15、独立 `...-saved-readback-first` key。它不调用原 evaluator，不重算旧角或新切口。

固定新根：`/home/qian-qi/HeptaRuntimeTasks/ndu-state-preference-two-cut-29c21622-v1`。Python与源都不借用当前Torch环境；本profile为纯stdlib精确整数/有理数。

首批小件是 `first_two_cuts_v1/RECEIPT.json`（≤64KiB），`run/PROCESS.json`（≤64KiB），`run/RESULT.json`（≤512KiB），每个 `run/cutN/RESULT.original.json`（≤64KiB）和 `RECORD_INDEX.json`（≤128KiB）；先读info再固定version全页。单条原数学记录≤2MiB，完整archive上限660MiB，不能把预计小压缩结果当实测资源。

`READ_SAVED.py` 的完整 member index 分100项页，每页≤64KiB；实际raw normal四件与输入binding一起保存。该小reader自身末RESULT为完整stdout，不生成新的科学返回。
