# C4 实际结果独立核对

## 结论

本次限定核对完成，未发现保存来源、字节 pin 或自然元数据之间的确定不一致。
C4 的 `originals_verified_after` 共 **16,120 个唯一绝对路径**，逐项连接到 16,072 个完整 installed 表项和 48 个其他来源，全部 bytes/SHA 相等，没有重复、缺失或多余项。
C4 保存的 installed metadata 与 C3 实际 `owned_before_result` 中 `venv/` 前缀投影，文件、链接、字节总量全部相等。
这是保存证据核对；没有重新启动 C4、导入运行库、安装、解压 wheel、运行模型、AD、LP、SMT 或 Git。
原 C3 仍为外层失败、pip 成功；C4 的新验证结果不改写历史，也不构成 D3 或物理端点资格通过。

## 1. 原件身份和读取范围

共同结果根：`/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1`。

| 原件 | bytes | SHA256 |
|---|---:|---|
| verification_v4/RESULT.json | 10,840,161 | 9aa4ba1a695e7ec745fa42c4ebec6e0f5f417b70d3989a89de2098de8026dcb2 |
| verification_v4/MANIFEST.json | 339 | f11180f7e545e4642de2288e037dfdb2564cbe330b7f09604570cc92caff53da |
| verification_v4/RECORD_CHECK.json | 3,460 | 9e4688d9c2625a07e42da8c4ebfb08f7df966e32863b4a81876a744445e4d79d |
| verification_v4/INSTALLED_FILES.json | 2,713,630 | 9ea33b627e8857f942e1bed52e276591cc59240b08b144855577b7bafe817d46 |
| install_v3/RESULT.json | 3,447,853 | b61587ef2a3f435a0426882fc674ab27c4f8af7f47e8556a008a7c17d69a4cf7 |

三个大文件均经固定 version 的 64 KiB 分块完整返回，对全部重组字节独立计算 SHA；末次 file_info 的大小、完整 SHA 和 version 仍相等。
另完整读取 16 个小文件，包含结果小件、C4/C3 source manifest、C4 AUTH、archives 两元数据、ARTIFACT_PLAN、DEPENDENCY_LOCK、C2 creation 三件和 C4 三个执行源码；每件末次全文的 text、bytes、SHA、version 均与首次相等。
C3 原 INSTALLED_FILES 另由 file_info 核完整 SHA 和大小，首末相同；没有另外传回其整份字节。完整传回的 C4 副本与它具有相同大小和完整 SHA。
完整读取清单和每个分块 pin 见 READ_IDENTITIES.json。

## 2. 完整末次来源对接

| 类别 | 条数 | 原件依据 |
|---|---:|---|
| C4 源 | 13 | manifest 自身及 12 成员 |
| C3 源 | 10 | manifest 自身及 9 成员 |
| C4 实际授权 | 1 | 完整 AUTH 返回 pin |
| C3 实际原件 | 5 | 原 manifest 四成员及自身 |
| archives 元数据 | 2 | C3 archive_files 与原两件全文 |
| ARTIFACT_PLAN | 1 | 固定源码 pin 与完整读取 |
| DEPENDENCY_LOCK | 1 | 固定源码 pin 与完整读取 |
| wheel | 12 | plan／lock、complete RESULT.archives、manifest 三方 |
| C2 creation 原件 | 3 | C3 venv_files、原 manifest、完整读取 |
| VENV 安装文件 | 16,072 | 完整 INSTALLED_FILES 每项 |
| 合计 | **16,120** | 完整集合一一相等 |

非 VENV 恰 48 项、声明总 bytes=231,081,825；VENV 总 bytes=843,324,388；所有 originals 总 bytes=1,074,406,213。
这些是保存 pin 的精确整数求和，不是本次重新读取全部库／wheel 的费用。
本次未打开 16,072 个实际安装 payload 或 12 个 wheel；核对对象是 C4 保存的末次完整 SHA 清单及固定来源关系。
还核对了 C4/C3 source pin、AUTH pin及其 C3 H／五原件字段、C2 H／三原件／source、archives H／两原件和 C4 输出 manifest，全部相等。
不把来源 manifest 的成员 pin 对接冒称为本次另一次完整源码树读回。

## 3. C3 自然元数据投影

C3 原 RESULT **没有 installed_metadata 字段**。本次仅从 `owned_before_result.files/links` 选择 `venv/` 前缀，剥去此前缀；bytes 对相应文件原值求和。
所得 16,072 个相对文件名与 C4 installed metadata、完整 INSTALLED_FILES 文件名集合相同。
每个文件逐项比较 `bytes/device/inode/mode/nlink/mtime_ns/ctime_ns`，共 **112,504 个字段**，全部相等。
其中 **32,144 个纳秒字段**使用原 JSON 整数的精确十进制词元，没有经过 JavaScript Number 舍入。
全部文件 nlink=1；两份链接表均恰为 `{"lib64":"lib"}`；字节总量均为 **843,324,388**。
C4 `owned_before_result` 的同一 VENV 投影也与 C4 installed metadata 相等。

C4 `installed_metadata.entries=17,248` 是 C4 当前完整库存。
C3 只保存整个恢复根的 entries=17,347，没有独立 VENV entries；本次没有从文件表补造目录数量，或比较两个不同根的 entries。
C4 整根 `owned_before_result.entries=17,353` 亦按原字段保留。

## 4. RECORD 与完整 installed 表

保存表含 **11 个顶层 RECORD + 12 个 setuptools/_vendor RECORD = 23 个 RECORD**。
11 个顶层 installed RECORD 的 bytes/SHA 分别与 RECORD_CHECK.distributions 相等，包名／版本与固定 plan／lock 的 11 包相同。
12 个 vendor RECORD 都保留在完整 installed 表中，作为普通 payload；没有过滤掉。
原 C2 五个 base 文件也逐项与 installed 表相同。

installed_entries 合计 **16,067**，等于 claimed_payload_files；加五个 base 得 all_files=16,072。
source RECORD 行数合计 16,029，未误当作 installed 行数。
各 source_RECORD pin 属于 C4 保存证据；本次没有重新解压 archives 或复跑 RECORD 算法。
全部 23 个 RECORD 与五个 base 的 pin 保存在 CHECK_SUMMARY.json。

## 5. 历史状态与费用

C4 保存 passed=true、first_error=null、cleanup_errors=[]、denied_effects=[]。
installation_calls、package_imports、models、AD、LP、synthetic_numeric_cases 均为 0；runtime_qualification_completed=false。
C4 RESULT 前原费用：opens=32,263，read_calls=65,675，reserved_bytes=2,154,671,381，returned_bytes=2,154,607,395。
CPU_before_result_ns=6,425,433,903；wall_before_result_seconds 原词元为 10.830586469965056。
没有把这些 RESULT 前费用冒充 stdout 后最终费用，也没有改动已计费用。

C4 prior_install_status 的首错完整记录、observed、CPU和wall词元，与完整 C3 RESULT 精确相等。
C3 保留 passed=false、pip_return_code=0、ValueError: one_wheel_RECORD、cleanup[]；C4 不覆盖这次失败。
Root 提供 C4 H 为 `1a2aa37cbe5-d253-20e72`、exit 0、stdout/stderr 365/0 且双 EOF。
本次没有查询 H 或读取新原 H envelope；运输状态明确归于 Root 提供，独立完成的是保存元数据核对。

## 6. 无损处理与交付

三个大文件完整已核返回 17,001,644 B，共 261 个有效块；16 个小文件两次返回 200,074 B。
四个额外块响应未通过身份门，未用于计算；只补读相同 version 的缺失偏移。
这些拒绝响应原体未保留，不猜测原因或返回字节数；没有重启安装或科学任务。

每个大文件使用一个 Uint8Array 作完整 SHA 与逐词元解析；原始分块随后释放，未同时保存多个 10 MiB 全文字符串。
不安全整数为带类型的十进制词元；浮点费用词元也原样保留。
清单索引是原 originals_verified_after 的零基索引，VENV 路径由 base_path + relative_path 完整复原；每项 pin 已同时等于原 RESULT 和独立来源表。

| 文件 | 条数 | 原索引 |
|---|---:|---|
| ORIGINAL_OTHER_48.json | 48 | 0–47 |
| ORIGINAL_VENV_PART_01.json | 5695 | 48–5742 |
| ORIGINAL_VENV_PART_02.json | 5219 | 5743–10961 |
| ORIGINAL_VENV_PART_03.json | 5158 | 10962–16119 |

CHECK_SUMMARY.json 保存所有结构比较、完整 RECORD/base pin 和历史费用。
READ_IDENTITIES.json 保存实际读取身份、分块 SHA 和未覆盖范围。
全部交付 create-only；原 C3/C4 源与输出保持不动。没有据此宣称 D3 导入、有限数值资格或物理端点五门已通过。
