# F53-01 独立静态复核

审阅者：/root/promise_finalize_v3；作者为独立同伴 /root/torch_finalize_v3。固定作者包 `d37bbab213d098141c56194532d776434bc101bb`、固定原树9b849/87bc。**有限范围未发现新增阻断，两个候选无需因本peer改动。** 这不是项目运行、漏洞复现或全仓新增覆盖。

## 实际读完的范围

完整读生产后像321行（Git `c490f0b921fcafb92d0072f7c396b75ab998fff4`）、测试后像477行（`04d5b4fc44b01a28af545ec420406e07ac5b39d9`），完整333行两目标差分（`c885f93b84fba2cb3f88eb998deb1f72d97e38bd`）及作者78行说明。另完整读service-main89行、runtime facade34行、runtime-host807行、runtime-contract257行、runtime-boundary52行、journal418行、package8行。

共23个完整可见段、2874行，无截断段。两原件正常全文fetch；原正文与后像的关系通过完整正反差分重建核对，未把“下载过”冒充另一遍语义阅读。新增全仓coverage为0。

## 构造链与最小改动

service-main55–80行实际构造AgentdBrowserChannel、**ParentFinalUseAuthority**、SubprocessBrowserDriver、FileBrowserOperationJournal和BrowserProfileHost，再把host传给BrowserAgentdService。runtime.js6–34行是继承类facade，不返回plain object。旧service的一般requireRecord要求Object.prototype，故不能接受这个实例；这仍是源推论，本peer未执行旧失败。

唯一生产hunk将本地host准入改为非null、非数组object。原七个方法检查全部保留，channel和authority的instanceof约束保留。没有把通用wire requireRecord改宽。调用仍为this.#host.method(...)，接收者没有脱离，继承方法和私有字段可按正常JS语义工作。runtime-contract18–23行自身的本地port检查本就接受class object，host对driver/authority/journal的既有接口合同与此一致。

仅这一个4增/1删hunk即可修复已知构造接线；无新依赖、公开API、profile、权限或数值模型语义变化。

## 两个正常生命周期回归

第一例用实际facade、真实channel/authority/MemoryBrowserOperationJournal，driver是受控异步fixture。顺序open→observe→close的完整返回值匹配host原freezeResult合同，包括三个authority=false字段；driver调用序列为start/observe/stop。它确实覆盖原fakeHost字面量漏掉的class实例准入，不只核一个typeof表达式。

第二例配置普通合法profile/grant/action：固定clock1000，profile expiry10000、effect expiry9500、deadline9000；pageGeneration先由observe推进。它读取同requestId的真实authority challenge，用对应requestDigest和epoch完成既有FinalUse，再核dispatch_boundary先于最终response。host在dispatch内先向journal保存intent，fixture返回terminalObserved=false后保留indeterminate和同semanticDigest。

原close在journal或内存任一未终态效果存在时拒绝；测试核stop未发生。随后reconcile只观察同一已派发身份、返回succeeded/terminalObserved并写同journal，最后close成功。契合runtime-host259–450、534–575和journal73–106、177–204的实际调用，不将“发出请求”当成已完成，也没有删除UNKNOWN边界。

旧三个测试没有删除或修改正文。完整patch的测试两hunk只有303行新增、0行删除。实际package gate仍是node --test；本peer不新增gate计划、筛选、超时、重试或运行请求。

## cleanup与有限保证

两个新例子的try包含真实host和service构造；finally始终结束两条PassThrough管道，已取得running时等待service.run。构造失败也会走管道结束，正常成功不会留下仍等待nextFrame的service loop。runtime-boundary的driver/authority计时器在finally清除；原budget保留。

这只证明本地fixture资源与正常流程的静态接线。没有真实Servo、Bubblewrap、网络、SubprocessBrowserDriver进程、FileBrowserOperationJournal崩溃持久性运行；不能外推为生产service-main所有退出都清理完毕，不能外推authority迟到或其它F53-02/F53-03已闭合。若早期断言失败，finally等待本身仍可能报告原run失败；没有把该结构描述成所有异步情况的强制终止保证。

## 独立元数据和实际运行分离

本peer独立做767项纯文本/JSON/普通完整性检查：15个正常Git取回对象、23段完整范围、两目标原新身份、完整正反patch、唯一生产替换、原3→5测试及原package test。仅执行自己的metadata JS，未import/解析项目、未执行Node/Rust/browser、0 H、0 refs。具体source/result另附，可独立重建，不复用作者39项检查作为自己的结果。

ROOT在本审阅期间另告知原实际fmt/npm test均exit0，完整npm90/90 pass、0skip/0fail/0cancel，新增real-host为ok6/7，两个后像未变。该事实是ROOT拥有的运行证据，本peer未重新取原完整日志或重新执行；记录为父线程观察，不能以767项metadata替代90项测试。

旧F53跟进的ParentAuthorityFenceAdapter命名不适用于这里；作者已另文纠正为实际ParentFinalUseAuthority，旧审计件保持原字。当前main身份和正式源码覆盖均不因本peer自动变化。
