# Phase14 显式 fragmented successor 独立静审

结论：本固定候选的源码、历史绑定与有限传输范围未发现剩余静态阻断。
这是一项新业务的静态放行依据；没有执行候选、HTTP、H、AST、导入、模型或科学计算，也未写 Git ref。

## 冻结范围

- 新源 `43708f82f2a1efabc8c51e860ad08ed1dea3d0fe`，417 行、26373 B，SHA256 `6395f45ffe59da6d78162d20d04c41f62519e188224f5c7b8e5589790c9f0b44`。
- 协议 `257cf14a8f00719be6c273b22ee3af7b4a03b192`，41 行；binding `97d460b1354c8b3d404cbaaee19ff1978fe0060b`。
- PROCESS `74c9d94c5f736a594c4e116471535174f106b0ba`，create-only payload `4a26a033f1141ae4fb736fc2f82c302b4a431dbc`。
- 精确差分 `2ed943036e57f7839048a9a25206ad07cdacdad0`；完整范围表 `a2f4703e4885e310eeca7a8e1505f4be9770c8a0`。
- 已全文读新源与协议，并读完整 binding/请求/历史原文；原 producer `630996a99244305fe210ffe8b5208ba0437436b9` 本次从 Git 完整取回用于字节差分，不冒称重做其既有执行验收。

## 独立原字与范围核验

9 个替换独立逐一正向、反向重放，精确还原两份原文。need/failure/encode/frozen_producer/transfer_part/assemble_extent/expected_plan 七函数逐字不变。
七份历史原件本次分别从 Git 取回，总5869 B；全部 bytes、SHA256、Git SHA1 独算匹配，且与 binding 内字符串逐字相同。
保留原 start 的 u64 字串原件，未通过 JS Number 重写原记录。
create 的 base64 实际解码逐字等新源；PROCESS 的 stdin 逐字等6961 B binding，路径、两 SHA、absent 前像与限额一致。
原 plan `8e79b282d38ca272c06632b23b1fc5e020213cd4` 本次取回，针对其 phase14 与范围表逐字段独立核88项全真。
固定16个 canonical IDs 为 e197..e212，63个至多2MiB子段连续覆盖131999498 B；parts+canonical 为263998996 B。没有额外 phase 或自动续阶段。

## 历史与失败语义

原 job `1a28b244f05-774e-6662` 的 launch_unknown、future launch fence、system/user 两scope有限观察和两项目录缺失原文均保留。
source 将原 PROCESS/原 binding/原 start 的 key、args、解释器和 digest 交叉绑定；retirement 必须是同 job/digest 的 confirmed retired_unobserved。
新输出仅 `fragmented_phase_14_v1_successor_01`。原两个业务目录出现即拒绝，网络前后复查；没有读取旧 payload、重放旧请求、删除旧目录或修改原生命周期。
history unknown、cost null、current_process_quiescence_verified=false 明确保留。两scope inactive 与目录缺失不被升级为全主机静止或历史未执行。
正常H原件真实性依 ROOT 通过正常工具取得与冻结；这里的 JSON/hash 比较不构成重新认证。
旧请求被未来 fence 不代表历史效果撤销，未知成本也不能计零。

## 传输与资源边界

严格单次206、Content-Range/Length、强ETag、Last-Modified和identity约束沿原函数；不增加HEAD、retry、redirect或Range降级。
最多2网络线程、20秒socket；各part记录实际写入前缀，fsync→rename后立刻更新retained_path，整盘核SHA/stat后才可拼接。
canonical拼接再读每part/全canonical，保顺序与来源；此处无publisher区块digest，完整视频MD5仍在后续assembly验收。
正常H900秒/1GiB/CPU100/nice5不变；840是共享协作检查点，不能声称包括阻塞IO和最终出版的严格内部whole wall。实际外层终态仍待读取。
receipt262144 B、metadata1MiB原门不变；增加5869 B历史原件不放宽门，是否最终容纳以实际出版结果为准。硬终止可能只保已落盘前缀。
完整视频、模型、64-bank与科学接受均仍未由此候选证明。

下游assembler/P必须显式接受本新schema/source与实际终态、保留原14unknown链；旧仅接原 fragmented-phase.v1 的路径不能默认为兼容。
