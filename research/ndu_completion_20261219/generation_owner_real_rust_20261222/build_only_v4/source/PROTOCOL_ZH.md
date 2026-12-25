# Build-only v4：原内容 pin 与当前运行 metadata

## 版本和入口

源根 /home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v4/source_v1；BUILD_ROOT=/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v4。byte_inputs.ROOT仍是原v2物化根；checkout_v1、cargo_home、全部失败输出与旧targets均不改。只新增target_v4及v4/build_run_v1和transport路径。run_stage仍只接受build，无materialize路由。SOURCE_FREEZE逐一锁定全部当前平面输入和原external来源；原helper执行/进程组/EOF/cleanup合同不变。

Root在独立源审及发表后，填真实BUILD_AUTH并唯一派发新key。AUTH强制新freeze、原成功物化H0/RESULT、v2失败H1、原probe H0与完整3376B原stdout，以及v3已闭合H1的固定job/digest/完整request。所有实际H要求整数exit和五个完成/EOF旗标。模板不能派发，未完成的实际构建/八测试保持0/null。

## 两遍缓存合同

第一遍保存每个personal来源的原pin、旧物化stamp、当前完整pin/stamp与全部历史drift字段，必须原字节相同。完整1278项及10owned pairs全过后才标complete并继续任何版本/编译命令。历史stamp不被当前值覆盖。

第二遍必须消费同一个完整first-pass状态与完全相同的1278名称集合。保留原个人canonical/regular/read-stable/link规则，核原bytes/SHA并与first-pass stamp严格相等；不能接受只等尺寸，不能在second pass重设基线。first pass部分失败后，收尾状态明确记录cache_first_pass_must_be_complete拒绝，原首错仍由build保留。第三次调用仍拒绝。

所有观察先登记read_attempted；read_file返回的pin/stamp在业务比较前保存。失败比较不再丢实际返回值。read_file内部失败没有正常返回值时保留null和已发生的全局IO，绝不伪造完整pin。最多两个各1278行的表；全部drift名称保留，不能只放行allocator一个文件或隐藏别的变化。

owned_cache.pairs及其原十组canonical/uid1000/gid1000/0600/二名同inode/nlink2/两份全文SHA/首末stamp逻辑逐字不变；其它owned副本仍single=True。唯一LICENSE ../LICENSE、原固定commit两条ls-tree、完整target pin与自然metadata、CargoDisk fd无跟随及全部采样/末门逐字不变。两遍快照不是互斥锁；实际编译输入仍是固定owned副本。

## 失败谱系和不增加读取轮次

原v2失败RESULT完整读取槽一换一为v3失败RESULT，旧external表也只替换这一项。v3实际first_error/final_error、五个not_run、两个21/20/10 partial cache记录、10453树及来源首末相等必须相接。其lineage中的v2失败H、原pin、阶段、完整compile receipt和原probe，与本次AUTH及原receipt全文逐字段相等。

本轮读v3全文，不重读v2失败RESULT；Root此前独立收齐并发表二者，两个原件不改。原925B compile receipt、成功物化AUTH/RESULT、原probe字符串与LICENSE来源继续原读。v3完整旧费用进入新lineage.cache_failure_work，单列于本次IO，不能减去或归零。

三处RESULT替换增加85218 B、read_block调用数不变。个人源/owned副本仍只有原两遍，没有第三轮采样、复制或新材料化。源码/文档大小变化继续在原预算内实际登记，不以这85218 B冒称整包所有字节变化。

## 保持的真实构建与资源门

原10453件checkout、真实crate/lib.rs、Cargo/BUILD/lock、rustc/cargo1.96.0完整profile、CC/AR/linker、空Git config与ancestor Cargo config门保持。CARGO_HOME为旧owned路径；CARGO_NET_OFFLINE、GIT_NO_LAZY_FETCH及无回退不变。原cargo test --locked --offline --no-run命令与同过滤器八名字/唯一8 passed终态逐字相同，不用Python资格代替Rust运行。

原H600秒、主体540、最终580、4GiB/CPU200、整execution_assets_v1含全部旧target和新target的2GiB采样/末门保持。bootstrap64calls/4MiB；payload read8GiB/200000calls、write1GiB、metadata32MiB、source tree128MiB/12000件均不提高。新增两个有界观察表使用原RESULT序列化、fsync、完整读回和原大小/写帽，无新文件runner。

PRE_RESULT/RESULT、首错/cleanup、失败not_run、stdout flush后的最后deadline与FINALIZATION_FAILED非零均原样。编译和测试过程中任一门失败不重试，不删除旧输出、cache、target或个人源，不安装/联网。新的H0仍要Root实际收齐；本source不预填成功。

## 静态审阅预期（未运行新资格）

| 情形 | 新合同结果 |
|---|---|
| 原字节相同、历史stamp不同、本run首末同 | 登记全部drift，允许这一缓存条件 |
| 原字节不同，即使stamp未变 | 拒绝，比较前保留实读pin |
| 原字节相同、本run第二次stamp不同 | 拒绝，保存前后stamp |
| 首遍第n项失败后进入final检查 | 拒绝未完首遍，不重设/补齐基线 |
| owned副本/十组pack/LICENSE任一原门失败 | 保持原拒绝 |
| 全缓存通过但编译/测试/末门失败 | 保留实际失败，不称八测试通过 |

REVISION_04.patch只重建五个父Python；SOURCE_DIFF_AND_REUSE列全部不变字节和必要selfpath更换。没有新增通用审计框架、测试套件或自动dispatch。
