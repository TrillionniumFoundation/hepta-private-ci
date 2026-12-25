# 固定执行输入格式（当前不是 READY_REQUEST）

请求写在闭合 source 目录外，UTF8 JSON 原字节 SHA 作为唯一 `--request-sha256` 参数。所有 `path`、root、output、cache 使用实际 canonical 绝对路径。以下占位不是已经存在的文件或作业；取得原件后填写，先发布/核对源码，再按冻结请求实际执行。

```json
{
  "schema": "hepta.stateflag.mnist-request.v1",
  "mode": "export",
  "source_freeze_sha256": "<SOURCE_FREEZE真实SHA>",
  "publication": "<40位真实commit>",
  "source_publication": {"path":"<实际发布receipt>","bytes":0,"sha256":"<实际SHA>"},
  "legacy_root": "<原frozen_v2>",
  "legacy_publication_receipt": "<原420ad63 receipt路径>",
  "data": {
    "root":"<适配器完整输出>",
    "manifest":{"bytes":0,"sha256":"<实际数据manifest SHA>"},
    "actual":{"job_id":"<唯一准备H job>","request":{"path":"...","bytes":0,"sha256":"..."},"start":{"path":"...","bytes":0,"sha256":"..."},"terminal":{"path":"...","bytes":0,"sha256":"..."},"reads":[{"path":"...","bytes":0,"sha256":"..."}]}
  },
  "output":"<新export输出>",
  "cache":"<新空cache>",
  "wall_seconds":1800
}
```

score 请求保留相同 source/data/legacy 绑定，mode 改 score、wall_seconds=900，使用新的 output/cache；另加 `export={root,manifest,actual}`，actual 的字段与 data.actual 相同，必须是先前 export 的原 H job。H 的原请求参数包含本脚本 `--request-sha256`，它须与 RUN_RESULT 中保存值一致；REQUEST.json 的 mode/output/data 也必须匹配。新 score 不是 export 的自动后继。

每个实际 H packet 的 request 是原工具参数 JSON；start/terminal/read 是原完整 CallToolResult，不能用内部报告代替。支持 structuredContent 或唯一 text JSON 原格式。start 的 job id、executable/args/cwd/host/idempotency_key 与原 request 相同；terminal 同 job 且真正 succeeded/0，无取消/超时，complete/durable/terminalconfirmed。reads 按原字节 offset 顺序，hex 与 UTF8 text 一致，最终双 EOF、size 与 terminal seen/stored 相同，未截断/日志错误。这些程序 stdout 为短 ASCII JSON；失败不进入后继。

H request建议如下：原 venv Python，args 为 `[-I,-B,-X,pycache_prefix=<同cache>,<固定source/run_once.py>,--request,<固定请求>,--request-sha256,<SHA>]`，host=rog、cwd 为已有自有工作目录、nice10；export H1920s/4GiB/CPU200，score H960s/2GiB/CPU100。不额外安装、修改 profile、替换模型或重试科学。具体 admission 与 fresh runtime 核对由根任务按真实接口完成。

SOURCE_FREEZE 的 schema 为 `hepta.stateflag.mnist-source-freeze.v1`，files 为 source 全部成员的 `{bytes,sha256}`，不含 SOURCE_FREEZE 自身。publication receipt schema 为 `hepta.stateflag.mnist-publication.v1`，字段 publication、files（含freeze）、readback_all_equal=true、actual_ls_remote={exit_code:0,observed_commit:publication}。若原根收据格式不同，只能从真实原件生成明示 derived projection，保留原收据及其 SHA，不能把投影称原工具输出。

封存结果目录的 MANIFEST={complete,members}，members 覆盖除 manifest 自身外所有文件；成功 export 固定 960 个文件（含manifest），其中939个batch NPZ、6个actor NPZ、9个seed JSON、6个根文件。只有内部成功且外部真0才进入 score。数据准备实际 job 的源码/argv 与输出关系由根冻结的准备计划绑定；本入口不解释任意 `-c` 程序的语义，也不把其字符串当新的来源证明。

metadata、准备失败、科学失败、未知终态都保留首次原记录。任何 request/receipt 来源尚未完整，先完成该项执行就绪条件；不把缺少原件转换为需要用户再次批准。
