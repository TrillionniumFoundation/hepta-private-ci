-- Retain the native cursor SQL and checksum unchanged at v27. A fresh/current
-- history runs that SQL with its original metadata value of 20; a relocated
-- cursor history runs the missing canonical v20..26 migrations and reaches 26.
DROP TRIGGER automation_meta_no_update;
UPDATE automation_meta SET schema_version = 28 WHERE singleton = 1 AND schema_version IN (20, 26);
CREATE TRIGGER automation_meta_no_update BEFORE UPDATE ON automation_meta
BEGIN SELECT RAISE(ABORT, 'automation owner metadata is immutable'); END;
