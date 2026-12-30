use super::ContextCompilerRuntimeHostV2;
use super::PromptRuntimeHost;
use super::PromptRuntimeMode;

#[test]
fn runtime_modes_are_mutually_exclusive() {
    let host = ContextCompilerRuntimeHostV2::new(
        "context.compiler.runtime.v2",
        |_request| Box::pin(std::future::ready(Ok(None))),
        |_request| Box::pin(std::future::ready(Ok(()))),
        |_record| Box::pin(std::future::ready(Ok(()))),
        |_record| Box::pin(std::future::ready(Ok(()))),
    )
    .unwrap_or_else(|error| panic!("host: {error}"));
    let wrapper = PromptRuntimeHost::new_context_compiler_v2(host);
    assert_eq!(wrapper.mode(), PromptRuntimeMode::ContextCompilerV2);
}
