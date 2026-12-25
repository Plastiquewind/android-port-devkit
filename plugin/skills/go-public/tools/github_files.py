"""Keep a port's issue forms, issue workflows, pull request template and labels the same as in every other port.

usage: python github_files.py check  [--labels] [PORT ...]   compare, change nothing; exit 1 on a difference
       python github_files.py write  [PORT ...]              write the files in the port's working tree
       python github_files.py labels [PORT ...]              create or correct the labels on GitHub (needs gh)

PORT is a port repository's folder, the current one by default. The originals are in ../assets: github/ holds the files,
gpu-policy.json the sentences that depend on which GPUs the port supports, labels.json the labels. What differs from port
to port is read from the port itself:

- android/port.json: the repository (app.github), and the GPU policy: a distribution that offers a renderer of the kind
  "panvk" makes Mali GPUs experimental, otherwise only Adreno GPUs are supported.
- .github/port-texts.json: "priorities" (what the README's priorities name), "secondary" (what gets less attention) and
  "saves" (the folder on the device that holds the saves).

The README is only checked for the policy's opening sentence: its text is the port's own.
"""
import argparse
import difflib
import json
from pathlib import Path
import re
import subprocess
import sys

ASSETS = Path(__file__).resolve().parents[1] / "assets"
TEXTS = ".github/port-texts.json"
TEXT_KEYS = {"priorities", "secondary", "saves"}


class PortError(Exception):
    """The port lacks something the files are made from."""


def read(path):
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def policy_name(spec):
    offered = {mode for distribution in spec.get("distributions", []) for mode in distribution.get("renderers", [])}
    modes = spec.get("renderers", {}).get("modes", [])
    return "mali-experimental" if any(m.get("kind") == "panvk" and m["id"] in offered for m in modes) else "adreno-only"


def load(port):
    """The port's repository, the name of its GPU policy, and the value of every placeholder."""
    try:
        spec = json.loads(read(port / "android/port.json"))
        texts = json.loads(read(port / TEXTS))
    except FileNotFoundError as error:
        raise PortError(f"missing {error.filename}") from None
    except ValueError as error:
        raise PortError(f"android/port.json or {TEXTS} is not valid JSON: {error}") from None
    repository = spec.get("app", {}).get("github")
    if not repository:
        raise PortError("app.github is not set in android/port.json")
    if set(texts) != TEXT_KEYS or not all(isinstance(text, str) and text.strip() for text in texts.values()):
        raise PortError(f"{TEXTS} must hold exactly these texts: {', '.join(sorted(TEXT_KEYS))}")
    # The texts go into unquoted YAML values.
    if any(": " in text or " #" in text or "\n" in text or "TODO" in text for text in texts.values()):
        raise PortError(f"{TEXTS}: a text holds ': ', ' #', a line break or a TODO")
    name = policy_name(spec)
    policy = json.loads(read(ASSETS / "gpu-policy.json"))[name]
    return repository, name, {**policy, **texts, "repository": repository}


def fill(text, values):
    """Replace {{name}}. A list stands for whole lines; an empty one removes the line."""
    def lines(match):
        value = values[match[1]]
        return "".join(line + "\n" for line in value) if isinstance(value, list) else match[0]
    text = re.sub(r"^\{\{(\w+)\}\}\n", lines, text, flags=re.M)
    return re.sub(r"\{\{(\w+)\}\}", lambda match: values[match[1]], text)


def expected(values):
    root = ASSETS / "github"
    return {".github/" + path.relative_to(root).as_posix(): fill(read(path), values)
            for path in sorted(root.rglob("*")) if path.is_file()}


def wanted_labels(policy):
    return [label for label in json.loads(read(ASSETS / "labels.json")) if label.get("policy", policy) == policy]


def gh(*arguments):
    try:
        run = subprocess.run(["gh", *arguments], capture_output=True, text=True, encoding="utf-8", timeout=60)
    except FileNotFoundError:
        raise PortError("gh is not installed") from None
    if run.returncode:
        raise PortError(f"gh {arguments[0]} {arguments[1]}: {run.stderr.strip()}")
    return run.stdout


def wrong_labels(repository, policy):
    present = {label["name"]: label for label in
               json.loads(gh("label", "list", "-R", repository, "--limit", "200", "--json", "name,color,description"))}

    def same(label):
        found = present.get(label["name"])
        return found and (found["color"].lower(), found["description"]) == (label["color"].lower(), label["description"])
    return [label for label in wanted_labels(policy) if not same(label)]


def differences(port, policy, values):
    found = []
    for name, text in expected(values).items():
        path = port / name
        if not path.is_file():
            found.append(f"missing: {name}")
        elif read(path) != text:
            found.append("".join(difflib.unified_diff(read(path).splitlines(True), text.splitlines(True),
                                                      f"{name} (this port)", f"{name} (expected)", n=0)).rstrip())
    readme = read(port / "README.md") if (port / "README.md").is_file() else ""
    if "\n## Status and priorities\n" not in readme:
        found.append('README.md: no "Status and priorities" section')
    if values["readme"] not in readme:
        found.append(f"README.md: does not say {values['readme']} (GPU policy: {policy})")
    return found


def main(arguments=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("check", "write", "labels"))
    parser.add_argument("ports", nargs="*", type=Path, metavar="PORT")
    parser.add_argument("--labels", action="store_true", help="check: compare the labels on GitHub too")
    options = parser.parse_intermixed_args(arguments)
    failed = False
    for port in options.ports or [Path.cwd()]:
        title = port.resolve().name
        try:
            repository, policy, values = load(port)
            if options.command == "write":
                for name, text in expected(values).items():
                    path = port / name
                    if not path.is_file() or read(path) != text:
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(text.encode("utf-8"))
                        print(f"{title}: wrote {name}")
            elif options.command == "labels":
                for label in wrong_labels(repository, policy):
                    gh("label", "create", label["name"], "-R", repository, "--color", label["color"],
                       "--description", label["description"], "--force")
                    print(f"{title}: set label {label['name']}")
            found = [] if options.command == "labels" else differences(port, policy, values)
            if options.labels and options.command == "check":
                found += [f"label on GitHub is missing or differs: {label['name']}" for label in wrong_labels(repository, policy)]
        except PortError as error:
            found, policy = [str(error)], "unknown"
        failed = failed or bool(found)
        print(f"{title}: GPU policy {policy}, {'differs' if found else 'in line'}")
        for text in found:
            print("  " + text.replace("\n", "\n  "))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
