#[cfg(all(windows, target_env = "msvc"))]
use windows_sys::Win32::System::LibraryLoader::LOAD_LIBRARY_SEARCH_SYSTEM32;
#[cfg(all(windows, target_env = "msvc"))]
use windows_sys::Win32::System::LibraryLoader::SetDefaultDllDirectories;

fn main() {
    if std::env::args_os()
        .nth(1)
        .is_none_or(|arg| arg != codex_exec_server::CODEX_FS_HELPER_ARG1)
    {
        eprintln!("This executable is an internal filesystem helper.");
        std::process::exit(2);
    }
    #[cfg(all(windows, target_env = "msvc"))]
    {
        // The VC delay loader uses the process's default DLL search path.
        // Limit it to system libraries, never the request's working directory.
        // SAFETY: the argument is a supported search flag; no pointers are passed.
        if unsafe { SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32) } == 0 {
            eprintln!("Could not restrict the filesystem helper DLL search path.");
            std::process::exit(1);
        }
    }
    codex_exec_server::run_fs_helper_main();
}
