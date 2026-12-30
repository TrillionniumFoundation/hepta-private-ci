import {
  createHash,
  createPublicKey,
  verify as verifySignature,
} from "node:crypto";
import { constants } from "node:fs";
import { lstat, open, realpath } from "node:fs/promises";
import { isAbsolute, join, resolve } from "node:path";

const STABLE_ID = /^[A-Za-z0-9._:-]{1,128}$/;
const DIGEST = /^[0-9a-f]{64}$/;
const SIGNATURE = /^[0-9a-f]{128}$/;
const MAX_RECEIPT_BYTES = 65_536;
const ED25519_SPKI_PREFIX = Buffer.from("302a300506032b6570032100", "hex");
const SIGNING_DOMAIN = Buffer.from(
  "hepta.browser.persisted-effect-observation.v2\0",
  "utf8",
);

function stableId(value, name) {
  if (typeof value !== "string" || !STABLE_ID.test(value)) {
    throw new TypeError(`${name} must be a bounded stable identifier`);
  }
  return value;
}

function digest(value, name) {
  if (typeof value !== "string" || !DIGEST.test(value) || /^0+$/.test(value)) {
    throw new TypeError(`${name} must be a non-zero lowercase SHA-256 digest`);
  }
  return value;
}

function positiveInteger(value, name) {
  if (!Number.isSafeInteger(value) || value < 1) {
    throw new TypeError(`${name} must be a positive safe integer`);
  }
  return value;
}

function nonNegativeInteger(value, name) {
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new TypeError(`${name} must be a non-negative safe integer`);
  }
  return value;
}

function exactKeys(value, keys, name) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    throw new TypeError(`${name} must be an object`);
  }
  const actual = Object.keys(value).sort();
  const expected = [...keys].sort();
  if (
    actual.length !== expected.length ||
    actual.some((key, index) => key !== expected[index])
  ) {
    throw new TypeError(`${name} contains missing or unknown fields`);
  }
}

function unsignedReceipt(receipt) {
  return {
    schema: receipt.schema,
    version: receipt.version,
    observerId: receipt.observerId,
    observerGeneration: receipt.observerGeneration,
    observedAtUnixMs: receipt.observedAtUnixMs,
    frontierDigest: receipt.frontierDigest,
    profileId: receipt.profileId,
    profileGeneration: receipt.profileGeneration,
    operationId: receipt.operationId,
    requestDigest: receipt.requestDigest,
    semanticDigest: receipt.semanticDigest,
    terminalObserved: receipt.terminalObserved,
    status: receipt.status,
    outcomeDigest: receipt.outcomeDigest,
  };
}

export function persistedEffectObservationSigningBytes(receipt) {
  return Buffer.concat([
    SIGNING_DOMAIN,
    Buffer.from(JSON.stringify(unsignedReceipt(receipt)), "utf8"),
  ]);
}

function rawEd25519PublicKey(value) {
  if (typeof value !== "string" || !DIGEST.test(value) || /^0+$/.test(value)) {
    throw new TypeError(
      "persisted reconciler verifyingKeyHex must be 32-byte lowercase hex",
    );
  }
  return createPublicKey({
    key: Buffer.concat([ED25519_SPKI_PREFIX, Buffer.from(value, "hex")]),
    format: "der",
    type: "spki",
  });
}

function checkAbort(signal) {
  signal?.throwIfAborted();
}

function sameIdentity(left, right) {
  return left.dev === right.dev && left.ino === right.ino;
}

function privateMetadata(metadata, kind) {
  const expectedKind = kind === "directory"
    ? metadata.isDirectory()
    : metadata.isFile();
  if (!expectedKind || metadata.isSymbolicLink()) {
    throw new TypeError("persisted reconciler path has the wrong file type");
  }
  if (process.platform !== "win32") {
    if ((metadata.mode & 0o077n) !== 0n) {
      throw new TypeError("persisted reconciler path permissions are too broad");
    }
    if (typeof process.getuid === "function" &&
        metadata.uid !== BigInt(process.getuid())) {
      throw new TypeError("persisted reconciler path has a different owner");
    }
  }
  if (kind === "file" && metadata.nlink !== 1n) {
    throw new TypeError("persisted reconciliation receipt must have one link");
  }
}

function sameFileVersion(left, right) {
  return sameIdentity(left, right) &&
    ["mode", "uid", "gid", "nlink", "size", "mtimeNs", "ctimeNs"]
      .every((field) => left[field] === right[field]);
}

async function readReceipt(root, path, signal) {
  checkAbort(signal);
  const directoryBefore = await lstat(root, { bigint: true });
  privateMetadata(directoryBefore, "directory");
  if ((await realpath(root)) !== root) {
    throw new TypeError("persisted reconciler root contains a symlink");
  }
  const noFollow = constants.O_NOFOLLOW ?? 0;
  const directory = await open(
    root,
    constants.O_RDONLY | noFollow | (constants.O_DIRECTORY ?? 0),
  );
  try {
    const heldDirectory = await directory.stat({ bigint: true });
    privateMetadata(heldDirectory, "directory");
    if (!sameIdentity(directoryBefore, heldDirectory)) {
      throw new TypeError("persisted reconciler root identity changed");
    }
    checkAbort(signal);
    let fileBefore;
    try {
      fileBefore = await lstat(path, { bigint: true });
    } catch (error) {
      if (error?.code !== "ENOENT") throw error;
      const directoryAfter = await lstat(root, { bigint: true });
      privateMetadata(directoryAfter, "directory");
      if (!sameIdentity(heldDirectory, directoryAfter) ||
          (await realpath(root)) !== root) {
        throw new TypeError("persisted reconciler root identity changed");
      }
      checkAbort(signal);
      return null;
    }
    privateMetadata(fileBefore, "file");
    // NONBLOCK prevents an unexpected FIFO replacement from blocking open.
    const handle = await open(
      path,
      constants.O_RDONLY | noFollow | (constants.O_NONBLOCK ?? 0),
    );
    try {
      const heldFile = await handle.stat({ bigint: true });
      privateMetadata(heldFile, "file");
      if (!sameFileVersion(fileBefore, heldFile) ||
          heldFile.size < 2n || heldFile.size > BigInt(MAX_RECEIPT_BYTES)) {
        throw new TypeError("persisted reconciliation receipt is not a bounded regular file");
      }
      const buffer = Buffer.alloc(MAX_RECEIPT_BYTES + 1);
      let length = 0;
      while (length < buffer.length) {
        checkAbort(signal);
        const { bytesRead } = await handle.read(
          buffer, length, buffer.length - length, length,
        );
        if (bytesRead === 0) break;
        length += bytesRead;
      }
      checkAbort(signal);
      if (length > MAX_RECEIPT_BYTES || BigInt(length) !== heldFile.size) {
        throw new TypeError("persisted reconciliation receipt changed while reading");
      }
      const [fileAfter, pathAfter, directoryAfter] = await Promise.all([
        handle.stat({ bigint: true }),
        lstat(path, { bigint: true }),
        lstat(root, { bigint: true }),
      ]);
      privateMetadata(pathAfter, "file");
      privateMetadata(directoryAfter, "directory");
      if (!sameFileVersion(heldFile, fileAfter) ||
          !sameFileVersion(heldFile, pathAfter) ||
          !sameIdentity(heldDirectory, directoryAfter) ||
          (await realpath(root)) !== root) {
        throw new TypeError("persisted reconciliation receipt identity changed");
      }
      checkAbort(signal);
      return new TextDecoder("utf-8", { fatal: true })
        .decode(buffer.subarray(0, length));
    } finally {
      await handle.close();
    }
  } finally {
    await directory.close();
  }
}

export class FilePersistedEffectReconciler {
  #root;
  #observerId;
  #verifyingKey;
  #minimumObserverGeneration;
  #minimumObservedAtUnixMs;
  #currentFrontierDigest;
  #now;
  #maxFutureSkewMs;

  constructor(
    root,
    {
      observerId,
      verifyingKeyHex,
      minimumObserverGeneration,
      minimumObservedAtUnixMs,
      currentFrontierDigest,
      now = () => Date.now(),
      maxFutureSkewMs = 60_000,
    },
  ) {
    if (typeof root !== "string" || !isAbsolute(root)) {
      throw new TypeError("persisted reconciler root must be absolute");
    }
    this.#root = resolve(root);
    this.#observerId = stableId(observerId, "persisted reconciler observerId");
    this.#verifyingKey = rawEd25519PublicKey(verifyingKeyHex);
    this.#minimumObserverGeneration = positiveInteger(
      minimumObserverGeneration,
      "persisted reconciler minimumObserverGeneration",
    );
    this.#minimumObservedAtUnixMs = positiveInteger(
      minimumObservedAtUnixMs,
      "persisted reconciler minimumObservedAtUnixMs",
    );
    this.#currentFrontierDigest = digest(
      currentFrontierDigest,
      "persisted reconciler currentFrontierDigest",
    );
    if (typeof now !== "function") {
      throw new TypeError("persisted reconciler now must be a function");
    }
    this.#now = now;
    this.#maxFutureSkewMs = nonNegativeInteger(
      maxFutureSkewMs,
      "persisted reconciler maxFutureSkewMs",
    );
  }

  async observe(input, { signal } = {}) {
    // Capture every caller-controlled identity before the first await.
    const identity = Object.freeze({
      profileId: stableId(input.profileId, "profileId"),
      profileGeneration: positiveInteger(input.profileGeneration, "profileGeneration"),
      operationId: stableId(input.operationId, "operationId"),
      requestDigest: digest(input.requestDigest, "requestDigest"),
      semanticDigest: digest(input.semanticDigest, "semanticDigest"),
    });
    const {
      profileId, profileGeneration: generation, operationId,
      requestDigest, semanticDigest,
    } = identity;
    const path = join(this.#root, `${profileId}.${generation}.${operationId}.json`);
    const body = await readReceipt(this.#root, path, signal);
    if (body === null) {
      return Object.freeze({
        operationId,
        requestDigest,
        semanticDigest,
        terminalObserved: false,
        observationReason: "authenticated_persisted_receipt_unavailable",
      });
    }

    let receipt;
    try {
      receipt = JSON.parse(body);
    } catch {
      throw new TypeError("persisted reconciliation receipt is malformed JSON");
    }
    exactKeys(
      receipt,
      [
        "schema",
        "version",
        "observerId",
        "observerGeneration",
        "observedAtUnixMs",
        "frontierDigest",
        "profileId",
        "profileGeneration",
        "operationId",
        "requestDigest",
        "semanticDigest",
        "terminalObserved",
        "status",
        "outcomeDigest",
        "signature",
      ],
      "persisted reconciliation receipt",
    );
    if (
      receipt.schema !== "hepta.browser.persisted-effect-observation.v2" ||
      receipt.version !== 2 ||
      receipt.terminalObserved !== true
    ) {
      throw new TypeError(
        "persisted reconciliation receipt is not a terminal signed v2 observation",
      );
    }
    if (
      stableId(receipt.observerId, "receipt.observerId") !== this.#observerId
    ) {
      throw new TypeError(
        "persisted reconciliation receipt observer is not the configured authority",
      );
    }
    const observerGeneration = positiveInteger(
      receipt.observerGeneration,
      "receipt.observerGeneration",
    );
    const observedAtUnixMs = positiveInteger(
      receipt.observedAtUnixMs,
      "receipt.observedAtUnixMs",
    );
    const frontierDigest = digest(
      receipt.frontierDigest,
      "receipt.frontierDigest",
    );
    if (observerGeneration < this.#minimumObserverGeneration) {
      throw new TypeError("persisted reconciliation receipt observer generation is stale");
    }
    if (observedAtUnixMs < this.#minimumObservedAtUnixMs) {
      throw new TypeError("persisted reconciliation receipt observation time is stale");
    }
    const nowUnixMs = positiveInteger(
      this.#now(),
      "persisted reconciliation current time",
    );
    if (
      nowUnixMs > Number.MAX_SAFE_INTEGER - this.#maxFutureSkewMs ||
      observedAtUnixMs > nowUnixMs + this.#maxFutureSkewMs
    ) {
      throw new TypeError("persisted reconciliation receipt observation time is in the future");
    }
    if (frontierDigest !== this.#currentFrontierDigest) {
      throw new TypeError("persisted reconciliation receipt frontier is stale");
    }
    if (
      stableId(receipt.profileId, "receipt.profileId") !== profileId ||
      positiveInteger(receipt.profileGeneration, "receipt.profileGeneration") !== generation ||
      stableId(receipt.operationId, "receipt.operationId") !== operationId ||
      digest(receipt.requestDigest, "receipt.requestDigest") !== requestDigest ||
      digest(receipt.semanticDigest, "receipt.semanticDigest") !== semanticDigest
    ) {
      throw new TypeError("persisted reconciliation receipt does not bind the durable operation");
    }
    if (receipt.status !== "succeeded" && receipt.status !== "failed") {
      throw new TypeError("persisted reconciliation receipt status is not registered");
    }
    const outcomeDigest = digest(receipt.outcomeDigest, "receipt.outcomeDigest");
    if (typeof receipt.signature !== "string" || !SIGNATURE.test(receipt.signature)) {
      throw new TypeError(
        "persisted reconciliation receipt signature must be lowercase Ed25519 hex",
      );
    }

    checkAbort(signal);
    const signingBytes = persistedEffectObservationSigningBytes(receipt);
    const signature = Buffer.from(receipt.signature, "hex");
    if (!verifySignature(null, signingBytes, this.#verifyingKey, signature)) {
      throw new TypeError(
        "persisted reconciliation receipt signature is not authentic",
      );
    }
    const evidenceDigest = createHash("sha256")
      .update(signingBytes)
      .update(signature)
      .digest("hex");

    return Object.freeze({
      operationId,
      requestDigest,
      semanticDigest,
      terminalObserved: true,
      status: receipt.status,
      outcomeDigest,
      observerId: this.#observerId,
      observerGeneration,
      observedAtUnixMs,
      frontierDigest,
      evidenceDigest,
      observationReason: "authenticated_persisted_receipt",
    });
  }
}

export function createFilePersistedEffectReconciler(root, options) {
  const reconciler = new FilePersistedEffectReconciler(root, options);
  return (input, context) => reconciler.observe(input, context);
}
