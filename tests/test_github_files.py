"""The go-public skill's GitHub files: what github_files.py writes for a port, and the issue form check's labels.

usage: python -m unittest discover -s tests   (needs PyYAML, and node for the labels)
"""
import contextlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import yaml

SKILL = Path(__file__).resolve().parents[1] / "plugin/skills/go-public"
sys.path.insert(0, str(SKILL / "tools"))
import github_files  # noqa: E402

ENDING = "; not supported by this port (only Adreno)"


def spec(mali, offered=True):
    modes = [{"id": "turnip", "kind": "turnip"}] + ([{"id": "mali", "kind": "panvk"}] if mali else [])
    return {"app": {"github": "example/ExampleGame"}, "renderers": {"modes": modes},
            "distributions": [{"id": "game", "renderers": [m["id"] for m in modes if offered or m["id"] != "mali"]}]}


class Port(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "android").mkdir()
        (self.root / ".github").mkdir()

    def make(self, mali, **texts):
        (self.root / "android/port.json").write_text(json.dumps(spec(mali)), encoding="utf-8")
        values = {"priorities": "Turnip, a controller", "secondary": "touch controls", "saves": "Android/data/com.example/files"}
        (self.root / ".github/port-texts.json").write_text(json.dumps({**values, **texts}), encoding="utf-8")
        policy = json.loads((SKILL / "assets/gpu-policy.json").read_text(encoding="utf-8"))
        opening = policy["mali-experimental" if mali else "adreno-only"]["readme"]
        (self.root / "README.md").write_text(f"# Game\n\n## Status and priorities\n\n{opening} More.\n", encoding="utf-8")

    def run_tool(self, *arguments):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = github_files.main([*arguments, str(self.root)])
        return code, out.getvalue()

    def form(self, name):
        return yaml.safe_load((self.root / f".github/ISSUE_TEMPLATE/{name}.yml").read_text(encoding="utf-8"))

    def field(self, name):
        return next(f for f in self.form("bug_report")["body"] if f.get("id") == name)["attributes"]


class Files(Port):
    def test_both_policies(self):
        for mali in (False, True):
            with self.subTest(mali=mali):
                self.make(mali)
                self.assertEqual(self.run_tool("check")[0], 1)
                self.assertEqual(self.run_tool("write")[0], 0)
                self.assertEqual(self.run_tool("check")[0], 0)
                fields = {f.get("id"): f for f in self.form("bug_report")["body"]}
                self.assertFalse({"device", "version", "gpu", "renderer"} & set(fields))
                self.assertTrue(fields["diagnostics"]["validations"]["required"])
                self.assertIn("Android/data/com.example/files", self.field("save")["description"])
                for path in (self.root / ".github").rglob("*"):
                    if path.is_file() and path.suffix in (".yml", ".md"):
                        self.assertIsNone(re.search(r"(?<!\$)\{\{|OWNER/NAME|TODO", path.read_text(encoding="utf-8")), path)
                        if path.suffix == ".yml":
                            yaml.safe_load(path.read_text(encoding="utf-8"))

    def test_check_changes_nothing_and_shows_the_line(self):
        self.make(True)
        self.run_tool("write")
        path = self.root / ".github/ISSUE_TEMPLATE/bug_report.yml"
        path.write_text(path.read_text(encoding="utf-8").replace("Screenshots help.", "Edited."), encoding="utf-8")
        before = path.read_bytes()
        code, out = self.run_tool("check")
        self.assertEqual((code, path.read_bytes()), (1, before))
        self.assertIn("Edited.", out)

    def test_line_endings_do_not_count(self):
        self.make(False)
        self.run_tool("write")
        path = self.root / ".github/ISSUE_TEMPLATE/config.yml"
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(self.run_tool("check")[0], 0)

    def test_readme_must_state_the_policy(self):
        self.make(False)
        self.run_tool("write")
        (self.root / "android/port.json").write_text(json.dumps(spec(True)), encoding="utf-8")
        self.assertIn("README.md: does not say", self.run_tool("check")[1])

    def test_unusable_texts(self):
        for texts in ({"saves": "TODO"}, {"saves": "a: b"}, {"saves": ""}, {"extra": "x"}):
            with self.subTest(texts):
                self.make(False, **texts)
                self.assertEqual(self.run_tool("write")[0], 1)
                self.assertFalse((self.root / ".github/scripts").exists())

    def test_labels(self):
        self.make(False)
        self.run_tool("write")
        wanted = [{k: v for k, v in label.items() if k != "policy"} for label in github_files.wanted_labels("adreno-only")]
        self.assertNotIn("gpu-mali", [label["name"] for label in wanted])
        self.assertIn("gpu-mali", [label["name"] for label in github_files.wanted_labels("mali-experimental")])
        wrong = [dict(label, description="old") if label["name"] == "gpu-unsupported" else label for label in wanted]
        calls = []

        def fake(*arguments):
            calls.append(arguments)
            return json.dumps(wrong)
        with mock.patch.object(github_files, "gh", fake):
            code, out = self.run_tool("check", "--labels")
            self.assertEqual((code, len(calls)), (1, 1))
            self.assertIn("gpu-unsupported", out)
            self.run_tool("labels")
        self.assertEqual([c[:3] for c in calls if c[1] == "create"], [("label", "create", "gpu-unsupported")])


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class IssueForm(Port):
    script = SKILL / "assets/github/scripts/issue_form_check.mjs"

    def labels(self, mali, body, offered=True):
        return self.check(mali, body, offered)[0]

    def check(self, mali, body, offered=True):
        """The labels the check would add to a new issue and the comment it would write, from its dry run."""
        manifest = self.root / "AndroidManifest.xml"
        manifest.write_text('<manifest xmlns:android="x"\n    package="com.example.port">\n</manifest>', encoding="utf-8")
        event, port = self.root / "event.json", self.root / "android/port.json"
        port.write_text(json.dumps(spec(mali, offered)), encoding="utf-8")
        event.write_text(json.dumps({"issue": {"number": 7, "body": body, "author_association": "NONE"}}), encoding="utf-8")
        run = subprocess.run(["node", str(self.script), "check"], capture_output=True, text=True, encoding="utf-8", timeout=60,
                             env=dict(os.environ, DRY_RUN="1", GITHUB_REPOSITORY="example/example", GITHUB_TOKEN="none",
                                      GITHUB_EVENT_PATH=str(event), PORT_SPEC=str(port),
                                      PORT_MANIFEST=str(manifest)))
        self.assertEqual(run.returncode, 0, run.stderr)
        comments = [json.loads(found)["body"] for found in re.findall(r"POST issues/7/comments (\{.*\})", run.stdout)]
        return ([label for found in re.findall(r"POST issues/7/labels (\{.*\})", run.stdout) for label in json.loads(found)["labels"]],
                "".join(comments))

    @staticmethod
    def report(gpu="Adreno (TM) 740 (Qualcomm); Vulkan=1.3", package="com.example.port"):
        return f"Package: {package}\nVersion: 0.2.1 (20199)\nGame: The game\nABI: arm64-v8a\nGPU: {gpu}\nRenderer: gles\nLast error: none"

    @staticmethod
    def body(report, happens="It stops."):
        values = {"Existing issues": "- [x] yes", "One problem per issue": "- [x] yes", "Project priorities": "- [x] yes",
                  "What happens": happens, "Diagnostic report": f"```text\n{report}\n```", "Save file": "_No response_"}
        return "\n\n".join(f"### {name}\n\n{value}" for name, value in values.items())

    def test_gpu(self):
        mali, other = "gpu-mali", "gpu-unsupported"
        cases = [("Adreno (TM) 740 (Qualcomm); Vulkan=1.3", None), ("not checked", None),
                 ("Mali-G78 (ARM); Vulkan=1.1" + ENDING, mali),
                 ("Immortalis-G715 (ARM); Vulkan=1.3; experimental support in this port", mali),
                 ("Samsung Xclipse 940 (Samsung)" + ENDING, other),
                 ("PowerVR B-Series BXM-8-256 (Imagination Technologies)" + ENDING, other)]
        for line, label in cases:
            for panvk in (True, False):
                with self.subTest(line=line, panvk=panvk):
                    want = other if label == mali and not panvk else label
                    self.assertEqual(self.labels(panvk, self.body(self.report(line))), ["needs-triage"] + ([want] if want else []))

    def test_panvk_that_no_distribution_offers(self):
        self.assertEqual(self.labels(True, self.body(self.report("Mali-G78 (ARM)")), offered=False), ["needs-triage", "gpu-unsupported"])
        self.assertEqual(github_files.policy_name(spec(True, offered=False)), "adreno-only")

    def test_diagnostic_report(self):
        report = self.report()
        for text in (report, report.replace("\n", "\r\n"), "  " + report.replace("\n", "\n  "), "Device: A phone\n" + report,
                     "launcher does not open", "The launcher doesn't open, Example Phone 3"):
            with self.subTest(good=text):
                self.assertEqual(self.check(True, self.body(text)), (["needs-triage"], ""))
        self.assertEqual(self.labels(True, self.body("see below", happens=report)), ["needs-triage"])
        crash = "The game crash report\nVersion: 0.2.0\nDevice: A phone\nRenderer: gles\n\nNative crash: SIGSEGV"
        for text in ("", "latest", ".", "the game does not open", crash, self.report(package="com.other.port"),
                     report.replace("GPU:", "Gpu"), report.split("\nGPU")[0]):
            with self.subTest(bad=text):
                labels, comment = self.check(True, self.body(text))
                self.assertEqual(labels, ["needs-triage", "needs-form"])
                self.assertIn("**Copy diagnostic report**", comment)
                self.assertIn("keep it and add the diagnostic report below it.", comment)
                self.assertNotIn("fields are empty", comment)
        self.assertEqual(self.labels(True, self.body(crash + "\n\n" + report)), ["needs-triage"])

    def test_feature_request_and_missing_fields(self):
        feature = "\n\n".join(f"### {name}\n\n- [x] yes" for name in
                              ("Existing issues", "One request per issue", "Project priorities", "Request"))
        self.assertEqual(self.labels(True, feature), ["needs-triage"])
        labels, comment = self.check(True, self.body(self.report(), happens="_No response_"))
        self.assertEqual(labels, ["needs-triage", "needs-form"])
        self.assertIn("fields are empty: What happens.", comment)
        self.assertNotIn("Copy diagnostic report", comment)
        self.assertEqual(self.labels(True, "It stops."), ["needs-triage", "needs-form"])

    def test_required_fields_are_in_the_forms(self):
        self.make(True)
        self.run_tool("write")
        source = self.script.read_text(encoding="utf-8")
        for name, form in (("bug", "bug_report"), ("feature", "feature_request")):
            block = re.search(name + r": \{\s*detect: .*?required: \[(.*?)\]", source, re.S).group(1)
            fields = {field["attributes"].get("label") for field in self.form(form)["body"]}
            self.assertLessEqual(set(re.findall(r"'([^']+)'", block)) | ({"Diagnostic report"} if name == "bug" else set()), fields)


if __name__ == "__main__":
    unittest.main()
