fn main() {
    if std::env::args_os()
        .nth(1)
        .is_none_or(|arg| arg != codex_exec_server::CODEX_FS_HELPER_ARG1)
    {
        eprintln!("This executable is an internal filesystem helper.");
        std::process::exit(2);
    }
    codex_exec_server::run_fs_helper_main();
}
