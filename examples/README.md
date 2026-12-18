# Two Lanterns samples

A two-second, original synthetic cue track: two illustrations, two captions, no
third-party book, recording, fonts, or generated art.

| Download | Manifest | Expected result |
| --- | --- | --- |
| [Bundle](bundle.storyweave?raw=1) | [JSON](bundle.json) | Self-contained v2; plays bundled tone |
| [Sidecar](track.swtrack?raw=1) | [JSON](track.json) | v2 visual-only; pair with [sample MP3](fixture.mp3?raw=1) |
| [Legacy](legacy.storyweave?raw=1) | [JSON](legacy.json) | v1 bundle, `book.json` |

At track time 0 and 0.999 s the first lantern is active; at 1 and 1.999 s
the second is active; at 2 s neither is active. An edition with a verified four-second
added preamble places the second cue at local time 5 s (track time 1 s).

The MP3 is an ffmpeg-generated 440 Hz tone; no speech is intended. Container-level
audio duration can include codec padding. Media is distributed under the repository
license. Rebuild ZIPs using `python tools/build_examples.py`. Verify the checked-in
downloads with `sha256sum -c examples/SHA256SUMS` from the repository root.
