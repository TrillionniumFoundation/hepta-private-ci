# 已保存训练输出的跨目标内容配对诊断

本目录是一个新的只读诊断。它用已经保存的实际输出字节，重新对同一训练队列的八个目标评分。它不生成媒体、不调用模型或优化器、不替换模型输入，也不执行 heldout。当前源码必须经独立审阅、精确冻结和单次执行授权；源码中的数量是预定覆盖要求，不是已完成观测。

## 固定输入和解释范围

全部五组检查点为 initial、head8、head32、joint1、joint2，对应原能力实验的初始、监督第 8/32 步、联合第 1/2 步。每组固定原训练上下文 8..15 的八棵树。固定原 ZIP、先前 a16 完整独审终态及其实际退出控制的完整 SHA/字节数都在 PROTOCOL.json。原审计不重跑。

新 bank 文件读取仅包括 result.json、BANK_MANIFEST.json 和训练八个上下文的 32 个 clean-target 原件。32 个目标及两个元数据文件逐字节/完整文件 stat 前后核验。程序依据固定 result 的 295 件身份表选择这 32 件，不能把这一元数据核对称为新一轮完整 295 文件重验；完整 bank 准入继承已固定的 a16 原证据。eval 原件、受损输入和 embedding 文件均不打开。本轮还核对两份既有审计原件以及整个结果 ZIP 的哈希、CRC 和完整成员清单；后者只涉及本次已保存的训练能力产物。

clean-target 原字节先经独立 codec.decode 单独解码，再供离线 quality 使用。输出 payload 的解码调用只接收该输出的模态与原字节，没有把目标作为条件传给输出解码器。目标不会用于模型生成、actor 或反馈生成路径。本诊断没有以替换目标重演 feedback 或 actor。原 head 张量没有保存，对角复核也不能重建或证明未保存的 head/runtime 行为。

## 精确表与账本

每个检查点输出 text、image、audio、video、joint 五张完整 8×8 表，共 25 表、1,600 个有理数单元。对每个原叶来源，先计算四项 q，再计算 G = sum(q)/8 + min(q)/2，最后用原 count/1024 加权。73 个叶来源、原整数质量及四个 payload 索引全部保留，不合并为均匀样本。

每表保存 D（八个对角均值）、B（56 个非对角均值）、Delta=D−B、八个逐行配对贡献以及每目标列跨输入的极差。两个不同判断分别保存：

- all_rows_identical_across_inputs：八个输入对应的整行完全相同。
- each_row_constant_across_targets：每一个输入行内部对八个目标的分数是否相同。

所有比较和零值判断使用 Fraction；不靠浮点容差、结果筛选或更换种子。零 Delta 不推出输出律相同；正 Delta 只描述这八个既定训练输入/目标在原代理质量上的配对优势。没有 IID 样本假设、bootstrap、总体置信区间、显著性或语义泛化结论。原费用和 CE 不属于这里的内容配对指标，也不会被替换。

完整缓存逐 typed-object 保存八目标分数及固定对象/目标字节身份。相同字节可复用解码与评分，但 3,040 个 occurrence 和 2,920 个叶来源不消失。五份叶账本保留每叶八项 joint 分数、每 occurrence 的精确对角核验、原路径/深度/整数质量和引用。40 棵原树、五份 evaluation 与 summary 原字节会保存在新证据中；大媒体对象继续通过固定整包/成员 SHA 引用，不重复复制整个 47 MB 输入 ZIP。

## 成功和失败保全

每个 occurrence 的新对角 q、每叶的 G 以及五组原 modal/joint 汇总必须逐项精确等于原记录。任意不等是新诊断失败，原值与新计算值均保留，不调阈值。

缓存记录区分已完成对象、部分目标分数、全部调用计数及未完成异常。中途失败时仍保存已经算出的缓存前缀；完整计数闭合只在成功分支强制。当前检查点另有失败快照，保留完成的树账本、当前树已完成 occurrence/叶以及带 None 标记的未完成矩阵，不能把未计算单元伪装成零。任何写入、fsync、空间、容量或封包失败都不得写完整成功；真实外层退出码和失败文件必须一起判定。

源码、请求、已读取原件都有前后身份。所有新原件私有，目录/文件分别采用 0700/0600；输出先做路径隔离，再 mkdir。32 MiB/512 文件是完整输出验收上限；不截断日志或删除明细来满足上限。若失败前缀或原日志超限，原文件保持，结果只能是保全未完成/需继续收件，不能写 PASS。

## 文件与运行接口

五个新 Python 模块分别处理输入准入、评分、实际入口、合成资格和隔离启动。三个 inherited 模块是 b86 完整独立 reader 中 audit_bank、audit_bundle、audit_codec 的原字节副本。它们仅以固定接口读取/解码原件；不实例化会重哈希全 bank 的 BankAudit。

入口必须通过 entrypoint.py 在 Python -I -B 下启动。该入口只用标准库核对外部指定的 SOURCE_MANIFEST SHA 以及全 11 件源码/协议/说明文件，并核对暂存目录只有这 11 件文件和 manifest，然后才把已经核验的 sibling 目录加入 sys.path 并执行明确选中的入口。外控会从原源码只复制该闭包到新的私有目录，child 从这份完整暂存源运行，避免原研究目录中的额外文件参与导入。不得用当前工作目录或 PYTHONPATH 绕过来源闭包。

实际请求仅允许 schema、archive、bank_root、audit_terminal、audit_control 五字段，schema 为 saved-training-content-pairing-request-v1。它没有可改的 checkpoint、split、目标列表或数值参数。

示例仅说明接口，不构成执行授权：

~~~text
python -I -B entrypoint.py --mode qualify --source-manifest-sha256 <fixed-sha> --output <new-private-directory>
python -I -B entrypoint.py --mode diagnostic --source-manifest-sha256 <fixed-sha> --request <fixed-request.json> --request-sha256 <fixed-sha> --output <new-private-directory>
~~~

真正执行还须使用独立审阅的单次外控：一个 child、600 秒总等待、超时 killpg 后最多一次 10 秒回收、零自动重试。外控保留原 stdout/stderr、真实退出码、完整前后来源、完整目录 namespace、成员 SHA/CRC 及私有原包；容量门不等同于 cgroup 或操作系统硬资源限制。实际诊断不因合成资格成功自动获得授权。

## 预定合成资格

12 个纯标准库手工/故障注入案例覆盖正差、相同行零差且行内不常数、不同各行仍零差、负差、先取 min 再期望、非均匀质量、非法质量与 bool 索引、train-only 元数据、mkdir 前路径隔离、固定 text codec 缓存、额外文件/完整字节但 fsync 失败、缓存及当前树的部分失败保全。15 个预期拒绝输入和每个真实异常原文分别保存。

所有 fixture 都由合成脚本明确生成；不读取实际 bank、模型、目标或自然树。该资格覆盖纯评分函数、被选中的 codec 文本接口、路径/写入故障以及注入的 checkpoint 失败路径。它不等于已经执行了实际 40 树请求准入、全部非文字原件解码或实际 CLI 数据接线；实际 CLI integration qualified 字段保持 false。后续实际请求必须单独完整源审和授权。

IMPLEMENTATION_PLAN_ZH.md 保留最初批准计划的原字节，开头的“尚未实现”是当时历史状态。当前源码状态以本说明、精确 SOURCE_MANIFEST 和随后生成的真实执行原件为准。
