# 原固定 15 个剩余窗口：待执行源码

本包只完成原 cohort 的私有媒体准备。P25_05（索引 0）已通过独立 saved-window V2 只读准入；其原 Range V2 与第一次 saved-window 准入的 FAILED 保持不变。索引 1–15 使用原 8351 B SELECTED_METADATA、既有 HEAD 原返回及实际已保存的 tuple16 selector，均受完整 SHA 约束，不重新选样本或窗口。

## 执行顺序与停止规则

根审阅、真实 Git 发布并写 ROOT_ACTUAL_PUBLICATION.json、ROOT_INPUT_BINDING.json 后，才允许填正常模板的三个实际身份占位。每一索引有唯一 key 与 create-only output。按索引顺序启动，最多 2 个独立 normal 作业同时活动；出现第一个已知失败立即停止启动新索引，已活动的另一个作业只观察至终态并保全。unknown 只查询原作业，不更换 key。没有周期调度或自动重放。每次正常请求/原 start/status/logs 独立保全，不能以 child 的 PASSED 代替正常完整终态。

每次正常资源 1140 秒、1 CPU、2.5 GiB、nice 15；子进程 wait 1080 秒，协作期限 960 秒，CPU 180/190 秒、AS 2 GiB。64 个不同 1 MiB 块、至多 65 次 GET、每块 3 次尝试、全操作最多 4 次已分类瞬态续接，socket 30 秒。GET 必须精确 206、强 ETag、Content-Range、Content-Length 和 URL 一致；HTTP/身份/本地保全错误立即失败。完整输出/ZIP 上限见冻结 EXECUTION_PLAN，任何上限拒绝不保证获得成功窗口。

## 新旧源边界

原 range_resumable、extract_retained、PTS/audio 插值、全部 pack/decode 源原字复用。range_file 只把两个 P25_05 虚拟名称改为已准入 episode；真实 Range 字节算法不变。新 wrapper 直接使用原 selector 返回的 typed row，JSON 副本只在显式 canonical 边界比较。每个成功新窗口 29 个完整 capture、2 次 container、8 次 codec；全 15 计划 435/30/120。纯测试、HEAD、CSV GET、selector、encoder/model/training 均不由本 profile 执行。

环境仍是实际 minimal codec 环境（Python 3.12.3、av 19.1.0、NumPy 2.4.6）及其 1548 文件完整身份。新增源域显式包含已在实际 Range 和 saved-window 中保全的 3 个 system ELF；不改原 codec build MF、不推断完整 39 包 encoder 环境。source/runtime 原实际映射与本地 dpkg 记录不是签名安装包的真实性证明。

## 原件和计数

每个真实 HTTP header/body/exception partial、虚拟 IO 和 codec 返回先保存后断言，保持正常与 exception partial 字节分开计数；完成后逐记录校验、29 typed capture 全读回、真实 PTS 覆盖、完整 ZIP SHA/CRC/EOF。旧 729-member archive 的验证继承已通过的 saved-window V2，当前每次重新核它的 43-member 小 readback archive，不声称又遍历旧大 ZIP。失败前缀和未知部分均保留。

## 仍待接线的 cohort consumer

1. 仅当 15 个独立作业实际成功后，汇总索引 0 的 saved-ranged-observation.v1 与索引 1–15 的 single-ranged-observation.v3；核完整 ordinal、原 participant/split/selection、各 producer/source/input/normal terminal、全部 64 observed payload 与 private commitments。新 cohort producer 必须有自己的 MF 与实际结果，不能冒填旧 full-GET producer MF。
2. 新 encode profile 只向 target-free encoder 暴露 observed payload，复用原 fresh_encode 科学核心，并准入完整 encoder 模型/39 包环境；原固定 16×4=64 encoder forwards 另行预算与保存。这一 minimal codec 环境不能替代它。
3. 复用原三个 generation arms，全部对应生成返回持久化后才允许 private scorer 首次读取 targets；新来源协议明确只证明 HTTPS/强 ETag/206 的片段一致性，未验证完整 MP4 publisher MD5。原窗口与输出 ABI 不改变。

这些接线是后续独立冻结工作；首窗口准入或 15 段准备成功都不等于 16 样本实验、收益或泛化闭合。
