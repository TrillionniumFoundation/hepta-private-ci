# MP1 成本/恢复 TSV 扩展合同

基线与范围见README_ZH.md。本扩展不修改既有MP1命令或授权边界；输入仍是同一有界TSV，最多4096B。字段中的session/version都必须对应原owner，不提供模型真实性担保。

## 查询和unknown

- MP1<TAB>COSTS<TAB>session<TAB>version：可用于Ready、pending和Sealed。先核完整session/version，再返回原response("COSTS")，末尾追加initial、acknowledged、reserved、uncertain、remaining五个十进制MAC。
- MP1<TAB>UNKNOWN<TAB>session<TAB>version：只能在AwaitRefinement或AwaitOutputs；原sealed/stale规则不变。把本次预扣从reserved标记到uncertain，phase/version/counts/remaining不变；重复同命令幂等。不代表provider已观察到unknown，调用者负责实际来源。
- 不明结果不会将费用放回remaining，不能提交第二次choose，也不能以零成本abstain结束。EOF仍失败。

## checkpoint

MP1<TAB>CHECKPOINT<TAB>session<TAB>version返回24字段：

0 MP1；1 OK；2 CHECKPOINT；3 session；
4 external-pin version；5 checkpoint_digest；6 config_digest；
7 snapshot version；8 remaining；
9..12 counts（text,audio,image,video）；
13 phase；14 pending modality；
15..18 latents（同顺序）；
19..22 outputs（同顺序）；23 certainty。

phase取ready / await_refinement / await_outputs / sealed。只有await_refinement的pending modality可为REFINE_text/audio/image/video，其他必须为“-”。只有sealed携带四个output digest，其他是四个“-”。certainty取reserved或uncertain；ready/sealed必须reserved，此时pending费用为0。

config_digest覆盖原Config全部字段（包括初始latent，而非最近latent），checkpoint_digest另覆盖config_digest、全部Snapshot、output存在性/字节及certainty。编码版本在域标签中明确，非Rust内存布局。session/version、余额及各费用使用u64大端；q_index明确为u32大端；max_refinements与各count使用u16大端；Digest32写32个原字节。phase/policy/output存在性/uncertain和模态标签各为u8。Committed的Vec长度在内存中是usize，原constructor先要求长度≤2，再显式转换为u8编码；没有写入usize::to_be_bytes，也不称usize跨架构固定宽度。模态为原内部声明次序。此为所列字段的版本化编码，不作跨语言Rust ABI或未测架构执行承诺。

## 恢复

先以原Config执行INIT建立一个全新owner；INIT本身从来不执行真实模型。随后：

MP1<TAB>RESTORE<TAB>session<TAB>pin_version<TAB>pin_digest<TAB>config_digest<TAB>snapshot_version<TAB>remaining<TAB>4counts<TAB>phase<TAB>pending_modality<TAB>4latents<TAB>4outputs<TAB>certainty

总共23字段；成功返回原response("RESTORE")。不允许覆盖已choose、已ack或已sealed的owner，避免恢复覆盖当前会话进展。恢复一个初始零动作checkpoint可重复，状态和成本不变；该情况没有可退款的执行费用。

调用host必须把pin_version/pin_digest替换成其独立可信的最新恢复记录，不能把同一不可信checkpoint所带pin当认证。该协议只负责精确匹配和结构验证，不能验证外部host的信任根或存储事务。

顺序为：新owner门→pin完整相等→Config/session/latent→counts/余额/version/unknown→ack次数与initial latent→policy→输出存在性→一次性替换内存状态。拒绝不改owner。不构造value table，不回放choose或任何kernel。

恢复pending后仍必须观察原provider操作，再提交原REFINED/EMITTED；旧版本/错模态/缺输出被原规则拒绝。成功ack只结算原注册费用，不新增真实执行认证。恢复sealed可以查询COSTS/CHECKPOINT，但不能再choose；既有递增session的新INIT规则保留。

## 费用单位

固定研究profile仍为351232总预算、3584初始化、每refine8704、全decoder330240。不会把它们替换成真实Omni的费用。ACK后同一费用从pending分类进入acknowledged，remaining保持已扣值；不进行二次扣款或退款。

账本没有隐藏的定时器、worker、网络或自动重试。真实wall、失败部分消耗和联合估值结构work需要各自来源与独立累计门，本扩展不据固定MAC推断它们。
