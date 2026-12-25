# HIA publish-tail R2 最终元数据窄复核

## 结论

未发现新增确定接线或预算描述阻断。本补充沿用首批核心独审，不改首批报告。
首批清单 blob 178af8c0feca9405591ba845960ab84b8f8a903e，报告 dcbe571f9c639bd24955ee6f08e7d0f70ae31005。
本补充完整读 14 件、71268 B 并逐件首末全文/SHA 核同；完整身份见 READ_IDENTITIES.json。
没有执行 Python、import、AST、parser、simplify、SMT、Native、模型或 H；没有宿主和 Git ref 写入。

## 精确交付与原字节复用

最终 DELIVERY_INDEX 为 31e6aba3cfb96c5780325ce6e2ee0a1bdc42d36a，
9438 B / e432fc6a2bddf37a8b576681d0119a088c566034d0ddc956b20438318d43f25b。
SOURCE_MANIFEST 为 d46b360bd1bc7a78b17efe622a5ea0c6d334fc2b，
5134 B / 840d98fae956ffc0710685fc31d8671effbba498dfca36ad02cd6c74953c31a3。
首批全部 9 文件在最终索引中维持同 blob/bytes/SHA，未静默修改已审核心。
新源码清单、来源绑定的 9 Python 与最终 freeze/map 逐项匹配。

SOURCE_FREEZE 共 16 payload /129580 B；清单自身 2417 B，
SHA b5c9845d36b0a0d461e155a551d7851a9dcffb92ee17028e0988422650183874。
MATERIALIZATION_MAP 恰 17 项/131997 B，目标路径唯一且均为固定 revision_02 根下相应 relative。
全部 16 payload 完整内容已由本补充或首批读取；单件≤65536 B、16≤32、freeze≤32768 B。
发布支持件和运行时消费文件明确区分；未把 support 文件冒作已消费的业务闭包。

## 请求和消费者

请求 executable=/usr/bin/python3.14，参数严格为 -I -S -B、新根 source/run_publish_tail.py、
实际新 freeze SHA、原 selection 路径与 4c62041d…完整 SHA。
cwd 同一新根，idempotency_key=ndu-affine-publish-tail-qualification-282018167c22-v2。
原 H180 s/512 MiB/CPU100，outer160 s/proof60 s/query20 s 全保持。
入口 ROOT 从自身路径得出，新输出 qualification_run_v1 与旧 v1 输出分离。
入口按 freeze 完整载入并首末核同；ORDER 和 NEW_NAMES 都包含 projection，
expected_new_sources 来自本轮 source_before，而不是旧源散列。
实际运行是否完成仍须 Root 的唯一派发与完整终态/输出核收。

## 继承、资格与费用

与 v1 SOURCE_BINDINGS 做逐字段 JSON 相等核对：
11 inherited_source_files、allowed_roots、extension_module_paths、6 actual_inputs、
actual_compiler、solver_selection、原 limits 全相同。
BUFFER_EVIDENCE_PLAN 原 blob/bytes/SHA 相同；39 项之和 619419 B，
每次旧证据首末两遍仍是本轮消费义务，不借原 tail 前四查询的 PASS。
计划保持 13 cases/9 actual queries、4 SAT/5 UNSAT、3 模板拒绝；
T05 明确归约，T10 对应 7 checker 与完整证书，未预填新实际结果。

旧 freeze 是 22 payload /128802 B，新为 16/129580 B，净增 778 B且文件数下降。
BUDGET 的保守增量两遍 65536+sentinel 共 131074 B 足以覆盖这项新增：
原声明外层预留 241198515→241329589 B，小于268435456；
原组合预留555764757→555895831 B，小于603979776。
这是在原静态上界基础上的增量核对，本轮没有重新实测1080 compiler或solver读数。
独立 source/solver identity 的未实测字节标志、普通 imports 不在显式文件账的范围保持。

## 范围

本补充核的是最终配置与已审消费者之间的接线；未读取作者全部支持性 READ_IDENTITIES、
未重新读取旧39个实际原件/实际image、未在宿主物化或执行新请求。
原失败、未归约公式 direct result=null、guard入目标、全地址域和所有未证明的whole claims保持。
首批条件化归纳结论与本补充一起，仍不构成新的 SMT/H 成功或生产准入。
