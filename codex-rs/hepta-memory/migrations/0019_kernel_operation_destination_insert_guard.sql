-- Terminal proof identity is create-only across the full current owner scope.
-- Legitimate replay observes the existing proof inside the owner transaction.
-- The before-insert guard preserves that identity independently of delete hooks.
CREATE TRIGGER cognitive_operation_destination_terminal_no_reinsert
BEFORE INSERT ON cognitive_operation_destination_terminal
WHEN EXISTS (
    SELECT 1 FROM cognitive_operation_destination_terminal
    WHERE destination_id = NEW.destination_id
      AND operation_scope_sha256 = NEW.operation_scope_sha256
      AND operation_id = NEW.operation_id
) BEGIN
    SELECT RAISE(ABORT, 'operation destination terminal proof is immutable');
END;
