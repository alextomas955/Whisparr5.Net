#!/usr/bin/env python3
"""Regenerate the Whisparr5.Net client tree from the committed spec, using the pinned generator.

Two things are corrected on the way in, both because the generator's C# generichost templates do
not follow the specification: the security requirement and the lists in the query. The committed
spec stays exactly what Whisparr served.

Generation runs in a temporary root and never bind-mounts the repository. The generator writes into
the root it is given and never prunes, and a repository on a mapped drive may not be
bind-mountable, which Docker reports as an empty mount and exit 0.

A failure after the old tree is deleted leaves the repository incomplete. Run this again, or
restore the tree with git.

    python generator/generate.py
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from _common import REPO_ROOT, die, write_json_lf

# openapi-generator-cli 7.25.0. By digest and never by tag, so a retagged image cannot change this
# library's public surface.
DEFAULT_IMAGE_DIGEST = "sha256:2ab0a9680222de65dc9d3baf861aa02b99e1b80c211d8221ebf3ae8f8a102524"
# The generated tree is these five subdirectories, not src/Whisparr5.Net itself: the hand-owned
# csproj sits beside them and survives every run.
GENERATED_SUBDIRS = ("Api", "Client", "Extensions", "Logging", "Model")
# Where the generator looks for the generichost api template, under both its own template tree and the
# templateDir that generator/gen-config.yaml names.
API_TEMPLATE = os.path.join("libraries", "generichost", "api.mustache")
HTTP_METHODS = ("get", "put", "post", "delete", "options", "head", "patch", "trace")


def prepare_spec(document):
    """Narrow the security requirement to the header, and refuse an operationId that would be renamed.

    Whisparr declares its header and query schemes at the root, which is the OpenAPI spelling for
    "either one". generichost applies every declared scheme, so the document as served puts the key
    in the query string of every request, where it reaches access logs (openapi-generator issue
    24138). Operations that are anonymous carry their own empty security list and keep it.
    """
    document["security"] = [{"X-Api-Key": []}]

    # The generator invents a name for an operation whose id is missing or is not an identifier, and
    # still exits 0. That renames public API without failing the build. Duplicate ids need no check
    # here, because validateSpec in generator/gen-config.yaml refuses them.
    unusable = [
        "    {} {} carries {!r}".format(method.upper(), path, operation.get("operationId"))
        for path, item in document["paths"].items()
        for method, operation in item.items()
        if method in HTTP_METHODS
        and not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", operation.get("operationId") or "")
    ]
    if unusable:
        die(
            "ERROR: REFUSED - {} operations carry an operationId the generator cannot use "
            "verbatim, so it would name those methods itself. Report it upstream. The repository "
            "was not touched.".format(len(unusable)),
            *unusable
        )
    return document


def repeat_list_parameters(template):
    """Correct the api template so a list in the query repeats its name, once per value.

    The generichost template joins every list with commas, whatever the spec declares
    (openapi-generator issue 17991). Whisparr declares its lists with the OpenAPI default, form with
    explode. It refuses joined numbers and reads joined strings as one value.
    isCollectionFormatMulti is the generator's own flag for a parameter declared that way.
    """
    # The required and the optional parameters are written by separate lines of the template.
    for value in ("{{paramName}}", "{{paramName}}.Value"):
        line = ('parseQueryStringLocalVar["{{baseName}}"] = ClientUtils.ParameterToString('
                + value + ");\n")
        if template.count(line) != 1:
            die(
                "ERROR: REFUSED - expected this line once in the generator's {} and found it {} "
                "time(s). The repository was not touched.".format(API_TEMPLATE, template.count(line)),
                "    " + line.strip(),
                "  Read how the template now writes a list in the query. Drop this correction if it "
                "repeats the name, and update it if it does not.",
            )
        start = template.index(line)
        indent = template[template.rindex("\n", 0, start) + 1:start]
        template = template.replace(indent + line, "".join(indent + text for text in (
            "{{#isCollectionFormatMulti}}\n",
            "foreach (var valueLocalVar in " + value + ")\n",
            '    parseQueryStringLocalVar.Add("{{baseName}}", ClientUtils.ParameterToString(valueLocalVar));\n',
            "{{/isCollectionFormatMulti}}\n",
            "{{^isCollectionFormatMulti}}\n",
            line,
            "{{/isCollectionFormatMulti}}\n",
        )))
    return template


def main():
    parser = argparse.ArgumentParser(description="Regenerate the Whisparr5.Net client tree.")
    parser.add_argument("--image-digest", default=DEFAULT_IMAGE_DIGEST)
    args = parser.parse_args()

    image = "openapitools/openapi-generator-cli@" + args.image_digest
    pkg_dir = os.path.join(REPO_ROOT, "src", "Whisparr5.Net")
    stage = tempfile.mkdtemp(prefix="whisparr5-generate-")
    # The image runs as uid 0. On a Linux runner that makes every directory it creates inside the
    # bind mount root-owned, and the cleanup below then cannot unlink under them.
    user_args = [] if os.name == "nt" else ["--user", "{}:{}".format(os.getuid(), os.getgid())]

    def run_generator(*command):
        # encoding is pinned because text=True alone decodes with the locale codec, and this image
        # emits bytes that cp1252 on a Windows console cannot decode.
        run = subprocess.run(
            ["docker", "run", "--rm"] + user_args + ["-v", stage + ":/local", image] + list(command),
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if run.returncode != 0:
            print((run.stdout or "") + (run.stderr or ""))
            print("ERROR: REFUSED - the generator exited {} for {}. The repository was not "
                  "touched.".format(run.returncode, image))
            sys.exit(run.returncode)

    print("Generate Whisparr5.Net client -> " + pkg_dir)
    print("  - image " + image)

    try:
        # --- 1. Stage the inputs ---
        for directory in ("spec", "generator", os.path.join("templates", os.path.dirname(API_TEMPLATE))):
            os.makedirs(os.path.join(stage, directory))
        with open(os.path.join(REPO_ROOT, "spec", "openapi.raw.json"), encoding="utf-8") as handle:
            write_json_lf(os.path.join(stage, "spec", "openapi.json"), prepare_spec(json.load(handle)))
        shutil.copy2(os.path.join(REPO_ROOT, "generator", "gen-config.yaml"), os.path.join(stage, "generator"))

        # The template comes out of the pinned image on every run, so there is no copy in this
        # repository to fall behind it. Only the corrected file is put in templateDir. The generator
        # reads every other template from inside the image.
        run_generator("author", "template", "-g", "csharp", "--library", "generichost",
                      "-o", "/local/image-templates")
        with open(os.path.join(stage, "image-templates", API_TEMPLATE), encoding="utf-8", newline="") as handle:
            template = repeat_list_parameters(handle.read())
        with open(os.path.join(stage, "templates", API_TEMPLATE), "w", encoding="utf-8", newline="") as handle:
            handle.write(template)

        # --- 2. Generate ---
        run_generator("generate", "-c", "/local/generator/gen-config.yaml")

        # --- 3. Replace, never merge ---
        # Copying over an existing directory keeps the files the new one does not have, so a file
        # the spec no longer implies would survive and compile. Nothing else in the staged tree is
        # copied.
        generated = [os.path.join("src", "Whisparr5.Net", name) for name in GENERATED_SUBDIRS]
        for path in generated + [".openapi-generator"]:
            shutil.rmtree(os.path.join(REPO_ROOT, path), ignore_errors=True)
            shutil.copytree(os.path.join(stage, path), os.path.join(REPO_ROOT, path))
        shutil.copy2(os.path.join(stage, ".openapi-generator-ignore"), REPO_ROOT)
        print("Done. " + pkg_dir)
    finally:
        shutil.rmtree(stage, ignore_errors=True)


if __name__ == "__main__":
    main()
