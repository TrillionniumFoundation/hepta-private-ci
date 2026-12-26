// Compile the actual product host's bounded stream tests under an ordinary
// integration target. The product binary keeps its existing test=false setting;
// including it here does not start its main function or a browser process.
#[allow(dead_code)]
#[path = "../src/bin/hepta-agentd-browser.rs"]
mod product_host;
