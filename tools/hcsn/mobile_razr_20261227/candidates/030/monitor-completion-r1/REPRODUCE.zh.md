# 030 生产修复的完整源码复现入口

本目录补齐原发布清单遗漏的前端编译入口和历史测试源。它复现真实 029 完整 JAR 上的 030 最小方法合并，不包含手机调用、APK 签名或安装。

## 原始记录与新增入口

首次前端编译由一次 inline HOST 脚本执行；原脚本未独立保存。`evidence/compile-r1/RESULT.json` 是未改写的真实原始记录，保存 3 次 javac 和 5 次 javap 的完整 argv、成功退出码及空 stderr。

`reproduction/compile_frontend030.py` 是现在根据该记录重建的可复现入口，不能称为原脚本。它只把原项目根替换成新的独立输出根，其余 argv 不变。复现结果与首次编译保存的全部 29 个 class 比较字节数和 SHA。这 29 个 class 属于前端 donor 中间产物；最终发布仍只合并 3 个旧 class 与 1 个新增 ticket class，绝不打包 compile-only 外层 stub。

## 必须保留的源和证据

`PUBLICATION-MANIFEST.json` 逐个列明本目录全部文件的相对路径、大小和 SHA。`production/` 含 baseline、candidate、ticket、candidate 生成器、compile-only stub、实际 r3 ASM 合并器及 build 脚本、历史 `tests/`、最终 `tests-r4/` 和两份离线 wire fixture。

`source-r3/build_overlay.py` 保持原字节。该历史入口确实调用 `tests/MonitorCompletionTest.java`：其 fixed 分支将 protocol 写成 7，导致 `PROFILE_SCOPE_MISMATCH`。原 `overlay-r3/RESULT.json` 必须保持 `passed=false`；前面的生产编译与方法合并已完成。不得把历史失败改成成功，也不得仅凭该失败丢弃已合并的生产 JAR。

最终 `tests-r4` 使用真实 protocol 4，在完全相同的生产 JAR 上验证 baseline 的原故障和修复后的边界。首次最终回归为 baseline 4 checks / 1 refusal、fixed 140 checks / 35 refusals；它没有重新编译生产代码。

## 实际依赖

`reproduction/EXTERNAL-INPUTS.json` 从原 029 已通过的 BUILD-RESULT 提取工具链及实际 029 完整 JAR 的精确 pins，共 456 个文件。它们包括原 JDK、android.jar 和 029 classes JAR。源码仓库无需复制这些二进制，但复现主机必须具有这些匹配字节；本入口不会下载或代换它们。原 029 JAR 已含 028 Main 文案、029 异步只读修复和 8 个 prepared-input overlays。

## 单次完整复现

先核对本目录 manifest 的 SHA，然后使用全新的、尚不存在的 HOST 输出目录：

```bash
python3 -I -B reproduction/reproduce030.py \
  --source-root /absolute/path/to/this/publication \
  --manifest-sha256 REVIEWED_PUBLICATION_MANIFEST_SHA256 \
  --out /absolute/path/to/new-isolated-replay
```

入口依次验证冻结源和工具链，复制生产源到新目录，重放原前端命令，核对 29 个 class，运行原 r3 构建并精确确认历史 fixture 失败，再运行最终 r4 回归。生产完整 JAR、4-entry donor 及方法合并 proof 必须与原件一致。输出新 `REPRODUCTION-RESULT.json`，不会覆盖原 compile、overlay 或 test 结果。

若只需要补建 `compile-r1`，可在已复制 `production/` 内容的新根运行 `compile_frontend030.py`，传入 `--root`、原 `--recorded-receipt` 和 `--expected-class-pins`。完整入口会额外验证所有 source/tool pins，建议使用完整入口。

## 复现结论的范围

成功仅证明已记录的 030 HOST 编译、精确方法合并和最终回归可复现。原签名 APK、独立验证、installer、真实安装和手机业务结果拥有各自独立证据，不能用此次复现结果替换它们。没有新增通用 foundation、HIA 解析或全部 App 操作能力的结论。
