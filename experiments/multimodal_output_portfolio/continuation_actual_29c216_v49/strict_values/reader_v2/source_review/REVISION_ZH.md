# R2：旧 point receipt 序列化接口修正

原 V1（MF `9d7100b778c0c6e1c44f9e934e3831186e647f46352907e2130777f32306116d`）在实际 job `1a2be946851-49c7-d175` 返回 exit 1。触发点是 `point.original_receipt_complete_normal`；失败记录和完整原件归档仍由根保留，未作成功重标。

## 真实原因与精确修正

旧 58b6 源的 `run_point_once.py` 第 141 行通过 `gh_io.json_bytes` 写 receipt；第 142 行用 `print(json.dumps(receipt, sort_keys=True, allow_nan=False))` 写 stdout。前者带两空格缩进，后者使用 JSON 默认分隔符；二者均有一个结尾换行。

实际 receipt 为 645 B / `9bace5bfa90a8e6770ed663b9572bc30ee62d2fb44334480abc17f92659486d4`；stdout 为 597 B / `a6da71e05d4e461296b88744438814e776f3502099c23888a501619ae95c3fcb`。它们的完整 JSON 对象相同，其他十个原 gate 条件在保存元数据上均成立。该诊断只比较真实字节与 JSON，不执行 reader、数学或科学函数。

R2 保留两份原件，要求它们各自严格等于同一 receipt 对象按上述两条原源码生成的完整字节。重复键/非有限值仍被原解析器拒绝，成功状态、全日志 EOF/SHA/字节数、零 stderr、无错误/重试/模型更新、原 archive 全 descriptor 与固定 SHA/长度/成员数均原样保留。第一层 82bccd producer 的 stdout/receipt 原字相等门未变。

## 变化边界

唯一语义修正是 `source/sr_origin.py` 的旧 point 编码关联。其余活跃变化仅为 R2 profile、source root、normal key、output 与安装/输入模板的版本身份。原 136 ACK、156 已选 inert 图、1561 保存 primitive 关系、六最终区间、费用与来源映射，以及资源和硬截止均未改变。

新远端根为 `/home/qian-qi/HeptaRuntimeTasks/ndu-samepoint58-Q192-readback-29c21622-v2`，output 为 `first_saved_v2`。不得在原失败目录覆盖或以原 key 自动重试。root 是唯一安装和执行者；当前 R2 实际字段均 null。

## 验证范围

本修版仅进行：完整旧源 pin 核对、真实保存 JSON/字节诊断、精确源差分、AST/compile-only、封包成员全 SHA/CRC/EOF、输入/请求元数据序列化。没有 reader、exp/log/cubic、模型、native、codec、目标或新数学调用。原 20,106,016 B 数学归档保持完整；本修正不说明剩余全部 reader 关系已实际通过。
