#!/usr/bin/env python3
"""Move this SDK to a new Whisparr version, or re-verify the pinned one.

Runs the whole pipeline in order, stops at the first failure, and names the step that failed and
what to do about it. With no arguments it re-verifies the digest spec/PROVENANCE.json records: every
gate is exercised and no committed file changes.

--image-digest is forwarded to capture_spec.py only when supplied, and capture_spec.py otherwise
reads the recorded digest itself. Each step runs as its own process, so a child that fails arrives
here as an exit code rather than as a traceback.

    python generator/refresh.py --image-digest sha256:0123abcd...
    # Move to a new Whisparr image. Omit --image-digest to re-verify the pinned one.
"""

import argparse
import os
import subprocess
import sys

from _common import REPO_ROOT

GEN_DIR = os.path.dirname(os.path.abspath(__file__))
SOLUTION = os.path.join(REPO_ROOT, "Whisparr5.Net.slnx")


def script(name, *extra):
    return [sys.executable, os.path.join(GEN_DIR, name)] + list(extra)


def main():
    parser = argparse.ArgumentParser(description="Refresh Whisparr5.Net from a Whisparr image.")
    # A Whisparr 5 image digest. Omitted, the digest spec/PROVENANCE.json records is used.
    parser.add_argument("--image-digest", default="")
    args = parser.parse_args()

    capture_args = ["--image-digest", args.image_digest] if args.image_digest.strip() else []

    # Each step is what to run and the one thing a reader needs to know when it refuses.
    steps = [
        ("capture-spec", script("capture_spec.py", *capture_args),
         "The capture failed, or the identity assertion refused what came back. Check that the "
         "digest names a Whisparr 5 image and that Docker can pull and boot it. Nothing "
         "downstream ran."),
        ("generate", script("generate.py"),
         "A refusal over operationIds is a defect to report upstream rather than to patch here: one "
         "is missing, two operations share one, or one is not a C# identifier. A refusal over the "
         "api template means the generator image changed."),
        ("build", ["dotnet", "build", SOLUTION, "-c", "Release", "--nologo"],
         "The regenerated surface does not compile on both target frameworks. "
         "Directory.Build.props treats warnings as errors, so a new warning stops here too. A build "
         "that passes here is also what proves no generated file is missing. An NU19xx error is a "
         "vulnerable package, direct or transitive. Fix a compile error in generate.py or in the "
         "hand-written layer, never inside src/Whisparr5.Net/."),
    ]

    source = args.image_digest if capture_args else "the digest spec/PROVENANCE.json records"
    print("Refreshing Whisparr5.Net from " + source)

    for name, action, remedy in steps:
        print("==> " + name)
        sys.stdout.flush()
        code = subprocess.run(action).returncode
        if code != 0:
            print("ERROR: refresh stopped at {}, which exited {}.".format(name, code))
            print("  " + remedy)
            sys.exit(1)

    print("Refresh complete. All {} steps passed.".format(len(steps)))


if __name__ == "__main__":
    main()
