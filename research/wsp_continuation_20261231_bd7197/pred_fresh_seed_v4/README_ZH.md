# PRED 新种子诊断：原协议独审与 v4 控制修订

## 已完成与尚未执行

固定科学来源为 hepta-private-ci 的 5965ebe7f99e8214a2352b40e2cf7920cd7c9d06。原协议32个种子、64条镜像流与已经执行的六 actor prior-only 24 字实验完全重叠。原协议 freshness gate 明确失败，不能称未曝光。

Root 授权另立 v3 科学合同：仅把 seed base 改为202701030900000；两族仍各16对、共32基本种子/64镜像、每流64步、5方法、原完整trace与预算。70个已知旧区间逐项列入注册；此结论不声称覆盖未提供的历史。

v3 控制源码在派发前被 Root 独审发现虚拟环境启动缺陷：resolved executable 不能替代 nominal venv 入口。v4仅修控制层：保留 nominal/base/resolved binary、symlink chain、四个prefix、pyvenv.cfg、-I -B、启动导入路径与NumPy定位，并让唯一实际child在科学入口之前复核。18科学文件、PROTOCOL.v3.json、SEED_REGISTRATION.v3.json及所有预算原字不变。源目录 fresh_seed_v4 是35项完整新闭包。

本次作者没有派发H或目标环境metadata/科学任务，也没有调用actor、reference、科学RNG、score、训练或native。未声称工具或解释器启动的全部内部熵开销为零。Root仍独占最终独审、实际metadata与科学dispatch。Git refs未修改。模板的执行/生产资格保持false。

## 交付入口

- fresh_seed_v4/SOURCE_FREEZE.v4.json：10393 B，e600fd84cf249b6ef76debe8a002f1896e4ac5ff79029390e7ac052170c25978。
- delivery_v4/SOURCE_STAGE_REQUEST.json：完整source-only一次进程请求，包括stdin。
- delivery_v4/METADATA_REQUEST.json：唯一环境预检请求，仍不导入NumPy或actor。
- delivery_v4/SCIENCE_REQUEST_TEMPLATE.json：不能直接派发；必须有真实环境、独立执行审查、Root一次权限、实际config哈希。
- review/PIN5965_INDEPENDENT_SOURCE_REVIEW.json：原pin源码/数学/费用/曝光独审，不给作者编写的owner自签执行资格。
- review/SIX_SUMMARIES_AND_NEXT_PREDICTION_ZH.md：一般joint的六摘要不充分反例；不指认当前完整joint实现或实际encoder缺陷。
- control_v3_unexecuted 与 delivery_v3_unexecuted：保留未执行旧控制/请求，不能再用于新任务。

## 环境、运输和保全边界

工作区断线前，v4源和本地压缩ZIP已完成AST/原字对照。断线使原工作区临时文件失去可读性，全部35项源已经入Git，12项新/改文本又独立远端读回。

当前明确使用delivery_v4的transport2容器717099 B / 72ff31dea6b340033f73a8b44ca6266837ce5ae32a86795c2281b3ec8b9a8623。它由已保存并校验的v3容器原压缩23成员和已校验的新12文本构成，源字节及freeze不变。它不是断线前本地678022 B的ZIP。全base64已通过Git原字读回；真实stager必须先核35成员CRC、SHA和长度再物化。这是新显式重封装，不是伪造原容器恢复。

两个辅助本地审查JSON未保全原字，状态在review/CUSTODY_AND_ADMISSION_STATUS.json明确列missing；没有按摘要重造并冒称原SHA。原pin独审9007 B、数学附注、Git读回证据和64原记录结构化身份保留；后者新文档标记为恢复结构化记录，不冒充已丢失的旧JSON。

## 科学回答范围

5方法为33×33 Gaussian joint、完整complement-count direct joint、rho=1/128、rho=0、特权已知law oracle。连续两方法在同一固定prior与有限64期限的理想数学结构下可比较；F64要通过原保存容差，而非宣称逐位等同。每族full trace和saved checker不删减。

这次不加入先前prior-only24字作为第六候选，不消费Pocket checkpoint，不测生产收益或全局NDU，也不替代原12门、两个high-hazard门、原guard或传统训练对照。一般联合分布反例中两joint有相同六摘要，但下一观测概率15/32与17/32；六摘要头的最小最大Brier excess为1/1024。未证明这两个joint为本任务固定prior的可达history，因此不是已确认实际模型根因。

普通Colab的已观察public32MiB合同不能承接原完整trace；research-3600s-128m正常profile不存在。Kaggle原401/remote-effect-unknown保留。Root的原始观察公开投影已冻结；新ROG隔离回退保持原360s主阶段/390s外层、CPU300/330、1GiB、全输出合同，不换账号、不改profile、不截断记录。

8MiB为新metadata文件写上限；128MiB为已有runtime单文件读取上限；累计runtime哈希闭包512MiB。两者不能互换。所有控制启动和child身份验证成本都计入原预算。
