"""Single-coordinator SQLite schema. Application owns the only write API."""
DDL = """
CREATE TABLE configuration (id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
CREATE TABLE revisions (
 revision INTEGER PRIMARY KEY, digest TEXT NOT NULL UNIQUE, body TEXT NOT NULL,
 UNIQUE(revision,digest));
CREATE TABLE current_head (
 id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, digest TEXT NOT NULL,
 FOREIGN KEY(revision,digest) REFERENCES revisions(revision,digest));
CREATE TABLE budget_state (
 id INTEGER PRIMARY KEY CHECK(id=1), reservation_revision INTEGER NOT NULL,
 reserved_risk TEXT NOT NULL, allocated_eta TEXT NOT NULL);
CREATE TABLE payloads (digest TEXT PRIMARY KEY, body BLOB NOT NULL);
CREATE TABLE operations (
 operation_id TEXT PRIMARY KEY, plan_sha256 TEXT NOT NULL, plan TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('PENDING','COMMITTED','REJECTED','ABORTED')),
 reservation_revision INTEGER UNIQUE,
 reserved_risk TEXT NOT NULL, allocated_eta TEXT NOT NULL,
 registration TEXT NOT NULL, finish_sha256 TEXT, evidence TEXT, receipt TEXT,
 CHECK((state='PENDING' AND receipt IS NULL) OR
       (state<>'PENDING' AND receipt IS NOT NULL)));
CREATE TRIGGER configuration_no_update BEFORE UPDATE ON configuration
 BEGIN SELECT RAISE(ABORT,'immutable configuration'); END;
CREATE TRIGGER configuration_no_delete BEFORE DELETE ON configuration
 BEGIN SELECT RAISE(ABORT,'immutable configuration'); END;
CREATE TRIGGER revision_no_update BEFORE UPDATE ON revisions
 BEGIN SELECT RAISE(ABORT,'immutable revision'); END;
CREATE TRIGGER revision_no_delete BEFORE DELETE ON revisions
 BEGIN SELECT RAISE(ABORT,'immutable revision'); END;
CREATE TRIGGER payload_no_update BEFORE UPDATE ON payloads
 BEGIN SELECT RAISE(ABORT,'immutable payload'); END;
CREATE TRIGGER payload_no_delete BEFORE DELETE ON payloads
 BEGIN SELECT RAISE(ABORT,'immutable payload'); END;
CREATE TRIGGER head_monotone BEFORE UPDATE ON current_head
 WHEN NEW.revision<>OLD.revision+1
 BEGIN SELECT RAISE(ABORT,'nonconsecutive bank revision'); END;
CREATE TRIGGER head_no_delete BEFORE DELETE ON current_head
 BEGIN SELECT RAISE(ABORT,'head deletion'); END;
CREATE TRIGGER budget_monotone BEFORE UPDATE ON budget_state
 WHEN NEW.reservation_revision<>OLD.reservation_revision+1
 BEGIN SELECT RAISE(ABORT,'nonconsecutive reservation revision'); END;
CREATE TRIGGER budget_no_delete BEFORE DELETE ON budget_state
 BEGIN SELECT RAISE(ABORT,'budget deletion'); END;
CREATE TRIGGER plan_immutable BEFORE UPDATE ON operations
 WHEN NEW.operation_id<>OLD.operation_id OR NEW.plan_sha256<>OLD.plan_sha256
 OR NEW.plan<>OLD.plan OR NEW.registration<>OLD.registration
 OR NEW.reservation_revision IS NOT OLD.reservation_revision
 OR NEW.reserved_risk<>OLD.reserved_risk OR NEW.allocated_eta<>OLD.allocated_eta
 BEGIN SELECT RAISE(ABORT,'immutable plan/reservation'); END;
CREATE TRIGGER terminal_immutable BEFORE UPDATE ON operations
 WHEN OLD.state<>'PENDING'
 BEGIN SELECT RAISE(ABORT,'immutable terminal operation'); END;
CREATE TRIGGER operation_no_delete BEFORE DELETE ON operations
 BEGIN SELECT RAISE(ABORT,'operation deletion'); END;
"""
