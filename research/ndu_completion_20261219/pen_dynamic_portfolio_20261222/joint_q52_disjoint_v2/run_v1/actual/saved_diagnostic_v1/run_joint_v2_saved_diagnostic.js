"use strict";
/* Root-only one-shot pure V8 entry after source/input review.
   rawByName must contain the 18 complete named originals, binary entries decoded
   to Uint8Array or integer arrays. No file/network read occurs in this driver. */
function runJointV2SavedDiagnostic(rawByName) {
 return diagnoseJointV2(rawByName,jointDiagnosticSha256,jointDiagnosticUtf8);
}
