//! Explicit listener custody into the current App Server main loop.

use crate::AppServerLaunchOptions;
use crate::AppServerTransport;
use crate::InheritedControlSocket;

/// Preserve the embedding's original listener and pathname custody through the
/// existing runtime. Configuration, thread storage, required features,
/// authentication, drain and RPC handling all use the ordinary implementation.
/// This entry does not prepare, rebind, chmod or remove the inherited path.
pub async fn run_main_with_inherited_unix_listener(
    options: AppServerLaunchOptions,
    listener: InheritedControlSocket,
) -> std::io::Result<()> {
    let transport = AppServerTransport::UnixSocket {
        socket_path: listener.socket_path().clone(),
    };
    crate::run_main_with_transport_options_inner(options, transport, Some(listener)).await
}
