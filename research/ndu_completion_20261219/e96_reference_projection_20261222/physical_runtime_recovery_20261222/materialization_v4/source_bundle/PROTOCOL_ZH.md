# C4：只读补齐安装后的完整 RECORD 校验

## 1. 原失败与确定源码原因

C3 的实际 H 为 `1a2aa2609eb-d253-20c3e`，退出1；pip_return_code=0，唯一首错为 `one_wheel_RECORD`。原 C3 RESULT、INSTALLED_FILES、PIP_REPORT、requirements 和 MANIFEST 全部保留。它是“安装器返回成功、后置核验失败”，不是整体安装阶段成功。C4 不重放、不重装，不调用或导入 pip。

原选择式把所有以 `.dist-info/RECORD` 结尾的路径当作顶层分发 RECORD。已闭合 INSTALLED_FILES 的固定版本片段中，实际 setuptools-84.2.1 顶层 RECORD 与 setuptools/_vendor 下12个 RECORD 同时存在，均符合旧后缀选择式。C3 异常本身未保存当前 wheel 名；本文把实际安装文件名证据与未保存的循环位置分开，不捏造旧报告字段。

唯一数学无关的 RECORD 修正是：选 PurePosixPath.parts 长度恰2、首段以 .dist-info 结尾、末段为 RECORD 的唯一顶层记录。嵌套 vendor RECORD 没有被删除、跳过或单独豁免，仍必须在完整 infos/原 RECORD 集合里，并作为普通 payload 逐项 SHA/size 匹配。原 scripts 原文 RECORD 检查、唯一 shebang 变换、installed RECORD、完整 base+claimed 覆盖都保留。

## 2. 新阶段的真实输入与自然 metadata

新源码目录是 materialization_review_v4；唯一新输出为恢复根的 verification_v4，AUTH 为 VERIFY_INSTALL_V4_AUTHORIZATION.json，key 为 ndu-e96-physical-runtime-verify-install-282018167c22-v4。原 C2/C3源、输出、tmp和VENV均不覆盖。

C4 首末完整读取绑定：
- C3 五件原件及已冻结全部 source，要求原H1、pip0、准确首错、无cleanup、完整 originals_verified_after。
- C2 实际创建三件原件和同一 creation_H/source，读取完整 VENV_FILES 基础文件表；不要求当前 SITE 为空。
- 固定 acquisition complete RESULT/MANIFEST、原 ARTIFACT_PLAN/DEPENDENCY_LOCK，12个完整 wheel 原 SHA首末复核。
- 当前 VENV 每一个文件的完整 SHA，必须与 C3 INSTALLED_FILES 原字节固定表相同。该表逐字保存为新阶段输入副本，不重造原声明。

C3 RESULT 没有 installed_metadata 字段。本实现从其真实 owned_before_result 的 files/links 精确筛选 venv/ 前缀、移除该前缀，作为原自然 metadata 的来源。当前 verification 初始 inventory 的 files、links、bytes 必须逐项相等。目录总 entries 不从旧全恢复根总数猜造，而是由本次初始 inventory 独立取得；完整 SHA校验后及最终收尾再检查相同 metadata。所有纳秒整数由 Python 直接读取原JSON，不经JavaScript Number重排。

原 pip report 的11包版本、requested标志、本地wheel URL及hash重新核对。C4结果里的 prior_install_status 保留原首错、wall/CPU/注册IO；新程序的成本独立计量，不把原H1费用挪给新阶段，也不把其pip0升级成旧H0。

## 3. 资源、权限与收尾

沿用 H540秒、work510、final530、1GiB RAM、CPU100；恢复根4GiB/65536 entries，读取预约总4GiB、131072调用、65536打开，单次读≤64MiB。完整原件/archives/installed/ZIP头及RECORD/脚本payload的读与最后重读全部进入同一 Files 账本。bootstrap两读≤98306 B单列。时间或字节预算耗尽仍失败，不保证任意非法wheel能走完整流程。

metadata输出帽64MiB/16件、每文档32MiB保持。正常四件是 INSTALLED_FILES.json、RECORD_CHECK.json、RESULT.json、MANIFEST.json；最终完整库存须恰等于本阶段已写集合。已有末次完整 SHA与 expected_outputs 比较保持，首错和cleanup分别保留，输出后截止仍真实影响返回码。

权限比安装阶段更窄：只允许新verification_v4内写；VENV、archives、旧输出不得写。网络、子进程、链接/改名均拒绝。无需临时目录，不导入 pip、NumPy或Torch，不创建任何新环境。完整验证不等价于numeric qualification或科学端点；D后继须分别绑定C3实际H1/pip0和C4实际H0，不能沿用D2对C3整体H0的旧门。

## 4. 实现与复核范围

本包3个Python文件；原 RECORD 核只改1处选择式，IO保留读/关文件/首错/位身份/完整收尾路径，只切新阶段位置、标签及完整输出集合门。新入口是原安装入口的验证分支提取，删除runpy/pip安装/环境改写/临时目录/写VENV路径。两个入口patch分片按同一父源坐标排列，可拼接重构，未将两个分片当作两次执行。

目前仅源码全文与精确差分核验，0 import/AST/ZIP/H/安装/数值/模型/AD/LP/Git。AUTH实际标志及后继结果仍为空。Root负责源码审核/发布、实际H派发和完整终态回读。任何失败保留原件，禁止旧请求重放或自动启动D/端点。
