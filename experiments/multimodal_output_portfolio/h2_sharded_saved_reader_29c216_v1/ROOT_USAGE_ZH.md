# 根执行器接口

本包没有自动 H 调用、调度循环或科学启动器。所有 normal 请求由根显式提交，保存工具原件后再继续。

## 源物化

根只读确认新 task root 是否存在；若缺失，可用附 `NORMAL_ROOT_MKDIR.request.json` 单次建立它。上传本包 `SOURCE_ORIGINALS.zip` 与相同字节 `executor/prepare_install.py` 到 task root。附 source-only install 请求只能写 `source_package` 和 `source_install_once_v1`，完整 ZIP SHA/成员CRC/EOF/已写文件SHA、AST/compile 核完后创建空的 `first_saved_readback_v1` 父目录。不能把安装成功称为 saved-data 验收。

## 外部实际授权

按 `templates/ROOT_BINDING.template.json` 填完整 reader MF 和 `authorization='root-authorized-saved-data-only-no-replay'`；其它固定路径、原run和INDEX不改。保存真实完整 JSON 字节为 task root `ROOT_BINDING.json` 并取得SHA。NORMAL_PLAN 模板只需填该SHA；本包最终 handoff 会提供已填本包MF、尚未填授权SHA的请求。没有假定模型或目标授权。

## plan → workers → join

根以一次实际正常作业执行 plan，完整保存其 request/start/status/logs。它生成 `first_saved_readback_v1/plan/PLAN.json`、INPUT_FILES、JOURNAL、小ZIP及receipt。根先验收这份实录，才可用以下纯 metadata 入口生成 task 请求：

```text
/usr/bin/python3.14 -I -B source_package/source/root_plan.py \
  --mode requests --root SOURCE_ROOT --source-sha READER_MF \
  --binding ROOT_BINDING --binding-sha ACTUAL_BINDING_SHA \
  --plan ACTUAL_PLAN --plan-sha ACTUAL_PLAN_SHA --output NEW_REQUEST_DIRECTORY
```

该目录的 `plan.NORMAL_REQUEST.json` 是已执行 plan 的精确参考，不能再次提交。`RESULT.json.order` 后续各 task 请求可依次执行；每个正常原件保留在新的 `SERVICE_ROOT/<task-id>`。只使用真实原返回，不从本地 RESULT 推造 normal 成功，也不因超时换 key。

全部 task 实际成功后，用相同 metadata 入口 `--mode completions --service-root SERVICE_ROOT --output NEW_COMPLETIONS_DIRECTORY` 绑定原件。该操作产生 COMPLETIONS 和唯一 JOIN.NORMAL_REQUEST，不运行全局 reader。根审查后提交 join；再读取其完整正常原件/receipt/小ZIP。

若 H 的 start 返回丢失或未知，当前脚本没有猜测/重发逻辑。根必须取得真实同job或同key正式观察原件；若完整 custody 不足，本片停止在缺件状态。已经失败的输出目录绝不覆盖。根若决定另版改进读回器，应另source/root/key保存全部原失败。

## 完成原件 schema

每个 completion 必须含 `normal_request`、`normal_start`、`normal_status`、`normal_pages`、`receipt`；每件都是绝对路径、完整bytes/SHA256。pages 是原序完整 stdout/stderr 页，不是摘录。join 以真实 normal argv 对齐 source/binding/plan/task/output/resource，核status/EOF/durable/zero-stderr与stdout receipt SHA，再核小档全成员和loose原件。最终最多一次正常 global join，不重复遍历原大图。

独立失败结果只说明该 reader 阶段失败；不能对原数学 9门重新判失败或成功。新读回本身没有新科学调用。
