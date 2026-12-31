# Native Body Endpoint CPU600 V4 接线审阅

当前为 SOURCE_ONLY / UNRUN。没有执行新 wrapper、其六项 fault 菜单、body proposal、native、NDU、provider 或普通 Git ref。只有现存原件的字节物化/ZIP 元数据封装、全文源比对和 AST 校验。原 V3 与 body v1/v1.1 全部保留。

## 一、精确父件

- body 完整 v1.1：Git `1344e98480de07a7b7e532bc07704265973a5720`，124112 B / `b4f3b3d3e48d1acf71aef051ebac5621e396b20ecc5c912cf7a6d17d7b4a2ec1`，26 成员。所有数学与科学源码原字嵌入，不修改八候选、54 forward/3168 ticks/608 RNE additions/54 exact laws、0 backward/0 adopt。
- normal wrapper V3：13197 B / `c95f7853a6cbdfa0eb201e6459fa2bfa59e57a0a82425f7c64c1b9c314378a3e`。完整 before 保留；其原 wait/error/poll/kill/wait/stream-close 顺序的 1047 B 区块逐字不变，SHA `b5420b5d0202a15d6302a18e89d318476f9613cdea443dfdae2297e56276cd93`。
- 已接受同一静态 ELF：1312880 B / `24552ebf6560f165369acdf05eda340c7fe446a9d39072e5dd9a5264b54dbd02`；同一构建回执 8174 B / `312cd38aea5c14a19282cc6b68bfa3cb91da173574516ed4bee20e40dc71ab66`。没有编译或修改 ELF。

## 二、必要语义变化，不能简称“只改容量”

1. head 科学入口换成已冻结 body 科学入口，显式传其 SOURCE_FREEZE SHA；公开 26 个 source/proof 元件在正常 public source 中可见，entry 142024 B，低于观察到的 262144 B 正常 Colab 门。它们不藏入 private ZIP。
2. private ZIP 改为五个逐字已观察元件：accepted AFTER、固定六输入、已接受 AFTER_CAPTURE、静态 ELF、旧 BUILD_RECEIPT。前三科学输入和 ELF 的原四 pins 不改；第五件只提供已有构建来源。ELF 明确是可执行依赖，不宣称纯媒体数据或绕过执行许可。
3. 输出空间从旧 head 菜单改为固定 body 的 120 个正常文件；允许失败时额外 `STDOUT_FAILURE.json`。仅枚举新 owned output 的这 121 个允许 basename，不递归扫描其他目录。所有合法失败 prefix 在解释 RESULT 前完成归档；缺 RESULT/FINAL 不伪造成功。
4. 原七槽从 2 MiB 扩成 4 MiB，总 28 MiB；ZIP_STORED 避免依赖压缩率证明可装下。完整科学数据总帽 26 MiB，保留原科学层 24 MiB 普通/2 MiB final 分域。每件仍不超过 normal FSIZE 4 MiB，不提高原记录的限制。
5. completion 接合新的固定 counts/54 laws、8 个唯一顺序 index、source/input 前后、FINAL 和最后实际 child stdout 的两 pin。**所有八点负或未决也可以完整通过执行门**；没有把“存在正增益”设成运行成功条件。adopt 必须 false。
6. `write` 只增加必需的 short-write 循环和首错/close 分离；write/fsync 首错保持原对象/traceback，secondary close 单列。该变化由独立 SOURCE_ONLY F5 资格覆盖，不能继承旧 V3 的实测。
7. resource helper 变为仅向下降低已有 soft/hard limits；目标仍为旧 V3 的 CPU500/505、AS8GiB、FSIZE4MiB。更紧的继承限制不会被提高。正常 CPU600 实际 profile 仍必须由 Root 新计划取得，不凭旧回执冒充当前环境。

完整 V3→V4 patch 包含上述变化及所有公开源码字面量。旧 V3 的成功只证明旧 menu/lifecycle 的已观察范围，不能替代 V4/source/faults/normal provider 的新资格。

## 三、有限数据容器准备已做什么

`PREPARE_PRIVATE.py` 的一次元数据工作只从原已接受数据按 whole pins 读四个原文件，从旧固定 ZIP 读一份 ELF，构造五成员 deterministic ZIP_STORED；没有调用这些原件中的任何代码。原输入逐件前后 metadata/hash 相等，新 ZIP 全成员整字回读。

新 private ZIP 1377556 B / `ac8fd114143a1ebcfdda6eb1b2466c7bda8b0c878143fcb45b6b8172d96009e1`，五个原正文合计 1376918 B。private Library 单独保存；公开包不包含私有模型、原始输入或 ELF 字节。PREPARATION_RECEIPT 原件和 Library 标识另有引用。

## 四、执行边界

新 source 根和 input 根由正常 owner 在当前 work 中 create-only 部署；完整 31 件 before/after hash 接合，science 自身另核 25 个 freeze/source 和 4 个科学 input 的九字段身份。leaf 与 Path 检查以 owned-staging、无敌对并发祖先替换为前件，不宣称跨目录别名/恶意 TOCTOU 完全安全。

V3 继承的 poll 只证明直接 child 状态，不推出所有后代已静默；Popen 尝试无返回 handle 时仍记录 unknown，不重派。body native capture 顺序执行且原静态二进制不创建后代。外层 deadline 与正常 provider close/release 仍由当前授权 owner 接续，不能由本机源码审阅代替。

所有 final `passed` 还必须和实际 outer exit0、完整 provider stdout/stderr、独立 OWNER_RESULT/parts/normal attestation 及正常 collect/release 相接。最后 stdout/receipt 写失败不能用早期 COMPLETE 字段接受。

## 五、同行与未执行资格

proof peer 另对 body_endpoints.py 62 行和 body_proposals.py 80 行全文窄审，未见数学/索引缺陷；指出 case 顺序和八 index 唯一要由 validate_capture/runner 保证。本 wrapper 又直接核八 index 顺序，原 validate_capture 完整保留。peer 没有执行代码或审完整 wrapper。

本包新增六个 owner 存储/接合测试方法均未执行。其 artificial completion records 仅检完成谓词，不伪造 native 科学证据；resource backend 仅在 F6 被 mock 来检“只降不升”的规则。未修改正式 deadline、limit 常量或 science 菜单来跑测试。
