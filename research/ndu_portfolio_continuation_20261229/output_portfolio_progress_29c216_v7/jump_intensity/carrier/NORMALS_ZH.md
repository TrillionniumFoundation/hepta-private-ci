# Root 执行接线

所有下述操作尚未发生。完整 argv 模板在交付 NORMALS.json；`cmd:null` 不是可发请求。Root 先把实际 review SHA 填入 argv，然后用 `shlex.join` 生成 canonical shell，不把占位符原引号机械保留。

## 本地优先可立即审阅的路线

新专属根建议 `B/jump_intensity_global_local_v1`。ROOT_REVIEW.json 在此根，out 为其新 `attempt_v1`；source 与输入 ZIP 使用冻结交付路径，均在 out 外。root 仅在实际审阅后填写 approved/four flags=true，route=`root_local_process`、account=null、profile=`jr-local-480-60-540-v1`，future_actual 仍 null。已生成的 ROOT_REVIEW.local.template.json 所有源 pin 已填写，flags false。

实际调用形式：

`timeout --signal=TERM --kill-after=5s 550s /usr/bin/python3 -E -s -S -B -u <source>/RUN_FINITE.py --out <new-out> --review <root-review> --review-sha <exact-hex> --source-sha <frozen-MF> --source-archive <frozen-ZIP>`

root 可在 `set -o pipefail` 下用 tee 保存完整 stdout，并以独立 stderr 文件捕获原流；进程 stdout 必须全文等于 STATE.json。外部 timeout/cwd/argv/exec 与全部后续 polling 原封套由 root 保全。必须看真实 exit0 和完整流，不能拿内部 passed 字段代替外部终态。

随后 metadata-only `READ_COLLECTION.py --directory <out> --state-sha <actual-STATE-SHA> --source-sha <MF>` 可以核全部14原片/ZIP/成员。它不重放数学，也不替 root 签最终 actual。实际数学独立检查已由 fresh reader 角色完成，保存23次case verifier和3次diagnostic verifier的完整结果/拒绝记录。

## 已有正式 CPU600 的可选兼容路线

root 先在 ROG 新任务根安装完全相同源码。固定 launcher `/home/qian-qi/.local/bin/hepta-compute` 的公开 v24 bootstrap 来源留在 provenance；部署身份和当时 eligibility 需要 root 实际核，不沿用他任务成功。账号必须在本新 task 的首次 plan 前明确选定；不能自动轮换或借用未知 runtime。

在 ROOT_REVIEW 中选择 route=`colab_private_cpu600`、account=明确的一项、profile=`private-ml-cpu600-as16g-art96m-v1`。源内 `PREPARE_PRIVATE_INPUTS.py` 仅新建 mode600 私有 SOURCE.zip/ROOT_REVIEW.json、正式 PRIVATE_INPUT_MANIFEST.json 与 PLAN_ARGV.json；不调用 CLI。它只读指定上传文件，不遍历或删除 provider `.hepta-lock-*`。新 canonical 目录存在即拒绝。

正式 plan 使用 `--request-id ndu-jump-intensity-global-29c21622-v1 --source <COLAB_ENTRY.py> --provider colab --account <root-selected> --accelerator cpu --timeout 600 --colab-resource-profile private-ml-cpu600-as16g-art96m-v1 --colab-private-inputs-cpu600-v1 --private-input-manifest <PRIVATE_INPUT_MANIFEST.json>`，再为14 part、manifest、STATE逐个添加 `--artifact`。平台两件保留名由官方补齐，不能显式重复添加。

后续是官方同 request-id 的 execute、inspect、collect `--max-bytes 100663296`。先看真实 plan 原件；拒绝/unknown 不换 key 盲重发，不改账户/权限/白名单，不绑定或结束他任务实例。owned runtime 的正式释放由 router 的原协议承担，本代码不宣称释放成功。

根应保存官方 input attestation 的最终 after=true、process resource attestation、完整 router receipt/原工具封套/日志/所有18产物以及已确认的 owned lifecycle，再准入该 Colab actual。`READ_COLLECTION` 只管保存字节；它明确把这些外部事实留给 root。

## 未发生的项目

本包没有 Git/H/cloud 调用，没有数学函数执行，也没有本轮性能或 gap 的实际结论。此前 root 报告的 utility 云 plan 拒绝或 unknown 不会被本包覆盖。四例及六诊断仍是有限合成目标，不是真实媒体/native、Q4 训练或神经权重全局优化。
