# Changelog

All notable changes to the Altium Developer extension are documented here. The
format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

Versioning works as described in [CONTRIBUTING.md](CONTRIBUTING.md): releases are
published from version tags, odd minor versions as pre-releases and even minor versions
as stable. Entries here are grouped by stable version, not by individual pre-release.

Entries cover what the extension does and the documentation shipped with it.
Repository, CI and test-suite changes are not listed; see the git history for those.

This changelog starts at 0.4. Earlier versions were published without one; see the
git history for what changed in them.

## Unreleased

### Security

- The endpoint, client and environment settings (`graphqlEndpoint`, `clientId`,
  `authEndpoint`, `tokenEndpoint`, `actionWaitEndpoint`, `redirectUri`, `scopes`,
  `environments` and `activeEnvironment`) are now read from user settings only.
  Previously a repository's `.vscode/settings.json` could set them, and opening it sent
  your stored access token to a host of its choosing the next time the side panel
  loaded, without asking you to sign in. If you set any of these in workspace settings,
  move them to your user settings.
- Local run, debug and **Install Script Dependencies** are disabled in an untrusted
  workspace, and the workspace's `altium365.pythonPath` and `altium365.extraEnv` are
  ignored until you trust it. Previously opening a repository could choose the
  interpreter and environment variables for your next local run, which receives your
  access token in `ALTIUM365_TOKEN`.
- The `altium365.environments` default now contains only `Prod`. Other environments
  are no longer shipped in the extension; add any you need in your user settings.

## 0.5

### Added

- `SECURITY.md`, `CODE_OF_CONDUCT.md`, issue and pull request templates, and this
  changelog.
- Contributor documentation covering build, run, test and pull request expectations.

### Changed

- `README.md` now points at the VS Code Marketplace for installation, documents the
  `clientId` and `activeEnvironment` settings, and lists the correct per-environment
  override keys and the side-panel-only commands.
- The extension now requires VS Code 1.101 or later, up from 1.85. 1.101 is the first
  release whose extension host runs Node.js 22, which the sign-in library already
  requires.
- Local script run and debug now require Python 3.10 or later, up from 3.8.1. Python
  3.8 and 3.9 are past end of life. Running, debugging or installing the script
  dependencies with an older interpreter stops with a message naming the interpreter and
  its version, instead of failing inside pip or at import time.
- The script dependencies are reinstalled when the configured interpreter's Python
  version differs from the one that installed them.
- Updated the bundled `altium_api` Python package to the version the Altium 365 sandbox
  runs. It adds the `altium_api.v1` API, which returns design data as typed pydantic
  models; `variant_name` and `variant_id` arguments to `load_project_data`, which load a
  single schematic variant; and `Pin.full_name`. Design data is now loaded through the
  current GraphQL API, and parameters without a name or value no longer raise an error.
- The script dependencies now use the same `gql`, `graphql-core` and `pydantic`
  versions as the Altium 365 sandbox, so a script behaves the same locally as it does in
  Altium 365. The dependencies are reinstalled on the first run after the update.

### Fixed

- Sign-in now fails straight away on a TLS certificate error, a DNS failure or an
  unreachable host, instead of retrying until it times out. An OAuth error returned to
  the sign-in callback, such as `access_denied`, is reported as that error instead of a
  generic missing-code message.

### Security

- Running a Python script locally now shows a cancellable progress notification, and
  cancelling it stops the script and its subprocesses. Previously a script that hung or
  looped had no stop control at all and kept running until VS Code exited.
- Closing VS Code stops any local script still running, and its subprocesses, instead
  of leaving them orphaned.
- The temporary parameters file written for each run is now readable only by the
  current user, and is deleted once the run ends, for Debug as well as Run. Previously
  every run left a world-readable `altium365-params-*.json` file in the system temp
  directory containing that run's test event values.
- The Python sandbox dependencies are pinned to tested ranges, so a local script run no
  longer resolves whatever `gql` and `requests` happen to be current. `gql` is held to
  the 4.x line, whose aiohttp transport verifies TLS certificates by default, and
  `requests` to 2.33.0 or later, which fixes GHSA-gc5v-m9x4-r6x2.
- Installing the Python sandbox dependencies now replaces `python/SandboxProcess/.deps/`
  instead of unpacking over it. `pip install --target` leaves an already-present package
  untouched, so every change to `requirements.txt` since the directory was introduced has
  been recorded as applied while the old versions stayed on disk.

- Signing out now revokes the refresh token at the authorization server before deleting
  the local copies, so it can no longer be used to mint new access tokens. Switching
  accounts or environments revokes the previous session's token the same way. Revocation
  is best-effort — sign-out still completes locally when the server cannot be reached.
  Access tokens already issued remain valid until they expire.
- Stored tokens now record the sign-in server that issued them, and are only ever sent
  back to that server. Previously, keeping the session when switching environments, or
  editing `altium365.activeEnvironment` by hand, sent the old environment's tokens to the
  new environment's sign-in and GraphQL endpoints, and signing in or out then revoked
  them at the wrong server. The extension now shows you as signed out in an environment
  that uses a different sign-in server, and revokes each token where it was issued. A
  session stored by an earlier version is assigned to the environment that is active
  when the extension first starts after the update.

## 0.4

### Added

- **Create Script** on an extension point: creates a Python script, assigns it to
  that extension point, and opens it for editing.

### Changed

- Authentication now uses the shared `@altium-developer/altium-auth` library instead
  of a bundled OAuth implementation.
- Updated the bundled `altium_api` Python package used by sandboxed scripts (design
  data access and ERC utilities).

### Fixed

- `npm run package` and `vsce package` now work on Windows; the build's clean step no
  longer depends on `rm -rf`.
- The assignment name shown for an extension point is now resolved correctly.
- Corrected the repository URL in the extension manifest.
