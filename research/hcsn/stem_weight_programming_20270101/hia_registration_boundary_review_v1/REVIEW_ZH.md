# HIA 当前库存与历史登记视图的独立静态审阅

## 固定对象与结论

审阅源码：`96111db3c71bcf8aa056797ef79927b72a317c4c`（D，tree `3ea796aa13f05c2121da6e372b82dc654ed370aa`）。
前层 C：`c8fb85a5a8c726a7c404a1c784bc16509b54fb45`；共同原始底座：`2eadb0889d28bdbdb4121770419dedff8b3efcd4`。
本文件附在组合 `47054355a2590f50ec247c13a787afa886d7c58c` 之后；审阅结论仍只指上述固定 D 源码。

未发现本层削弱已登记完整源、两个明确 owned 模块、独立 feature 或当前 native 产物准入的确定问题。
但必须准确区分：`registration_view` 的无 forecast 分支允许历史视图与 root 当前文件不同；
它不能单独证明传入字典等于当前 checkout 的库存。

本次没有导入或执行候选 Python、测试、编译器、模型、native 或应用，没有改生产源、阈值或 ref。
下述“核同”均指读取固定原文、Git blob、数据结构和字节逆像的静态比较，不是资格运行结果。

## 完整来源逆像

C 的 21 个当前原件长度、SHA256、Git blob 与 manifest 相同。
D 的 22 行当前长度/SHA256、每个 literal 的唯一出现次数、最终前像长度/SHA256 均核同。
原 12 行的 previous_identity 和原 operations 尾部保留；D 只增加 reader 行并给 Phase helper 前置一次 reader 逆像。
D manifest SHA256：`755738cfd8b02fb105c9b96f43bc16363b5ba49017891ee381fe29c173251bfe`。
历史、native、performance 三个资格转授字段均为 false。
Python current_sources 仍是原 54 条路径：C 只重绑 build.py、consumer_manifest.py、joint_module_roles.json、toolchain.json；
D 再只重绑既有 test_network_host_abi.py 项，qualification 对象没有改变。

未登记路径在逆像器中原样返回；该辅助函数不是全仓未知文件拒绝器。
完整源闭包及上层 admission 承担未知或错身份输入的拒绝，不能把辅助函数的返回值当作资格。

## 无 forecast 早退的具体边界

固定 [registration_view][revision] 第 101 行起，仅检查传入值的三个位置。
当 forecast 同时不在 modules、entry_profiles 和 roles.modules 时，直接返回，不读取 root 的两个原件。
从实际 193 项字典同时删除这三个 forecast 位置，所得两个字典与声明的历史 192 视图完全相等。
因此该 helper 按固定代码会接受这种输入，即使 root 原件仍是 193；这不是“当前库存身份检查通过”。

完整 [project_gaussian_registration][composition] 第 120 行起仍验证：
192 库存/角色的类型、唯一性、集合和顺序；frame 的完整角色 JSON、profile、allocator 及资格字段；
27 份完整来源输入；以及删去 frame 后整个 191 toolchain/roles 的精确前像。
27 项来源已按已验证的当前逆像或固定不变 Git blob 静态核同。
上述具体 192 字典删 frame 后，整份序列化前像也相同：

| 历史前像 | 字节数 | SHA256 |
| --- | ---: | --- |
| toolchain | 6485 | b7428f551ca9fe8022b9e2d7f0d3bf9e9b799ed4f0576805f133a7fa1aaa1bb7 |
| roles | 313833 | 2be37edd2723332d2d2719a0384488696e437c8117e09085b997ede4e4e1746e |

这证明该输入满足历史比较关系，不能补成“输入就是 root 当前 193 原件”的命题。

## 已追踪的实际调用路径

固定 hia 子树共 4311 个条目，其中 935 个 Python blob 全文读回并按固定树 blob 绑定后检索。
registration_view / project_gaussian_registration / project_registrations 及其模块名的显式引用集中在 9 个文件。
这是固定 hia Python 范围，不是全仓所有语言或任意动态调用者的形式化证明。

| 文件或入口 | 实际路径与用途 |
| --- | --- |
| gaussian_cfg_source_revision.py | 定义来源逆像和 registration_view；不加载产物。 |
| memory_projection_digest_composition.py | Composition.__init__ 重新读取 root 两个 JSON，再调用 project_registrations；随后仅建立历史比较视图。 |
| test_gaussian_pairwise_registration.py | 首次读实际库存；历史、变异及幂等副本只用于源控制断言。 |
| test_neuron_phase_belief_registration.py | setUpClass 首先读实际文件并投影；其他调用用于历史角色、完整前像及拒绝控制。 |
| test_memory_projection_digest_composition.py | setUpClass 构造读取实际 root 的 Composition，再取得历史 view；后续不将结果作为 native lock。 |
| test_memory_projection_digest_source.py | setUpClass 核实际来源闭包（含 toolchain/roles），登记测试再次读取实际 JSON；返回值用于历史断言。 |
| test_memory_projection_digest_abi.py | 首先执行独立 current-locked native_inputs，再记录实际来源、运行 source/composition 子进程；历史 view 不提供给 reader。 |
| test_gaussian_cfg_source_revision.py | 直接检查实际 193、历史 192 幂等和变异；不是生产 admission。 |
| test_consumer_manifest_routes.py | 导入来源控制测试类，不把历史输出交给实际 manifest 或 reader。 |

## 当前 native 与矩阵为什么仍绑定实际库存

[Memory ABI][memory-abi] 第 147 行起只允许 current-locked，且第 169–171 行先调用 native_inputs。
[reader][reader] 第 266 行起重新读取 source.parent/toolchain.json，不接收上述历史 lock 字典；
要求 build.toolchain 等于实际 lock、构建模块集合等于实际模块集合、entry_profiles 全等并绑定 lock hash。
随后检查所有模块产物、B1–B3、输入、对象、archive、receipt，且第 391 行起重新读取实际 roles。
只有这些步骤完成后才写 native_build/current_manifest_verified。
旧 192 构建不能借历史 helper 返回值替代当前 193 库存。

[validate.manifest][validate] 第 90 行起直接读取实际两个 JSON、绑定各源、比较实际 Rust link sites，
返回实际 module_count；没有调用历史变换器。
[matrix][matrix] 第 50 行起绑定实际 toolchain/roles 摘要和 manifest，
第 568 行起重新获取实际 checkout 与 validate.manifest(repo)，第 654 行起核对报告的完整输入身份。

因此，已读调用链没有将历史 192 view 转授为当前 native admission。
新增 reader 五项解析器/拒绝控制即使后续通过，也不等于完整 193 构建、owner 或性能资格。
Agentd policy blob `8e546580255eb56ab7721716958b05bdac69d231` 不在上述 22 或 54 路径集，无这两清单的交叉重绑。

[revision]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/96111db3c71bcf8aa056797ef79927b72a317c4c/hia/gaussian_cfg_source_revision.py
[composition]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/96111db3c71bcf8aa056797ef79927b72a317c4c/hia/memory_projection_digest_composition.py
[memory-abi]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/96111db3c71bcf8aa056797ef79927b72a317c4c/hia/tests/test_memory_projection_digest_abi.py
[reader]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/96111db3c71bcf8aa056797ef79927b72a317c4c/hia/tests/test_network_host_abi.py
[validate]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/96111db3c71bcf8aa056797ef79927b72a317c4c/hia/validate.py
[matrix]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/96111db3c71bcf8aa056797ef79927b72a317c4c/hia/validation_matrix.py
