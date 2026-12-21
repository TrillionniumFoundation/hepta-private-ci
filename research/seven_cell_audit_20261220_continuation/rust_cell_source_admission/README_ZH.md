# A3：真实当前工件来源 → A2 scalar credit

本目录是独立的 source-admission 研究 crate，复用相邻已验证 A2 实现；不修改其八个 Rust 文件，也不替代产品训练 journal。关闭的范围是有界 head 来源关联接线：实际产品 owner 已接纳的当前 bundle、从持久化文件读取的 payload、当前 registry 和真实 CellHeadV1 必须对应，才会创建 A2 端口。

## 实际路径

受控生成 DatasetIndependent 工件 → LearningArtifactOwnerService.publish → load_pinned_candidate 文件回读 → CellParameterBundleOwnerV1.append → 同一 owner 的 current_registry_view 与 revalidate_current_registry_view → RevalidatingCandidate.with_current_result → 严格 HEPTACH1 解码 → ScalarCreditUpdatePortV1 → 原产品 temporal-credit 算术与 head 构造。

三个 CAS 工件均由真实 owner 发布。base 是受控 identity encoder 标识字节，adapter 是受控 noop 标识字节，head 是真实 canonical CellHeadV1 的 A1 编码。它们不是用户实际轨迹、已经训练的神经网络或部署身份。固定测试签名密钥只服务于正常功能验证；签名与 registry 校验使用原产品和已锁定库。

## 精确来源与验证

产品固定为 83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a。四份产品 crate 共 285 个 .rs/Cargo.toml 输入：原 A2 三库 233 个，加 hepta-learning-artifacts 的 52 个。每份先核 Git blob，再记 SHA-256。A2 八 Rust 源从保留的 83250 兼容 runner 原样复制；其原有 17 项证据仍在 A2 目录，本轮没有重跑或改写它们。

| 轮次 | 实际结果 | ROG job |
|---|---|---|
| round1 | offline 缓存缺 ed25519-dalek 2.2.0，编译前退出 101 | 1a296529b4f-d253-1a1e |
| locked fetch | 按 Cargo.lock 正常取回缺少依赖；无权限、TLS 或全局配置变更 | 1a29653727e-d253-1a32 |
| round2 | 新 A3 三项定向测试 3/3；源码前后无变化 | 1a29653d3e8-d253-1a42 |

command 是 just test；recipe 使用 offline、locked 和单线程，包限定为 codex-hepta-source-admission-research --lib。未执行整个产品 workspace、依赖自己的 test suites、HIA native features 或真实用户训练。旧 A2 Cargo.toml 的 lints 继承警告保留，未修改原文件来消除警告。

成功轮完整编译/测试 wall 为 10.286691878 秒，child CPU 为 17.246307 秒，child peak RSS 为 450512 KiB；这不是单次端口成本或收益比较。Cargo.lock SHA-256 为 c4e30fccea86e29afb025ca9e0ceac74f4e5de2a2d6876a48d34fd6a83400863。

最后执行 just fmt；之后未重跑测试。FORMAT_RESULT.json 保留前后源码 pin，最终文件对应 after_sha256。SOURCE_MANIFEST.json.gz 是原实际测试输入清单，不能把格式化后的文件伪称逐字相同的测试输入。

## 三项验收

1. 实际发布、回读、append、CURRENT 使用及 A2 数值路径：同一 payload 的 pin 与 semantic head digest 分别核对；同一端口重试只保留一次 credit 调用；权重 1→1.25，实际 head 前向 1→1.125，其他 readouts 和源 bundle/registry 不变。真实 artifact owner 关闭再重开后，原 ACK 和来源可回读；新 A2 端口仍没有 attempt，明确不是数值 attempt 恢复。
2. 其他 scope、实际已接纳但克隆组件代际不合的 successor bundle，以及由真实 CAS 接纳的普通非 head 字节均在消费前拒绝。该 scalar profile 要求 bundle/head/manifest 同代；不泛化支持所有 cloned bundle 或 rollback 情况。
3. CURRENT 正常过期时不消费；原 RevalidatingCandidate 按既有 API 关闭，后续旧时间视图不能使同一缓存恢复。

## 可复现装配

Cargo.toml 按隔离 workspace 布局引用 ../candidate 和四份原产品 crate，不能直接当成整个产品 workspace 的部署补丁。assemble.py 从固定 Git blob 或已校验 workspace 构建新目录，不覆盖已有路径：

```bash
python assemble.py --product-repo /path/to/hepta-private-ci \
  --candidate /path/to/rust_cell_head_candidate --output /tmp/hepta-source-admission
cd /tmp/hepta-source-admission
just fetch
just test
just fmt
```

已存在对应精确源码 workspace 时，可用 --source-workspace 替代 --product-repo/--candidate。装配只复制与核对文件；调用方实际执行命令才产生新测试证据。原完整日志、失败日志、依赖获取日志及最终格式记录均保留。

## 仍开放

shared-base/encoder 的真实语义工件对应、训练 rows/CellPartitionOwner frontier 接纳、跨 owner 或跨进程原子性、A2 durable attempt、CellParameterBundleOwner 持久化恢复、学习候选发布、独立 EVAL、selection/adopt、新 run 消费和任务收益仍开放。artifact owner 恢复不能替代这些条件；详见 CONTRACT_ZH.md。
