# Gaussian 两模块 ABI reader 修复：待执行资格合同

固定基线：`2eadb0889d28bdbdb4121770419dedff8b3efcd4`。
原 reader：`2a095f40cdce8cb67cff67915f90ab2eded7e0a3`。
候选 reader：`75a510165cb87343f6d8677a27aeb42a7df066dd`；
SHA256 `dfc3ecfe098874995be8e612416e59a60ce3cff95c41de82a5e0c7e86ba48d03`。

## 实际问题与变更范围

当前 toolchain 已显式列出 193 个模块，其中包括
`gaussian_pairwise_frame` 与 `gaussian_pairwise_forecast`。
build.py、owned_allocator_backend.py 和 Cargo owned helper 已支持这两种明确模块；
原完整构建 reader 只加 frame entry_profile、只将 frame 识别为 owned，并固定 frame 分配域。
因此真实当前构建在进入原 ABI 调用之前就会被 reader 拒绝。

候选只有 7 处精确替换，23 行新增、11 行删除：
显式两个模块名；绑定 helper 的 MODULE、完整 MODULES 二元组、PROFILE、PROFILE_FIELDS；
按已声明模块生成严格 entry_profiles；识别两种 owned 路由；
分别核 frame 的 62984 B、seed 3 / step 4 和 forecast 的 36720 B、forecast 3 分配域。
所有分配域键、类型和值继续完整比较；数值相等的 float / bool 不冒充整数。

原 schema / build_mode / B1–B3 / compiler / lock / source / object / archive / input /
named inventory / relocation / canonical receipt / joint role 全部拒绝保持。
未知 owned 模块没有 fallback，普通模块不得带 allocator profile 或 calloc/free imports。
旧 FULL_MODULE_PROFILES、local-incremental 路由、network_host wire oracle 与 Probe 未改。
静态 AST 核对：仅三个既有函数变化；其余十个既有函数/类 AST 全等。
EXACT_READER_INVERSE.json 的七处逆操作必须逐字还原原 reader，而不是声明旧资格适用于新字节。

## 唯一待执行定向门

命令（仓库根目录、完整固定 checkout）：

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m unittest discover -s hia/tests -p test_gaussian_native_reader_contracts.py -v
```

一次执行新增 5 方法，保留原始 stdout、stderr、退出码、每项名称与实际结果、Python 身份、
当前 source commit、源前后 SHA256 / Git blob、失败原件；没有成功前不改条件再报告通过。
不运行或重复旧 Gaussian / Memory / Python 来源面板、Rust、HIA 编译、原 ABI Probe 或设备。

五项覆盖：完整及两个单模块明确 entry roster；三 helper 真实字节 pin 与未知 helper module 拒绝；
两种 named ELF / owned receipt 与实际 writer 字节一致；完整分配域 / 错型 / 互换 / 未知模块拒绝；
field order、实际 object hash、完整 inventory 与 relocation 拒绝。
命名 ELF 是本新测试构造的解析器 fixture，绝不执行或称为 HIA 编译产物。
entry roster 正控制故意使用错误 lock hash，并要求越过 roster 后在该 hash 拒绝；
它证明识别与拒绝顺序，不是“完整 193 构建通过”。

## 与真实生产资格的界限

此定向门若通过，仅证明 reader 的两个明确合同与拒绝条件。
原 193 模块生产资格仍须由真实 build 的完整原始对象、回执、bootstrap、roles 和源身份来验收；
不允许合成 build.json 或改旧 fixture 迁移旧资格。
现有历史 Gaussian 27 / Memory 62 / Python 54 来源锁含本 reader；
math 代理负责以此精确新原件增加独立逆像并更新当前源描述，旧 source / ABI 身份不改。
本候选不修改其 21 源或历史测试夹具；完整聚合在上述来源协调完成前不称可用。
当前状态：source-only；新增 5 方法未执行；native 调用 0；ref 与 workflow 操作 0。
