# a507 NDU CI 路由修复

固定 private-ci base：a5078eea979cd1de7a67044d495a855c4f8968af；锁定 Hepta：dc7c2d68440cc030426054e19665b6f20a85290a。

## 根因与修复

原 run 53267970054 / job 164961713373 失败。Root 保存的日志指出：cold source CLI 准备成功后，build.py 因 allocator profile 拒绝五项 selected producer/layout/archive/naming/shared 选择器。本包包含原 run 元数据及源码，不包含 Root 持有的约 80 KB 日志全文。

build.py 没有 --native-selfhost 选项。不传 seed-only 或 producer 即走默认路线：Python B0 → 实际 B1/B2/B3；三代 SHA 相同且等于 lock；B3 编译全部锁定 modules/platform components；GNU objcopy/ar/ld 后处理。allocator 模块仍按原代码检查 calloc/free、重定位及 Cargo owned receipt。该准入门、toolchain、所有算法、Cargo feature、原协议测试、20 分钟 CI 上限均未修改。

三个改动文件的仓库路径就是 patched/ 下相对路径：workflow 仅替换原 preparation/build/capture 块，并删除过时 preparation artifact glob；新 custody 与12项 metadata tests 是另外两文件。APPLY.patch 已在内存逐 hunk 应用并与三新原字完全比较。它需应用到完整固定基线 checkout；此包不是完整仓库或 compiler checkout。新 head 需要另外做增量审查。

## Custody 的范围

旧 native_source_preparation.capture 要求 selected-source selection/manifest/cold/source-kit 等证据，不能给默认路线复用或伪造。新增 helper 仅读取保存的 build/toolchain、源、B0/B1/B2/B3 和模块对象/归档/shared bytes。它核默认模式、GNU 名称、profile、完整模块集合、编译输入的官方 header 转换、receipt/ABI0/源未变/forbidden 空、大小/SHA、规范 static-link/owned-static-link。FD 平台源与原报告绑定；FD 的深层 ELF/行为仍由原 build/Cargo 门负责。没有另调用 compiler 或目标。

运行时两个 subprocess 只查询 compiler Git HEAD 与 clean status。输出必须新建、无 symlink、独立于 artifacts/源/Hepta 根。复用原 put 的 exclusive/fsync；完整 inventory 和相关源做前后比较。原二进制仍在 native/**，必须由原 workflow 全部上传；custody 中哈希不冒充二进制副本。新 report 保持 source-CLI 资格、行为转移、whole-native 资格为 false。

Python B0/驱动、GNU 后处理和 Rust transport 边界没有消失。gaussian-pairwise-native 是独立 feature，本补丁未擅自加入现有 hia-native 测试。不能借此说整个桥或 Pocket 应用已原生化。

## 实际验证与尚未发生的执行

原12项 unittest仅 synthetic 元数据，真实 exec b065f6 exit0（12/12，0.230s）；AST/YAML 与4个未改嵌入 Python 块核验 exec 5e198b exit0。原回执完整保存在 VALIDATION.json。后续 bash -n 请求在进程创建前遇执行器 HTTP502，未运行，不能记 PASS。原临时 checkout 已在环境 reset 后丢失，原字和测试回执预先保全；没有重跑。

没有实际运行新 CI、B0/B1/B2/B3、GNU build、Rust protocol、SDK、VM、native 或科学目标。20 分钟能否完成仍待 Root 后续正常 CI；本包不承诺速度。workflow 只有明确默认路线，无失败自动切换或重试。Root 审核/应用/实际执行与 Git refs 由 Root 负责。
