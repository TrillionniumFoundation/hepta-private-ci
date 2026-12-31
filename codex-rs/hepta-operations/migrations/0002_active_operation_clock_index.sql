-- Preserve the existing clock-frontier query and exclude settled history.
CREATE INDEX operation_ledger_active_clock ON operation_ledger (updated_at_ms)
    WHERE terminal_at_ms IS NULL;
