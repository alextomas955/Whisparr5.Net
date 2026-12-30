# Whisparr5.Net

C# SDK for Whisparr 5, generated from Whisparr's own OpenAPI spec.

Instructions that hold on one machine only go in `CLAUDE.local.md`, which git ignores.

## Upstream

Upstream is `Whisparr/whisparr-next`. That repository is Whisparr 5, and it is the only source of
truth for anything this library generates from. Its active branch is `develop`. Builds publish to
`ghcr.io/whisparr/whisparr` under the moving `v5-develop` tag and a `v5-develop-<version>` tag per
build. There is no v5 release channel yet.

`Whisparr/Whisparr-Eros` is Whisparr 3 and `Whisparr/Whisparr` is Whisparr 2. Neither is this
project's upstream. Do not read them to answer a question about v5 behaviour.

Two things make the wrong source look right, and neither is evidence.

- whisparr-next also serves a v3-compatible API. `/docs/v3/openapi.json` and `/api/v3` answer on
  a v5 instance. This library generates from `/docs/v5/openapi.json` only.
- The captured spec names the wrong repository itself. `info.license.url` in
  `spec/openapi.raw.json` reads `https://github.com/Whisparr/Whisparr/blob/develop/LICENSE`. That
  string is hardcoded in `src/NzbDrone.Host/Startup.cs` upstream and is not a pointer to follow.

`spec/PROVENANCE.json` is what settles which commit a question is about. It records the image the
spec was captured from, with its version and branch. Its `whisparrPackageVersion`
with a `v` in front is the tag of that build in `Whisparr/whisparr-next`.

## How Whisparr 5 produces its spec

Swashbuckle 10 builds the document at runtime. `src/NzbDrone.Host/Startup.cs` upstream registers
two documents, `v5` and `v3`, and serves them unauthenticated at `/docs/{documentName}/openapi.json`.
The filters in `src/NzbDrone.Host/OpenApi/` shape it. `OperationIds.FromRoute` derives every
`operationId` from the HTTP method and the route with the `api/vN/` prefix removed, so
`GET api/v5/tag/{id}` is `getTagById`. A route change upstream therefore renames a public method
here.

The docs endpoints are not served while the instance is in setup mode, which a fresh container is
not. Nothing in the repository holds a static copy of the spec, so the capture boots the image.

## Writing style

Write plainly, with one idea per sentence. Use a plain dash, never an em dash.

## Generated vs hand-written

Nothing under `src/Whisparr5.Net/` is ever hand-edited. That directory is openapi-generator output
and every edit inside it is destroyed on the next regeneration.

Customisation goes to one of three places instead:

- `generator/generate.py`, which corrects the generator's input before it runs. `prepare_spec`
  narrows the security requirement to the header. `repeat_list_parameters` edits the api template
  taken from the pinned image, so a list in the query repeats its name. It stops the run when the
  lines it replaces are not there. Both work around defects in the generator, and each names the
  upstream issue that would make it unnecessary.
- `Directory.Build.props` at the repo root, which owns target frameworks, language version,
  nullable, the warning policy, the deterministic-build flags and all NuGet package metadata.
- A hand-written directory outside the generated tree.

That directory is `src/hand-written/`, and the XML documentation comments in it are the reference
for what it holds. One join makes it real: `src/Whisparr5.Net/Whisparr5.Net.csproj`
carries the `Compile` glob that pulls the directory into the library assembly. Without that glob,
files there compile into nothing while the build stays green and every test passes against
generated code alone. The glob lives in the library csproj and deliberately not in
`Directory.Build.props`, which would also compile those sources into the test assembly and define
every hand-written type twice.

`Directory.Build.props` sits at the repo root, which is outside every directory the generator writes to.
That is the property this repo currently has. The generator emits no props file at any setting,
measured against generator 7.25.0 by running it with `openapiGeneratorIgnoreList` removed entirely and listing
what it wrote: thirteen paths outside the five generated subdirectories, none of them a props file.
The props therefore survive a regeneration because they sit at a path the generator never writes
to, not because an ignore file protects them.

Two related facts a reader of this file needs.

- The `.openapi-generator-ignore` committed at the repo root is a record of what
  `openapiGeneratorIgnoreList` in `generator/gen-config.yaml` produced, never an input. Generation
  stages only the corrected spec, `generator/gen-config.yaml` and the corrected api template into a
  fresh root, so the generator never reads the committed file and a hand edit to it
  is discarded on the next run. Edit the config key instead.
- `useSourceGeneration` is left at its generator default of `false`. The reason is recorded in
  `generator/gen-config.yaml`.

## Regenerating

`generator/refresh.py` runs the whole pipeline and stops at the first failure, naming the step and
what to do about it: capture, generate, build. It needs Docker, Python 3 and both .NET SDKs. A
fresh restore fails on a package with a known vulnerability, direct or transitive.

```
python generator/refresh.py
```

With no arguments it re-verifies the digest `spec/PROVENANCE.json` records, and no committed file
changes. To move to a new Whisparr, resolve the moving tag to a digest and pass it:

```
docker buildx imagetools inspect ghcr.io/whisparr/whisparr:v5-develop --format "{{.Manifest.Digest}}"
python generator/refresh.py --image-digest sha256:...
python generator/record_refresh.py
```

`record_refresh.py` writes the Whisparr version into README.md, moves the package version when the
current one is already tagged, and adds the list of specification changes to CHANGELOG.md. Run it
once, before committing: it compares the working tree with the last commit.

`.github/workflows/refresh.yml` does all of this every day. It captures the build `v5-develop`
points at and stops if the specification matches the committed one or an open refresh pull request.
Otherwise it opens a pull request and starts the checks on it. It never merges and never tags.

Generation alone is `python generator/generate.py`. It stages its inputs into a temp root, runs the
pinned generator image there, then deletes the five generated subdirectories and copies the new ones
back. The build is what shows that no generated file is missing. It never
bind-mounts the repository: the generator does not prune, and a repository on a mapped drive is not
always bind-mountable, which Docker reports as an empty mount and exit 0.

To confirm a regeneration reproduces what is committed:

```
python generator/generate.py
git add -A -- src/Whisparr5.Net .openapi-generator .openapi-generator-ignore
git diff --cached --exit-code
```

Staging before diffing is required rather than tidy: a bare `git diff` reports nothing for an
untracked path, so a run that emitted a new file would pass an unstaged comparison. This is what
`.github/workflows/determinism.yml` runs on every push.

## Build and packaging

- A test or sample project needs three things in its csproj, and the first two were each found by
  a measured failure rather than by reading.
  - `<IsPackable>false</IsPackable>`. `PackageId` is set in `Directory.Build.props` and therefore
    applies to every project in the tree, so a second packable project claims the same package id.
  - `<PackageId>$(MSBuildProjectName)</PackageId>`. The packable flag alone is necessary and not
    sufficient: restore still fails with `Ambiguous project name 'Whisparr5.Net'`, because the
    inherited `PackageId` applies whether or not the project packs.
  - No `<TargetFramework>` element at all. `Directory.Build.props` sets the plural
    `TargetFrameworks`, and a project that also sets the singular one builds green while the test
    runner reports `No test is available`. That is a silent zero-test pass. Omit the element and
    let the project cross-target.
- Do not adopt central package management. The library csproj carries versioned `PackageReference`
  elements, and central package management turns each one into a hard `NU1008` error.

## Tests

There are two test projects. `test/Whisparr5.Net.UnitTests/` needs no Docker and is what a
per-change check should run. `test/Whisparr5.Net.IntegrationTests/` drives a pinned Whisparr
container through Testcontainers and skips itself when Docker is unreachable, so a machine without
Docker still gets a green build. Both sit outside `src/` deliberately, so the generator's sweep
cannot reach them, and neither is packed.

The generator writes no tests of its own. It does write
`[assembly: InternalsVisibleTo("Whisparr5.Net.Test")]` into `Client/ClientUtils.cs`, naming a
project this repo does not have and will not add. Tests therefore stay on the public surface. Do
not add a second `InternalsVisibleTo` and do not rename the test project to match that attribute.

Both test projects reference the library project and call `AddWhisparr5` directly. That coupling is
load-bearing: it is what turns a broken `Compile` glob into a build error instead of a green build
over a hand-written layer that was never compiled. Do not test through an intermediate abstraction
and do not copy hand-written sources into a test project.

## Secret hygiene

Nothing scans a commit for secrets here. This repo relies on `.gitignore` and on reading what you
stage. The tracked `.gitignore` covers `.planning/`, `.serena/`, `.claude/settings.local.json`,
`CLAUDE.local.md`, `*.nupkg`, `*.snupkg`, `*.env`, `.env*`, `**/config.local.*` and `**/*.secret.*`.

## Commits

- Conventional Commits.
- No agent co-author trailer, no agent name, no planning content.
