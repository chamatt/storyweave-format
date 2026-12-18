# Storyweave Open Format Specification — Version 2 (`formatVersion: 2`)

- **Status**: Draft v2.0 (supersedes `formatVersion: 1` / `DemoBundle`)
- **Schema**: [`schemas/manifest.v2.schema.json`](./schemas/manifest.v2.schema.json)
- **MIME Type**: `application/vnd.storyweave+zip`
- **Extensions**: `.storyweave` (bundle or sidecar), `.swtrack` (sidecar visual track)
- **Apple UTIs**: `com.storyweave.bundle`, `com.storyweave.track`

---

## 1. Overview & Design Goals

A `.storyweave` archive packages everything required to present an audiobook as a synchronized, living graphic novel:

1. **Timeline structure** — `chapters`, processing `spans`, and word/phrase `lines`.
2. **World Bible** — persistent `entities` (`character`, `place`, `prop`) with visual appearance sheets (`lookTag`, `lookDetail`) and reference portraits.
3. **Visual choreography** — `panels` anchored to half-open audio time ranges `[startSec, endSec)` with framing, mood, lighting, and entity references.
4. **Live typography overlays** — `bubbles` (`speech`, `thought`, `caption`, `sfx`) placed in normalized coordinates. **Panel artwork MUST NOT bake text or speech bubbles into image pixels.**
5. **Append-only versioned art** — `renders` with full generation lineage (`engine`, `model`, `prompt`, `inputsHash`, `seed`, `version`) and optional `.mp4` motion clips.
6. **Two distribution modes**:
   - **`bundle`**: Self-contained archive including the audio file (`audio.*`). Ideal for public-domain Marketplace editions, demos, and personal backups.
   - **`sidecar`**: Visual-track-only archive with **no audio file**, bound to a user's separately acquired audio via `audioMatch`. Avoids redistributing audio; obtain rights for all distributed artwork and text separately.

---

## 2. Archive Container & Directory Layout

A `.storyweave` or `.swtrack` file is a standard PKZIP archive. Writers MAY use ZIP64 for size and offset fields, UTF-8 entry names, and ZIP data descriptors; readers claiming support for these encodings should handle them without extraction to disk.

### 2.1 Compression Rules

| Entry Type | Required ZIP Method | Rationale |
| :--- | :--- | :--- |
| `manifest.json` (or legacy `book.json` / `demo.json`) | `DEFLATE` (method `8`) | High compression ratio on structured text |
| `audio.*`, `cover.*`, `portraits/*`, `renders/*`, `videos/*` | `STORE` (method `0`, uncompressed) | Zero recompression CPU cost; enables direct byte-range streaming and memory-mapped seeking |

### 2.2 Canonical Archive Layout

```text
my-book.storyweave (or my-book.swtrack)
├── manifest.json                         # REQUIRED (DEFLATE). v1 archives use book.json or demo.json
├── audio.m4b                             # REQUIRED in mode="bundle"; MUST BE OMITTED in mode="sidecar"
├── cover.jpg                             # OPTIONAL (matches book.coverFileName; .jpg, .png, or .webp)
├── portraits/                            # OPTIONAL directory of World Bible reference portraits
│   ├── <entity-uuid>.jpg                 # Referenced by entities[].portraitFileName
│   └── ...
├── renders/                              # REQUIRED (may be empty for script-only tracks)
│   ├── <panel-uuid>-v1.jpg               # Referenced by renders[].fileName
│   ├── <panel-uuid>-v2.jpg               # Append-only versioned art (never overwrites v1)
│   └── ...
└── videos/                               # OPTIONAL directory of motion sidecars (H.264/HEVC .mp4)
    ├── <panel-uuid>-v2.mp4               # Referenced by renders[].videoFileName or derived stem
    └── ...
```

### 2.3 Path & Discovery Rules

1. **Manifest resolution**: Readers MUST look for `manifest.json` first, then fall back to `book.json` and `demo.json` (v1 compatibility, matching `BookBundleArchive.findManifest`).
2. **Wrapped folders**: If no manifest exists at archive root, readers SHOULD check a single top-level subdirectory (ignoring `__MACOSX` and dotfiles) to support archives re-zipped by desktop file managers.
3. **Path safety**: All relative filenames (`audioFileName`, `coverFileName`, `portraitFileName`, `fileName`, `videoFileName`) MUST be plain filenames without path traversal (`..`, leading `/`, or backslashes).
4. **Motion video fallback**: v1 exporters (`BookBundleArchive`) place `.mp4` motion sidecars alongside still renders at `renders/<renderStem>.mp4`. v2 standardizes `videos/<videoFileName>` (or `videos/<renderStem>.mp4`) as the canonical location while requiring readers to fall back to `renders/<renderStem>.mp4` if not found under `videos/`.
5. **Encoding conventions**:
   - UTF-8 JSON without BOM.
   - Dates encoded as ISO 8601 UTC strings (e.g., `"2026-12-04T21:50:13Z"`), matching `JSONEncoder.DateEncodingStrategy.iso8601`.
   - UUIDs encoded as standard RFC 4122 strings (case-insensitive on read; uppercase canonical in Swift `UUID.uuidString`).
   - All timestamps (`startSec`, `endSec`, `firstSec`, `durationSec`) are floating-point seconds (`Double` / `Seconds`) relative to the start of the audio (`0.0`).
   - Time ranges are **half-open**: `startSec <= t < endSec` (matching `TimeRange.contains(_:)`). Touching ranges (`a.endSec == b.startSec`) do not overlap.

---

## 3. Top-Level Manifest Structure

`manifest.json` is a single JSON object extending `DemoBundle` / `BookBundle`.

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `formatVersion` | `integer` | **Yes** (v2) | Must be `2` for v2 archives. (`1` or omitted indicates legacy v1 `DemoBundle`.) |
| `mode` | `"bundle" \| "sidecar"` | **Yes** (v2) | `"bundle"` includes audio inside the ZIP; `"sidecar"` omits audio and binds via `audioMatch`. Defaults to `"bundle"` when reading v1. |
| `audioMatch` | [`AudioMatch`](#4-audio-binding-in-sidecar-mode-audiomatch) | **Conditional** | **REQUIRED** when `mode == "sidecar"`. Optional in `"bundle"` mode (useful as a fingerprint if a bundle is later stripped to a sidecar). |
| `stylePack` | [`StylePack`](#59-stylepack) | No | Embedded copy of the visual style pack used to generate the artwork so third-party players can match bubble fonts and accent colors even without Storyweave's built-in catalog. |
| `provenance` | [`Provenance`](#510-provenance) | No | Generator software, AI model versions, seed strategy, authorship, license, and public-domain / attribution metadata. |
| `book` | [`BookSnapshot`](#51-book-booksnapshot) | **Yes** | Top-level book metadata and playback defaults. |
| `chapters` | [`ChapterSnapshot[]`](#52-chapters-chaptersnapshot) | **Yes** | Ordered chapter boundaries. |
| `spans` | [`SpanSnapshot[]`](#53-spans-spansnapshot) | **Yes** | Pipeline transcription/scripting windows (may be `[]` in lightweight third-party tracks). |
| `lines` | [`LineSnapshot[]`](#54-lines-linesnapshot) | **Yes** | Timestamped transcript lines (may be `[]` if omitted for copyright minimization in sidecar mode). |
| `entities` | [`EntitySnapshot[]`](#55-entities-entitysnapshot--world-bible) | **Yes** | World Bible: characters, places, and props. |
| `panels` | [`PanelSnapshot[]`](#56-panels-panelsnapshot) | **Yes** | Time-coded comic panel choreography. |
| `bubbles` | [`BubbleSnapshot[]`](#57-bubbles-bubblesnapshot) | **Yes** | Live typeset speech, thought, caption, and SFX overlays. |
| `renders` | [`RenderSnapshot[]`](#58-renders-rendersnapshot) | **Yes** | Append-only versioned panel artwork records. |
| `videoRenderFileNames` | `string[]` | No | Convenience list of render filenames (matching `StudioSyncManifest.videoRenderFileNames`) that have an accompanying `.mp4` motion sidecar. |

---

## 4. Audio Binding in Sidecar Mode (`audioMatch`)

When `mode == "sidecar"`, the archive contains **no audio file**. Instead, `audioMatch` enables a player to verify compatibility with a user's local or streamed audiobook and automatically compensate for intro/outro timing differences between editions.

### 4.1 `AudioMatch` Fields

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `durationSec` | `number` | **Yes** | Total duration in seconds of the reference audio used when authoring the track. |
| `toleranceSec` | `number` | No | Acceptable duration delta for automatic matching without prompting the user. Defaults to **`2.0`** (±2 seconds). |
| `sha256` | `string` | No | Lowercase 64-character hex SHA-256 digest of the exact source audio file. When matched, alignment offset is guaranteed `0.0s`. |
| `chapterCount` | `integer` | No | Number of chapters in the reference audio. |
| `chapterDurationsSec` | `number[]` | No | Ordered array of per-chapter durations in seconds. Allows fuzzy matching and per-chapter drift detection across re-encoded editions. |
| `audibleAsin` | `string` | No | Audible ASIN edition hint (e.g., `"B002V0QCYU"`), matched against OpenAudible/Libation/Audiobookshelf metadata. |
| `isbn` | `string` | No | ISBN-10 or ISBN-13 edition hint (digits/hyphens). |
| `librivoxId` | `string` | No | Optional LibriVox catalog ID for public-domain recordings. |
| `narrator` | `string` | No | Narrator name hint to disambiguate multiple recordings of the same book. |
| `transcriptAnchors` | `TranscriptAnchor[]` | No | Short verbatim phrases near the start, middle, and end of the audio with exact reference timestamps for automatic offset alignment. |

### 4.2 `TranscriptAnchor` Fields

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `position` | `"start" \| "middle" \| "end" \| "custom"` | **Yes** | Nominal location in the audiobook (`start`, `middle`, `end` recommended as a minimum 3-point set). |
| `timeSec` | `number` | **Yes** | Timestamp (in seconds) where `text` begins in the reference audio. |
| `text` | `string` | **Yes** | Short distinctive spoken phrase (recommended 5–12 words, punctuation-tolerant) heard at `timeSec`. |
| `chapterIndex` | `integer` | No | Optional zero-based chapter index containing this anchor. |
| `windowSec` | `number` | No | Search radius in seconds around `timeSec` for local ASR alignment. Defaults to `30.0`. |

### 4.3 Recommended Sidecar Matching & Offset Alignment Algorithm

1. **Exact match**: If `audioMatch.sha256` is present and equals the SHA-256 of the user's audio file → **Exact Match**, offset $\Delta t = 0$.
2. **Duration & chapter verification**:
   - Compute $\Delta D = |D_{\text{local}} - \text{audioMatch.durationSec}|$.
   - If $\Delta D \le \text{toleranceSec}$ (default `2.0s`) and (if provided) `chapterCount` matches → **Candidate Match** (duration and chapter count do not prove edition identity), suggested $\Delta t = 0$.
   - If the digest differs or $\Delta D > \text{toleranceSec}$ (common when one edition adds a 4-second *"This is Audible"* or 18-second LibriVox disclaimer), check `audibleAsin` / `isbn` / `chapterDurationsSec` similarity and run **Anchor Alignment**:
3. **Anchor alignment via `transcriptAnchors`**:
   - Transcribe a small window (`timeSec ± windowSec`) around the `start`, `middle`, and `end` anchors on the user's local audio using on-device speech recognition (`AppleTranscriber` / Whisper).
   - Measure the local onset timestamps $t'_{\text{start}}, t'_{\text{mid}}, t'_{\text{end}}$ and compare against reference timestamps $t_{\text{start}}, t_{\text{mid}}, t_{\text{end}}$:
     - If $(t' - t)$ is constant across all 3 anchors within `±0.5s`, apply a **constant global offset** $\Delta t = \text{median}(t' - t)$.
     - If $(t' - t)$ shifts monotonically (e.g., slight tempo/encoding drift or inserted chapter announcements), fit a piecewise-linear or per-chapter offset map using `chapterDurationsSec` + anchors.
   - During playback at local playhead $t_{\text{local}}$, evaluate the visual track at $t_{\text{track}} = t_{\text{local}} - \Delta t$.

---

## 5. Record Schema Definitions

These records are portable and independent of any implementation language.

### 5.1 `book` (`BookSnapshot`)

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `id` | `uuid` | **Yes** | Stable identifier for this book instance. |
| `title` | `string` | **Yes** | Display title of the audiobook. |
| `author` | `string` | **Yes** | Primary author credit. |
| `audioFileName` | `string \| null` | **Yes** (bundle) / No (sidecar) | Relative filename of the bundled audio (e.g., `"audio.m4b"`). **MUST** be a non-empty filename when `mode == "bundle"`; **MUST** be `null` or omitted when `mode == "sidecar"`. |
| `coverFileName` | `string \| null` | No | Relative filename of cover artwork at archive root (e.g., `"cover.jpg"`). |
| `durationSec` | `number` | **Yes** | Total audiobook duration in seconds (`>= 0`). |
| `createdAt` | `date-time` | **Yes** | ISO 8601 timestamp when the book project was created. |
| `lastOpenedAt` | `date-time` | **Yes** | ISO 8601 timestamp of last access/export. |
| `playbackRate` | `number` | No | Default playback rate (default `1.0`). |
| `languageCode` | `string` | **Yes** | BCP-47 language tag (e.g., `"en"`, `"en-US"`, `"pt-BR"`). |
| `comicEnabled` | `boolean` | No | Whether comic mode is enabled by default (default `true`). |
| `stylePackId` | `string` | **Yes** | Identifier of the style pack (e.g., `"classic"`, `"noir"`, `"storybook"`, `"manga"`, `"moebius"`, `"color-noir"`, `"pulp-horror"`). |
| `isDemo` | `boolean` | No | `true` for bundled sample/demo titles (default `false`). |

### 5.2 `chapters` (`ChapterSnapshot`)

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `id` | `uuid` | **Yes** | Unique chapter identifier. |
| `bookId` | `uuid` | **Yes** | Foreign key to `book.id`. |
| `index` | `integer` | **Yes** | Zero-based sequential chapter index (`0, 1, 2, ...`). |
| `title` | `string` | **Yes** | Chapter title (e.g., `"Chapter 1: The Time Machine"`). |
| `startSec` | `number` | **Yes** | Inclusive start timestamp in seconds. |
| `endSec` | `number` | **Yes** | Exclusive end timestamp in seconds (`endSec >= startSec`). |

### 5.3 `spans` (`SpanSnapshot`)

Spans are contiguous processing windows (typically 60–180 seconds) used by Storyweave's transcription and scripting pipeline.

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `id` | `uuid` | **Yes** | Unique span identifier. |
| `bookId` | `uuid` | **Yes** | Foreign key to `book.id`. |
| `chapterId` | `uuid` | **Yes** | Foreign key to `chapters[].id`. |
| `index` | `integer` | **Yes** | Zero-based span index within the book/chapter. |
| `startSec` | `number` | **Yes** | Inclusive start timestamp in seconds. |
| `endSec` | `number` | **Yes** | Exclusive end timestamp in seconds. |
| `stage` | `enum` | **Yes** | Pipeline stage: `"pending" \| "transcribed" \| "ready"` (`SpanStage`). |
| `attemptCount` | `integer` | No | Number of pipeline attempts (default `0`). |
| `lastError` | `string \| null` | No | Last error message if an attempt failed. |
| `usedFallback` | `boolean` | No | `true` if deterministic `BasicScripter` fallback was used. |
| `summary` | `string` | No | Short narrative summary of this span used for cross-span continuity. |

### 5.4 `lines` (`LineSnapshot`)

Transcript segments aligned to the audio timeline.

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `id` | `uuid` | **Yes** | Unique line identifier. |
| `bookId` | `uuid` | **Yes** | Foreign key to `book.id`. |
| `spanId` | `uuid` | **Yes** | Foreign key to `spans[].id`. |
| `index` | `integer` | **Yes** | Zero-based line index. |
| `text` | `string` | **Yes** | Spoken text of this line. |
| `startSec` | `number` | **Yes** | Inclusive start timestamp in seconds. |
| `endSec` | `number` | **Yes** | Exclusive end timestamp in seconds. |

> **Sidecar copyright note**: Authors distributing sidecar tracks for copyrighted commercial books MAY omit `lines[]` (setting `"lines": []`) and rely solely on concise `bubbles[]` and `audioMatch.transcriptAnchors` to minimize verbatim text reproduction.

### 5.5 `entities` (`EntitySnapshot` — World Bible)

The World Bible maintains visual consistency across hundreds of panels by locking canonical descriptions and reference portraits for every recurring character, place, and prop.

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `id` | `uuid` | **Yes** | Unique entity identifier. |
| `bookId` | `uuid` | **Yes** | Foreign key to `book.id`. |
| `kind` | `enum` | **Yes** | `"character" \| "place" \| "prop"` (`EntityKind`). |
| `name` | `string` | **Yes** | Canonical display name (e.g., `"The Time Traveller"`, `"Morlock Cavern"`, `"Brass Time Machine"`). |
| `normalizedName` | `string` | **Yes** | Lowercased, whitespace-normalized key used for deduplication. |
| `aliases` | `string[]` | **Yes** | Alternative names, epithets, or pronouns resolved to this entity. |
| `summary` | `string` | **Yes** | Spoiler-safe narrative bio / description. |
| `lookTag` | `string` | **Yes** | Compact visual anchor tag injected into panel prompts. |
| `lookDetail` | `string` | **Yes** | Detailed physical/wardrobe/architectural design sheet for portrait & scene generation. |
| `lookSource` | `enum` | **Yes** | Origin of the look description: `"model" \| "fallback" \| "user"` (`LookSource`). |
| `lookVersion` | `integer` | **Yes** | Monotonic revision counter incremented whenever the look is edited (`>= 1`). |
| `evidence` | `string[]` | **Yes** | Textual excerpts from the book justifying the visual design. |
| `firstSpanId` | `uuid` | **Yes** | Span where the entity first appears. |
| `firstSec` | `number` | **Yes** | Timestamp of first appearance (enables spoiler-free World Bible filtering). |
| `mentionCount` | `integer` | **Yes** | Number of times the entity is referenced across the book. |
| `portraitFileName` | `string \| null` | No | Filename inside `portraits/` (e.g., `"<entity-uuid>.jpg"`). Used as image-conditioning reference. |
| `portraitLookVersion` | `integer` | No | The `lookVersion` for which `portraitFileName` was generated (detects stale portraits). |

### 5.6 `panels` (`PanelSnapshot`)

Each panel represents a single visual beat synchronized to `[startSec, endSec)`.

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `id` | `uuid` | **Yes** | Unique panel identifier. |
| `bookId` | `uuid` | **Yes** | Foreign key to `book.id`. |
| `chapterId` | `uuid` | **Yes** | Foreign key to `chapters[].id`. |
| `spanId` | `uuid` | **Yes** | Foreign key to `spans[].id`. |
| `index` | `integer` | **Yes** | Zero-based panel sequence index. |
| `startSec` | `number` | **Yes** | Inclusive start timestamp in seconds. |
| `endSec` | `number` | **Yes** | Exclusive end timestamp in seconds. |
| `visual` | `string` | **Yes** | Wordless visual scene description (composition, action, subject expression, environment). |
| `shot` | `enum` | **Yes** | Core framing enum (`Shot`): `"wide" \| "medium" \| "closeUp" \| "overShoulder" \| "lowAngle" \| "highAngle"`. |
| `shotType` | `string \| null` | No *(v2)* | Optional fine-grained shot taxonomy (e.g., `"establishing"`, `"extremeCloseUp"`, `"twoShot"`, `"insert"`, `"dutchTilt"`). Supplements `shot` without breaking v1 decoders. |
| `cameraAngle` | `string \| null` | No *(v2)* | Optional explicit camera angle (e.g., `"eyeLevel"`, `"lowAngle"`, `"highAngle"`, `"birdsEye"`, `"wormsEye"`, `"overShoulder"`). |
| `lighting` | `string \| null` | No *(v2)* | Optional lighting direction/palette descriptor (e.g., `"amber gaslight rim against slate-blue fog"`). |
| `characterIds` | `uuid[]` | **Yes** | Ordered IDs of `character` entities visible in this panel. |
| `placeId` | `uuid \| null` | No | ID of the `place` entity depicted in this panel. |
| `entityIds` | `uuid[]` | No *(v2)* | Unified list of all entity IDs (`character`, `place`, and `prop`) featured in this panel. When omitted, readers derive it from `characterIds + [placeId]`. |
| `placeText` | `string` | **Yes** | Human-readable setting label when `placeId` is null or supplemented with sub-location detail. |
| `mood` | `string` | **Yes** | Emotional/atmospheric tone (e.g., `"tense"`, `"wondrous"`, `"melancholic"`, `"uncanny"`). |
| `seed` | `integer` | **Yes** | Deterministic default random seed for rendering this panel. |
| `activeRenderId` | `uuid \| null` | No | ID of the currently active record in `renders[]`. If `null`, readers select the highest `version` render for this `panel.id` (if any). |
| `needsRedraw` | `boolean` | No | Studio hint indicating the panel script/look changed since `activeRenderId` was rendered (default `false`). |
| `renderFailCount` | `integer` | No | Studio retry counter (default `0`). |
| `compiledPrompt` | `string \| null` | No | Optional AI-directed or user-edited full image prompt overriding the deterministic template compiler. |

### 5.7 `bubbles` (`BubbleSnapshot`)

> **CRITICAL INVARIANT — WORDLESS ARTWORK**: Panel images in `renders/` **MUST NOT** contain baked-in speech bubbles, captions, or typography. Every bubble is stored structurally in `bubbles[]` and typeset at playback time by the player.

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `id` | `uuid` | **Yes** | Unique bubble identifier. |
| `bookId` | `uuid` | **Yes** | Foreign key to `book.id`. |
| `panelId` | `uuid` | **Yes** | Foreign key to `panels[].id`. |
| `index` | `integer` | **Yes** | Zero-based reading order within the panel. |
| `kind` | `enum` | **Yes** | `"speech" \| "thought" \| "caption" \| "sfx"` (`BubbleKind`). |
| `speakerId` | `uuid \| null` | No | Optional foreign key to a `character` entity in `entities[]`. |
| `speakerName` | `string` | **Yes** | Display name of the speaker (empty string `""` for narrator captions or SFX). |
| `text` | `string` | **Yes** | Lettered bubble text. |
| `startSec` | `number` | **Yes** | Audio timestamp when this bubble animates in (`panel.startSec <= startSec < panel.endSec`). |
| `frame` | `NormRect` | **Yes** | Normalized bounding box `{ "x": 0..1, "y": 0..1, "w": 0..1, "h": 0..1 }`, origin at top-left of the panel artwork. |
| `tail` | `NormPoint \| null` | No | Optional normalized speech/thought pointer tip `{ "x": 0..1, "y": 0..1 }` directed toward the speaker's face/subject. |
| `isPlaced` | `boolean` | **Yes** | `true` when `frame` has been placed by face-aware `BubblePlacer` or manual Studio editing; `false` if the player should auto-layout on the fly. |

### 5.8 `renders` (`RenderSnapshot`)

Renders are **append-only and versioned**. Re-rendering a panel creates a new `RenderSnapshot` with `version = maxExistingVersion + 1` and updates `panel.activeRenderId` without deleting prior versions. A portable snapshot MAY omit historical renders, provided all selected render IDs resolve.

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `id` | `uuid` | **Yes** | Unique render identifier (used for idempotent deduplication during sync). |
| `bookId` | `uuid` | **Yes** | Foreign key to `book.id`. |
| `panelId` | `uuid` | **Yes** | Foreign key to `panels[].id`. |
| `version` | `integer` | **Yes** | Monotonically increasing 1-based version number per `panelId` (`>= 1`). |
| `fileName` | `string` | **Yes** | Filename inside `renders/` (e.g., `"<panel-uuid>-v2.jpg"`). |
| `videoFileName` | `string \| null` | No *(v2)* | Optional motion clip filename inside `videos/` (e.g., `"<panel-uuid>-v2.mp4"`). |
| `width` | `integer \| null` | No *(v2)* | Image pixel width (e.g., `1024`). |
| `height` | `integer \| null` | No *(v2)* | Image pixel height (e.g., `1024` or `1344`). |
| `engine` | `string` | **Yes** | Rendering backend identifier (e.g., `"flux-klein"`, `"coreaiflow"`, `"openai"`, `"drawthings"`, `"storyweave-cloud"`). |
| `model` | `string` | **Yes** | Specific model name or checkpoint ID (e.g., `"FLUX.2-klein-9B-bf16"`). |
| `prompt` | `string` | **Yes** | Exact positive prompt sent to the image engine. |
| `negativePrompt` | `string` | **Yes** | Exact negative prompt sent to the image engine. |
| `inputsHash` | `string` | **Yes** | Deterministic hash of prompt + style + portrait refs + seed for cache/staleness checks. |
| `seed` | `integer` | **Yes** | Random seed used to produce this frame. |
| `durationMs` | `integer` | **Yes** | Render wall-clock time in milliseconds (`>= 0`). |
| `createdAt` | `date-time` | **Yes** | ISO 8601 timestamp when this render completed (used as the cursor for delta sync). |

### 5.9 `stylePack`

Embedding `stylePack` in v2 manifests allows any third-party player to render authentic bubble typography and UI accents even when the book uses a custom community style pack.

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `id` | `string` | **Yes** | Unique slug (must match `book.stylePackId`). |
| `name` | `string` | **Yes** | Human-readable name (e.g., `"Ligne Claire Sci-Fi"`). |
| `tagPrefix` | `string` | **Yes** | Prompt prefix establishing medium and linework. |
| `tagSuffix` | `string` | **Yes** | Prompt suffix establishing lighting and wordless constraint. |
| `negativeExtra` | `string` | **Yes** | Additional negative prompt terms. |
| `instructionStyle` | `string` | **Yes** | High-level style-transfer instruction for reference-conditioned models. |
| `accentHex` | `string` | **Yes** | UI/caption accent color in `#RRGGBB` format. |
| `bubbleFont` | `string` | **Yes** | Preferred PostScript or family font name for speech bubbles. |

### 5.10 `provenance`

Captures generation lineage, creator attribution, and licensing — required for Public Domain Marketplace releases and strongly recommended for community sidecar tracks.

| Field | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `generator` | `string` | **Yes** | Tool that authored the archive (e.g., `"Storyweave Studio 1.4"`, `"Storyweave Cloud Pipeline 2.0"`). |
| `generatedAt` | `date-time` | No | ISO 8601 timestamp when the archive was packaged. |
| `textModel` | `string \| null` | No | LLM / script director model (e.g., `"sticky-codex-v2"`, `"gpt-4.1"`, `"apple-foundation"`). |
| `imageEngine` | `string \| null` | No | Primary image backend used across the book. |
| `imageModel` | `string \| null` | No | Primary image model checkpoint used across the book. |
| `defaultSeed` | `integer \| null` | No | Book-level seed base used to derive deterministic panel seeds. |
| `creator` | `string \| null` | No | Human creator, studio, or community contributor name/handle. |
| `license` | `string \| null` | No | SPDX license identifier or rights string for the visual track (e.g., `"CC0-1.0"`, `"CC-BY-4.0"`, `"All-Rights-Reserved"`). |
| `attribution` | `string \| null` | No | Attribution notice (e.g., Standard Ebooks / LibriVox narrator credits). |
| `sourceUrl` | `uri \| null` | No | Upstream source URL for public-domain text or audio. |
| `publicDomain` | `boolean` | No | `true` when the underlying literary work and bundled audio (if any) are verified public domain / CC0. |

---

## 6. Scope and conformance

This is a file interchange specification. It defines no hosted APIs, DRM integration,
generation service, or required AI implementation. A producer must produce a conforming
archive; a reader must interpret the selected profile. A playable archive has all
referenced assets; a script-only archive may have no render records.

The uppercase terms MUST, SHOULD, and MAY have the meaning given in
[BCP 14](https://www.rfc-editor.org/info/bcp14) when and only when capitalized.
Check the [schema](schemas/manifest.v2.schema.json) for JSON structure and
[conformance rules](CONFORMANCE.md) for package and playback requirements.

---

## 7. Backwards Compatibility with `formatVersion: 1`

`formatVersion: 1` (`DemoBundle` / `BookBundle`) archives remain fully supported:

1. **Reading v1 in a v2 reader**:
   - Accept `book.json` or `demo.json` when `manifest.json` is absent.
   - Treat missing `formatVersion` as `1`.
   - Treat missing `mode` as `"bundle"`.
   - Default optional v2 fields (`audioMatch`, `stylePack`, `provenance`, `panel.shotType`, `panel.cameraAngle`, `panel.lighting`, `panel.entityIds`, `render.videoFileName`) to `null` / derived values.
   - Look for `.mp4` motion sidecars in `renders/<renderStem>.mp4` if `videos/` does not exist.
2. **Reading v2 in a legacy v1 reader**:
   - Legacy Storyweave v1 builds (`BookBundleArchive.extract`) explicitly check `formatVersion > BookBundle.currentFormatVersion` (`1`) and throw `BookBundleArchiveError.unsupportedFormatVersion(2)`, prompting the user to update the app.
   - Exporters targeting legacy v1 clients can emit a v1-compatible bundle by writing `book.json` with `formatVersion: 1` and including the audio file.

---

## 8. Downloadable examples

See [examples](examples/README.md) for complete archives and matching JSON files that
can be validated and opened independently of Storyweave Studio.
