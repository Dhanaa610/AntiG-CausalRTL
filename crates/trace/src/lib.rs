//! CausalRTL Trace Engine (Phase 1 scaffold; full VCD/FST engine in Phase 4).

use thiserror::Error;

#[derive(Debug, Error)]
pub enum TraceError {
    #[error("I/O error: {0}")]
    Io(#[from] std::io::Error),
    #[error("Unsupported trace format: {0}")]
    Unsupported(String),
}

/// Placeholder version helper for Phase 1 smoke tests.
pub fn engine_version() -> &'static str {
    env!("CARGO_PKG_VERSION")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn version_is_non_empty() {
        assert!(!engine_version().is_empty());
    }
}
