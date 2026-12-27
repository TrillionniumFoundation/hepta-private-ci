# 旧 MEM HIA 库的原编译来源补全

本次只读查回了已经使用的 MEM 库原始编译包及其 B3 恢复回执。没有重新编译、链接或执行 native，也没有重跑数值参考。完成的是来源记录补全。

## 已逐字核对的链条

- 仓库原件：`cbae9bf26407225452148539dc1cacf6b4ceea1c` 的 `research/cell_biomimetic_20261221/continuation_v2/persistent_memory/HIA_MEM_NATIVE_EVIDENCE.tar.xz`，38,988 B，SHA256 `ed670c13175c8075d1f585815532327f25840a733052b37a748aedd4776e6d38`，Git blob `54bea2e5ee9cdb21eaf901b6bc485e6e46830752`。原 EXECUTION 记录的源提交为 `bc437e11b46ed714e1342d5a2cb0937845842fd1`，两条原构建/资格命令均 exit 0。
- 原包 42 个成员，其中 41 个有独立 size/SHA 清单。九份原源与 build/source_snapshot 完全一致，并与原 BUILD_RESULT 的九项身份相符。
- 原生成 HIA 22,894 B；按原编译入口准备的输入 22,878 B。原 input.bin 与 prepared.hepta 相同；编译器完整 1 MiB output 的前 22,616 B 与实际 ELF object 完全相同，完整 output 与原 receipt 的摘要相符。
- 实际 ELF object SHA256 `7ee91369e7d6ac51dde89dca5353bb0a9cdd3e8d99d23c8cc96fd87a519eb7ba`；GNU ld 链接命令和 linker 身份在原包中。
- 链接库 33,576 B、SHA256 `22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8`，与当前 `FROZEN_MEM.so` 逐字相等。
- 使用的 B3 679,927 B、SHA256 `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a`，与本轮此前保留的 B3 字节相同。原 compiler revision 为 `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`。
- ROG 原 `RECOVERY_BUILD_RESULT.json` 130,795 B，通过同一文件 version 的三段读取取得，SHA256 `785f230c6c259db086d93242549bb21e2658496413d4fd770e9995e80e6f1fda`，与原 MEM BUILD_INPUT/BUILD_RESULT 引用精确一致。其 254 个 compiler source 身份与原 MEM build 输入清单完全相同。

原恢复回执保留 B1/B2/B3 的调用结果和相同产出身份；本次校验了这些记录与实际已保留 B3 字节的对应关系，没有重新取回 B1/B2 全部 output 归档，更没有重新运行自举。不能把这次取证记作新的自举实验。

## 原数值记录与 ABI

原 NATIVE_TRACE 共 346 行，正好是 173 对 before/after。每对调用号、标签、状态、输入保持与 guard 记录一致；34 个原拒绝案的输出与调用前原字节相同。这里仅检查原记录完整性，没有重新计算 173 个数值参考。原资格摘要仍限定为有界 ABI 与有限 cue 轨迹。

该 MEM 库的 width-one ABI 为 68/88/68 字节，f0 返回 u32；较宽的原资格还包含其他已声明 width。H12 公共接口使用 432/96/0 字节及 packed-u64 wrapper。两条编译路径和接口不可互换。MEM 采用已恢复 B3 编译路径，H12 当前采用公开 Python direct emitter；相同仓库版本不等于相同执行路径或默认安装状态。

## 记录位置与未作出的扩展

`ROOT_RETAINED_BUILD_REVIEW_V1.json` 保留尚未找回独立恢复回执时的阶段性结果；V2 补充原恢复回执的精确链接。第一次 recovery 批读因单文件超过 64 KiB 上限而拒绝；随后按实际 130,795 B 大小进行版本绑定分块，没有采用部分结果。初次本地路径解析在写入前失败，也保留于 READ_HISTORY。

本次关闭了“旧 MEM 原始编译回执尚未定位”这一证据缺口。它不把旧库改为最新默认 public slot，也不证明新闭环宿主、生产准入或七细胞 RSI 已完成。后续闭环继续使用同一冻结库和原 bridge，不需要以新构建冒充原结果。
