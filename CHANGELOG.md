# Changelog

Every release of Whisparr5.Net is recorded here, newest first. The stability policy the version
numbers refer to is at the bottom of this file and does not move.

## 0.5.0

Regenerated against Whisparr 5.0.0.609 (`v5.0.0-develop.609`).
Names are the ones the specification uses.

Added:

- `ImportExclusionReason`: value `networkExclusion`.
- `ImportExclusionType`: value `network`.

## 0.4.0

Regenerated against Whisparr 5.0.0.582 (`v5.0.0-develop.582`).
Names are the ones the specification uses.

Breaking:

- `IMovieApi.GetMovieAsync` takes `foreignId` before `stashId`. Both are strings, so a call that
  passes `stashId` by position still compiles and sends the value as `foreignId`. Pass it by name.

Fixed:

- A list with two or more values in the query now works. The client joined the values with commas
  under one name. It now repeats the name for each value, as in `eventType=3&eventType=4`. This
  covers every list parameter on `blocklist`, `history`, `manualimport`, `moviefile`, `queue`,
  `rename`, `statistics`, `wanted/cutoff` and `wanted/missing`.
- Some of those calls returned wrong results instead of an error. Whisparr refused joined numbers
  with 400. It read a joined list of strings, such as `movieTitle`, as one value, and read some
  joined enum values as a different one: `queued,paused` was taken as `downloading`. If you passed
  two or more values to one of these before 0.4.0, do not rely on what came back.
- An empty list is now left out of the query. It was sent as a name with no value, which Whisparr
  refuses for a list of numbers or enum values.

Changed:

- `GET /api/v5/movie`: parameter `tmdbId`.
- `GET /api/v5/movie`: parameter `tpdbId`.
- `GET /api/v5/movie`: parameter `stashId`.
- `GET /api/v5/movie`: `description` is now "Exact-id lookups return a 0-or-1 element array and hit indexed MovieMetadata columns.\nKeyset paging walks the library in stable ascending Movies.Id order with a bounded read per page;\nwhen more rows exist, the next cursor is returned in the X-Next-Cursor response header.\nA lookup parameter or a paging parameter (cursor/limit) is required, and the two modes cannot be combined.".
- `GET /api/v5/movie`: `summary`.

Added:

- `GET /api/v5/movie`: parameter `foreignId`.
- `GET /api/v5/movie`: parameter `cursor`.
- `GET /api/v5/movie`: parameter `limit`.
- `ImportRejectionReason`: value `runtimeMismatch`.
- `ImportRejectionReason`: value `corruptFile`.
- `ImportRejectionResource`: property `expectedRuntime`.
- `ImportRejectionResource`: property `foundRuntime`.

## 0.3.0

Regenerated against Whisparr 5.0.0.531 (`v5.0.0-develop.531`).
Names are the ones the specification uses.

Removed:

- `GET /api/v5/blocklist`: parameter `movieIds`.
- `GET /api/v5/wanted/cutoff`: parameter `movieIds`.
- `GET /api/v5/history`: parameter `movieIds`.
- `GET /api/v5/wanted/missing`: parameter `movieIds`.
- `GET /api/v5/movie`: parameter `excludeLocalCovers`.
- `GET /api/v5/queue`: parameter `movieIds`.

Changed:

- `GET /api/v5/movie`: `description` is now "Look up movies by TMDB ID, TPDB ID, or Stash ID. A lookup parameter is required."

Added:

- `GET /api/v5/blocklist`: parameter `movieTitle`.
- `GET /api/v5/blocklist`: parameter `movieTitleOp`.
- `GET /api/v5/wanted/cutoff`: parameter `movieTitle`.
- `GET /api/v5/wanted/cutoff`: parameter `movieTitleOp`.
- `GET /api/v5/history`: parameter `movieTitle`.
- `GET /api/v5/history`: parameter `movieTitleOp`.
- `GET /api/v5/wanted/missing`: parameter `movieTitle`.
- `GET /api/v5/wanted/missing`: parameter `movieTitleOp`.
- `GET /api/v5/queue`: parameter `movieTitle`.
- `GET /api/v5/queue`: parameter `movieTitleOp`.
- Schema `ImportRejectionReason`.
- `ImportRejectionResource`: property `reasonType`.
- `ManualImportResource`: property `possibleMovieIds`.
- `PerformerResource`: property `sceneProgress`.
- `StudioResource`: property `sceneProgress`.

## 0.2.0

Released 2026-12-25. Regenerated against Whisparr 5.0.0.470 (`v5.0.0-develop.470`).

Breaking:

- `HostConfigResource.WhisparrValidateRuntimeLimit` is removed. Whisparr replaced it with three
  limits, one per media type: `WhisparrValidateRuntimeMovieLimit`,
  `WhisparrValidateRuntimeSceneLimit` and `WhisparrValidateRuntimeJavLimit`.

Added:

- `ITaskApi.PutSystemTaskByIdAsync`, for `PUT /api/v5/system/task/{id}`.
- `TaskResource`: `DefaultInterval`, `IsConfigDrivenInterval`, `TimeZone`, `WindowStart` and
  `WindowEnd`.
- `MediaManagementConfigResource.AllowMultiFileMovies`.
- `UpdateResource.Repository`.
- `ImportListType.Tpdb`. Version 0.1.0 throws `NotImplementedException` when it reads an import
  list of this type from a 5.0.0.470 instance.

No operation was renamed.

## 0.1.0

Released 2026-12-06. The first version, generated against Whisparr 5.0.0.320
(`v5.0.0-develop.320`).

- Covers every operation in Whisparr's `/api/v5` OpenAPI document, with method names taken from the
  `operationId` Whisparr assigns each one.
- Targets `net8.0` and `net10.0`, with an assembly and an XML documentation file shipped for each.
- One registration entry point, `AddWhisparr5`, which validates the base URL and the API key and
  registers nothing until both pass.
- One typed error, `Whisparr5ApiException`, carrying the status, the route template, the request
  URI and the raw body, and distinguishing a failed request from a success with no readable body.
- `EnsureSuccess` classifies a response, which the generated success accessor does not.
- `CommandApi.SendCommandAsync` sends a command with its arguments, which the specification does
  not describe.

## Public API stability policy

Version numbers follow semantic versioning, and what they apply to is the public API surface of
the `Whisparr5.Net` package: the hand-written entry points, and every generated API interface,
method signature and model type the package exposes.

**While the major version is 0, that surface is not frozen.** A minor release may rename, change or
remove a public member. In practice this means you should pin an exact version rather than a range,
and read this file before you move.

### A specification refresh can rename a public method

This is the clause that matters most, because it is the one that can break a consumer without
anyone deciding to break it.

Method names in this library are the operation identifiers the specification assigns, taken at
generation time. They are not pinned by a committed map. A Whisparr release that renames an
operation therefore renames the corresponding public method here.

What that does to your build is concrete: it stops compiling, at your own call site, with an error
saying the name no longer exists. It is not a silent behaviour change and it is not deferred to
runtime.

When it happens:

- The rename moves the minor version component while the major version is 0, and will move the
  major component once the major version reaches 1.
- The changelog entry lists every rename, with the old and the new name. A refresh is never
  summarised as a version bump alone.

### How you find out

Two ways, and both are meant to reach you before you upgrade.

- The changelog entry for the release, above. It names every rename by name.
- The refresh itself. Moving to a new Whisparr version arrives in this repository as a pull
  request that shows the regenerated tree, rather than as a direct commit to the default branch, so
  the renamed methods are visible in a diff before they are ever released.
