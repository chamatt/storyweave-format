# StoryWeave Open Format

**A visual track for an audiobook.** StoryWeave synchronizes illustrations and live
lettering with audio. You can build a reader or exporter without StoryWeave Studio,
an account, or an AI model.

| Profile | File | Contents |
| --- | --- | --- |
| Bundle v2 | `.storyweave` | Audio, timed panels, and optional lettering and World Bible data |
| Sidecar v2 | `.swtrack` | The visual track only, bound to a separately supplied audio edition |
| Legacy v1 | `.storyweave` | Bundled audio with `book.json` or `demo.json` |

**Status:** v2 public review draft. Release tags version this documentation and toolset;
`formatVersion` versions the file format. This is not an IANA or standards-body endorsement.

- Read the [specification](storyweave-format-v2.md) and [JSON Schema](schemas/manifest.v2.schema.json).
- Download a [working sample](examples/README.md) and follow the [implementer checklist](CONFORMANCE.md).
- See [security](SECURITY.md), [file associations](MEDIA-TYPE.md), [version history](CHANGELOG.md), and [how to propose a change](CONTRIBUTING.md).
- The specification, schema, tools, and synthetic examples are [Apache-2.0](LICENSE).
  The license does not grant rights to third-party audio, artwork, fonts, or transcripts.

## Quick start

Python 3.10+:

```sh
python -m pip install -r requirements.txt
python tools/validate.py examples/bundle.storyweave
python tools/validate.py examples/track.swtrack --audio examples/fixture.mp3
python -m unittest discover -s tests -v
```

The checker validates structure and package references. It does not decode media,
assess synchronization quality, or certify third-party interoperability.
