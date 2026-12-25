# jieba 固定 sdist 来源：完整 Colab 后继 profile

## 固定目的与父版本

本候选沿用父 source publication `15bf5babd950817f8f1ed50c923aa0bab1d138ea` 的完整 checkpoint 四个文本请求。父 provider `7454b73d-d764-4a3a-9f14-d38c3a7dbad0` 在 imports 阶段失败，其原件和 null/实测零字段不改。
新生产代码只替换已发布 jieba 候选的 official_wheels.py 与 loaded_closure.py；资格发布为 `8be8028fd8653e3c81a252b36f47e68fa97b8448`。其余19个科学文件、30个输入与父 freeze 逐字相同。
科学 SOURCE_FREEZE 仍恰21 source +30 inputs。资格用 SOURCE_BINDINGS.json、RUNNER、fixtures、官方 sdist 测试归档及结果均不加入生产 source 目录或 capsule。
原文档含历次 profile 的工作根/来源限定；本文件仅覆盖本轮工作根和明确 jieba 来源例外，其他约束沿用父版本，文件身份以新 freeze 为准。

## 唯一来源例外

只有 canonical name=jieba、version=0.42.1 可进入固定官方 sdist 分支；其他分发仍要求原官方 wheel/RECORD 与 native/loaded closure。
URL、压缩长度19,214,172 B、完整SHA256=055ca12f62674fafed09427f176506079bc135638a14e23e25be909131928db2均为固定输入。必须完成整包验证后才解析；不执行 setup、build、install 或该包代码。
手工有界tar解析拒绝链接、特殊类型、扩展头、重复/冲突/越界路径、坏checksum/padding/终止；固定原包84项，保留54个官方包内文件及23个Python文件的原始身份。
已安装的54个代码/数据文件必须与官方成员逐字一致。provider构建的METADATA/WHEEL/RECORD仅作本地构建布局和自洽检查，明确不是官方wheel证明；Name/Version、纯Python tag与新增依赖限制仍检查，关闭前重核。
这不证明完整provider安装树、setup执行历史、运行时缓存/自定义字典的数据流，也不准入新路径或新分发。失败保持拒绝，不能补白名单救回本轮。

## 原资源和费用边界

账号固定 qiqian；使用正常官方 research-3600s-128m-v1、一张 T4、STANDARD。未在此组装阶段分配资源或取得未来UUID，资源可用性以root后续正常select/create/bind实际结果为准。
同一provider起点的3600s总预算不重置；原120/180/360/480/1200/2880/3400/3470/3490/3540/3580/3600阶段门及返回门保持。
原HTTP body总量5GiB、256次request、32MiB保留来源证据等门完全不变；新增19,214,172 B sdist正常计入现有官方下载计数与setup时限，无免费来源检查。
固定Torch wire、十个私有小wheel、完整四shard SHA与1260-key安装、921个audio键的现有要求不变。全部四个原shard完整SHA通过且READY成功前不允许生成。
保持8GiB CPU观察门、11GiB GPU观察门、128MiB单新文件、8MiB流/日志、原归档界限及Owner真实收尾。观察门不改写为未测的全时硬峰值保证。
原四请求、最多80个backbone forward、原sampler、frozen eval和requires_grad门不变；这是文本完整checkpoint闭环，不是四模态生成完成。

## 启动与字节组装

新provider owned工作目录字面为 `ndu_full_checkpoint_text_jieba_source_v1`。bootstrap除这一字面外与父文件相同；build_payload.py、launch.py、worker.py及Owner保持父原字节。
普通exclusive-copy生成新stage的51项和SOURCE_FREEZE共52角色；不复制H工具控制sidecar，不改父目录、不做hardlink。第53角色只在root真实Git发布/全22项内容和blob回读/actual ls-remote后补实际receipt。
生产receipt schema仍为hepta.omni.fulltext.publication.v1，要求actual_ls_remote的exit_code=0及observed_commit匹配；资格receipt的schema/actual_ref不可代替它。
真实receipt就绪后原byte builder组合45个capsule成员+8个固定公开小资产URL。不得将资格归档或新增系统包偷偷塞入payload，也不复制模型权重。
bootstrap同PID exec、科学worker -I -S -B及新空pycache、显式固定路径和所有启动检查保持；不执行site、不扩大系统目录准入。

## 有限资格和实际模型分开

本次已发布离线资格唯一H `1a2a4fe84ca-d253-163f5` actual exit0，118 B stdout/0 B stderr、双EOF、complete/durable/confirmed。
36 cases/36 named verdicts全部成立：4 accept、32 reject；5次离线fake opener、54官方成员，源/输入150项首末相同。结果RESULT的SHA为4d230d92c9e2d0ad318e9e92c9ae7195c792471b87bb0c237975d39566fdaadc。
资格在固定CPython3.14.4运行，未import jieba/Torch、未访问网络、未执行完整observe/ABI/模型；不能据此声称provider3.13.18实际安装字节已匹配。
正式科学仍由root依据新freeze/publication和具体资源请求唯一派发。首失败完整保留；unknown只观察原身份，不换key、账号或静默重试。正常fetch与release各取实际终态。
