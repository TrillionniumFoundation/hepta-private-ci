# maps 首错诊断候选交接（未执行资格）

源根：/home/qian-qi/.cache/ndu-omni-maps-diagnostics-source-282018167c22-v1

## 已保存证据与补丁范围

- 原 a25 科学 failed/1；319 原件完整保留，公开14件另在原 cloud_result_a25aab58_v1/public_results_v1。jieba 官方54成员来源检查通过；失败是 no_deleted_loaded_native_file，实际被拒路径未保存，不能猜测来源。
- 父发布 5c878bb206630f6e823552dce36a9b33e91d619f，只改既有 loaded_closure.py；候选638行，74增14删。原模块循环和其他14个方法/全局AST保持，worker、30输入与模型未改。
- maps 有界完整原字节在解码/拒绝前写入；错误记录保留具体行、原始/可得解析路径、阶段及快照身份。原 deleted 拒绝和1024路径上限不变。
- 新日志沿原8 MiB单件/32 MiB累计预算；读超界、I/O失败、被强制终止均不能声称完整捕获。次级记录失败不覆盖首错，不退款或覆盖部分文件。

## 源身份

|文件|SHA256|
|---|---|
|candidate_v1/loaded_closure.py|70819b73df950d156c8e5b5c8fd5f05eca9689dfb8c2e115afc1d4afb295f78c|
|qualification/check_maps.py|c000fe0ea67bbd749977bd7431713b5e83947d56befe6fafc386e64edb86c0af|
|SOURCE_BINDINGS.json|a3469ba0e135e89222f07ac00c12df29e4c9cc83df7d7405eca503e3995195d8|
|SOURCE_MANIFEST.json|93e5145bd6e2477dc283cafdae3272eef9cb129a0e9af0efe0ca051f63b51246|
|QUALIFICATION_REQUEST.template.json|4767b70f72f68bebc9bf763ffc19165446ac903638f225a604d7332abe4d0331|

## 实际静态检查与后继门

- 原H 1a2a52f0d77-d253-1685e succeeded/实际0；607 B stdout、0 B stderr、双EOF，完整/持久/终态确认。5份AST、21父源、141 runtime文件仅字节核对；候选未import，未产生资格案例。
- 原request/start/status/read完整保存于 review/ACTUAL_STATIC.private.json；公开投影为 review/STATIC_EXECUTION_PUBLIC.json。私有工具原件不得直接发布。
- 资格预计划16 cases/64 checks，3接受13拒绝，16次maps入口含2次空模块完整observe；_loaded/_device明确为trace桩，实际proc读取/网络/模型0。它不验证真实分发、设备、Torch或ABI。
- 已冻结模板使用CPython3.14.4 -I -S -B及新cache，100s内部/120s H、512 MiB、CPU100%、输出16 MiB末检；当时cache/output均absent。dispatch_authorized=false，仍等根发布/回读后具体派发。
- delivery/PUBLICATION_GROUPS.json 分A/B两组，每组<500 changed lines；生产文件就地更新既有Git路径。578行父源只引用固定旧commit，不复制成新文件。
- SOURCE_MANIFEST 保留为ROG源库存，含未拟复制到新Git前缀的父快照和私有request，不把此库存称作新Git闭包；所有原件停写。
