# Public cohort owner 独立源码交付

## 结论与范围

已完成可由 Root 单次派发的 public-cohort owner 冻结源码、明确 H 请求和恢复协议。当前结论为 **SOURCE_ONLY/AST 与保存身份接受**；没有执行 owner、候选 main、模型、科学参考或 H。143 项静态检查全部通过，13 个科学源码均逐字继承已接受 cohort bundle；只有 owner 的部署、身份和结果接受适配有变化。没有更新 ordinary Git ref。

主要输入为 cohort bundle `dbc2a0730e53be1154b5d7863a396b745eaeaeda`（482814 B / SHA256 `6072307a7c641a0776e17aed932672a8a2b9e22ff26651fe9ebc61813397798e`）、已接受 natural owner `e0277b6ff2d3a3606cd3c97a0c56e91b8f026940`（536610 B / `bb8701a05ac090d38b95f29fe688ed21a6181a22cb9e8cf2b333e4c282b2ce7f`）及 Root 提供的原 natural OUTER_RESULT 保存 JSON。没有使用新平台探测或科学入口来补充这些来源。

Root 提供的两个 bundle、旧 template、旧 config 的本地副本各比其 immutable 原字多一个末尾 LF。本交付保留 supplied local 原件，同时在 exact Git/blob/bytes/SHA 匹配后建立 canonical 副本。`INPUT_CAPTURE_LINEAGE.json` 完整列出这一关系。所提供 OUTER_RESULT 的本地 bytes/SHA 只标记该本地保存副本，不冒充远端原 artifact 字节 pin；七项 runtime 与 16 个特征物理身份来自其完整 JSON 的保存 observation，且该结果内 before=after。

## 本次适配

新 root 与 key 均为 `ndu-public-cohort-c7fa-282018-v1`。冻结 H 请求 1800 秒、2 GiB、CPU 100%、nice 15；使用现有 CPU Torch venv，科学限 1680 秒。外层不导入任何科学模块，而是在完整部署后按旧 owner 原单子进程流程启动全新解释器。`run_child` 及七个基础函数的 AST 与接受版完全一致；没有暖机、自动重试或额外子进程。

stdin 为 15 个 UTF-8 源码/元数据文件，249829 B；解码原文 231491 B。16 个 f32 特征完全不嵌入 stdin，也没有在本地读取。未来 owner 只读打开旧 ROG 原文件，要求 data freeze pin 与原 natural 保存的完整 metadata/hash 同时一致，再 create-only 写入新域；每件均核新目标 readback 和旧源 copy-after，child 后再核全部旧源。新域 31 个输入也有完整 before/after。复制全过程与未处理前缀可独立恢复。

固定 source freeze 6620 B / `6e7405ba960cc96b468e463ffe5047a8b8934923d353ab2150b01383cf6fbe56`，13 运行源包括原 InitialState body 及两上游依赖，全部无变化。当前科学 profile 仍是 mode-only coarse observation、固定公共模板、8-world uniform assessor；这不是原 full-feature 任务的条件律。decoder cache 和末步 fold 都未加入。

## 重点接缝核对

| 项目 | 冻结的实际要求 |
|---|---|
| 模型入口预设 | 6 初始化、200 F、192 B、192 updates；来源为两 seed、三 arm、32 步及 8 次评价 |
| 三 arm | cohort_ndu、cohort_risk_neutral、row_first_ndu；公共 graph 来源相同 |
| baseline cells | budget.counts.baseline_squared_error_cells = 49152；不访问旧字段 evaluation_squared_error_cells |
| baseline 文件 | prediction_file 对应 MEAN_FEATURE_BASELINE.f64le，24576 B；四个模态 slice hash/shape/offset 与保存 JSON 对应 |
| model weights | 8 件 × 1008944 B = 8071552 B，每件 29 tensors |
| f64 全集 | 8 weights 加 1 baseline，共 9 件，不能只接受 checkpoints 子集 |
| manifest schema | ndu.public-cohort.parameters.v1 |
| shared initial | s2801-shared-initial 与 s2802-shared-initial |
| runtime | 原 7 项完整物理身份，前后各等于保存原值 |
| stdout 绑定 | counts 差值仅为最终 RUN_RESULT 写入量，最终结果文件 pin 与物理索引相同 |
| 失败记录 | 保留首错、清理错、当前读/写前缀、未处理复制、未验证 artifact 名单与双流已保存内容 |

物理 artifact index 的 complete 只表示已扫描并核读全部物理文件，candidate_complete 单列；因此语义拒绝不会丢弃已读回的负面结果。复制原源文件的操作域只包含读，写函数只在新 ROOT 下 create-only。新文件 0600、根 0700，与旧 owner 相同；不声称权限层面对拥有者不可修改。

## 静态资源核对

预算由原 source freeze、RESOURCE_COUNTS 与仅允许常量表达式的 AST 算术核对得到。normal 科学产物静态上界 67467648 B，normal/failure 上限 112/16 MiB。外层最大写预约 2426947 B，低于 3 MiB；最大读预约 174203800 B，低于 256 MiB。完整 8 weights 为 8071552 B，另有 24576 B baseline。13 运行源只做 AST；原 owner AST 用于精确比较未改监控函数；新 rendered owner 与 builder 也仅做 AST/字符串核验。

这些检查没有实测 RAM、耗时或科学分数，也没有形成新的梯度数值 certificate。基线对照、参数充分拟合、风险目标有效步幅等科学问题仍需这次固定任务的真实结果；不能把 SOURCE_ONLY 静态检查称作这些问题已闭合。

## 可复查产物

`BUILD_OWNER.py` 是完整可复查组装与检查脚本；`BUILD_OWNER.first.exec.json` 保存首次运行原工具回执，143 checks 通过且 0 candidate/model/H。`STATIC_OWNER_CHECKS.actual.json` 逐项保存结果和请求/output pins。`OWNER_DELTA_FROM_NATURAL.patch` 保留 owner 相对接受版的完整文本差异，原 before 在 canonical 与 original 目录完整保存；没有修改任何接受版旧 source。

`OWNER_PROTOCOL_ZH.md` 给出唯一派发、失败收口和物理回收规则。`H_REQUEST.public.json` 是完整具体请求，`H_STDIN.source-only.json` 是确切 stdin，`OUTER.py` 为渲染后的 owner，`OUTER.body.py.in` 为可审模板，`WRAPPER_CONFIG.json` 为全部固定参数；不能在请求外追加解释器/模块/步骤。

Root 仍需独立全文回读并审查这个 owner，随后才可按同一具体请求单次派发。下一阶段应保存并审阅 actual，不允许因部署或科学失败而自动重派旧请求。本次未创建或消耗任何 H 标识。
