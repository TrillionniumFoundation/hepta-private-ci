# B53 普通功能后继设计（静态，未应用）

本文件只给源码级最小方向与正常生命周期回归需求。没有运行浏览器、网络、故障复现、项目测试或H，没有改原权限/sandbox/FinalUse/lease/阈值。所有原源仍固定9b849；候选postimage尚未创建。ROOT仍是唯一实际工作树、测试与refs执行者。

## F53-01：真实BrowserProfileHost无法通过service构造

完整源链：agentd-service-main.js71–80构造BrowserProfileHost再传BrowserAgentdService；runtime.js1–34是继承class facade；runtime-host.js22–74是普通class构造，无return object。agentd-service.js17–26的requireRecord要求Object.getPrototypeOf(value)===Object.prototype，231–244把host交同一个helper。现有agentd-service.test.js19–60仅plain object fakeHost，因此测试形态避开了真实装配。

最小生产变更：保持wire/payload plain JSON准入原样；单独增加structural host-port验证，要求非null非array对象和原七个方法。不要把所有requireRecord一并改宽；authority仍必须是原ParentAuthorityFenceAdapter实例，不改变请求封闭字段、帧完整性、FinalUse准入或输出状态。

正常回归：用既有MemoryBrowserOperationJournal、受控合法driver、真实BrowserProfileHost，以及成对PassThrough channel/ParentAuthorityFenceAdapter构造实际service。验证构造与正常open/observe/close请求可走通；未决dispatch仍需reconcile后关闭。无需real Servo、网络或新增公共测试API。原fakeHost协议测试全部保留；package原node:test命令需在实施前按真实package.json/工作流核定，本批不猜已运行。

## F53-02：stop错误后的cleanup责任没有共同状态

worker-driver.js503–522在stop finally无条件close/kill(SIGTERM)/null/cleanup；runtime-host.js534–575只有stopped=true才删profile。普通stop Err/取消后可形成host持有profile、driver无client的状态。再次close仍需要原session，而#requireSession已不满足；SIGTERM没有exit确认，fakeLauncher.kill只return true。

最小方向：driver保留原child/session incarnation的stopping owner；stop请求与实际退出/清理观察分开。只有确实观察原child退出且本地资源清理完成，才形成可供host承认的stopped结果。Err/timeout保留可查询的同身份记录及失败原因，不能随意null owner、重新start或把未知browser effect清空。host继续先检查journal和内存是否存在未决动作。

正常回归可使用受控child EventEmitter：正常ack和exit、等待结束时正常取消后同owner完成观察、显式Err只清一次、重复close幂等且不会重新执行动作。以合法同步门观察责任转移；不启动真正worker或构造攻击。若OS teardown后不可再观察，则记录unknown并给owner恢复接口，不能伪造成功。

## F53-03：UI/native shell的in-flight登记晚于异步调用

RuntimeClient #submit236–277在await request后才set pending。NativeShellRuntime172–233在permission/invoke后才set operations。普通同ID同时等待时，两调用都可以先看到prior缺席；传输/平台返回Err时也尚无该次本地责任。这里只确认client层的调用与显示缺口，backend仍可能具有durable K去重，不能推导外部重复效果。

最小方向：对session incarnation+operation+冻结语义在进入异步端口前建立唯一local owner，后续同identity共享promise；不同语义拒绝。端口必须区分明确尚未dispatch的拒绝和可能已经交付但未观察到应答。后者保持unknown且通过backend-owned只读reconcile收敛，不自动重发、不把timeout标failed。scope仅限client本地状态；不得修改permission/授权policy。

NativeShellRuntime当前没有unknown后终态观察入口，重复请求只返回旧receipt。后继应先定义哪个可信backend观察可以更新这个owner，再写API；不能仅为了让测试“闭合”删除unknown记录。正常受控Promise回归覆盖同ID共享一次端口调用、普通成功ack、await期间取消的责任、unknown后真实观察更新；不做网络或恶意输入流程。

## 有限未决 P53-02

runtime-host #withVerifiedUse735–793的phase-one timer是不可abort的Promise竞速。对晚完成authority的关闭状态和责任保留，现有runtime.test.js虽然fixture有delay参数，但没有该正常生命周期回归。本批仅留作防御性契约复核；不建立绕过/利用流程，不放宽FinalUse，也不归因任何历史故障。若后继修复，先明确timed-out入口对晚到合法完成的责任与禁止新副作用的边界。

## 与已排优先级的F52分开

按ROOT指令，本批冻结后优先在独立目录准备 `qualification/hnmf-reference/src/lib.rs` 两个reference功能修复：
- F52-01：checked generation successor；所有可失败检查在任何状态变化前，max generation返回既有typed error。
- F52-02：最终clamp后保存effective_delta=new−old；保留apply一致性检查、eligibility和原未饱和行为。

这两项不修改B53生产JS、不修改ROOT正在编译的27路径工作树；完整pre/postimages、普通回归和原gate合同另包交付。
