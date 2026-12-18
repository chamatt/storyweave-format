# Implementer checklist

1. Open the ZIP as untrusted input. Detect the layout and version from the manifest,
   not from the filename. Canonical v2 writers put `manifest.json` at root.
2. Validate against the local, bundled Draft 2020-12 schema. Do not fetch arbitrary
   remote schemas. Ignore unknown optional keys. Reject unsupported versions explicitly.
3. Validate identifier references and nonempty half-open time ranges. Treat UUID
   strings case-insensitively. Asset names are exact ZIP paths, not URLs.
4. Select the active panel at track time `startSec <= t < endSec`. Use its active
   render, or the highest version for that panel when no active render is selected.
   Composite lettering from normalized coordinates with a top-left origin. Preserve
   gaps as gaps; when multiple panels overlap a reader should use a stable tie-break.
5. For a sidecar, ask the reader to supply the matching recording. An exact byte
   fingerprint establishes the source edition. Duration alone is only a candidate.
   A mismatch should prompt for another recording or verified alignment. For local
   time `t` and local-minus-track offset `d`, evaluate track time `t - d`.
6. Writers store already-compressed media, deflate the manifest, and avoid duplicate
   paths, encryption, symlinks and traversal. Readers should support ZIP64 where
   available and may impose resource bounds; do not extract untrusted entries blindly.

The supplied checker tests the canonical v2 archive profiles and a narrower legacy
bundle packaging smoke check. It is not a substitute for playback or cross-reader
tests. A nonzero exit means the archive did not satisfy the implemented checks.
