# HIA 编译依赖闭包修复合同

状态：源码候选；本修复的编译和测试尚未执行。

## 固定来源

开发基线：9458e9bf3a690feed7631fd8a286ea1b18c9e907。
原失败运行：53253314844，attempt 1。
原失败 head：d7fdbfecb8c5cab85e46136fc4cfe6f10e56aaac。
原实际受测 merge：a89215ffec92fbb25bd490e9253295ade442d342。
其 main 父版本：144a6be6ab67a2ec2c4ad76c35b22011097879a3。
两 job：164915379428（default）和 164915379639（native）。

两 job 在 step 19 的 test_current_v7_build_script_keeps_its_actual_new_include 发生
25 tests / 1 error。provenance.products 最终在 wanted <= dependencies 拒绝。
step 23 随后拒绝 skipped 的 sandbox/owners 结果，未执行后面的消费者门。
原 decoded job logs 完整保留；这是 GitHub 日志工具返回的文本，不称作 run ZIP。

## 不变量与修复

target_provenance.py 保持 blob b91f13e275c120e6731acce997d251f32f06f8ba。
不改 Lease 的源、编译器、模式、配置、锁、原产品以及冷恢复检查。
不改 dep-info 的来源闭包条件，不信任 dep-info 自己声明哪些源可省略。
不改 Clippy 两份额外配置的专门准入，不改任何 workflow 或测试门。

生产只调整 codex-rs/utils/hia-native/build.rs：
gaussian_owned 模块始终编译；feature 通过 cfg! 常量只控制 main 是否调用链接函数。
默认和启用 feature 时，同一个字面 include 闭包都参与编译。
这是当前 HIA helper 的固定编译合同，不是通用 Rust 条件语法解释器。
未来新增条件 include 不自动获准忽略，现有严格闭包检查继续拒绝不一致。

原 link_owned_native 函数及 cargo_owned_object 全文不变。
两个 helper 只有函数、字面常量、标准库以及父模块引用；无 env!、include_bytes!、
include_str!、静态初始化 I/O 或外部 crate 导入。
编译模块本身不读取环境、不验证归档、不暂存或链接对象。
feature 关闭时 cfg! 为 false；开启时仍执行原 Cargo feature、目标、回执与归档校验。
调用前不生成新设备权限。

仓库固定工具链为 Rust 1.96.0；不改其声明。候选仅使用已有稳定 cfg! 控制流，
把现有 helper 的标准库调用也纳入 default 编译；不声称支持更旧的默认工具链。
编译依赖量增加是有意保守选择，不能当成免费性能优化。

## 首次验证计划

原 25 个测试方法逐字保留，新增 1 个真实双配置集成测试，总 26 个方法：
1. 用实际 rustc 分别以无 feature 和显式 gaussian-pairwise-frame 编译当前 build.rs。
2. 两份实际 dep-info 均须被原 products 检查接受，且完整输入身份相等。
3. 两种配置分别删除 cargo_owned_build 或 cargo_owned_object 依赖记录，均须拒绝；
   每次先确认真实记录存在，之后恢复原件，不生成“预期” dep-info 代替编译结果。
4. default 执行时移除所有 Cargo feature 环境变量，须成功且无链接输出。
5. active 执行在相同缺失环境下，须到达原 Cargo feature 校验并拒绝。
   此项不是具备有效回执的完整 native 链接资格。
6. 恢复真实 dep-info 后完成原 Lease，再通过原 replay 冷读取两份产品身份。

与原套件一致，Lease 的编译器身份行是明确夹具；两个 build-script 二进制由真实
rustc 产生。此测试验证来源协议和链接选择，不冒称完整生产编译器或 native owner 资格。
首次正式门由根代理在独立完整源码树上启动；本作者不预先运行此候选。
失败不删、不改权重、不修改检查阈值；后续完整 required CI 保持原规则。
