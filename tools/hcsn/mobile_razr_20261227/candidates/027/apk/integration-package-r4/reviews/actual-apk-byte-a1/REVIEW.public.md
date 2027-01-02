# 027 r4 unsigned APK：实际原件独立审核

## 结论

**实际 HOST 构建、APK 成员字节和原始门禁链已通过独立审核。** 该结论绑定 unsigned APK `a179592e79e1e75052c32b3fbae1228c088410d844d83a8b7bdf97570bd5f8a9`，110,193,705 字节。它仍是 `TRANSITION_INTEGRATION_ONLY`；未签名、未安装、未执行 Android／HTP／业务任务，也没有闭合旧 LLM 退役或已知 broker physical-fence 问题。

此前因控制服务传输错误而未知的同一请求按原参数对账。服务实际创建一次作业，随后 exit 0，stdout 509 字节、stderr 0；未重跑构建。私有原件保留原请求与作业标识，本公开副本去除这些标识。

## 实际检查范围

原 auditor 在 AI MAX 对完整 APK/JAR 和每个 ZIP 成员重新读字节、核完整 SHA256；重新核八个运行库的实际源文件，并在结束前再次核所有已接纳输入。本地完整取回 525,204 字节证据包，核九个传输块、整包 `9920568688a6f6bf6e2b7f2fbfe23a8478fe2a77427a5326bb877ec9f0e07eca`、固定 INDEX，以及 52 份原件。未把整份 110 MB APK 复制到本地；本地拥有实际 JNI、三个旧 ELF、全部原始门禁与构建记录。

本地 `LOCAL-REVIEW.json` 将原件逐项重新绑定；`verify_captured_artifacts.py` 不执行 APK、模型或手机代码。首次本地查看器错误地把 producer 的 `member_exemptions: 0` 当作空列表，因而拒绝；已保留 attempt01 源码和失败流，仅按原 producer 的整数零更正后通过，生产输入没有变动。

| 项目 | 已核事实 |
|---|---|
| 构建来源 | 固定 packager r4 `97672c7074204fa5611770465a1f1e850135bface105675409ae7694e7e89dab`；实际 BUILD-RESULT `8490d168ea093fe3117bafb8cff07bcd8f90e8bdc38a04b66d4350b5520d1d1a` |
| Java | 实际 JAR 8,339,718 字节，`eaf20805756393237e3ea4f7bf63b92552cf2997a3b6259e5dbdea518fb486a4`；2828 类，22 新增、39 修改、0 删除，2767 类保留原字节 |
| 原门禁 | 39 严格 ABI 行、138 accessor 映射均通过，零豁免；原 DEX gate 扫描 41,490 method IDs、无未解析 accessor；原 JSON ABI gate 检查 4950 引用、65 种成员，零错误 |
| 原始命令 | 9 条构建／验证命令完整 stdout/stderr 均与原结果引用匹配，exit 0、未超时；没有重复执行旧测试 |
| APK 内容 | 54 成员；45 个旧 payload 原字节保留，6 个新增；只替换 AndroidManifest.xml、classes.dex 和 build identity |
| JNI | APK 成员与实际 API31 link 输出及先前独立审过的 JNI 完全同字节：229,560 字节，`5851dac0ceecef1f16d76c3607632ce5f35ddb07f128bd63794b671e724646ca` |
| 模型与 SDK | 固定 STEM `101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6`、HEAD `936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929`，八个 SDK 成员与 native manifest 全部同字节 |
| Android 范围 | 实际 badging min SDK 31、target SDK 35，D8 min-api 31，未新增 INTERNET；HOST 不证明当前手机 API／App UID 兼容 |
| unsigned | 全 ZIP 无 JAR 签名项；额外重新核完整 APK SHA 并绑定版本读取尾部，EOCD 与 central directory 连续，所需 footer 处无 `APK Sig Block 42` |

旧取证 4 MiB 限制被实际 `JSON-ABI-JAR.json` 5,747,068 字节和 `JSON-ABI-APK.json` 5,768,118 字节超过；新取证上限 64 MiB 已保存两份完整原件，不以截断文本代替结果。

native ZIP 的原打包门槛是 4 KiB。实际部分库成员没有 16 KiB ZIP 对齐；JNI 自身的 16 KiB ELF LOAD 对齐不等于所有 vendor ELF、ZIP 或整 APK 的 16 KiB 兼容。原 DEX/HIA gate 中 `native_hia` 指向既有 `libhepta_hia_tensor.so`；本次 HTP JNI 另由固定 native manifest、实际 ELF 与 APK 成员字节链核对，二者没有互相代称执行证据。

## 三个旧 ELF 的新增直接证据

三份均从本次实际 APK 成员提取，SHA 与旧 026 保留清单相同。已保存 GNU readelf、strings 原输出，并直接解析实际 ELF64 头、program headers、dynamic table 与 dynamic symbols，未执行 ELF。

| 实际 payload | 类型与直接依赖 | 明确观察 |
|---|---|---|
| `libhepta_mini47_lease_probe.so`，33,480 B，`147653ad86bc17314d093e9d78a860893867d231f79b77ddc95b500909eb7c34` | AArch64 PIE，可执行入口非零；libc/libdl/libm | 没有动态 Java/JNI 导出；字符串含退休环境 lease probe 和参数用法 |
| `libhepta_mini47_retire.so`，64,656 B，`5d3071d10245e63121242ef8f1c94b5174a848561fcbfe3d18442d53e0233a2b` | AArch64 PIE，可执行入口非零；libc/libdl/libm | 没有动态 Java/JNI 导出；字符串含 `--retire-one-files`、lease 状态和退休标记 |
| `libhepta_model_import.so`，7,576 B，`56aa0a9b2d993c37e84aae9586369efaf2830d678f6e15bad3fcfe8a51d82908` | AArch64 shared object；libdl/libc | 唯一动态 JNI 导出为 `LocalModelImportFile$AtomicPublication.renameNoReplace`；导入 `renameat2` |

三者所有 LOAD 对齐为 16,384；dynamic imports 没有 dlopen、android_dlopen_ext、dlsym。这关闭“无实际旧 ELF、未知其自有直接依赖和导出”的观察缺口。它**不证明无入向调用或可安全删除**：mini47 两个是退休／lease 工具，model_import 提供原子发布操作；仍须看实际最终 JAR/DEX 的 ProcessBuilder／loader／反射调用与运行中清理状态。旧 ONNX、QNN 等其他 payload 仍在，不能称旧模型已全部退役。

## 下一步边界

本审核不批准把该 transition 包当成最终修复版本。broker parser 修复若形成继任 Java／包，须显式更新 source/product 身份并在新实际包上重核对应 ABI、DEX 与 payload 绑定。签名前需要确定最终 source 版本、真实设备 API 和既有安装签名匹配；签名、安装以及所有虚拟屏幕运行验收由 root 按既有授权执行。本阶段没有签名材料、phone 操作或 Git 写入。

原件在 `originals/`，私有传输记录在 `transport/`。两者包含真实 HOST 路径，不应整包推公共仓库；若发布，应仅选择经过审阅的源码、摘要与非私有构建证据。

## 公开副本范围

本文件是原审核说明的公开文本副本，原始字节身份见本批 PUBLICATION-SOURCES.json。只移除作业／请求标识并补充此说明；保留全部通过条件和未通过范围。公开目录只包含已审文本和字节身份，完整 APK、JAR、ELF、SDK、私有 HOST／手机路径、手机日志和签名材料均未发布。
