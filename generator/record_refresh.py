#!/usr/bin/env python3
"""Record a refresh in README.md, Directory.Build.props and CHANGELOG.md.

Run once after refresh.py and before committing. The specification changes are found by comparing
the working tree with the last commit, and are printed as well as written to the changelog.

    python generator/record_refresh.py
"""

import json
import re
import subprocess

from _common import REPO_ROOT, die, resolve_repo_path


def committed_json(path):
    return json.loads(subprocess.run(
        ["git", "show", "HEAD:" + path], cwd=REPO_ROOT, capture_output=True, check=True,
    ).stdout.decode("utf-8"))


def working_json(path):
    with open(resolve_repo_path(path), encoding="utf-8") as handle:
        return json.load(handle)


def replace_once(path, pattern, replacement):
    path = resolve_repo_path(path)
    with open(path, encoding="utf-8") as handle:
        text, count = re.subn(pattern, lambda _: replacement, handle.read())
    if count != 1:
        die("ERROR: expected one match for {} in {}, found {}.".format(pattern, path, count))
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def operations(spec):
    return {
        "{} {}".format(method.upper(), path): operation
        for path, item in spec["paths"].items() for method, operation in item.items()
    }


def spec_changes(old, new):
    changes = {"Removed": [], "Changed": [], "Added": []}

    def compare(before, after, label):
        """Report keys on one side only, and return the shared keys whose values differ."""
        changes["Removed"] += [label.format(key) for key in before if key not in after]
        changes["Added"] += [label.format(key) for key in after if key not in before]
        return [key for key in before if key in after and before[key] != after[key]]

    def compare_rest(before, after, name, handled):
        for key in sorted(set(before) | set(after)):
            if key not in handled and before.get(key) != after.get(key):
                # A description is shown because it can state a rule the schema does not. As JSON it
                # stays on one line.
                detail = "."
                if key == "description":
                    detail = " is now {}.".format(json.dumps(after.get(key), ensure_ascii=False))
                changes["Changed"].append("`{}`: `{}`{}".format(name, key, detail))

    before, after = operations(old), operations(new)
    for name in compare(before, after, "`{}`."):
        a, b = before[name], after[name]
        parameters = [{p["name"]: p for p in side.get("parameters", [])} for side in (a, b)]
        for key in compare(*parameters, "`" + name + "`: parameter `{}`."):
            changes["Changed"].append("`{}`: parameter `{}`.".format(name, key))
        if a.get("operationId") != b.get("operationId"):
            changes["Changed"].append("`{}`: operation `{}` renamed to `{}`.".format(
                name, a.get("operationId"), b.get("operationId")))
        compare_rest(a, b, name, ("parameters", "operationId"))

    before, after = old["components"]["schemas"], new["components"]["schemas"]
    for name in compare(before, after, "Schema `{}`."):
        a, b = before[name], after[name]
        properties = a.get("properties", {}), b.get("properties", {})
        for key in compare(*properties, "`" + name + "`: property `{}`."):
            changes["Changed"].append("`{}`: property `{}`.".format(name, key))
        compare(dict.fromkeys(a.get("enum", [])), dict.fromkeys(b.get("enum", [])),
                "`" + name + "`: value `{}`.")
        compare_rest(a, b, name, ("properties", "enum"))

    if not any(changes.values()):
        changes["Changed"].append("The specification outside its operations and schemas.")
    return changes


def next_version(version):
    """The version this refresh belongs to: the current one until it has been tagged."""
    tag = subprocess.run(
        ["git", "ls-remote", "--tags", "origin", "refs/tags/v" + version],
        cwd=REPO_ROOT, capture_output=True, text=True, check=True,
    ).stdout
    if not tag:
        return version
    major, minor, _ = version.split(".")
    return "{}.{}.0".format(major, int(minor) + 1)


def main():
    old = committed_json("spec/openapi.raw.json")
    new = working_json("spec/openapi.raw.json")
    if old == new:
        die("ERROR: the specification matches the last commit, so there is nothing to record.")
    provenance = working_json("spec/PROVENANCE.json")

    entry = "Regenerated against Whisparr {} (`v{}`).\nNames are the ones the specification uses.\n".format(
        provenance["whisparrVersion"], provenance["whisparrPackageVersion"])
    for heading, lines in spec_changes(old, new).items():
        if lines:
            entry += "\n{}:\n\n{}\n".format(heading, "\n".join("- " + line for line in lines))

    with open(resolve_repo_path("Directory.Build.props"), encoding="utf-8") as handle:
        version = re.search(r"<Version>([^<]+)</Version>", handle.read()).group(1)
    release = next_version(version)
    replace_once("Directory.Build.props", r"<Version>[^<]+</Version>",
                 "<Version>{}</Version>".format(release))
    replace_once("README.md", r"\*\*Whisparr [\d.]+\*\*",
                 "**Whisparr {}**".format(provenance["whisparrVersion"]))
    # A new version gets its own section above the current one. An untagged version already has a
    # section, and the entry goes at the top of it.
    current = "## {}\n".format(version)
    replace_once("CHANGELOG.md", "(?m)^" + re.escape(current),
                 "## {}\n\n{}\n{}".format(release, entry, current) if release != version
                 else "{}\n{}".format(current, entry))
    print(entry, end="")


if __name__ == "__main__":
    main()
