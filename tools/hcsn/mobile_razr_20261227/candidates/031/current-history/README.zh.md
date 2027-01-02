# 031 当前历史读取最小修复（HOST 已验，手机待验）

G1 首个真实拒绝为 prepare_done / RESPONSE_RECENT_HISTORY / RETIRED_ORIGINAL_READ_DEADLINE；请求随后到期。原件由父任务归档，本文不宣称实机成功。

## 变化

实际 030 的 ProfileOwnedTask.currentRecentsOnce 原本已取得一份当前 Binder 树及 raw Recents，但后续 retained-foreign bracket 又独立获取 before Binder 与 before Recents。新增 lexical PublicCurrentHistoryRead 把这份当前完整树交给既有 PublicTaskRead.RetiredPrefix，既有 schedule 消费这份同一 census 的原 Recents，继续读取新的 WM displays/windows、after activities、after Recents 与 after Binder。原 began 在 PM/Binder 读取前捕获，1.5 秒、当前 RPC/lease 最短期限只缩不扩，退出（包括异常）立即 close；没有跨请求缓存、期限刷新、重试或输入/清理授权。

仅一旧方法改变、两 adapter 方法新增、一新 helper。原 322 方法与 2826 JAR 条目不变；Reader、Schedule、所有历史/归属校验、028 UI、029 异步scope、030 completion-ticket及8个prepared-input overlay保留。最终 donor 严格四个 production class，不包含任何测试假件。

## 实际验证与限制

compile-r1 与 overlay-r1 passed；test-r3 原始 -Xverify:all 输出 baseline 8 checks、fixed 61 checks / 29 expected refusals。测试使用实际合并类，Android/PM 与 Binder 返回字节为 HOST 假件；覆盖原始 begin、1.5秒边界、请求缩短、异常回收、跨线程/重用、PM/UID变化及原读取次序。合成成本对照只说明删除重复读取可在不扩期限时省预算，不是实机性能测量，也不是完整foreign-census或业务验收。test-r1/r2 是测试假件错误（继承final类、fixture String引用与解码新String不等），保留原失败回执，生产候选未随测试迭代变化。

## 复现

SOURCE-PINS.json 冻结源和 HOST 假件。REPRODUCTION-INPUTS.json 冻结实际030 JAR与原工具链；不含私钥。用新空目录执行：

python3 -I -B tools/reproduce031.py --source-root <本清单目录> --source-manifest-sha256 <SOURCE-PINS的SHA256> --out <新的隔离目录>

wrapper 仅把三份已记录构建入口的项目根改为新目录，并把原coldbuild源码读取位置替换为本包已冻结 baseline。编译参数、JAR、SDK、ASM、测试条件不变。成功要求候选JAR及四class donor逐字重现原 SHA。它不封APK、不签名、不操作手机或Git。历史目录不可作为 --out。

生产部署须独立031构建、原ABI/accessor/DEX/HIA全部门禁、同证书签名和真机后台新会话验收。不能把这份候选记为已经安装。
