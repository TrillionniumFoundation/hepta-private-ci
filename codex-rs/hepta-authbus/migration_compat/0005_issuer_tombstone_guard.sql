-- Keep the complete issuer epoch history required for monotonic rotation and
-- revocation. Add the guard without changing any applied migration.
CREATE TRIGGER authbus_issuer_delete_forbidden
BEFORE DELETE ON authbus_issuer_registry
BEGIN
    SELECT RAISE(ABORT, 'AuthBus issuer tombstones cannot be deleted');
END;
