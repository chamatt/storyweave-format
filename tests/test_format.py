import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
from jsonschema import Draft202012Validator
from tools.validate import SCHEMA, validate

EXAMPLES=Path(__file__).resolve().parents[1]/"examples"

class FormatTests(unittest.TestCase):
    def fixture(self, *, base="bundle", change=None, extra=None, remove=None, directory="", store_manifest=False):
        path=Path(self.tmp.name)/"test.storyweave"
        suffix=".swtrack" if base=="track" else ".storyweave"
        with ZipFile(EXAMPLES/(base+suffix)) as src, ZipFile(path,"w") as dst:
            for info in src.infolist():
                if info.filename==remove:
                    continue
                data=src.read(info)
                method=info.compress_type
                if info.filename=="manifest.json":
                    if change:
                        m=json.loads(data); change(m); data=json.dumps(m).encode()
                    if store_manifest: method=ZIP_STORED
                dst.writestr(directory+info.filename,data,method)
            if extra: dst.writestr(extra,b"synthetic")
        return path

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_schema(self):
        Draft202012Validator.check_schema(json.loads(SCHEMA.read_text()))
    def test_bundle(self):
        self.assertEqual(validate(EXAMPLES/"bundle.storyweave"),"StoryWeave v1 bundle")
    def test_sidecar(self):
        self.assertIn("verified",validate(EXAMPLES/"track.swtrack",EXAMPLES/"fixture.mp3"))
    def test_unmarked_old_manifest(self):
        with self.assertRaisesRegex(ValueError,"format marker"):
            validate(self.fixture(change=lambda m:m.pop("format")))
    def test_wrapped(self):
        with self.assertRaisesRegex(ValueError,"missing root manifest"):
            validate(self.fixture(directory="Folder/"))
    def test_missing_art(self):
        with self.assertRaisesRegex(ValueError,"missing or empty asset"):
            validate(self.fixture(remove="renders/lantern-1.png"))
    def test_audio_in_sidecar(self):
        with self.assertRaisesRegex(ValueError,"bundled audio"):
            validate(self.fixture(base="track",extra="audio.mp3"))
    def test_wrong_audio(self):
        with self.assertRaisesRegex(ValueError,"fingerprint mismatch"):
            validate(EXAMPLES/"track.swtrack",EXAMPLES/"bundle.json")
    def test_duplicate_case_path(self):
        with self.assertRaisesRegex(ValueError,"ambiguous path"):
            validate(self.fixture(extra="renders/LANTERN-1.png"))
    def test_future_version(self):
        with self.assertRaisesRegex(ValueError,"unsupported formatVersion"):
            validate(self.fixture(change=lambda m:m.update(formatVersion=99)))
    def test_bad_active_render(self):
        with self.assertRaisesRegex(ValueError,"another panel"):
            validate(self.fixture(change=lambda m:m["panels"][0].update(activeRenderId=m["renders"][1]["id"])))
    def test_unknown_optional_member(self):
        self.assertEqual(validate(self.fixture(change=lambda m:m.update(futureExtension={}))),"StoryWeave v1 bundle")
    def test_bad_range(self):
        with self.assertRaisesRegex(ValueError,"invalid panels time range"):
            validate(self.fixture(change=lambda m:m["panels"][0].update(endSec=0)))
    def test_bad_manifest_compression(self):
        with self.assertRaisesRegex(ValueError,"manifest must use DEFLATE"):
            validate(self.fixture(store_manifest=True))
    def test_playhead_known_answers(self):
        m=json.loads((EXAMPLES/"track.json").read_text())
        def panel(t): return next((p["index"] for p in m["panels"] if p["startSec"]<=t<p["endSec"]),None)
        self.assertEqual([panel(t) for t in (0,0.999,1,1.999,2,5-4)],[0,0,1,1,None,1])
