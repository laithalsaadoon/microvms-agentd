# Changelog

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versions are [semantic](https://semver.org/spec/v2.0.0.html); the wire contract in
`docs/PROTOCOL.md` is the public surface that versioning applies to.

## Unreleased

The next release's entries are fragments in `changelog.d/`, a file for each issue and type,
and `mise run changelog:draft` prints them as this section will read. At release,
`mise run release:prepare X.Y.Z` writes them in below as that version and removes them.
CONTRIBUTING.md, "Changelog", says how to write one.

<!-- towncrier release notes start -->

## [1.4.0] - 2026-12-25

### Changed

- **The documentation of `microvms_protocol::tunnel::close::IDENTITY_REFUSED` covers every
  refusal the daemon sends it for (#585).** The daemon closes with 4403 when the identity
  handshake fails and when the caller does not confirm the session; the documentation still
  called it one code for "all three" causes, a list that #585 removed.
- **The npm package's loader comes from @napi-rs/cli 3.10.9 (#748).** It exports the same
  names, and `index.d.ts` and the addons are byte-identical to 3.10.8's. Two loading paths
  changed: on FreeBSD ppc64, a platform this package publishes no addon for, the loader now
  looks for one before it fails; and when a package-level fallback swaps the native binding
  for a generated WASI loader, `__napiBindingTarget` reports that loader's flavor, where it
  reported `'native'`.
- **`SigstoreVerifier` checks the daemon release with `sigstore-verify` 0.16.0 (#749).**
  `sigstore-verify`, `sigstore-trust-root` and `sigstore-types` move from 0.15.0 to 0.16.0
  together, as the verifier takes the other two's types. The check is the same: the certificate
  chain to Fulcio, the SCT, the Rekor inclusion proof, checkpoint and SET, the release workflow's
  identity and issuer matched exactly, and the SLSA provenance predicate, offline against the
  embedded public-good trusted root, which 0.16.0 carries unchanged from 0.15.0. No source
  changes: the one breaking change in 0.16.0 is to `sigstore-trust-root`'s embedded signing
  config accessors, which this crate doesn't call.
- **`ARCHITECTURES` lists `X86_64` and `CHIPSETS` lists `INTEL`, as the Lambda MicroVMs service
  model has since 2026-11-05 (#758).** Both constants follow the model's enums, and
  `microvm constants --emit-json` prints the new values. Image builds still send `ARM_64`, the
  first entry, because agentd ships an aarch64 binary only. Both arrays grow from one
  element to two, so code that names the type `[&str; 1]` or destructures the array needs a
  change to build against this release.
- **The wrong-architecture and x86-rate refusals say this client builds ARM64 images only (#758).**
  The messages from `microvm doctor --binary`, the daemon preflight on every build path, and
  `RateTable::from_catalog` name the client, because the service lists `X86_64` on managed image
  `al2023-1` version 3 (us-east-1, 2026-11-09, API 2025-09-09). The refusals keep their error
  kinds and exit codes; only the message text differs.
- **The npm package's loader comes from @napi-rs/cli 3.12.0 (#793).** It exports the same
  names, and `index.d.ts` and the addon are byte-identical to 3.11.1's. One loading path
  changed: with `NAPI_RS_ENFORCE_VERSION_CHECK` set, the loader compares a per-platform
  package's version with SemVer build metadata (a `+...` suffix) removed, where it compared
  the whole string. This package ships its addons inside itself and names no per-platform
  package, so the loader reaches that check only after the bundled addon fails to load.

### Fixed

- **`microvm cost` and the bindings' cost reports no longer carry the stale-rates warning
  (#796).** The pinned us-east-1 rate table said it was retrieved 2026-08-07, and a table warns
  once it is more than 90 days old, so every report carried the warning. The AWS Pricing API
  (us-east-1, API version `2017-10-15`) returned the same rates on 2026-12-22 as on 2026-08-07,
  so the table now carries that date, and no rate and no estimate changes.
- **An event stream that packs many small events into one read no longer stalls the client (#797).**
  Wherever the client follows a command's output as it arrives, such as `microvm exec --stream`
  and `ExecHandle.stream()` in the Python and Node.js SDKs, it searched the rest of each read
  again for every event in it, so the time to parse one read grew with the square of the
  number of events it held. While it parsed, output, the idle timeout and cancellation all
  waited. Parsing a read now takes time in proportion to its size. The events delivered, their
  order and the 4 MiB ceiling on undelimited data are unchanged.
- **A token-mint reply that fails to parse no longer puts the token in the error (#797).** When
  the reply to `CreateMicrovmAuthToken` or `CreateMicrovmShellAuthToken` didn't match the shape
  this client reads, the error quoted the offending value and up to 512 characters of the body,
  and kept the parser's error as its cause, so the token could reach CLI output, a Python
  exception and its cause, or a JavaScript error message. The error now names the operation,
  where the parse failed and the reply's top-level member names with their JSON types, withholds
  every value, and has no parser cause. Its kind is unchanged.
- **Bringing files back from a VM skips every spelling of `.git` the host's filesystem opens as that directory (#797).**
  The `artifacts` of `microvm run <DIR>`, `Session.download_dir` in Python and `downloadDir` in
  Node.js never write under `.git`, because a workload could otherwise plant a file that git
  runs on your machine. The check compared the exact spelling only. A member whose name the
  host's filesystem resolves to the same directory was written when a glob selected it: a
  different letter case on a case-insensitive volume, which is the default on macOS and
  Windows, and on NTFS and HFS+ the other forms git itself refuses in a tree (trailing dots or
  spaces, a stream suffix, a backslash, the 8.3 short name, and ignored zero-width code
  points). All of them are now skipped on every host, like `.git`. Names that only start like
  it, such as `.gitignore`, `.github` and `.gitattributes`, are still written. A Linux host on
  a case-sensitive filesystem was not affected. If you run on macOS or Windows and bring files
  back with a broad glob into a directory that is a git repository, upgrade.
- **`microvm discovery` reads `--agent-token-file` and warns on a literal `--agent-token` (#797).**
  The command accepted `--agent-token-file` but never read the file, and failed with
  "--agent-token is required unless --name is given". It now takes the token from a protected
  file, or from stdin with `-`, and prints the same warning for a literal `--agent-token` that
  the other attached commands print.

## [1.3.0] - 2026-10-25

### Added

- **Region constants, `MEASURED_REGIONS` and `Region::is_measured` (#743).** `Region::US_EAST_1`,
  `US_EAST_2`, `US_WEST_2`, `EU_WEST_1` and `AP_NORTHEAST_1` replace the deprecated variants.
  `MEASURED_REGIONS` holds the 14 regions the Pricing API priced MicroVMs in on 2026-10-24, and
  `is_measured` says whether a region is one of them. Both bindings add `Region.measured()` and
  `is_measured` (`isMeasured` in Node.js), and `microvm constants` adds a `MEASURED_REGIONS` key.

### Changed

- **Every well-formed region name works, and the null-message diagnosis moved to the error the
  call produces (#743).** `--region`, `$AWS_REGION`, a project file's `region` and `Region.parse`
  in both bindings take any name of lowercase letters, digits and hyphens, such as
  `eu-central-1`. 1.2 refused every name outside five regions unless the caller opted in with
  `--unlisted-region` or `Region.unlisted`. A malformed name, such as one in capitals or with a
  trailing space, is still refused before any call, and the CLI exits 2. When a call in a region
  outside the 14 AWS was measured running MicroVMs in gets an `AccessDeniedException` with a null
  message, the error names the region's service availability as a cause to verify alongside the
  IAM policy. The region line of `preflight` and `doctor` passes for the 14 and is an advisory
  failure elsewhere. `microvm manifest` reports `--region` as a string with no `choices`.
- **The region docs and messages no longer claim that a region without MicroVMs always answers
  with a null-message `AccessDeniedException`, or that such a message rules out IAM (#743).** The
  CLI's suggestion for a credentials failure names both causes, a region without MicroVMs or an
  IAM denial of an implied action, and still says to check `--region` first. The error for a
  region the rate catalog has no line items for says the same.

### Deprecated

- **The closed list of five regions is deprecated (#743).** Deprecated starting in 1.3.0, and
  removable no earlier than 2.0.0, after at least six calendar months and two minor releases. In
  Rust, `Region`'s variants, from `Region::UsEast1` to `Region::Unlisted`, are deprecated along
  with `Region::unlisted`, `Region::is_supported` and `MICROVM_REGIONS`. Use the constants such as
  `Region::US_EAST_1`, `name.parse::<Region>()`, `Region::as_str`, `Region::is_measured` and
  `MEASURED_REGIONS`. 2.0.0 at the earliest makes `Region` a name with no variants, so a `match`
  on the variants stops compiling there. In both bindings, `Region.unlisted`, `Region.supported()`
  and `is_supported` (`isSupported` in Node.js) are deprecated, keep their 1.2 results, and raise
  a `DeprecationWarning` in Python; use `Region.parse`, `Region.measured()` and `is_measured`. In
  the CLI, `--unlisted-region` keeps its 1.2 behavior, taking a name without `--region`'s check,
  and prints a warning, and the `MICROVM_REGIONS` key of `microvm constants` keeps the five; use
  `--region` and `MEASURED_REGIONS`.

## [1.2.1] - 2026-10-23

### Changed

- **The Python package builds with PyO3 0.30 (#722).** `microvms.pyi` now types integer
  parameters as `SupportsIndex`, float parameters as `SupportsFloat | SupportsIndex`, and list
  parameters as `SupportsGetItem`, so a type checker accepts any argument with `__index__` or
  `__float__` that the package already took at runtime. Every call the earlier stub accepted
  still checks, and no return type changed. Module-level functions report their native
  module, `microvms.microvms`, as `__self__`, where they reported `None`.
- **`SigstoreVerifier` checks the daemon release with `sigstore-verify` 0.15.0 (#723).**
  `sigstore-verify`, `sigstore-trust-root` and `sigstore-types` move from 0.14.0 to 0.15.0
  together, since 0.15.0 is a breaking release of each and the verifier takes the other two's
  types. The check is the same: the certificate chain to Fulcio, the SCT, the Rekor inclusion
  proof, checkpoint and SET, the release workflow's identity and issuer matched exactly, and the
  SLSA provenance predicate, offline against the embedded public-good trusted root, which 0.15.0
  carries unchanged from 0.14.0. The crypto backend is now a feature of `sigstore-crypto`, so the
  manifest names `aws-lc-rs`, the backend 0.14.0 built in.

### Fixed

- **Concurrent daemon provisioning on Windows keeps both callers' installs (#717).** Two callers
  installing the same daemon version at once rename their verified bytes onto the same cached
  path, and Windows can refuse the second rename with `Access is denied` while the first one
  replaces the file. A caller whose rename is refused now uses the cached binary, or its record,
  when the file already holds exactly the bytes it verified; any other content keeps the error.

### Security

- **TLS certificate paths through the distrusted emSign intermediates are rejected (#728).** The
  CLI and both bindings verify AWS endpoints and a VM's tunnel through rustls-webpki, which
  0.103.15 left open to RUSTSEC-2026-0382 (CVE-2026-111943): the private keys of several emSign
  intermediate CAs are public, and a certificate path through one of them was accepted whenever
  the configured trust anchors allowed it. rustls-webpki 0.103.16 rejects a path that carries
  those keys whatever the anchors. The bundled root store, webpki-roots 1.0.10, had already
  dropped the emSign ECC Root CA - G3 in the 2026-10-20 dependency rollup (#726).

## [1.2.0] - 2026-10-18

### Added

- **Invocation contracts:** Parity checks now inventory public types, callable signatures, and inputs across Rust, the CLI, Python, and TypeScript. The command manifest also records argument aliases, arity, actions, delimiters, and positional indexes for consumers checking accepted calls.
- **Default parity checks cover strings, zero, omitted values, and TypeScript inputs (#570).**
  Published defaults are compared with their shared Rust owners. Optional override markers
  are explicitly recorded separately from the effective defaults selected by core.
- **The default daemon port has a shared protocol constant (#573).**
  `microvms_protocol::DEFAULT_AGENT_PORT` is also available through the existing
  client imports. The default remains 9000.
- **Discover the configured image user (#625).** Rust, CLI, Python, and Node clients can read authenticated image-user configuration without changing the published `Health` response. Older daemons report discovery as unavailable.
- **Preserve a wrapped Dockerfile's final user (#626).** Opt-in wrappers record the builder-resolved uid and primary gid for workload execs while keeping the daemon as root and retaining explicit image and request user precedence.
- **Verify the Box example on native ARM64 Linux (#628).** The hosted build records its source, toolchain, and binary digests, and the full live suite runs those binaries through the metadata probes and policy scenarios.
- **Expose launch retry and readiness observations (#674).** Sessions report control-plane attempt counts, total backoff time, and observed RUNNING and daemon-ready timestamps; launch failures include typed retry details.
- **Prefix cleanup:** add `ControlPlane.sweep` and `microvm gc --prefix` to discover or clean up a job's images and VMs, with exact-name or ARN keep lists, dry-run defaults, paced pagination, and confirmed cleanup reports.
- **Allow custom throttle retry budgets (#677).** Python and Node control-plane and sandbox constructors accept an optional attempt and elapsed-time budget while preserving the default behavior.

### Changed

- **Run records and VM history are reusable from the shared Rust client (#569).**
  The CLI uses the shared storage policies and file store without changing existing
  JSON records, history lines, or state directory locations.
  Ledger filenames that cannot be represented as Unicode remain untouched and are
  reported as unreadable, so they cannot alias another record during cleanup.
- **Strict formal verification is deferred (#571).** Coverage and guard-relation
  findings remain unresolved. The issue stays open, and this release makes no
  strict formal verification claim.
- **The ready-hook measurement past five minutes is deferred (#629).** The live suite
  still runs it and prints its result, and it records an inconclusive service outcome as
  a skip instead of failing the run. The issue stays open, and the platform notes keep
  their current entry.

### Fixed

- **VM listing timestamps:** preserve `startedAt` in Rust, Python, and Node list summaries so age-based cleanup can avoid a separate request for each VM.
- **The Box example's metadata route installs (#628).** `run.sh` names `/sbin/ip` in full, because an exec's PATH has no `/sbin`, so the example no longer stops with exit 13 at its first root command.
- **Share cached credential providers across clients (#670).** Reuse one credential chain per region for control-plane clients and image builds, refresh temporary credentials without a metadata request for every signed call, and preserve safe provider failure categories in Python exception causes and JavaScript diagnostics without exposing credential values.
- **Concurrent daemon provisioning keeps complete verified binaries (#671).** Each download and verification record owns its temporary file, so threads sharing a cold cache cannot truncate or rename each other's downloads.
- **Canceling `ensure_image_async` releases the Sandbox for cleanup (#672).** The Python Sandbox and AgentVm stop waiting without recording an image. A build already accepted by the service continues and can be joined by ensuring the same inputs again.
- **Clarify null-message access denials (#673).** Explain both IAM denials and unsupported regions for null-message HTTP 403 responses, using the request region and a CloudTrail lookup to guide diagnosis.
- **Correct the preflight IAM action hint (#676).** Service failures now recommend `lambda:ListManagedMicrovmImages`, so the suggested permission uses the IAM namespace.
- **Guest shutdown retries a procfs observation when a process disappears during its stat read.** A vanished row remains inconclusive, so shutdown still waits for a complete observation of an exited process group.
- **Python async calls drain their pending callbacks before interpreter shutdown (#700).** Completing or canceling an awaitable also waits for its in-flight Python wake, while shielded Rust work keeps its existing lifecycle behavior.

## [1.1.1] - 2026-10-15

### Added

- **An image can set the user an exec without `user` runs as (#595).** The daemon reads
  `AGENTD_DEFAULT_USER` from the image's environment at startup: a user name, or a uid as
  digits. A start request that omits `user`, from `exec` or `run --exec` alike, resolves it at
  each start to a row of the guest's `/etc/passwd`, by name or by uid, so a user an earlier exec
  created resolves on the next. The child gets that row's uid, primary gid, `HOME`, `USER` and
  `LOGNAME`, a uid included. A request's own `user` still runs as given, `root` and `0`
  included. If no row matches, digits included, each start without a `user` answers
  `400 unknown_user`, and the detail mentions the variable. Uploads don't follow the variable:
  what `PUT /v1/fs/tar` and `PUT /v1/fs/file` create stays root's. For a non-root default,
  the shared client stages uploads privately and transfers their ownership to that user.
  It then installs them with that user's privileges. Sync's in-guest deletions also run as that user. With the variable
  unset, nothing changes. Workload hook handlers still run as root. The agent recipe's
  `chown` of `/workspace` asks for uid 0 by number, so an image's default user can't make it
  fail. An image that sets the variable needs a client at this release or later: older clients
  leave uploads owned by root and send that `chown` with no `user`, so it runs as the default
  user and fails.
- **Opt-in exec capability policy (#599).** Images can set
  `AGENTD_DROP_EXEC_CAPABILITIES=true` to clear inheritable and
  ambient capabilities and remove selected high-privilege bounding bits before
  the daemon starts threads. Daemon permitted and effective privileges remain
  unchanged for operations such as identity repair. The mode defaults off and
  refuses startup if parsing, reduction, or verification fails.
- **Executions can opt into guest power-off after their original process group exits (#614).**
  Use `exec --poweroff-on-exit`, Python `poweroff_on_exit=True`, or Node
  `poweroffOnExit: true`. Clients require advertised daemon support; the daemon
  requires its own `CAP_SYS_BOOT` and never elevates the workload. Power-off waits
  until the group has no live members, ends other VM work too, and can race delivery
  of the start response or result. Platform idle suspension can pause the monitor.
  A terminal service state does not establish when billing stops.
- **Image reuse supports guest identity repair in both bindings (#616).** Pass
  `repairGuestIdentity` to JavaScript's `ensureImage`, or `repair_guest_identity` to
  Python's `ensure_image` and `ensure_image_async`. The option joins the image's content-addressed
  name, so repaired and unrepaired images are kept separate.
- **The npm package reports which addon its loader loaded (#620).** The package now builds its
  loader and declarations with @napi-rs/cli 3.10.8 in place of 3.8.2, and that loader exports
  `__napiBindingTarget`, which `index.d.ts` declares: `'native'` when it loaded one of the
  platform addons this package publishes. When `NAPI_RS_NATIVE_LIBRARY_PATH` points it at
  another generated loader, the value is the one that loader reports. Platform selection is
  unchanged.

### Deprecated

- **The identity-repair flag on an existing-image run is deprecated (#602).**
  Passing `--repair-identity` with an existing image to `microvm run` is deprecated
  starting in 1.1.1. This combination will be refused no earlier than 2.0.0, after at
  least six calendar months and two minor releases from this announcement. Build the
  image with `microvm build --repair-identity`, then run that image without the flag.

### Removed

- **Python 3.9 and 3.10 support ended (#624).** The Python package now requires
  CPython 3.11 or newer. The Python support policy follows CPython's lifecycle:
  minor releases may drop versions after CPython ends support for them. Python
  3.9 and 3.10 users can keep installing the latest compatible 1.0.x release.

### Fixed

- **A resume past the suspended window reaches the service (#597).** `Sandbox::resume` refused
  with `ERR_WINDOW_CLOSED` once `suspendedDurationSeconds` had passed since the sandbox's own
  `suspend()`, before any call. The service didn't hold an explicit suspend to that window:
  measured 2026-10-12 in us-east-1, two VMs suspended with `SuspendMicrovm`, under the idle
  case's own policy, resumed about 910 s into a 60 s window, and a third at 1283 s, so the
  client refused resumes the service honors. AWS doesn't promise that behavior, and the client
  no longer depends on either answer. The window ends a VM the idle
  policy suspended, and the service then refuses the resume with a `ValidationException`.
  `ERR_WINDOW_CLOSED` now reports that refusal, for a VM `GetMicrovm` reports TERMINATING or
  TERMINATED, with its state and `stateReason`, and the sandbox is TERMINATED after it. The
  mapping is core's `ControlPlane::resume`, so `microvm resume`, which exited `ERR_PLATFORM`
  (9) there, now exits `ERR_WINDOW_CLOSED` (8), and both bindings' `ControlPlane.resume` raise
  the same code. A VM a terminate or its maximum duration ended gets the same refusal, so the
  error names no cause, and it carries the service's refusal as its source.
- **#599** Fix capability-policy conformance checks to account for default identity
  repair and observe the daemon without requiring the child's dropped ptrace authority.
- **An existing-image run warns about an ineffective identity-repair flag (#602).**
  `microvm run --image <arn> --repair-identity` now warns on stderr that identity repair
  applies only when `run` builds the image, and directs callers to rebuild with
  `microvm build --repair-identity`. The command continues to use the existing image
  unchanged, including under `--quiet` and `--json`.
- **Resume observes platform idle suspension (#603).** `Sandbox::resume` now reads the service
  state when its local state is RUNNING, so it can resume a VM suspended by the idle policy
  and report `ERR_WINDOW_CLOSED` if the VM has ended.
- **Uploads are writable by the image's default user (#604).** The shared client
  stages uploads privately and transfers their ownership to that user. It then
  installs them with that user's privileges. Non-root uploads refuse symbolic links in
  destination paths; older root-default images retain direct uploads.
- **Default-user uploads work without `find` (#604).** Destination checks use a
  shell tree walk that includes hidden entries and filenames containing whitespace.
  Inherited Bash glob settings no longer affect those checks.
- **Exec cleanup includes workers whose main thread has exited (#605).**
  Kill, reap, and timeout escalation no longer stop after SIGTERM when a zombie
  thread-group leader still has live workers. These processes remain visible in
  `/v1/procs` until their workers exit.
- **Keep live conformance credentials valid through cleanup (#605).** The workflow requests a two-hour AWS session for its 90-minute job so the suite and its cleanup can finish before credentials expire.
- **Verify branch quickstart with its matching release (#605).** Live verification loads the CLI version's matching release before AWS work, so an unpublished draft can be verified while the suite still uses source-built binaries.
- **Version-skew checks use the last published stable release (#605).** The conformance suite
  excludes drafts and unpublished tags from its compatibility baseline. Invalid publication
  metadata fails the check.
- **Sandbox launches poll readiness sooner (#615).** `Sandbox.run` and its Python and
  JavaScript bindings poll for RUNNING every second for the first three retries, then
  back off to the usual five-second interval. Explicit control-plane wait intervals
  retain their behavior.
- **An image build on Windows writes the same artifact as on Linux and macOS (#621).** zip
  recorded the host that ran the build in each entry's header, MS-DOS on Windows, so a Windows
  build of the same inputs made different bytes, against the artifact's promise of identical
  bytes on any host, and a reader that follows that record takes the entries' modes for DOS
  attributes: zip 9's reader gives the daemon `0o664`, without its execute bit. Every entry now
  records Unix as its host, whatever host builds it; Linux and macOS builds make the same bytes
  as before.
- **Port forwards handle HTTP/1 framing and keep-alive.** Chunked uploads and binary header values reach the upstream, conflicting content lengths receive 400, HEAD keeps its upstream length, and 204 carries no content length. Local request bodies are capped at 16 MiB; headers, idle connections, and unfinished bodies have a five-second deadline.
- **Port forwards stream response bodies as they arrive.** Server-sent events and long downloads reach the local client before the body ends. The exchange timeout bounds the response head and each gap between body reads, so an active stream can stay open beyond that timeout.
- **Tar extraction preserves a member linked to itself (#636).** Archives produced by
  listing a file twice no longer remove that file and fail with a missing-source error.
  The same-path case still checks that the source exists without traversing symlinks.

### Security

- **TLS connections use rustls 0.23.46 (#618).** The CLI and both bindings reach AWS endpoints
  and a VM's tunnel through rustls, which 0.23.45 left open to RUSTSEC-2026-0349: a
  network attacker who answers one handshake with a classical-only ServerHello makes later
  connections to that host name send only a classical key share, and a server that accepts it
  completes the handshake without post-quantum key exchange. The other three advisories fixed in
  the same release (RUSTSEC-2026-0346, -0347 and -0348) need a custom session store, Encrypted
  Client Hello or the `brotli` feature, which these packages don't use.

## [1.1.0] - 2026-10-15

This version was tagged but never published. Its [tag verification run](https://github.com/laithalsaadoon/microvms-agentd/actions/runs/38757839191)
failed before the suite and cleanup completed. The [tag](https://github.com/laithalsaadoon/microvms-agentd/tree/v1.1.0)
remains as the record of that attempt. Version 1.1.1 is the first published release carrying its intended changes.

## [1.0.1] - 2026-10-12

### Fixed

- **The daemon reports the release number as its version (#592).** The 1.0.0 `agentd` reported
  `0.1.0` in `GET /v1/health`, the `microvms-agentd-version` header, `/v1/schema`'s
  `daemon_version` and its startup log, because its crate version never moved with a release. It
  now carries the release number, and `release:tag` refuses a release whose daemon version
  differs from the tag. `PROTOCOL_VERSION` stays 2, so a client that compares only it proceeds
  as before.

## [1.0.0] - 2026-10-11

### Changed

- **Refresh source contract notes and CLI installation (#553).** The installation task uses the current crate directory. Source comments describe the split client layers, adoption, streaming output, and hook acknowledgment.
- **Publish the Node.js package as `microvms` (#553).** Installation commands and imports use the unscoped package name.
- **Document the stable public surfaces (#553).** The CLI, Python and Node packages, published Rust crates, and wire protocol now have a shared stability policy and deprecation window. Updated guides describe the supported workflows and link to the contract checks.
- **Release builds use fixed tool versions (#561).** The TypeScript declarations follow
  the pinned NAPI-RS generator and omit `__napiBindingTarget`, which the package loader
  does not export.

### Fixed

- **Redact run-hook debug output (#553).** The payload and its envelope retain field names while omitting token, environment, and identity values.
- **Describe the schema response as JSON (#554).** Its advertised media type matches the response the endpoint serves.
- **Bound client response and state handling (#559).** Disable HTTP redirect following, cap buffered responses, preserve release verification outcomes, resolve default state under an absolute user home, and reset incomplete verified TCP streams.
- **Bound daemon connection and hook processing (#560).** Hook envelopes have
  explicit size and collection limits; connections have admission, header-read,
  and idle bounds. Rejected request draining and handler output collection finish
  within their budgets. Archive file replacement preserves other hard links.
- **Use configured publishing forks and protected editor credentials (#562).** Publish background changes through configured forks with Actions disabled, require a protected password configuration for the remote editor, validate local forwarded Host headers, and render job text literally.
- **Bind verified tunnels to the guest port (#563).** Wire protocol 2 binds the version, route, and guest port to each session. It confirms the session before it dials the guest. Peers refuse protocol 1 verified handshakes. Upgrade the client and daemon as a pair. Rebuild old guest images before use.
- **CLI credential inputs (#564):** Read agent tokens and tunnel identity secrets from protected files or stdin, and recommend registered names for subsequent commands.
- **Validate JavaScript native class identity (#565).** Class arguments and getter receivers are checked against their declared native classes.

## [0.12.0] - 2026-10-10

### Added

- **`Sandbox.launch_image_arn` in Python and `Sandbox.launchImageArn()` in Node (#280).** Both
  bindings expose core's `Sandbox::launch_image_arn`: the image ARN `run` sent in `RunMicrovm`,
  with a bare name resolved, recorded before the call so a refused launch still names it. It is
  `None` (Node: `null`) until `run` has resolved an image, and on an adopted sandbox.
- **Native asyncio awaitables in the Python binding (#544, BIND-25, BIND-26, BIND-27).** Every
  Python method that calls AWS or the daemon has a twin with the same arguments and an `_async`
  suffix that returns a coroutine: `await Sandbox.create_async(region)`,
  `await sandbox.run_async(...)`, `await session.run_sync_async([...])`,
  `await handle.wait_async()`, `await preflight_async()` and the rest. A twin runs the future its
  blocking spelling runs, as a task on the binding's shared runtime, so the event loop never
  waits on the network and concurrent awaits overlap. `ExecStream` and `ByteStream` work with
  `async for`, and `Sandbox`, `AgentVm`, `KeepAwake`, `Tunnel` and `PortForward` with
  `async with`. Cancelling a read, wait, transfer or exec start aborts it; cancelling a lifecycle
  transition (a launch, an image build, a suspend, a resume or a teardown) lets it finish, so a
  cancelled launch still leaves its VM on the sandbox that started it. Built on PyO3's own
  coroutine support, with no new dependency.

### Changed

- **A cost report counts no suspend/resume cycle unless its caller names one, on every surface
  (#280).** `microvm cost` and `cost --estimate` defaulted `--cycles` to 1, so a report of a run
  that never suspended carried a snapshot write and read it never paid, while Python's and
  Node's `run_report` and `estimate_run` defaulted to none. A report claims only what the caller
  says happened, so each surface takes core's new `DEFAULT_REPORT_CYCLES`, zero, which the
  manifest publishes as `clientDefaults.reportCycles`. The residency comparison keeps its
  default of one cycle, `DEFAULT_RESIDENCY_CYCLES`, on every surface, since its per-cycle figure
  is the point: `cost --compare` with no `--cycles` still prices one, and a `--cycles` given
  feeds both the report and the comparison. A script that relied on the old CLI default passes
  `--cycles 1`. Python's `run_report`, `estimate_run` and `compare_residency` name core's
  constants, so the stub prints those defaults as `...`.
- **`SigstoreVerifier` checks the daemon release with `sigstore-verify` 0.14.0 (#523).**
  `sigstore-verify`, `sigstore-trust-root` and `sigstore-types` move from 0.13.0 to 0.14.0
  together, since 0.14.0 is a breaking release of each and the verifier takes the other two's
  types. The check is the same: the certificate chain to Fulcio, the SCT, the Rekor inclusion
  proof, checkpoint and SET, the release workflow's identity and issuer matched exactly, and the
  SLSA provenance predicate, offline against the embedded public-good trusted root, which 0.14.0
  carries unchanged from 0.13.0.

### Fixed

- **A credential failure during a proxy token mint is `ERR_CREDENTIALS` (#280).** A mint the
  control plane refused for the caller's identity was reported as `ERR_RETRYABLE` (exit 3), with
  a message saying the identical request may succeed. It keeps its credential class: exit 4
  on the CLI and `CredentialsError` in Python, and its message says the request fails the same
  way until the identity is fixed. A throttle or any other mint failure stays retryable.
- **`ControlPlane::list_microvms` lists each VM once (#280).** The service can return one VM on
  two pages of a `ListMicrovms` walk while VMs change state, and the listing concatenated the
  pages, so `ls --remote` and both bindings' `ControlPlane.list` could list a VM twice. A repeat
  keeps the place the VM was first listed and the entry read last, the newer reading of its
  state.
- **An ensured image's name covers the fields the service fixes at create (#280).**
  `ensure_image`, `build --reuse` and the agent recipes named an image for its artifact, base,
  base version and size alone, so a reuse could return an image built without the identity
  repair, `inherit_workdir`, hook timeouts or log destination the caller asked for. Those
  fields are part of the name's hash, and the hash's version moves to 2, so every ensured image
  is renamed once: the first ensure after upgrading builds a fresh image, and the old one is
  left for the caller to delete. Tags stay out of the name.

## [0.11.0] - 2026-10-02

### Added

- **`isRetryable(error)` in TypeScript, and `ErrorKind::retryable` in Rust (#256).** The
  TypeScript spelling of Python's `.retryable`: it reads the `ERR_*` code off `err.cause` and
  asks core, so the answer is the one a Python or Rust caller gets. It's `false` for a value
  this library didn't raise. `microvms_core::ErrorKind::retryable` is the rule
  `Error::retryable` reads.
- **`run`'s envelope reports `artifactUri` (#258).** The `s3://` URI of the artifact the image was
  built from: the caller's `--artifact-uri`, or the content-addressed key `run`'s build uploaded
  to or found through `ensure_image`. It's null for `run --image`, and a failure envelope carries it
  once it's known. A consumer reads the object from there rather than deriving the key, which
  moved with #258 from `<name>.zip` to `<name>/artifact.zip`.
- **`AgentVm.ensure_image` builds or reuses an agent VM's image in one call (#258).** In Rust,
  Python and TypeScript it is `Sandbox.ensure_image` over the agents' request: the image is
  returned at once when ready, waited on while building, rebuilt when failed, and the artifact
  is uploaded to `s3://<bucket>/<prefix>/<name>/artifact.zip` only when a build is needed.
  `EnsureImageRequest` also carries the create request's project files, pinned base version,
  logging, identity repair, `inherit_workdir` and hook timeouts, and
  `EnsureImageRequest::from_create` turns a create request into an ensure.
- **`exec --timeout-sec`, `exec --complete`, and `posixExitCode`, `notes` and `synthesized` on
  the exec envelope (#259).** `--timeout-sec SECONDS` sends the daemon's own deadline
  (`timeout_sec`), which `--timeout`, this process's wait, never did: past it the daemon ends
  the process group and the result reads `timedOut`, `posixExitCode: 124` and `ERR_TIMEOUT`.
  `--complete` waits the way the SDKs' `run_to_completion` does, through core's
  `CompletionPlan`: the client deadline is `--timeout-sec` plus `--client-grace` (core's
  `DEFAULT_CLIENT_GRACE`, 60 seconds, when omitted), and past it the group is killed and the
  result collected within the grace, or synthesized with `posixExitCode: 124`,
  `synthesized: true` and a note naming both failures when that fails too; any deadline that
  ended the command exits `ERR_TIMEOUT`. `--complete` conflicts with `--timeout`,
  `--kill-on-timeout`, `--stream`, `--detach` and `--poll`. Every exec shape, and
  `agent-prompt`, now reports core's `posixExitCode` (124 for a deadline, 128 plus the signal
  for another signal death, the exit code otherwise), `notes` (one line per condition that
  changes how the output reads, also printed in the human output) and `synthesized`.
  `microvms_core::session::ExecResult::deadline_ended` is the condition `posix_exit_code` reads
  for 124.
- **Directory transfer in core: `microvms_core::workspace` (#260).** The manifest, the diff and
  the incremental sync pass that `microvm sync` ran are core's now, over a `LocalTree` port the
  edges implement on the real filesystem (`DiskTree`): `Session::sync_manifest`,
  `Session::sync_dir(tree, dir, full, delete_timeout)` (one sync against the guest's manifest,
  or with `full` against none), `Session::sync_pass(tree, dir, baseline, delete_timeout)`
  (hash, diff, upload the changed
  members, remove the vanished ones with one in-guest `rm`, rewrite the guest manifest) and
  `Session::download_dir(tree, remote, globs, dir)`, which unpacks only the glob-selected
  regular files of the daemon's archive, never under `.git` and never outside `dir`. A local
  tree's failure is `ERR_INVALID_ARG` with a `WorkspaceError` source. `microvm sync`, `run
  <DIR>`, `agent-up` and `doctor`'s glob check call it, and their results don't change: the
  in-guest `rm`'s exec id is minted like any other, and `sync` prints what a pass did once it's
  done rather than before each step. The CLI no longer depends on `tar`, `globset`, `sha2` or
  `const-hex`.
- **Directory transfer in both bindings: `download_dir` and `sync_dir` (#260).** Python's
  `Session.download_dir(remote, local_dir, globs)` and Node's `downloadDir(remote, localDir,
  globs)` bring the regular files of a directory in the VM back, the ones the globs select,
  never under `.git` whatever the globs say and never outside the local directory; a symlink,
  a special file or a `../` member is skipped. Python's `Session.sync_dir(local_dir, *,
  full=False, delete_timeout=None)` and Node's `syncDir(localDir, { full, deleteTimeout })` sync
  a directory into `/workspace` once, uploading only what changed since the last sync and
  removing what's gone, and answer with a `SyncReport`. Both are core's `Session::download_dir`
  and `Session::sync_dir`, the ones `run <DIR>` and `microvm sync` use. `docs/EMBEDDING.md`'s
  harness sketch uses them where it pointed at the raw tar calls.
- **`Session.spawn` in Python, over a stdout and stderr split in core (#261).** It returns an
  `ExecProcess`: `stdout` and `stderr` iterate `bytes`, `wait()` reads the daemon's exec record,
  `kill()` can run twice, and `gaps` and `exec_id` are there too. It takes `run`'s keyword
  arguments and `ExecHandle.stream()`'s, plus `gap_policy`: by default a byte range the daemon
  evicted raises `PlatformError` from both iterators naming the range, and `gap_policy="event"`
  records it on `gaps` under the stream that followed it. The demultiplexing that was Node's
  (`session.spawn()`'s routing, gap attribution and gap policy) is core's
  `microvms_core::session::ExecHandle::split`, which both bindings read, with `GapPolicy`,
  `OutputGap`, `GapLog`, `Split` and `SplitItem` beside it. Node's `ExecProcess` behaves as it
  did; the gap error now ends "or read with the event gap policy" where it named
  `gapPolicy: 'event'`.
- **`Session.tunnel` and `Session.port_forward` (`portForward`) in Python and TypeScript, and
  the tunnel identity on launch (#263).** Each returns a running handle over core's loop, with
  `local_address`, `running` and `stop()`, which resolves with the report the CLI's envelope
  carries plus each connection that didn't end clean. `stop()` waits for open connections;
  given a timeout, it cuts the ones still open after it. Dropping a handle stops it and cuts its
  connections. `Sandbox.run(identity=True)` (`{ identity: true }`) generates a tunnel identity,
  `Sandbox.tunnel_identity` (`tunnelIdentity()`) returns it as the new `TunnelIdentity`, and
  `Session.tunnel(port, verify_identity=...)` (the third argument in TypeScript) proves each
  connection reaches that VM's daemon. `NameRecord.tunnel_identity` (`tunnelIdentity()`) reads a
  record's pair, and neither class prints the host seed. `microvm manifest`'s
  `clientDefaults.launch` carries `identity`, the default `run(identity=...)` restates.
- **Core serves a tunnel and a port-forward itself, the loops `microvm tunnel` and
  `microvm port-forward` now call (#263).** `microvms_core::session::serve::serve_tunnel` and
  `serve_forward` accept local connections until a stop future resolves, a connection limit is
  reached or the listener fails, serve each on a task of its own, hand each connection's end to
  a callback, and return a report with the counts the CLI's envelopes carry. A connection that
  fails never ends the loop. Both also serve a direct session: the tunnel goes through the
  daemon's relay with no proxy credential, and the forward goes to the endpoint's host at the
  guest port.
- **`Sandbox.preflight` and `Sandbox.managed_base_versions` in Python and TypeScript (#264).**
  `preflight` takes `build_image`'s arguments and raises the refusal `build_image` would, with
  no AWS call, so a caller who uploads its own artifact can check the request before the
  upload. `managed_base_versions` lists a managed base's versions (the new `ManagedBaseVersion`),
  the values a base-version pin takes, given the base's full ARN.
- **Image administration on the bindings' `ControlPlane` (#264).** Python and TypeScript can
  list images (`list_images`), delete one on its own (`delete_image`, with the teardown's
  retries and a `bool` answer), list a version's configuration and status
  (`list_image_versions`), retire or restore a version (`set_image_version_status` with
  `"ACTIVE"` or `"INACTIVE"`, checked against the readback), and inspect builds
  (`list_image_builds`, and `get_image_build` with the snapshot sizes). The results are the new
  `ImageSummary`, `ImageVersion` and `ImageBuild` types. A status other than the model's two
  spellings is refused by core before the call.
- **`base_image_version=` and `project_dir=` on the bindings' image calls (#264).** Python's
  `build_image`, `preflight` and `ensure_image` take both, and `build_artifact` takes
  `project_dir`; Node's `buildImage`, `preflight`, `buildArtifact` and `ensureImage` options take
  `baseImageVersion` and `projectDir`. The project directory is read by core's rule
  (`microvms_core::control::read_project_files`), the one `microvm build --project` now calls, so
  every surface refuses a directory without exactly one manifest+lockfile pair the same way. The
  CLI's refusals name a project directory instead of `--project`.
- **`microvm build --tag`, `--base-image`, `--inherit-workdir`, `--run-hook-timeout-sec` and
  `--build-hook-timeout-sec` (#264).** The CLI's `build` now takes the image options the
  bindings' `build_image` already takes. Tags (`KEY=VALUE`, repeatable) and both hook timeouts
  are checked by core's own rules at parse time. `--base-image` names the managed base and pairs
  it with the `--dockerfile`'s `FROM`. `--inherit-workdir` is refused before the upload when
  nothing declares a `WORKDIR`. `--reuse` carries them all.
- **`microvm image-versions`, `image-set-status` and `image-builds` (#264).** The CLI can list
  an image's versions with their status and configuration, retire a version (`INACTIVE`, which
  `RunMicrovm` refuses while running VMs keep running) or restore it (`ACTIVE`), and list a
  version's builds or read one with `--build-id` and its snapshot sizes. Each takes the image's
  ARN or its name, and the envelopes carry the service's readback in its own spelling;
  `image-set-status` fails when the readback doesn't carry the status asked for.
- **Line-range file reads on every surface (#265).** `GET /v1/fs/file` has taken `start_line`
  and `end_line` since v0.1.0, and no client sent them. Core's
  `Session::download_file_lines(path, start_line, end_line)`, Python's
  `Session.download_file(path, *, start_line=None, end_line=None)`, Node's
  `downloadFile(path, { startLine, endLine })` and `microvm cp vm:/path ./local --lines START:END`
  (either side may be empty) read lines 1-based and inclusive, sliced by the daemon, and an end
  past the last line reads through EOF. Line 0 and an end before the start are refused with
  `ERR_INVALID_ARG` before any request, by the rule the daemon applies
  (`protocol::fs::FileReadQuery::line_window`), in its words. `--lines` is refused with `--tar`
  and `--mode`, and on an upload. With no range, each read sends the request it always has.
- **Both bindings publish core's wait defaults (#266).** `session_constants()` (Python) and
  `sessionConstants()` (TypeScript) gain `defaultExecWaitSeconds`, `defaultReadyTimeoutSeconds`,
  `defaultLifecycleTimeoutSeconds` and `lifecyclePollIntervalSeconds`, the figures a wait uses
  when its caller leaves the timeout out. Python's stub prints a default named for a core
  constant as `...`, so this is where it's readable.
- **`prompt_sync` in core (#266).** `microvms_core::agents::prompt_sync(session, spec, task,
  options)` and `AgentVm::prompt_sync(agent, task, options)` start one task, wait for it and ack
  it, with `options.timeout` (core's `DEFAULT_PROMPT_TIMEOUT` when unset) as the daemon's budget
  and the wait at once. Python's `AgentVm.prompt_sync` and TypeScript's `AgentVm.promptSync`
  call it instead of composing the request and the wait themselves; they answer as before.
- **`WaitOpts::for_lifecycle(timeout)` in core (#266).** A lifecycle wait (launch, suspend,
  resume, terminate) with the caller's deadline, core's `LIFECYCLE_POLL_INTERVAL` and no stall
  probe. The app's own waits, the CLI's `suspend`/`resume`/`terminate` and both bindings'
  `wait_for_state` build their waits from it instead of restating those values, and
  `WaitOpts::for_launch()` is it at `DEFAULT_LIFECYCLE_TIMEOUT`. No wait changes.
- **An agent VM's default agents and its before-launch refusal come from core (#266).** Core's
  `agents::default_specs()` is the list an `AgentVm` carries when its caller names none (Claude
  Code alone), and `agents::launched_session` the refusal a call before `launch` meets; both
  bindings use them instead of their own copies. `agent_constants()` publishes the list as
  `default_agents` in Python and `defaultAgents` in TypeScript.
- **Python's `ControlPlane` has a `region` property, as TypeScript's does (#267).** It answers
  the `Region` the plane was built for.
- **Run-to-completion takes `reap_group_on_exit` in both bindings (#267).** Python's
  `Session.run_to_completion(reap_group_on_exit=)` and TypeScript's
  `runToCompletion(command, { reapGroupOnExit })` send it on the start request, as `run` does:
  the daemon signals the whole process group once the command's own child exits. It's off by
  default. TypeScript used to drop the option without a word.
- **A terminate can wait a given number of seconds for TERMINATED (#267).**
  `microvm terminate --wait-sec SECONDS` waits at most that long, and implies `--wait`, which
  keeps core's lifecycle default. Python's `terminate(wait_for_terminated=)` and TypeScript's
  `terminate({ waitForTerminated })`, on `Sandbox` and `AgentVm`, take a number of seconds as
  well as a boolean: `True` still waits core's default, and a number core can't read as a
  duration is refused before the teardown.
- **Every keepalive surface takes the count of retryable poll failures it tolerates (#267).**
  Python's `Session.keep_awake(tolerated_errors=)`, TypeScript's `keepAwake({ toleratedErrors })`
  and `microvm keepalive --tolerated-errors N` set core's `KeepAwake::tolerated_errors`: how many
  failures in a row it retries, a second apart, before it ends with the error. Left out, it's
  core's `DEFAULT_TOLERATED_ERRORS`, as before.
- **`microvm names` lists the name registry, and `--delete NAME` clears a name (#267).** The CLI
  registered names on `run --keep --vm-name` and released them only when a terminate was
  accepted, so a name whose VM ended some other way refused its reuse with no way to clear it
  but deleting a file. `names` lists each record without its agent token and identity seed, the
  redaction core's new `NameRecord::redacted_json` does; `--delete`, repeatable, refuses a name
  the registry doesn't hold before it deletes anything. Local files only, no AWS call.
- **`AgentVm.launch` takes `launch_env`, `shell` and `ready_timeout` in both bindings (#267),** as
  `Sandbox.run` does: the base environment for every exec, a shell-capable launch, and the wait
  for RUNNING. The wait for the daemon after it stays core's.
- **`microvm run --keep --no-wait` returns once the launch is accepted, and `microvm wait`
  finishes it (#269).** The run's envelope carries the endpoint, agent token and MicroVM id
  with the VM still PENDING, and `--vm-name` registers the name as usual. `wait`, given
  `--name` or that triple, adopts the VM and waits through core's new
  `Sandbox::wait_until_ready`: for RUNNING (up to `--timeout`, core's
  `DEFAULT_RUNNING_TIMEOUT`) and then for the daemon from PENDING, for the daemon alone from
  RUNNING, and it refuses a VM in any other state. `--no-wait` refuses an exec and sync mode,
  which need the VM answering.
- **`--cpus` and `--memory-mib` size a VM by its request on `run`, `build`, `cost` and
  `agent-up` (#269).** In place of `--memory`'s closed set of classes, they go to core's
  `SizeClass::from_request`, the SDKs' `SizeClass.from_request`, which picks the smallest
  class whose baseline covers the request (`--memory-mib 1500` selects 2048). On `run` they
  win over `memory` in microvm.toml as a typed `--memory` does, and a request no class
  covers is refused before any AWS call.
- **`microvm adopt` holds a `--name` record or a pasted triple to the service through core's
  `Sandbox::adopt` (#269).** As the SDKs' `Sandbox.adopt` does, it reads the VM's lifecycle
  from `GetMicrovm` and refuses a triple whose endpoint isn't the one the service reports for
  its id, an empty agent token, or a state this client doesn't know. The envelope is the
  adopted sandbox's view: the state, endpoint, image, state reason and idle window. It
  writes nothing.
- **`microvm egress-posture` answers the egress posture a launch would report, before it
  (#269).** It takes `run`'s egress flags, microvm.toml and region, merges them through
  `run`'s own merge, and answers core's `egress_posture_for`, as the SDKs'
  `egress_posture_for` does: `open`, `unsealed`, `best-effort` or `sealed` in `data.posture`,
  or the refusal the launch would raise. No AWS call and no credentials.
- **`microvm exists PATH` says whether a path exists in a running VM (#269),** as the SDKs'
  `Session.file_exists` does. Only the daemon's not-found answers `false`, any other refusal
  fails the command with its own code, and it exits 0 either way: the answer is `data.exists`.
- **`microvm dockerfile` prints core's other two Dockerfiles: `--wrap FILE` and `--agent AGENT`
  (#269).** `--wrap` appends the agentd stanza to a task Dockerfile, as the SDKs'
  `wrap_dockerfile` does, taking `--port`, `--workdir` and `--inherit-workdir`, and refusing
  what core refuses (no `FROM`, an unfinished last instruction). `--agent`, repeatable, prints
  the agent VM image's Dockerfile `agent-up` builds, as `AgentVm.dockerfile` does, with
  `--claude-version` and `--codex-version` pins. Both answer with the default stanza's keys.
- **The budget gate is core's, and both bindings have it (#270).** `microvms_core::cost::Budget`
  (a ceiling and an `OnBreach` judgement, which has no default) checks a report into a
  `BudgetVerdict`: whether the floor breaches the ceiling, whether that's a lower bound, the
  overage, and its renderings. `microvm cost --max-cost --on-breach` applies it, and
  Python's `check_budget(report, max_usd, on_breach)` and TypeScript's
  `checkBudget(report, maxUsd, onBreach)` return the same verdict. The CLI's budget line
  now reads ", and N line(s) are unpriced" where it had a dash.
- **Registering a record another machine wrote is core's, and both bindings have it (#270).**
  `microvms_core::names::import(store, record, session)` writes `record` only after the VM
  has answered one authenticated request over `session`, which must be attached with the
  record's own endpoint and token, and refuses a name another VM (or an unreadable file) holds
  before any request. `names::probe` and `names::import_probed` are its two halves; the proof
  one returns is what the other takes. `microvm attach` applies them, and Python's
  `NameRegistry.import_record(record, session)` and TypeScript's
  `NameRegistry.importRecord(record, session)` call `import`.
- **`StartRequest::new` and its `with_*` setters (#273).** `protocol::exec::StartRequest` has a
  builder: `StartRequest::new(exec_id, command)` sets every other field to the default the
  daemon gives a body that omits it, and `with_shell`, `with_cwd`, `with_env`, `with_user`,
  `with_group`, `with_timeout_sec`, `with_stdin`, `with_reap_group_on_exit` and
  `with_inherit_image_env` set the rest. Core, the CLI and both bindings build every request
  with it.
- **The client defaults the bindings and the CLI used to retype (#273).**
  `microvms_core::session::DEFAULT_EXEC_WAIT` (300 seconds, the wait for an exec and a
  one-shot `run_sync` when the caller names none), `microvms_core::cost::DEFAULT_RESIDENCY_CYCLES`
  (one) and `microvms_core::sandbox::LIFECYCLE_POLL_INTERVAL` (5 seconds, now public). The
  TypeScript defaults read all three and the Python ones read `DEFAULT_EXEC_WAIT`, with the
  same values as before.
- **`microvms-domain`, the rules and values with no I/O (#282, ARCH-6).** Sizing, the cost
  engine and its rate table, regions, the service constraints, name validation and the
  name record, the error kinds, the preflight report, the ELF checks, and the tunnel
  identity's derivation and pin moved out of `microvms-core` into a new published crate. Its
  `clippy.toml` refuses the std file, process, network, environment and clock calls and the
  clock and entropy calls of its own dependencies, and its dependency set and their features
  are asserted exactly, so nothing in it can read ambient state. Core
  re-exports every moved item at its old path (ARCH-1, amended), and
  `crates/microvms-core/tests/public_paths.rs` names every v0.10.0 path to keep it that way. The
  pure constructors are new: `CalendarDate::from_unix_secs` (it refuses a time past
  9999-12-31, such as a millisecond count), `NameRecord::new_at`,
  `LaunchIdentity::from_seeds` (public now, and it validates), and
  `names::resolve_record`. No behavior changes, and no AWS call changed.
- **`microvms_core::entropy`, the port every random value a launch mints comes from
  (#283).** Client-token nonces, log-stream discriminators, agent tokens and identity seeds
  are drawn from the control plane's `Entropy`, which is `OsEntropy` (the kernel pool)
  unless `ControlPlane::with_entropy` swaps it. An unavailable pool now refuses the create or
  the launch with an error instead of panicking. `control::token::create_token_with` and
  `run_token_with` take the source; `create_token` and `run_token` keep drawing from the OS
  pool. `session::exec_id_at` mints an exec id for a given wall time, and
  `SessionBuilder::with_clock` sets the clock a session's exec ids and default proxy auth
  read.
- **`microvms_core::adapters`, and a port-taking constructor for each type (#283).**
  `ControlPlane::from_ports` takes the transport, clock, entropy and an `Adapters`, the port a
  sandbox builds its session backend and its STS and S3 client through; `SystemAdapters` is
  the production one. `SessionBuilder::try_build` builds from exactly what was set and
  refuses a builder with no backend or clock, and `SessionBuilder::build_with` fills those
  from an `Adapters`. `ProxyAuth::with_clock` is the default refresh interval on a given
  clock. `control::context::from_dir` is the directory read behind `BuildContext::from_dir`.
  `sandbox::ControlPlaneMinter` is public, with `ControlPlaneMinter::new`, so an adapter that
  builds its own session doesn't need a copy of it. A sandbox's session now reads the plane's
  clock, which in production is the same tokio clock it read before.
- **The `test-support` feature and `microvms_core::testing` (#283).** The test doubles
  core's own tests use, for a dependent's `[dev-dependencies]`: `FakeControlPlane` and its
  response bodies, `TestClock`, `YieldingClock`, `SequenceEntropy`, `CountingMinter`, the
  recording HTTP backend `Recorder`, `TestAdapters`, and `testing::control_plane`.
  `FakeControlPlane::fail_credentials` scripts a credential chain that resolves nothing. The
  CLI's guards and core's integration tests use them in place of their own copies.
- **`microvms-app` and `microvms-edges`, and core as the composition root (#283, ARCH-1,
  ARCH-7, ARCH-8).** The use cases (the control-plane client, `Sandbox`, `Session`, the
  agent helpers, preflight, names and the ports) moved into `microvms-app`, which depends
  on no crate that performs network, AWS, filesystem, subprocess or entropy I/O. Its
  `clippy.toml` forbids the std and tokio file, network, process and stream calls and types,
  tokio's signals, the environment reads, the `SystemTime::now`, `SystemTime::elapsed` and
  `Instant::now` clock reads, and `std::thread::sleep`. The production
  port implementations (SigV4 over reqwest, the tunnel, the OS entropy pool, the tokio
  clock, the name file, the environment lookup and provisioning) moved into
  `microvms-edges`. `microvms-core` now holds only the prelude and re-exports, and every
  v0.10.0 path still resolves. `verify/arch/placement.toml` and
  `crates/microvms-cli/tests/dependency_direction.rs` pin each layer's dependencies and
  features exactly. Both new crates join the release's publish set, and their first publish
  is by hand, in dependency order after `microvms-domain`. No behavior changes.
- **Accessors the split needed (#283).** `ControlPlane::entropy` is public.
  `agents::prompt_request_with` takes the exec-id minter, `bedrock::BearerToken::new`
  wraps a key, `BuildContext::with_warnings` and `IgnoreRules::has_exceptions` are new,
  and `control::context::DAEMON_ENTRY`, `DOCKERFILE_ENTRY`, `IGNORE_FILES`,
  `control::transport::SIGNING_NAME` and `Call::body_bytes` are public. `Adapters::warn`
  reports a warning no caller is left to receive: a `Sandbox` dropped with its VM live warns
  through it, and `SystemAdapters` writes that to stderr as before.
- **The daemon release's verification policy and its ports (#284).**
  `microvms_app::provision` holds `fetch_release`, the order a fetch is proven in, written
  against a `ReleaseSource` (the asset, `SHA256SUMS`, and the attestation bundles for a
  digest, as `Bundles`: published, absent, or unreachable) and an `AttestationVerifier`, with `Signer::release` naming who must have signed.
  `microvms_core::provision` re-exports them beside the edges' implementations:
  `GitHubRelease` (reqwest), `SigstoreVerifier` (`sigstore-verify` 0.13 with its embedded
  public-good trusted root), `PolicyFetch`, which runs the policy over any source and
  verifier, and `HttpsFetch`, the shipped fetch over those two.
- **`microvms_core::env::process`, the process-environment lookup (#285).** The lookup
  `Region::from_env`, `FileNameStore::default_location` and the other resolvers take, in
  production. The CLI and both bindings pass it instead of each wrapping `std::env::var`,
  which their `clippy.toml` now bans along with the other environment reads,
  `std::process::Command` and `tokio::process::Command`. No behavior changes.
- **Every surface default is held to core's (#300).** `microvms_core::defaults::client_defaults()`
  names each default a surface can restate (the exec, readiness, lifecycle and prompt waits, the
  launch windows, the size classes, the agent port, the request types' switches), read from
  core's constants and request defaults, and `microvm manifest` publishes it as
  `data.clientDefaults`. `parity:check` maps every numeric CLI default and every numeric, `True`,
  `False` or named default in `microvms.pyi` to one of them through `[[default]]` rows in
  `verify/parity/capabilities.toml`, and fails on a default no row holds or one that differs
  from core's.
- **`$MICROVM_RELEASE_DIR` provisions the daemon from a release on disk, proven by the same
  attestation (#383).** With it set, a run with no binary reads release `<tag>`'s `agentd` and
  `agentd.sigstore.json` from `<dir>/<tag>/`, where `gh release download <tag> --dir` puts
  them, instead of downloading them from GitHub, and verifies the bundle against the release
  workflow at that tag as a download is verified. A directory without the bundle is refused,
  never checked against its `SHA256SUMS`, and a directory without the release is an error
  rather than a fall-back to GitHub. It lets a machine that can't reach GitHub provision a
  verified daemon, and it's how the live run that gates each release tests the draft release
  before anything is published.

### Changed

- **`--artifact-uri` refuses the flags it makes meaningless (#249). A usage error where
  these used to parse.** `build --reuse` with it: the reuse name is a hash of the local build
  inputs only, so an image built from a caller's object under it would later be handed to a
  plain `build --reuse` of the same binary as if it were that binary's image. `--dockerfile` on
  `run` and `build`, and `--project` on `build`: they only shape an artifact the CLI builds, and
  beside a caller's URI it builds none, so they were dropped with nothing said, and an unused
  Dockerfile could still fail the build's local checks. To keep a command that passed them,
  drop `--artifact-uri` and let the CLI build and upload, or drop the other flag and bake it
  into your own artifact.
- **A `--name` gets `Sandbox.from_name`'s answers for a disagreeing region and an illegal
  name (#251).** A `--region` or `--unlisted-region` that disagrees with the name's record
  used to win over the record; it's now refused with `ERR_INVALID_ARG` before any AWS call. A
  `--name` that breaks the name grammar (`a/b`, `mvm-1`) is now `ERR_INVALID_ARG` with the
  grammar's reason instead of `ERR_PRECONDITION` "no VM named"; the lifecycle commands still
  pass such an identifier through to the service. A script that passes the region it launched
  in beside `--name` is unaffected.
- **`Sandbox.run` returns once the daemon answers, on every surface (#254).** Core's
  `Sandbox::run`, and `wait_until_running` after a `run` that didn't wait, returned at RUNNING;
  only the CLI's `run` and `AgentVm.launch` also waited for the daemon, each on its own. Now core
  waits for RUNNING and then polls health until the daemon answers, so the first exec after a
  launch doesn't meet the moment the endpoint's proxy path still refuses connections. `run`
  returns later by that poll, and a daemon that never answers fails it with `ERR_TIMEOUT`, the
  VM left RUNNING. `ready_timeout` still bounds the RUNNING wait; the daemon wait after it is
  core's `DEFAULT_BOOTSTRAP_TIMEOUT`.
- **A cost report's defaults and JSON shape are core's, so every surface answers a plan alike
  (#255).** Python's and TypeScript's `estimate_run` label an estimate `"estimate"`, not
  `"plan"`, as `microvm cost --estimate` does, and `run_report` and `estimate_run` infer
  `launched` when it's left out (running time, or an image of non-zero size), where they
  assumed a launch: a plan of suspended time alone no longer carries a launch snapshot-read
  line. `CostReport.to_dict()` and `toJson()` now carry `size.headroomMib`, which only the CLI
  emitted. An explicit `launched` or `label` still wins, and the CLI's output is unchanged.
  In Rust, `microvms_core::cost` adds `DEFAULT_RUN_LABEL`, `DEFAULT_ESTIMATE_LABEL`,
  `RunUsage::infer_launched`, `PlanUsage::infer_launched`, and `to_json` on `CostReport`,
  `LineItem` and `ResidencyComparison`.
- **A daemon 507 is `InsufficientStorage`, `ERR_PLATFORM` and not retryable, on every surface
  (#256).** The daemon answers 507 when a write would take the VM's disk under its reserve, and
  it picked 507 over 500 because a client retries a 500. Core read it as one more 5xx, a
  retryable `ServerError`, so Python's `.retryable` was `True` for a full disk, and `microvm cp`
  reported it as `ERR_RETRYABLE` while `sync` reported `ERR_PLATFORM` by matching the message.
  Now `wire_kind` (Python), `err.cause.cause.message` (TypeScript) and `data.kind` (the CLI)
  are `InsufficientStorage`, the code is `ERR_PLATFORM` and the exception `PlatformError`, and
  it isn't retryable. Every CLI command that writes into the VM (`cp`, `sync`, `run <DIR>`,
  `agent-up`) reports it with `data.diskUnderPressure: true` and the free-space remedy. Every
  other 5xx but 503 is still a retryable `ServerError`. A Rust source break, part of 0.11.0:
  `microvms_core::WireKind` isn't `#[non_exhaustive]`, so a `match` over it that names every
  variant needs an arm for `InsufficientStorage`, and `WireKind::ALL` is a `[WireKind; 14]`.
- **Every build refuses a daemon that isn't an aarch64 ELF before the upload (#257).** `run`,
  `build` and `agent-up` with an explicit binary, and `build_artifact`, `build_image` and
  `ensure_image` in Rust, Python and TypeScript, took the daemon's bytes as given, so an x86_64
  binary or a file that isn't an ELF at all was uploaded and built and failed as a run-hook
  timeout far into the build. Now they're refused with `ERR_PRECONDITION` (`PreconditionError`
  in Python) before any AWS call, naming what the bytes are and the `cargo build` that makes an
  aarch64 daemon. A build from `--artifact-uri` with no binary, whose artifact already holds its
  daemon, checks nothing. Code that passed placeholder bytes to a build call to get as far as AWS gets the
  refusal instead: pass a real aarch64 build.
- **`build --reuse`, `run`'s build and `agent-up` build through core's `ensure_image`, and the
  CLI no longer needs the AWS CLI to upload (#258).** The CLI kept its own reuse: a name hashed
  over the daemon and the Dockerfile alone, an artifact at `s3://<bucket>/<name>.zip` uploaded
  with `aws s3 cp`, and any image under the name returned as reused, a failed or still-building
  one included. Now the name is the one the bindings' `ensure_image` gives (it covers the base
  image, a pinned base version and the `--memory` size class too, so every `--reuse` and agent
  image name changes once and builds again), the artifact goes to
  `s3://<bucket>/[<--s3-key-prefix>/]<name>/artifact.zip` through core's signed, retried upload,
  a ready image is reused, one building is waited on, and a failed one is deleted and rebuilt.
  `build --reuse` gains `--s3-key-prefix` and `--force`, and `build`'s envelope reports
  `artifactUri`. A plain `build` keeps its name and its `s3://<bucket>/<name>.zip` key and
  uploads through core as well. `run --name X` now reuses `X-<hash12>` when its inputs are
  unchanged and reports `imageReused`; it deletes at teardown only an image it built. Old
  images and objects under the old names are left where they are.
- **An agent VM's image name covers its size class (#258).** `AgentVm.image_name`,
  `find_image` and `build_image` name the image the way `Sandbox.ensure_image` does: the
  artifact's content hash, the base image and the size class, so an image built at one size is
  no longer found for another. Every agent image name changes once: an image built before is
  not found under the new name and is built again, and the old one stays until you delete it. A
  pinned base version is now part of an ensured image's name too; an unpinned name is unchanged.
- **`microvm port-forward` serves connections concurrently (#263).** It served one connection
  at a time, so a slow request (a long poll, a first compile) held the browser's next one
  behind it. Each connection now has a task of its own, as `microvm tunnel`'s always did, and
  the envelope is the same.
- **`StartRequest` is `#[non_exhaustive]` (#273). A Rust source break in the published
  `microvms-protocol`, part of the same 0.11.0.** A struct expression outside the crate no longer
  builds (E0639), so a client can't pick its own default for a field it didn't mean to set,
  and a field the daemon adds reaches every client as its wire default. Build requests with
  `StartRequest::new(exec_id, command)` and the `with_*` setters. Reading the fields is
  unchanged, and so is the JSON on the wire. The Python and TypeScript APIs don't change.
- **Four methods moved to `microvms_core::prelude` (#282). A Rust source break, so the next
  release is 0.11.0.** `CalendarDate::today_utc`, `NameRecord::new`,
  `LaunchIdentity::generate` and `TunnelIdentity::initiator` read the clock or the OS
  random pool, which the domain crate can't do, so they're extension traits in core now:
  `CalendarDateExt`, `NameRecordExt`, `LaunchIdentityExt` and `TunnelIdentityExt`. Add
  `use microvms_core::prelude::*;` and the calls compile unchanged. The Python and
  TypeScript APIs don't change.
- **One `Clock` trait (#283). A Rust source break for anyone who implements it.** The
  control plane's `Clock` and the session's `Clock` are one trait, `microvms_core::clock::Clock`,
  still reachable at `control::Clock` and `session::Clock`. It carries `elapsed`, `sleep`,
  `unix_now` and a provided `today_utc`, and requires `Debug`. `control::SystemClock` is now
  a name for `session::TokioClock`, so the control plane's waits measure their deadlines on
  tokio's clock: the same monotonic time in production, and the simulated time under a
  deterministic simulator, where a wait over `std::time::Instant` never reached its deadline.
  `NameRecord` stamps and the prelude's `CalendarDate::today_utc` read the same clock.
- **The constructors that wire production I/O moved to `microvms_core::prelude` (#283). A
  Rust source break, part of the same 0.11.0.** `ControlPlane::new` and
  `ControlPlane::with_transport` (`ControlPlaneExt`), `Sandbox::new`, `Sandbox::adopt_in` and
  `Sandbox::from_name` (`SandboxExt`), `AgentVm::from_name` and `AgentVm::adopt_in`
  (`AgentVmExt`), `Session::connect`, `Session::attach` and `Session::direct`
  (`SessionExt`), `SessionBuilder::build` (`SessionBuilderExt`), `ProxyAuth::new`
  (`ProxyAuthExt`) and `BuildContext::from_dir` (`BuildContextExt`). Each wires the
  production transport, backend, clock, entropy or filesystem read into the type's
  port-taking constructor, with the same behavior as before. The async ones still return
  `Send` futures. `use microvms_core::prelude::*;` keeps every call compiling, and
  `crates/microvms-core/tests/public_paths.rs` checks each still resolves. The Python and
  TypeScript APIs don't change.
- **The daemon fetch no longer runs `gh` or `curl` (#284).** When `run`, `build`,
  `quickstart`, `agent-up` or a binding provisions `agentd`, it downloads the release asset
  over HTTPS and checks the release workflow's Sigstore attestation in-process: the
  certificate chain, the transparency log evidence, the signature over the asset's digest,
  the workflow identity at exactly the requested tag, and the SLSA provenance predicate. A
  machine without a `gh` login used to get only the checksum; it gets `attestation` now.
  The bundle comes from the release's `agentd.sigstore.json` asset, and from GitHub's
  attestations API when that asset can't be fetched, with `GITHUB_TOKEN` sent to the API
  when it's set. A bundle that doesn't verify still stops the fetch, and so does a release
  that answers it has none for the downloaded bytes (the bundle asset is a 404 and the API
  has no bundle, or the API says it has no attestation for the digest): every release that
  ships `SHA256SUMS` ships its bundle too, so a missing one means a replaced asset.
  `SHA256SUMS` is the proof only when no answer can be had at all (a connection failure, a
  rate limit, a server error). The release workflow now verifies the bundle it produced with
  the same verifier before it publishes the release, so a Sigstore change the embedded
  trusted root doesn't know stops the release rather than every client. v0.5.0 and v0.6.0
  are refused without `gh` too now: their attestations name the repository's former owner,
  which `gh attestation verify --repo` refuses as well.
- **`provision::ReleaseFetch`, `Runner`, `Subprocess` and `SubprocessFetch` are gone (#284).
  A Rust source break, part of the same 0.11.0.** They were the `gh` and `curl` fetch. Use
  `HttpsFetch` for the shipped fetch, or `PolicyFetch` over your own `ReleaseSource` and
  `AttestationVerifier` where a test scripted a `Runner`. `crates/microvms-core/tests/public_paths.rs`
  stops naming the four, and `tools/generate-public-paths.py` lists them as removed. The
  Python and TypeScript APIs don't change.

### Deprecated

- **The two constants named `DEFAULT_READY_TIMEOUT` are renamed (#254).** They named different
  waits: `sandbox::DEFAULT_READY_TIMEOUT` (300 s, for RUNNING) is now
  `sandbox::DEFAULT_RUNNING_TIMEOUT`, and `session::DEFAULT_READY_TIMEOUT` (120 s, for the daemon)
  is now `session::DEFAULT_BOOTSTRAP_TIMEOUT`. The old names stay for one release as deprecated
  aliases. Both bindings' `session_constants()` also publish `defaultRunningTimeoutSeconds`
  beside `defaultReadyTimeoutSeconds`, the daemon wait.

### Fixed

- **`run` and `build` no longer upload over a caller's `--artifact-uri` (#249).** With a bucket
  also set, by `--bucket` or `$MICROVM_BUCKET`, both commands built their own artifact and
  uploaded it to the caller's URI, replacing the object there, so the image was built from the
  CLI's bytes and not the caller's. A caller-supplied URI now means no upload whatever the
  bucket says, and a progress line names the bucket that went unused. With no binary given, no
  daemon is provisioned beside it either, so the build doesn't fetch a release asset it won't
  use, and `build`'s envelope reports `agentd: null` rather than a daemon the image doesn't
  hold. A build with a bucket and no `--artifact-uri` still uploads to `s3://<bucket>/<name>.zip`.
  A script that passed `--artifact-uri` with a bucket and never uploaded there itself relied on
  the bug: drop `--artifact-uri` to have the CLI upload, or upload first. The live suite checks
  that the caller's object is unchanged after such a build.
- **`doctor --region` and `--unlisted-region` reach the credentials and managed-base checks
  (#250).** Those two checks resolved the region again from `$AWS_REGION` alone, so
  `doctor --region us-west-2` listed another region's managed bases and named that region on
  those lines. The region is now resolved once, and every line reports on the one the region
  line names. When it doesn't resolve, the credentials check still runs, against us-east-1 as
  before, and now says us-east-1 stood in, and `managed-bases` says it wasn't read instead of
  listing us-east-1's bases.
- **Every `--name` lookup follows core's name rule (#251).** The attached commands, `shell`,
  `tunnel`, `keepalive`, `agent-up`'s refresh, `attach --from`, and `suspend`, `resume` and
  `terminate` by name read a name through `microvms_core::names::resolve_record`, the rule
  `Sandbox.from_name` uses. The VM's region comes from its record, so `terminate <name>` and
  `keepalive --name` reach the VM from a shell whose `AWS_REGION` names another region, and
  `keepalive` reads the idle window there. A torn record is refused with `ERR_PRECONDITION`
  naming the file, instead of an attach with empty fields. `tunnel --verify-identity`
  answers a free name with "no VM named" instead of "carries no identity material". The
  exit-code changes this brings are under Changed.
- **`session.spawn()` stream errors carry the error code chain (#252).** When a spawned
  process's `stdout` or `stderr` rejected, on a gap under the default `gapPolicy: 'error'` or
  on a drive error such as a spent reconnect budget or a refused reconnect, `err.cause` was
  `undefined`. It's the documented chain now: `err.cause.message` is the `ERR_*` code and
  `err.cause.cause.message` the wire kind. A spawn gap reports `ERR_PLATFORM` and
  `OutputGap`, the same as `ExecHandle.stream({ errorOnGap: true })`. Both streams get their
  rejection at once, so a caller reading `stderr` to the end before `stdout` no longer waits
  forever when an unread `stdout` chunk is buffered. The messages don't change, and no AWS
  request changes.
- **`Sandbox.run` and `AgentVm.launch` launch by bare image name, as `run --image NAME` does
  (#253).** The Python and TypeScript launches, and core's `Sandbox::run`, sent a name verbatim
  in `RunMicrovm`, and the service answered HTTP 400 "Malformed ARN". Core's `run` now resolves
  a name to its ARN with one `ListMicrovmImages` read after the launch's local refusals, so a
  launch this client refuses still costs no call, and a name no image carries fails with
  `ERR_PRECONDITION` before anything launches. An ARN passes through with no extra call. The
  CLI's `run --image` launches through the same resolution, and `Sandbox::launch_image_arn`
  reports the ARN a launch sent, a refused one included.
- **`for await` over `ExecHandle.stream()` type-checks in TypeScript (#262).** `index.d.ts`
  declared `ExecStream` with no `[Symbol.asyncIterator]()` member, because the binding's
  `AsyncGenerator` impl lacked the `#[napi]` attribute napi-rs reads the yield type from, so
  `tsc` rejected the loop the method's docs show. Each event is now typed `StreamEvent`. A
  type-level probe (`bindings/microvms-js/__test__/types/`) compiled with `tsc --strict` against the
  declarations runs in `dts:check` and in CI's bindings job.
- **A VM named or adopted through a record keeps its tunnel identity (#263).**
  `Sandbox.name_record` wrote no identity and `Sandbox.adopt_record` dropped the record's, so a
  VM launched with an identity and named through the SDKs lost what `tunnel --verify-identity`
  needs to check it. Both now carry the pair, and a record holding one half of it is refused
  before any AWS call.
- **A seconds flag that isn't a duration is refused before anything runs (#268).**
  `exec --timeout`, `run --timeout`, `suspend --timeout`, `resume --timeout`,
  `sync --timeout`, `cost --compare --hold-sec`, `agent-prompt --timeout` and keepalive's
  `--interval`, `--for` and `--idle-window` parse through core's `duration_of_secs_f64`, so
  `inf`, `NaN`, a negative value or one too large for a duration is refused with
  `ERR_INVALID_ARG` before any call. Before, `inf` panicked after the exec had started, the
  VM had launched, or the suspend or resume had been sent, and a `run` that panicked left its
  VM running with no teardown; `NaN` and a negative value meant zero.
  `ls --watch --interval-sec 1e300` is refused instead of panicking. `0` still parses; `sync`
  sends it to the daemon, which refuses a zero budget after the upload, as before. A `sync`
  whose budget is under a second now waits that budget plus 30 s, not 31 s. The CLI's and
  both bindings' `clippy.toml` ban `Duration::from_secs_f64` and `from_secs_f32`. No AWS call
  changed.
- **A wait longer than the clock can hold waits instead of panicking (#268).** Core's exec,
  readiness and completion deadlines saturate thirty years out when `now + timeout` would
  overflow, which it did past about 9.2e18 seconds, after the exec had started. That reached
  every surface: `exec --timeout 1e19` on the CLI, and each binding's exec wait, which hands
  core the same `Duration`.
- **The seconds refusal names the figure as typed (#268).** Core's message is now
  `1e300 seconds is not a duration: it must be finite, non-negative and below 2^64, ...` on
  every surface, where `1e300` used to print as 301 digits and `inf` as `infs`.
  `ls --watch --interval-sec` prints its refused figure the same way.
- **`ensure_image` no longer stalls the caller's runtime while it hashes and zips the
  artifact (#309).** The hash and the zip ran on the task that called it, about a second of
  CPU for the 2 MB daemon in a debug build, so no other task on that worker ran in between. On
  EC2, ECS or Lambda credentials, a second `ensure_image` running at the same time could have
  its credential fetch time out behind the first and fail with `could not resolve credentials
  for GetCallerIdentity`, while the first went on to create its image. The work now runs on the
  runtime's blocking pool, in Rust and through both bindings.
- **The guards fire reads a command's restored runs in worker order.** With `--jobs`, the
  restored check read each command's runs in the order the workers finished, so the seeded
  fault that holds it to every worker fired or didn't by timing, and turned main's
  `seeded faults fire` red at 8ebc766. It reads them by worker now, and that fault fires every
  time.
- **A huge `timeout_sec` no longer breaks the daemon's exec, and a huge service timestamp no
  longer panics the parser (#335).** agentd converted `timeout_sec` with the panicking
  conversion, so a figure past what a `Duration` holds, such as `1e300`, panicked in the start
  handler and came back as a 500, which clients retry; it's now a 400 `malformed_request`. A
  figure a `Duration` holds but the clock can't add to now, such as `1e19`, started the child
  and then panicked in the task that waits on it, so the exec never reported a result and a
  wait on it hung; that budget is now no deadline, and the exec reports its exit. The
  control-plane client read `startedAt` and `terminatedAt` the same way, so such a figure in a
  `GetMicrovm` reply panicked; it now reads as absent, as a negative one does.
- **`doctor` checks the region a `microvm.toml` pins, as `run` does (#336).** `run` resolves its
  region from `--region` or `--unlisted-region`, then the file's `region`, then `$AWS_REGION` or
  `$AWS_DEFAULT_REGION`. `doctor` skipped the file, so in a project pinning `us-west-2` with
  `AWS_REGION=us-east-1` it checked credentials and listed managed bases in us-east-1 while `run`
  launched in us-west-2. Both commands now resolve the region through one function, and
  `doctor`'s region line says what set it: the flag, the file's path, the environment, or the
  built-in default.
- **Python stream events are typed, and TypeScript tells the two hook-timeout classes apart
  (#337).** `microvms.pyi` typed `ExecStream.__next__` as `Any | None`, so a checker saw every
  event of `for event in handle.stream()` as `Any`. It's now `OutputChunk | Gap | Exit`, and
  `isinstance` narrows each event to its class. The iterator's end is still `StopIteration`. In
  `index.d.ts`, `RunHookTimeout` and `BuildHookTimeout` had the same members, and `tsc` compares
  classes by structure, so it accepted either where the other was wanted. Their `maxSecs` getters
  are now typed as the literals `60` and `3600`, the values they return, and `tsc` refuses the
  swap. The TypeScript reference on the docs site shows `ExecStream`'s member as
  `[Symbol.asyncIterator]()` instead of a property named `asyncIterator`.
- **A wait's refusal no longer claims a credit on a cost report (#338).** A seconds figure that
  isn't a duration on a wait, a window, an interval or a lifetime (the CLI's `--timeout`s and
  keepalive's flags, and every binding wait such as `wait_until_ready(timeout=-1)`) is refused
  by core's new `microvms_core::duration::of_secs_f64`, whose message says what a duration must
  be and nothing about a report. A figure a report prices (`Duration.measured`, the residency
  comparison's hold, `cost --compare --hold-sec`) still goes through
  `cost::duration_of_secs_f64`, whose refusal keeps the reason. The values refused, the code
  (`ERR_INVALID_ARG`) and the exit code are unchanged.
- **A throttled control-plane call is retried even when the service sends it as HTTP 400
  (#514).** Lambda MicroVMs has answered a throttled `ListMicrovms` with HTTP 400 and
  `x-amzn-ErrorType: ThrottlingException`, where its model says 429, and the client read every
  400 as a validation refusal: a fleet listing long enough to meet the throttle failed with
  `ERR_PLATFORM` instead of retrying the page. The control-plane `Reply` now carries the
  header's error name (`Reply::error_type`, cut down by `error_type_name`), and a
  `ThrottlingException` it names is retryable whatever the status.

### Security

- **A verified tunnel's end is proved inside its Noise session, so a stream cut short no
  longer reads as complete (#342).** A `--verify-identity` tunnel ended with a plaintext
  WebSocket close, and the client read a close frame, a transport error and a hangup alike as
  a clean end, so anything on the path could cut a transfer short and have it look finished.
  Each side now sends an end of stream, an empty Noise message, before its close, and offers
  it in the handshake. When the daemon offered one and the tunnel ends without it,
  `TunnelEnd::Truncated` replaces `TunnelEnd::Closed`, and `microvm tunnel` warns and counts it
  in `connectionsTruncated`; when the caller offered one and the tunnel ends without it, the
  daemon resets the guest connection instead of closing it. A daemon from before this release
  sends none: its tunnels end `TunnelEnd::ClosedUnproven`, which `microvm tunnel` warns about
  and counts in `connectionsUnproven`, and an older client's close still closes the guest
  connection as before. A Rust caller matching `TunnelEnd` adds arms for the two new variants.

## [0.10.0] — 2026-09-25

### Added

- **`Sandbox.ensure_image` goes from build inputs to a usable image in one call (#221,
  IMAGE-6..IMAGE-12).** A harness provider used to spend about 180 lines on this: naming,
  the STS lookup, the context zip, the upload, and describe/wait/delete/race handling.
  Core now does all of it (Python `Sandbox.ensure_image(...)`, JS `sandbox.ensureImage(...)`,
  both returning the image with `reused`, `uploaded`, `artifact_uri` and `warnings`).
  - The image is named `<prefix>-<hash12>`, over the daemon, the Dockerfile, the build
    context, the base image and the size class.
  - `BuildContext::from_dir` reads a task directory the way `docker build` does:
    `Dockerfile.dockerignore`, else `.dockerignore`. Symlinks are skipped with a warning.
  - The artifact has fixed dates and modes, and goes to `<prefix>/<name>/artifact.zip`.
  - The image ARN comes from one `GetCallerIdentity` per sandbox.
  - A ready image is reused and a building one waited out. A failed one, or any one under
    `force`, is deleted and rebuilt.
  - A create refused because a sibling created the name first joins the sibling's build.

  The artifact hash of a request without a context is unchanged, so no `build --reuse`
  name moves. STS and S3 are hand-signed with the control plane's credential chain behind
  a `BuildServices` seam. Every local check runs before the first call. Specified in
  `spec/core.symspec.json` and checked by the Stateright model of two concurrent callers
  in `model/src/image.rs`, the Gherkin scenarios over a stateful fake platform, and
  bolero harnesses over the ignore rules (against moby's regex translation), the hash and
  the key. A live conformance section builds a task image with two concurrent calls,
  reuses it, launches from it, and force-rebuilds it.

- **`SizeClass.from_request` and `preflight` (#223, BIND-14..16).**
  - `SizeClass.from_request(cpus, memory_mib)` (JS `SizeClass.fromRequest`, core
    `SizeClass::from_request`) returns the smallest class whose baseline covers both
    values. `None` or zero means no requirement on that axis. With neither set, it returns
    the default class. It raises `InvalidArgError` naming the largest class when nothing
    covers the request.
  - `microvms.preflight(region=None)` (JS `await preflight(region)`, core
    `preflight::preflight`) returns a `PreflightReport` of three checks: the region
    resolves, the credential chain resolves credentials, and one free, read-only
    `ListManagedMicrovmImages` page answers in that region. A check after a failure is
    reported as not run and makes no call. `ok` is true only when every fatal check passed.
    Nothing billable is called.
  - `microvm doctor` now shares the region and credentials checks. Its credentials line
    resolves the chain instead of only building a client. The default chain always has a
    provider, so `doctor` used to report "resolved a provider" on a machine with no
    identity.
  - `docs/EMBEDDING.md` says what preflight does not check.
  - Specified in `spec/core.symspec.json` and checked by the Stateright model in
    `model/src/preflight.rs`, the Gherkin scenarios in
    `microvms-core/tests/features/request_and_preflight.feature`, a bolero harness over
    `from_request`, and a live section (`drive_preflight`, four checks).

- **`wrap_dockerfile` and `BaseImage.from_dockerfile` make a task's own Dockerfile
  buildable in two calls (#220, IMAGE-1..IMAGE-5).** A harness whose tasks bring a
  Dockerfile used to carry the agentd stanza as a string literal and build a `BaseImage`
  whose `docker_ref` matched the task's `FROM` by hand to get past the `FROM` guard.
  `wrap_dockerfile(task, WrapOptions)` (Python `microvms.wrap_dockerfile(task, *, port,
  workdir, inherit_workdir)`, JS `wrapDockerfile(task, options)`) appends the stanza the
  default Dockerfile uses, rendered by the same function, with `USER root` ahead of it when
  the task ends on another user. It refuses a task with no `FROM`, one ending inside a line
  continuation or an unterminated heredoc (either would swallow the stanza and build an
  image with no daemon), a keepalive the client cannot tolerate, a bad port or workdir, and
  `inherit_workdir` with nothing to inherit. `BaseImage::from_dockerfile` (Python
  `BaseImage.from_dockerfile`, JS `baseImageFromDockerfile`) keeps the managed base's name
  and takes the first `FROM` whole, digest pin included, so the guard passes by
  construction. The default Dockerfile's bytes are unchanged, so no content-addressed image
  name moves. Specified in `spec/core.symspec.json`, checked by the Stateright model in
  `model/src/wrap.rs`, the Gherkin scenarios in `microvms-core/tests/features/`, and a
  bolero harness over Dockerfile text.

- **An exec can name its user, group and shell, and inherit the image's `ENV` (#224, #225,
  #226, AGENTD-7..AGENTD-16).** Three backward-compatible additions to `POST /v1/exec/start`;
  `PROTOCOL_VERSION` stays `1`, and a request that sends integers and booleans is
  byte-identical to before.
  - `user` and `group` take a JSON integer or a string. A string is resolved against the
    guest's `/etc/passwd` and `/etc/group` before anything is spawned; a name the guest does
    not have answers `400 unknown_user` or `400 unknown_group` naming it, and no child
    exists. All-digit strings that name no row are read as ids. A user with a passwd row
    (by name or uid) gets `HOME`, `USER` and `LOGNAME` from it, beneath the launch
    environment and the request's `env`; a named user with no `group` gets the row's
    primary gid. A numeric uid keeps the daemon's group, as before, and one with no row
    sets no variables.
  - `shell` takes `false`, `true` (`/bin/sh -c`, unchanged), or a shell name such as
    `"bash"`, resolved on the child's `PATH`, the image's `PATH`, `/bin` and `/usr/bin`. A
    missing shell answers `400 unknown_shell` before spawning, instead of an exit 127 that a
    caller cannot tell from the command failing.
  - `inherit_image_env: true` makes the daemon's startup snapshot of its own environment,
    minus every `AGENTD_*` variable, the lowest layer of the child's environment: image <
    passwd identity < launch env < request env. Off by default, which keeps the child's
    environment exactly the launch and request maps. The token is never in the snapshot: it
    arrives in the run hook after the snapshot is taken. `GET /v1/health` reports
    `image_env_keys`, the count and never the values; `null` means no snapshot, which is
    also what an older daemon reports, and such a daemon ignores the flag.
  - Clients pass the fields through: `microvm exec --user NAME|UID --group NAME|GID
    --shell bash --inherit-image-env`, Python `run`/`run_sync(user: int | str, group: int |
    str, shell: bool | str, inherit_image_env=False)` and `Health.image_env_keys`, Node
    `ExecOptions.user`/`group` (`number | string`), `shell` (`boolean | string`),
    `inheritImageEnv` and `Health.imageEnvKeys`, and `microvm health` `imageEnvKeys`.
  - Specified in `spec/agentd.symspec.json`, checked by the Stateright model in
    `model/src/exec_start.rs` (validation before spawn, layer precedence, the token and
    `AGENTD_*` never in a child), the Gherkin scenarios in
    `agentd/tests/features/exec_start.feature`, a bolero harness over the union fields'
    deserialization and resolution, and live checks keyed AGENTD-*.
- **`Session.run_to_completion` runs one command to exactly one result (#222, BIND-6..10).**
  The composition every harness wrote for itself is one call in core
  (`Session::run_to_completion`, `CompletionPlan`), Python
  (`Session.run_to_completion(command, *, on_output=None, ..., timeout_sec=None,
  exec_id=None, client_grace_sec=60.0)`), and Node (`session.runToCompletion(command,
  options, onOutput)`): start with a minted or caller-supplied exec id, stream output to
  the callback, ack on the `exit` event, fall back to wait and ack when the stream ends
  without one, and when `timeout_sec + client_grace_sec` passes, kill the process group
  and wait and ack within the grace again. Only when that fails too is a result
  synthesized, with exit code 124. `ExecResult` gains `posix_exit_code` (124 when a
  deadline ended the command, 128 plus the signal for any other signal death, otherwise
  the exit code), `notes` (one line per truncation, deadline, lingering writer, or client
  deadline), and `synthesized`. `docs/EMBEDDING.md` documents the call and the
  `["bash", "-c", command]` idiom for bash semantics.

- **Daemon provisioning moved into core and reached every surface (#219, BIND-17..BIND-20).**
  `microvms_core::provision::agentd(version, state_dir)` returns the `agentd` binary with its
  path, source (`caller-supplied`, `cache`, `fetched`), verification, version, and SHA-256,
  from the chain the CLI already ran: a caller-supplied binary or `$MICROVM_AGENTD`, then
  the version's cache entry, then the GitHub release asset verified by
  `gh attestation verify` or the release's `SHA256SUMS`. The version defaults to the core's
  own. Python gains `microvms.provision_agentd(version=None, state_dir=None, binary=None)`
  (bytes) and `provision_agentd_report()` (a `ProvisionedAgentd`); Node gains
  `provisionAgentd(options?)` and `provisionAgentdReport(options?)`. The CLI calls core and
  keeps its envelope. Two refusals are new on every surface, the CLI included: a
  caller-supplied binary (`$MICROVM_AGENTD` or `binary`) that is not an aarch64 ELF is
  `ERR_PRECONDITION`, where the CLI used to bake it; and a cache entry is served only while
  it matches the digest recorded beside it at install, so a changed entry, or one an older
  client installed with no record, is fetched again once. A version that is not a plain
  release tag is `ERR_INVALID_ARG`. Specified in `spec/core.symspec.json`, checked by the
  Stateright model in `model/src/provision.rs`, and driven through a fake release by
  `microvms-core/tests/features/provision.feature`.

- **The bindings expose the egress posture, before and after a launch (#227, BIND-11..13).**
  `microvms.egress_posture_for(egress, connectors, deny_egress, *, region=None)` (JS
  `egressPostureFor(egress, connectors, denyEgress, region)`, core
  `control::egress_posture_for`) answers `open`, `unsealed`, `best-effort`, or `sealed` for a
  set of launch options with no AWS call, and raises the launch's own `InvalidArgError` for
  options it would refuse: managed egress with the deny or with a VPC connector, a connector
  that is not a connector ARN in the region, or more than 10 connectors. `Session.egress_posture`
  (JS `await session.egressPosture()`, core `Session::egress_posture`) carries the launch's
  value, and it is the same derivation the CLI envelope's `egressPosture` uses, so a harness
  reads what the CLI would report. A session that does not hold its launch options (direct,
  attached, adopted) reports `unsealed`. Nothing answers `sealed`: isolation needs a VPC
  connector and separately verified routing without an internet gateway or NAT gateway, which
  no launch option carries. `docs/EMBEDDING.md` tells harness authors to advertise network
  isolation only for `sealed`. `microvm run` now refuses a malformed or over-ceiling
  connector list before the image build rather than at the launch after it. Specified in
  `spec/core.symspec.json`, checked by the Stateright model in `model/src/posture.rs`, the
  Gherkin scenarios in `microvms-core/tests/features/egress_posture.feature`, a bolero harness,
  a CLI-envelope parity guard, and a live section (`drive_posture_parity`, six checks).

- **`Sandbox.detach()` hands a launched VM to another process without a leak warning.** A
  durable workflow's launch step used to end by dropping its `Sandbox`, which printed the
  "dropped without terminate()" billing warning for a VM a later step was about to adopt.
  `detach()` (core `Sandbox::detach`, Python `Sandbox.detach()` / `AgentVm.detach()`, JS
  `sandbox.detach()` / `agentVm.detach()`) returns the `Detached` record `Sandbox.adopt`
  takes (id, endpoint, region, port, and the agent token, kept out of repr and
  `toString()`), makes no AWS call, and leaves the sandbox inert: every later transition is
  refused and dropping it is quiet. Refused without a live VM.

### Fixed

- **`agent-prompt --agent codex` no longer fails as a precondition on a healthy fresh VM.**
  The installed-version probe had a 10 s budget; Codex's first `--version` on a new VM
  takes about 13 s while its executable pages in. The probe now allows 60 s, and a probe
  that does time out is reported as `ERR_TIMEOUT` naming the budget instead of telling the
  caller to check the image. Found by a full live run; the live suite also records a
  section that raises as one named FAIL with the envelope's message and runs the sections
  after it, where before it stopped the run.

- **A closed stdout or stderr no longer panics the CLI (#216, CLI-7, CLI-8, CLI-9).**
  `microvm keepalive --help | head -3` exited 101 with "failed printing to stdout: Broken
  pipe": clap's help and `constants --emit-json` went through `print!`, which panics when
  the reader has gone. Every write now goes through `Output`, which records a closed reader
  and never writes to it again; print macros are denied in the CLI and core, and core's
  drop-time warning about a live VM no longer panics inside `drop`. A closed reader never
  changes the exit code: a `run` whose output nobody reads still tears down and keeps its
  outcome. `exec --stream` stops at the next event once its stdout reader leaves, leaves
  the exec running, names it and the reattach command on stderr, and exits
  `ERR_INTERRUPTED`. SIGPIPE stays ignored, as std sets it: resetting it would kill a
  teardown mid-way. Specified in `spec/core.symspec.json`, checked by the Stateright model
  in `model/src/output.rs`, the Gherkin scenarios in
  `microvms-cli/tests/features/closed_output.feature`, a bolero fuzz harness, and guards. The
  CLI-9 scenario runs against a real VM in `mise run live` (`MICROVM_BDD_ATTACH`); plain
  `cargo test` leaves it out and says why.

- **`mise run spec` and `mise run spec:core` run again.** `spec:core` named a node path in
  one home directory that had moved, and the `symspec` on PATH (1.2.1) reads only
  `docVersion: 3`. Both go through `scripts/check-spec.sh`, which refuses an absent or
  pre-1.0 CLI by name, and `spec/agentd.symspec.json` is migrated to v3 with keys
  AGENTD-1..6. Both documents report zero error findings.

## [0.9.0] — 2026-09-24

### Security

- **Each VM gets its own machine-id: identity repair moves from daemon start to the run hook
  (#205).** Two VMs launched from one image had the same `/etc/machine-id`, `boot_id` and
  hostname (measured 2026-09-23, us-east-1), and both reported `identity_repaired: true`.
  The daemon starts in the image-build VM, so the repair it ran at startup was captured by
  the snapshot and handed to every VM. Repair now runs once, on the winning run hook: the
  first per-VM moment, before the platform forwards traffic or any workload starts.
  `/v1/health` adds `identity_steps` (each step's name, outcome and error) so
  `identity_degraded` says which step failed. `boot_id` and the hostname still need
  `CAP_SYS_ADMIN`, which the platform's capability set lacks, so those steps report
  `EPERM` and stay shared; do not key uniqueness on them.

### Added

- **Workload handlers for the lifecycle hooks (#198).** An executable at
  `/etc/agentd/hooks.d/<hook>` runs for `run`, `suspend`, `resume`
  and `terminate`, before the daemon answers the platform, within a budget
  (`AGENTD_HOOK_HANDLER_TIMEOUT_SECS`, default 20, at most 55) after which its process group
  is killed. The hook always answers 200; the outcome (exit code, signal, timeout,
  duration) is on that hook's `/v1/health` entry as `handler`, and output goes to the
  daemon log. The platform keeps a suspended VM's full memory and disk with no option to
  change it, and held outbound connections are aborted on resume (measured 2026-09-23), so
  this is where a workload closes and reopens them. Handlers run as root and can be
  triggered by any guest process posting a hook path; see `docs/TRUST.md`.
- **`Health.hooks`, `hooks_dropped` and `identity_steps` in both bindings (#203).** Python
  adds `HookObservation`, `HandlerOutcome` and `IdentityStep`; JS adds the same shapes as
  plain objects. `microvm health` carries `handler` on hook entries and `identitySteps`.

- **Every run reports what its outbound network actually is, and "no `--egress`" no longer
  reads as a seal.** A defensive review of an unrelated tool reported that a VM launched
  without `--egress` reached `extensions.duckdb.org` (301) and `pypi.org` (200) and that a
  DuckDB `INSTALL lance` downloaded a 242 MB extension inside it. The platform behaviour was
  already measured and documented (`docs/PLATFORM.md`, "A VM launched without the egress
  connector still has outbound network", 2026-09-11 and 2026-09-12); what this client owned
  was the claim it made about it, which was `egress: false` in the envelope's
  `resolvedConfig` and nothing else. A request flag read as a guarantee.

  There is no seal to switch on. `RunMicrovm`'s whole outbound surface is
  `egressNetworkConnectors`, a list of connector ARNs, with no deny-all, VPC-only or policy
  member in the service model (`2025-09-09`, re-read against botocore 1.43.83 on
  2026-09-13), so omitting it is already the strongest request there is. Nor is there an
  in-guest one: `ip`, `iptables` and `nft` are absent from `al2023-minimal`, and the exec
  child **and `agentd` itself** run with `CapBnd 00000000a80425fb` — no `CAP_NET_ADMIN`, no
  `CAP_SYS_ADMIN` — so a route, an nftables rule, a sysctl and a network namespace are all
  `EPERM`, at boot as much as at exec time.

  So the client reports the posture instead of the request. `microvms_core::control::
  EgressPosture` has four values — `open`, `unsealed`, `best-effort`, `sealed` — derived in
  one place from the request and from one constant,
  `PLATFORM_HONOURS_OMITTED_EGRESS` (`false`, with the three measurement dates on it).
  `run`, `quickstart` and `agent-up` carry `egressPosture` in the envelope, always present
  and never null; the human report prints it with the mechanism named; the dense form adds
  an `egress` field. A default launch is `unsealed`, never `sealed`. The day the platform
  honours the omission, flipping that one constant moves every label, and the live suite is
  what earns the flip.
- **`--deny-egress`, the strongest thing this client can do, and labelled as what it is.**
  Sets `http_proxy`, `https_proxy` and `all_proxy` (both cases) to `http://127.0.0.1:1` in
  the launch environment, so `curl`, `uv`, `pip` and `npm` fail closed instead of quietly
  downloading; the posture is `best-effort`, because a workload that unsets three variables
  or uses a client that never read them reaches the internet exactly as before. It asks the
  platform for nothing and adds no kernel enforcement, and the docs say so in those words
  (`docs/TRUST.md`, **Egress**). Also a `microvm.toml` key (`deny-egress`), refused beside
  `--egress` three times over: clap on the command line, `merge_config` when the file
  supplies the other half, and `microvms-core` for a library caller who reaches neither.
  A caller's own `--launch-env` on one of those keys keeps their value.
- **The name registry records the posture of the launch, so `agent-up`'s refresh path does
  not assume one.** `agent-up` launches with the connector (AGENT-9) and its fresh path can
  say `open`; its *refresh* path attaches to whatever the name points at, and `microvm
  attach` can register a connector-less `run --keep` under any name. `NameRecord` gains an
  optional `egressPosture` label — written by `run --keep --vm-name` and by `agent-up`'s own
  launch, absent for a record `attach` wrote or one predating the field — and the refresh
  reads it back, falling back to the weakest true claim (`unsealed`) rather than to `open`.
  `EgressPosture::default()` derives through `for_launch` for the same reason: a `#[default]`
  attribute would have hardcoded `unsealed` past the one constant everything else follows.
  Both were review findings on this change, each now a test that was watched failing.
- **Three live checks (188, up from 185).** `drive_platform_posture` now measures a package
  registry from the connector-less VM (`pypi.org` — the harm class, not a reachability
  curiosity), asserts the launch envelope's own `egressPosture` against what the guest can
  reach, and measures the advisory proxy stopping `curl` on that same VM while the platform
  keeps routing. Four of that section's checks are now written to go red the day the
  platform seals a connector-less VM; that red is the signal to re-measure, append to
  `docs/PLATFORM.md`, and flip the constant.

### Fixed

- **A launch retried with its client token no longer reports a suspended VM as dead
  (#195).** A repeated `clientToken` makes `RunMicrovm` answer with the VM the first
  attempt launched, which may have idle-suspended since; the RUNNING wait treated that
  SUSPENDED as a startup death (TRAP-8). A launch carrying a caller token now waits through
  SUSPENDING, resumes a SUSPENDED VM once, and fails fast only on TERMINATING/TERMINATED
  (`ControlPlane::wait_for_launch`). A launch with a minted token keeps the fail-fast.
- **STATE-12 falls back to the window `GetMicrovm` reports.** A sandbox without a window of
  its own reads `idlePolicy.suspendedDurationSeconds` from the service; the comments that
  said the member exists only in the request are corrected.

### Added

- **Lifecycle by ID in both bindings (#197).** `ControlPlane` (Python constructor, JS
  `ControlPlane.create`) wraps core's `get`, `list` (every page, with the service's
  `imageIdentifier`/`imageVersion` filters), `suspend`, `resume`, `terminate`, and
  `wait_for_state`, returning `Microvm` with `state_reason`, `idle_policy`, `started_at`,
  `terminated_at`, and `maximum_duration_seconds`. It holds no lifecycle state and checks
  no STATE guard: it is for a process that has only an identifier.
- **Find a VM by name from any process (#202).** The CLI's name registry moved into core
  as `microvms_core::names`: a `NameRecord` (id, endpoint, agent token, region), a
  `NameStore` trait, and `FileNameStore`, which reads and writes the CLI's existing
  `<state dir>/names/<name>.json` files unchanged. Python and JS gain `NameRegistry` (the
  CLI's registry by default), `NameRecord` with `to_dict`/`from_dict` (JS `toObject`/
  `fromObject`) for keeping records in your own store, and `Sandbox.from_name` /
  `AgentVm.from_name`, which adopt through #196. A missing name or a record from another
  region is refused before any AWS call. Record files are now created owner-only rather
  than narrowed after the write, and a record's agent token and identity seed appear in no
  `Debug`, `repr`, `toString`, `JSON.stringify`, or error. Tag-based lookup stays out:
  tagging a MicroVM still fails (`docs/PLATFORM.md`). `drive_find_by_name` is the live
  check.
- **Adopt a VM by ID (#196).** `Sandbox.adopt(region, microvm_id, endpoint, agent_token)`
  and `AgentVm.adopt(..., agents)` in core and both bindings rebuild a full handle for a VM
  another process launched. The lifecycle comes from `GetMicrovm`, so every STATE guard
  applies (the suspended window from the reported `idlePolicy`); `run` is refused and no
  run-hook payload is re-sent (STATE-3); the session re-mints proxy tokens as usual
  (STATE-8); an endpoint that disagrees with the service's, an empty token, or an unknown
  state is refused, and the token appears in no `Debug` or error. `drive_adopt_by_id` is
  the live check.
- **`Sandbox.run(wait=False)` and `Sandbox.wait_until_running()`**, in core and both
  bindings: the launch returns once accepted, with the lifecycle PENDING, and the wait
  finishes it later.
- **Per-VM logging (#201).** `RunMicrovm`'s `logging` member reaches the wire:
  `log_group`/`log_stream`/`disable_logging` on `Sandbox.run` and `AgentVm.launch` in both
  bindings, and `--vm-log-group`/`--vm-log-stream`/`--no-vm-logs` on `run` and
  `agent-up`. The CLI ledger records the group as `vmLogGroup`, and
  `scripts/verify-clean.py` reports ledger-named groups as standing and removes groups
  passed with `--vm-log-group`.
- **Launch parity (#203).** `AgentVm.launch` takes `image_version` and
  `egress_network_connectors` (which replace the managed internet connector), and `run` and
  `agent-up` take `--client-token`, with the agent token read from `$MICROVM_AGENT_TOKEN`
  so a retry is the identical launch. Image builds still mint a fresh token (TRAP-1).
- **Live checks.** `drive_lifecycle_by_id` adds six named checks: the #195 adoption, lifecycle
  by ID through the control plane, `run --client-token` twice returning one VM, and a per-VM
  log group receiving the VM's streams.

## [0.8.0] — 2026-09-12

### Fixed

- **`run` prints `agentToken` only for a kept VM (#161).** A run that tears its VM
  down emits the key as `null`: the token had no consumer, and stdout outlives the
  process, so a run that failed between printing and terminating left a live
  credential in whatever captured it. The key stays so a consumer never guards
  against a missing key; `--keep` still carries the value, since `exec` needs it.
  Pinned by a `RunOutcome::to_data` test; the live suite asserts both shapes (a
  kept launch carries it, a sync-mode run nulls it).
- **`run --image <arn>` reports the launched image's name.** The envelope's
  `imageName` for a launch from an existing image was the per-invocation default a
  build would have used (`microvm-cli-<epoch>`), measured 2026-09-12 while
  re-measuring #154/#155. It is now the ARN's last colon segment, which is the
  image's name and the stem of its build log group. A kept launch from an
  existing image still records no image of its own, so `terminate --delete-image`
  on it stays explicit: the run did not build that image.
- **`terminate --delete-image` reads the image off the run record (#160).** The
  clap `requires` on `--image-identifier` is gone. `run --keep` leaves a record
  naming the VM, the image, and the image's name, so the handler resolves both
  from it — the build log group is named without `--image-name` too — and keeps
  `ERR_INVALID_ARG`, before any call, for the case where neither a flag nor a
  record names an image. The envelope's `imageIdentifier` reports what was
  resolved. After the teardown the record is narrowed to what is still
  outstanding (a kept image, a failed delete, the log group this CLI can only
  name) and removed when nothing is, which is the same convention a `run`
  teardown follows and the reason `ls` no longer keeps reporting a kept VM after
  the command that removed it. The live suite's teardown now passes neither flag
  and asserts the derived identifier and group.
- **`scripts/verify-clean.py` sweeps the whole `/aws/lambda-microvms/` namespace
  and classifies each group (#158).** Three prefixes missed a group left by an
  image built with a custom `--name`, and the script called the account clean —
  the false assurance its own docstring warns about. Now every group under the
  service's namespace is classified: ours by prefix, ours because the local run
  ledger names its image or lists the group under `leaked`, or *unclassified*,
  which is listed and counted in the verdict line and never deleted — in the
  shared account this project measures in, that list is other projects' groups
  (about eighty on 2026-09-12), so by the script's own rule they are somebody
  else's; `--strict` fails on them for an account that exists only for the
  suite. Images get the same ledger oracle (name or ARN). `--delete` prunes what
  it removed from the ledger records so `ls` stops reporting it. `--self-test`
  proves the classification and verdict rules offline and `--state-dir` points at
  another ledger. The live suite runs the script before deleting its own group
  and asserts the group is a LEAK and the configured `--log-group` is
  UNCLASSIFIED (159 checks, up from 152). Measured 2026-09-12, us-east-1: an
  image built as `seam-probe-<epoch>` and torn down with `terminate
  --delete-image` left `/aws/lambda-microvms/seam-probe-<epoch>`, which the
  script named as a leak through the run record.

### Measured

- **A VM launched without the egress connector still has outbound network** (us-east-1,
  2026-09-12, API version `2025-09-09`, `al2023-1` at 512 MiB, microvm 0.7.0 with the
  tree's agentd; first measured 2026-09-11 with microvm 0.5.0 in #154). Two VMs from one
  image, one with `--egress` and one without: `example.com` 200, `github.com` 200,
  `sts.amazonaws.com` 302 from both. The request without the flag omitted
  `egressNetworkConnectors`, as the client's tests pin. `docs/PLATFORM.md` gains the entry
  and a bold pointer under "Network connectors are ARNs"; `docs/TRUST.md`'s **Egress**
  paragraph and the README's guest-Dockerfile guidance no longer say the omission seals the
  VM. The live suite's new `drive_platform_posture` pins the measured posture on its
  connector-less VM and is written to go red the day the platform honours the omission.
- **The guest reaches the execution role's credentials through MMDS, and no in-guest block
  works** (same region, date and setup; first measured 2026-09-11 in #155). The IMDSv2
  token `PUT` answers 200 with a 48-byte token, `iam/security-credentials/` lists
  `execution_role`, and the credential document is served with a 200 and 1164 bytes — to
  root and to a `--user 1000` exec, on both VMs. `ip`, `iptables` and `nft` are absent from
  `al2023-minimal`; with `iproute` installed, `ip route add blackhole 169.254.169.254/32`
  is `Operation not permitted` as root because the exec child's bounding set
  (`CapBnd a80425fb`) has no `CAP_NET_ADMIN`, and passing `--repair-identity` to `run --image` does not widen it.
  `docs/TRUST.md` gains "The execution role is the boundary": least privilege on the role
  is the first control and the only one this client can name today. The suite now reads
  the conformance execution role back from IAM and fails on any action outside `logs:`,
  an `Allow` statement's `NotAction` included (six new checks; 165 in all).

### Added

- **A supported keepalive for busy VMs (issue #199).** Idleness is inbound requests
  through the endpoint proxy and nothing else: measured 2026-09-23 in us-east-1, a
  CPU-busy exec was suspended 60 to 70 seconds after the last request under a 60-second
  `maxIdleDurationSeconds`. `microvms_core::session::KeepAwake` is the poll every caller
  used to hand-roll: unauthenticated `GET /v1/health` at an interval capped at half the
  idle window (the platform minimum of 60 seconds when the window is unknown), retryable
  failures retried after one second up to three in a row, optional end on `busy: false`
  or after a maximum duration, and a stop future. `KeepAwake::spawn` runs it as a task
  that stops when dropped. Python `Session.keep_awake(...)` (a context manager with
  `wait()` and `stop()`), JavaScript `session.keepAwake({...})` (`done()` and `stop()`),
  and `microvm keepalive` (`--interval`, `--while-busy`, `--for`, `--idle-window`; the
  window is read from `GetMicrovm` when not given) all use it. A keepalive on a
  sandbox-held session ends when that sandbox suspends or terminates, because its next
  poll would auto-resume the VM. It reads the new `Sandbox::watch_lifecycle` rather than
  the sandbox lock, which a long exec holds for its whole run. `Session` is now `Clone`
  (a clone shares the transport), and `Sandbox::idle_window` reports the launch's window.
  29 commands now, from 28.
- **A stop button and process accounting for execs (issues #156, #157).** The daemon
  gains `GET /v1/procs`, a bearer route answering `{procs: [{exec_id, pgid, started_at,
  child_exited, reap, pids}]}` — every registered exec with the live pids of its process
  group, read from `/proc/<pid>/stat` inside the guest so the al2023 base image needs no
  `ps`. `child_exited` reads the same write-once marker `busy` does, so an acked exec still
  reads exited, and zombies are not listed. The row the route exists for is `child_exited:
  true` beside a non-empty `pids`: the survivor of a command that finished (measured
  2026-09-11: a ticker still counting six seconds after its exec reported exit 0). 20 routes
  now, from 19; `docs/PROTOCOL.md`'s table also gains the `/v1/tcp` and `/v1/schema` rows
  it lacked.
- **`reap_group_on_exit` on `POST /v1/exec/start`.** Opt-in, `#[serde(default)]` false.
  When set, the daemon runs the kill route's SIGTERM-then-SIGKILL escalation against the
  exec's process group as soon as the child's exit is observed and before the output linger
  begins, so nothing the command backgrounded outlives it and `writers_may_be_alive` reads
  false because the linger saw EOF. A timed-out exec is not escalated twice. The default
  keeps today's grandchild-output guarantee. The escalation's grace wait now ends as soon as
  nothing *live* is left in the group instead of always running its full length, and
  "live" is read from `/proc`, not from `killpg(pgid, 0)`: the daemon is PID 1 in the guest
  (measured 2026-09-12, `/proc/1/comm` is `agentd`) and reaps only its own children, so a
  signalled grandchild stays a zombie that still answers the existence probe. Measured on the
  first live VM before that fix, every `--reap` cost the whole 10 s grace; on the second, the
  reaped group read empty within one second. The timeout path benefits the same way.
- **`microvm kill <EXEC_ID>`** — `POST /v1/exec/{id}/kill` over the attached door, envelope
  `microvm.kill` `{microvmId, execId, killed}`. `killed: false` with exit 0 is a group that had
  already exited. The VM is addressed like every attached command, by `--name` or the
  identifier triple; the exec by its id.
- **`microvm ps`** — `GET /v1/procs`, envelope `microvm.procs` `{microvmId, procs}` with
  camelCase keys and `pgid` null rather than absent; `--dense` is one TSV row per group, exec
  id first so `cut -f1` feeds `kill`. 28 commands now, from 26; `RESPONSE_TYPES` is
  `[_; 28]`.
- **`exec --reap`** sets `reap_group_on_exit` on the start body; the behavioral guard asserts
  the key in both directions on the recorded request.
- **`exec --kill-on-timeout`** follows an `ERR_TIMEOUT` with one best-effort kill and puts the
  daemon's verdict in the failure envelope's `data.killed`; the exit code stays `ERR_TIMEOUT`
  because the deadline is still what ended the wait.
- **Bindings.** `Session.procs()` returns typed objects on both sides (`ProcGroup`, a frozen
  class in Python and a plain object in Node); `run`/`run_sync` take
  `reap_group_on_exit` (Python keyword, `reapGroupOnExit` in `ExecOptions`); both retryable
  tables list `procs`.
- **Conformance.** `drive_kill_and_procs` adds sixteen live checks: a live group listed with
  `childExited: false` and two or more pids, killed to a non-zero exit and an empty group;
  the #157 survivor listed with `childExited: true` and a live pid, its tick file growing
  across two reads four seconds apart and frozen after a kill; the same shape under `--reap`
  leaving no pid within `kill_grace` + 2 s; `exec --timeout 2` raising `ERR_TIMEOUT` whose
  suggestions name `microvm kill`, and `--kill-on-timeout` reporting `data.killed: true`
  with the group empty afterwards. 181 checks, from 152.

### Changed

- **`ERR_TIMEOUT`'s suggestion names the remedy.** It kept saying the exec and its output are
  untouched and re-pollable — true, and read as a stop by a caller who then found the command
  still running (issue #156). A second line now says a timeout is not a stop, that the command
  is still running in the guest, and that `microvm kill <exec-id>` or `exec --kill-on-timeout`
  is what stops it.

### Added

- **`microvm ls --remote` reconciles the local ledger against the account (#159).**
  Through the same control plane every other command uses, it reads
  `ListMicrovms` and `ListMicrovmImages` to their last page and judges each
  identifier in a ledger entry's `leaked` list: the entry is `live` when one of them
  is still listed alive (every MicroVM state but `TERMINATED`, every image state
  but `DELETING`/`DELETED`, the predicate `scripts/verify-clean.py` uses), `gone`
  when every one is a MicroVM id or image ARN the listings no longer carry, and
  `unjudged` when one is something neither listing can see — a service-created
  `/aws/lambda-microvms/…` log group above all, whose ledger record is the only
  pointer to it (3 of 72 real records had that shape) — or when the record is from
  another region or cannot be read. The envelope's new
  `remote` object carries the region, both listings, the per-entry verdicts with
  the listed `microvmState`/`imageState`, and `unknownToLedger`: what is alive in
  the account that no entry names. `--prune` (requires `--remote`) removes the
  files of `gone` entries and reports them in `pruned`; a live or unjudged record
  is never removed. `--remote` conflicts with `--watch`, which stays ledger-only.
  Measured 2026-09-12 05:35 UTC, us-east-1, against a copy of a developer's 72-entry
  ledger in the shared conformance account: 72 entries, 3 `live` (their images still
  exist), 69 `gone`; 9 MicroVMs listed, all `TERMINATED`; 61 of 63 listed images
  unknown to the ledger; `--prune` on the copy removed 69 files and left 3. Four
  permanent checks in `drive_named_vm`.
- **The manifest publishes the global flags (#131).** `microvm manifest` gains a
  `globalFlags` array — `--json`, `--dense`, `--quiet`, in the same parameter
  shape as a command's own — read off the root command's `global = true`
  arguments without building the tree, so no command lists them as its own.
  The docs site's Reference overview renders them as a table under "Global
  flags", every command page points there, and `validateManifest` refuses a
  manifest that lists a global flag on a command. `--dense`'s help now states
  its interaction with `--json`: tab-separated alone, compact one-line JSON with
  `--json`.

### Changed

- **`microvm ls` says what it is.** Every `microvm.runs` envelope carries
  `source: "local-ledger"`, `remote` (null unless `--remote` asked), and `pruned`
  (`[]` unless `--prune` removed something), and the text and TUI header reads
  `local ledger of <state dir>: what this CLI could not confirm it deleted, not
  what exists in the account` (#159). The Reference's `ls` entry opens with the
  same sentence. `ls` now accepts `--region`/`--unlisted-region` for the remote
  half; the plain form still touches no AWS door, and the behavioral guard
  asserts both halves.

## [0.7.0] — 2026-09-11

### Added

- **Agent VMs: the L3 helpers over the lifecycle (`docs/AGENT-VMS.md`).** A new
  `microvms_core::agents` module gives a caller one VM with a coding agent
  installed, Bedrock access wired, and a non-root user to run it as, then one
  call that hands the agent a task. `Agent::{ClaudeCode, Codex}` is a closed
  enum over a dated profile table (`agents::profile`): install lines, default
  model id, environment lines, Codex's bedrock-runtime provider config, and the headless
  command template, each overridable at the call site. `AgentVm` wraps a
  `Sandbox` for the build, launch, provision, prompt, terminate shape; the free
  functions `install_access`, `installed_agents`, and `prompt` take a `Session`
  for a process that only holds an attached VM. `agents::bedrock::mint` ports
  the `aws-bedrock-token-generator` recipe onto the `aws-sigv4` crate core
  already carries, so the `uvx aws-bedrock-token-generator` step the example
  script performed is now done in-process, the token is a `BearerToken` whose
  `Debug` prints its length only, and it reaches the guest as a `0600` file
  rather than an argv element. `Sandbox` gains one read-only accessor, `port`,
  so the derived Dockerfile's `AGENTD_PORT` agrees with the launch; nothing in
  L1 or L2 depends on `agents`.
- **`microvm agent-up` and `microvm agent-prompt`.** `agent-up --vm-name NAME
  [--agent claude-code|codex]...` builds the profile image under its
  content-hash name (`agent-vm-<agents>-<hash12>`, reused when unchanged),
  launches a kept, named VM with egress, mints a token, installs the
  credentials, optionally uploads `--project`, and registers the name last.
  Against a name that is already registered it attaches, mints a fresh token,
  and re-installs instead of building or launching, reporting `vmReused: true`;
  that is how a 12-hour token is refreshed on a long-lived VM. `agent-prompt
  TASK` runs the agent's headless command as uid 1000 in `/workspace`, sourcing
  the installed environment file; without `--agent` it reads the guest marker
  `/workspace/.agent-vm.json` and refuses when two agents are installed.
  Envelope types `microvm.agent` and `microvm.agent.prompt`; no new exit row.
  Two measured values from the first live runs are pinned by tests: the system
  layer installs `nodejs22-npm` by name (with weak deps off, bare `npm` is Node
  18's and the npm layer exits 127), and the Codex config sets
  `model_reasoning_effort = "medium"` (Codex has no metadata for a Bedrock
  model id and otherwise sends none; one no-effort run in five declined its
  task with zero tool calls and exit 0). Codex's provider is `bedrock-runtime`'s
  `/openai/v1` (the Responses wire API is served there; the Mantle host the
  example used to name is a separate surface), with the inference-profile id
  `global.openai.gpt-5.6-sol` and `web_search = "disabled"`, both required on
  that host. Because that decline exits 0, callers
  verify effects with an `exec` that reads them back, as the docs show.
  Teardown stays `microvm terminate NAME`.
- **Codex reads `AWS_BEARER_TOKEN_BEDROCK`, not the provider's `env_key`.** On a
  `bedrock-runtime` host Codex 0.154.0 authenticates from that variable and ignores
  the `env_key` its own `config.toml` declares, so the environment file exports the
  token under both names. Measured 2026-09-10, us-east-1, in a VM carrying Codex
  alone: with only `OPENAI_API_KEY` set, ten of ten identical tasks failed
  `401 Unauthorized: Credential should be scoped to correct service: 'bedrock'`
  after five reconnects, while a `python3` POST to the same endpoint with the same
  variable returned 200; adding the bearer variable made the task succeed, and
  setting it with `OPENAI_API_KEY` unset also succeeded. Twelve of twelve tasks
  wrote their file after the fix. A VM that also carries Claude Code got the
  variable from that profile, which is why every earlier two-agent run passed and
  hid it. Two tests pin it, and the live suite now reads the credential file's
  variable *names* (152 checks, up from 151).
- **Bindings.** `microvms-py` and `microvms-js` carry the layer as `AgentVm`,
  `AgentSpec`, and `BearerToken`, one method per `agent-up` step (`find_image`,
  `image_name`, `build_artifact`, `build_image`, `launch`, `install_access`,
  `prompt`, `prompt_sync`, `terminate`), plus `installed_agents`,
  `install_agent_access`, `prompt_agent`, and `mint_bedrock_token` for a process
  holding only a session. The binding shares the sandbox lock with every session
  it hands out; every refusal is the core's; the token has no constructor and
  one door, `expose()`. New core entry points back it: `image_request_for`,
  `image_name_for`, `launch_request_for`, `spec_for`, `require_specs`, and
  `FromStr for Agent`.
- **The rule change.** Until now agent-specific detail (CLI installs, model
  ids, credential wiring) lived only in `examples/` and docs. `docs/AGENT-VMS.md`
  records why L3 crosses that line for two agents and how the churn is bounded:
  one dated table, every default overridable, the generic layers untouched,
  still not an orchestrator. The harness-provider-class non-goal in
  `docs/HARNESS-CAPABILITIES.md` still holds; L3 is the layer such a class
  would call.
- **Live conformance.** The live half is `drive_agent_vm` in
  `conformance/run_rs.py`: both profiles up, the marker naming both, one task
  per agent, a refresh reporting `vmReused: true` with a later
  `credentialExpiresAt`, and `terminate` releasing the name. It is the only
  section that needs Bedrock model access in the conformance account.

### Fixed

- **Every repository and docs-site URL the registries read now names `laithalsaadoon`.**
  The GitHub account was renamed on 2026-09-09; `github.com` redirects reads but npm
  compares `package.json`'s `repository.url` against the provenance certificate's source
  repository byte for byte, so the 0.7.0 npm publish would have failed on it even with a
  corrected trusted-publisher configuration. Changed: `Cargo.toml` `repository`,
  `microvms-js/package.json` (`homepage`, `repository.url`, `bugs.url`),
  `microvms-py/pyproject.toml` `[project.urls]`, `microvms-cli/src/provision.rs`
  `RELEASE_REPO` (the daemon download and `gh attestation verify --repo` hint),
  `.vex/microvms-agentd.openvex.json` `@id` and `author`, `protocol/README.md`, and the
  `links.yml` `DOCS_SITE` fallback. The npm scope `@theagenticguy` is a registry name, not
  an account, and is unchanged.

## [0.6.0] — 2026-09-02

### Added

- **`build --project` — lockfile-keyed environment layers (#74).** The build
  artifact gains the project's manifest+lockfile pair (`pyproject.toml`+
  `uv.lock`, `package.json`+`package-lock.json`, or `Cargo.toml`+`Cargo.lock`),
  entry names fixed by the ecosystem so nothing else can enter the shared image
  snapshot. The derived Dockerfile copies the pair and installs from the
  lockfile (`uv sync --locked` / `npm ci` / `cargo fetch --locked`); it
  previously installed nothing. The content hash behind `--reuse` now covers
  the pair — two projects with identical dependency files share an image, a
  lockfile edit builds a fresh one — while the projectless digest is pinned
  byte-identical to its pre-#74 value so existing reuse names survive. A caller
  Dockerfile that never mentions the lockfile is refused before the artifact
  upload, because it would bake no layer while building cleanly. Measured
  2026-09-02, us-east-1 (`docs/PLATFORM.md`): a fresh VM from the project
  image answers its first import in 11.1–12.4 s with no `--egress`, against
  31.8 s for a plain VM that bootstraps the toolchain and syncs in-guest —
  about 20 s (roughly 65% of the run) per launch for a one-dependency project,
  paid for once by a build about 15 s longer (110 s to 126 s); a `--reuse` hit
  takes 0.5 s. `conformance/run_rs.py` gains `drive_project_build`, seven
  named checks on the same round trip.

- **`cost --max-cost <USD> --on-breach <warn|abort>` (#77).** A budget gate over
  the report's total. The compared figure is the priced total, which is a *lower
  bound* whenever any line is unpriced — a detected breach has therefore already
  been exceeded by an unknown margin, which is why warn-vs-abort is a required
  flag rather than a default. The verdict ships in `data.budget`
  (`{maxUsd, onBreach, basis, breached, overageAtLeastUsd}`), in both text
  renderings, and as a stderr warning `--quiet` does not swallow; `abort` exits
  `ERR_PRECONDITION` (12, an existing row — no new exit vocabulary) after the
  full report is written, so a CI gate still receives the figures it is gating
  on.

- **`microvm shell` — an interactive PTY into a running VM (#69).** A thin
  client over the platform's shell WebSocket (Option B): `session_init`, then
  binary terminal bytes both ways, resize as a validated JSON control frame,
  close code 1000 as the clean end. No exit-status channel exists on the wire,
  so the command reports transport facts and never fakes an exit code. Control
  frames are validated client-side before sending, because the server injects
  unrecognized control frames into the shell as literal keystrokes.
- **`run --shell` and the `shell` `microvm.toml` key.** A launch that wants a
  shell requests the measured `[HTTP_INGRESS, SHELL_INGRESS]` connector pair
  (replacing `ALL_INGRESS`, which the platform refuses to combine with finer
  ingress). The Python and JS SDKs gain the matching `shell` parameter.
- **Connector variants `HTTP_INGRESS` and `SHELL_INGRESS` (#114).** Requested
  sets are validated client-side before anything launches or bills:
  `ALL_INGRESS` cannot combine with finer ingress, and `SHELL_INGRESS` without
  `HTTP_INGRESS` is refused.
- **`run --auto-resume` (#68).** The platform resumes a suspended VM on an
  incoming request; flag, `auto-resume` toml key, and wire field
  `idlePolicy.autoResumeEnabled`. Its idle-timer interaction ships as a
  live-conformance scenario pending its first run.
- **`microvm sync` — incremental sync into a running VM (#71).** The
  incremental half of #71 (`run <DIR>`, shipped 0.3.0, remains the
  launch-coupled batch half). The first sync uploads the tree and writes a
  content manifest beside it in the guest (`/workspace/.microvm-sync-manifest.json`,
  inside the workspace so a workload that wipes the tree also wipes its
  description); every later sync hashes locally, diffs against that manifest,
  and uploads only the members whose bytes differ — a second sync of an
  unchanged tree sends no archive at all, just one manifest read. Locally
  deleted paths are removed in the guest by one argv `rm -rf --` exec rooted in
  `/workspace`; deletion paths are validated before the exec is built, because
  the manifest is the VM's word and must not be able to order deletions outside
  the workspace. `--watch` (the `notify` crate) keeps the loop alive on
  debounced filesystem events — events only wake a re-hash, the hash compare
  decides whether bytes move — and Ctrl-C resolves into the summary envelope.
  The watcher is armed before the first pass, so an edit that lands while the
  initial upload is in flight is not lost until the next save, and the filter
  accepts the kernel's spelling of the root as well as the caller's: macOS
  reports a `/var/folders/…` tree as `/private/var/folders/…`, and the first
  cut dropped every such event as outside the tree.
  `--full` forces a whole-tree upload when a workload has edited the workspace
  behind sync's back. The daemon's disk-pressure refusal (507) surfaces as
  `ERR_PLATFORM` with the byte counts and the free-space remedy, never as
  `ERR_RETRYABLE` — retrying an identical upload against a full disk cannot
  succeed. With `microvm port-forward` in a second terminal this closes the
  "feels local" loop: edit here, reload there.
- **`microvm attach` — adopt a VM another machine launched (#66).** Registers
  a name here for a running VM this state directory did not launch, so every
  later `--name` command on this machine can act on it. Two spellings of the
  same facts: `--from <FILE|->` reads a name record exactly as the registry
  writes it (the export format is the existing
  `<state-dir>/names/<name>.json`, so `attach --from <(ssh other cat …)` needs
  no export command; `--name` renames on the way in), or the explicit
  `--name/--microvm-id/--endpoint/--agent-token` from a `run` envelope.
  Nothing is written until the VM has answered one authenticated request with
  the token being registered — a zero-byte read of `/dev/null` through the
  session seam, deliberately not `/v1/health`, which is an open route and
  would accept a wrong token. A dead endpoint or a refused token surfaces
  with the daemon's own class (`ERR_CREDENTIALS`, `data.kind: Unauthorized`)
  and leaves the registry untouched. A name already held here by a
  *different* VM is `ERR_NAME_TAKEN` before any AWS call, `run --vm-name`'s
  own row; the same VM under the same name is an idempotent success with
  `replaced: true`. `--verify-identity` runs the same Noise KK handshake
  `tunnel --verify-identity` runs (`session::tunnel::verify_identity`, the
  tunnel's open-and-handshake step with no relay after it) against the
  record's pinned VM key and refuses up front when the record carries no
  identity pair; an adopt without the flag keeps whatever pin the record
  carried, so a later verified tunnel still works. The envelope carries
  `{name, microvmId, endpoint, region, verifiedIdentity, replaced,
  statePath}` and never the token. The "no VM named" refusals now suggest
  `attach --from` as the cross-machine remedy.

### Changed

- **`terminate` releases every name a registry holds for the VM, not the first
  match.** `Names::release_by_vm` returned after one hit; with `attach` able to
  register one VM under two names in one state directory, a terminate through
  one alias left the other as a record pointing at a terminated VM (observed
  live, 2026-09-02). It now removes every matching record and reports each.
- **`microvm logs` succeeds with the working read command (#79).** The command
  used to exit `ERR_PRECONDITION` with the `aws logs tail` invocation as a
  suggestion on the failure; it now succeeds, printing the build log group, the
  runnable `aws logs tail <group> --since 1h --format short` command
  (`data.tailCommand`), and the version floor (`data.tailRequires`): the
  subcommand is **AWS CLI v2 only** — it does not exist in v1 (verified present
  in 2.35.7). `data.lines` stays explicitly `null`, never `[]`, so a consumer
  cannot mistake "this client did not read the group" for "the group has no
  events". The CLI still carries no CloudWatch client; both thinness guards are
  untouched.

### Added

- **`ls --watch` (#78).** Fleet watching on the command that already enumerates
  it, `port-forward` style: snapshots on stderr, one summary envelope at the end
  (`data.watch`), Ctrl-C exits 0; `--interval-sec` (default 2, floor 0.1) and
  `--max-refreshes` bound it for scripts. The loop is ledger-only — zero
  platform calls per refresh, no `/v1/health` — so it resets no idle timer and
  bills nothing, and the output says so in both machine (`data.watch.calls`)
  and human form, with the measured reason: an outside `/v1/health` poll DOES
  reset the idle timer (a polled VM stayed RUNNING through 311s of a 60s window
  while the unpolled control suspended at 66s, `docs/PLATFORM.md`), so a
  health-polling watcher would keep every watched VM alive and billing. There
  is deliberately no `status` subcommand.

- **Terraform read grant for build logs (#79).** `conformance/infra/main.tf`
  now ships a standalone managed policy granting `logs:FilterLogEvents`,
  `logs:GetLogEvents`, and `logs:DescribeLogStreams` on
  `/aws/lambda-microvms/*`, exported as `logs_read_policy_arn`. Attach it to
  the identity that runs `aws logs tail`; previously those three actions were
  granted to nobody, so the printed command failed with
  `AccessDeniedException` on a fresh install.

## [0.5.0] — 2026-08-30

### Added

- **Self-provisioning daemon: `microvm run --exec "…"` needs no binary path.** `run`
  and `build` with no positional resolve `agentd` themselves: `$MICROVM_AGENTD`, then
  the version-matched cache under the state directory, then a fetch of the CLI's own
  version's release asset — `gh` + `gh attestation verify` when available (provenance),
  `curl` + the release's `SHA256SUMS` otherwise (integrity, fail-closed). Fetched bytes
  pass the same aarch64 ELF gate `doctor` runs before they are cached; the install is
  partial-write-then-rename so an interrupted download cannot poison the cache; and the
  run/build envelopes report `{path, source, verified}` under a new `agentd` key. The
  fetch is a subprocess behind a scripted-in-tests seam — the CLI still carries no HTTP
  client, and every existing behavioral guard now also proves its command never fetches.

- **`microvm quickstart` (#75).** Zero to a live exec: provision the daemon, build,
  launch, run a hello-world (or `--exec`), report the cost, tear everything down. It is
  `run` with every decision pre-made — the arguments come from parsing `run`'s own
  command line, so the defaults cannot drift — and its envelope keeps the `microvm.run`
  discriminant. Prebuilt cross-account base images (the other half of #75) are declined:
  image ARNs are account-scoped (`docs/PLATFORM.md`) and the measured API carries no
  image-sharing operation, so the provisioned default build is the portable equivalent.

- **Host CLI release assets and `cargo binstall microvms-cli` (#76).** The release now
  ships `microvm-<target>` archives for Linux x86_64/aarch64 (cargo-zigbuild, glibc 2.17
  floor), macOS arm64/x86_64, and Windows x64 — each attested with the same sigstore +
  intoto pair the daemon asset carries — plus one `SHA256SUMS` over every binary asset
  (the file the provisioning curl fallback verifies against). `crates-io` publishing now
  also waits on the CLI builds, keeping every buildable failure ahead of the first
  irreversible publish. Homebrew is deliberately absent: a tap is a second repository to
  maintain, and binstall + `cargo install` cover the same machines.

## [0.4.0] — 2026-08-30

### Added

- **Configurable build-log destination with a per-build stream discriminator (#98).**
  `microvm build`/`run` accept `--log-group`/`--log-stream` (and `log-group`/`log-stream`
  in `microvm.toml`), sent as the image-build `logging` config. The platform treats
  `logStream` as an **exact** stream name — no prefix support — so a fixed name would
  collapse every build's three streams (docker build, snapshot per chipset generation)
  into one; this client therefore never sends the configured name verbatim and appends
  `/<16 hex>` fresh per create attempt. The build envelope reports the resolved stream,
  `microvm logs` now labels the three-VM build topology in `data.streams`, and
  `docs/PLATFORM.md` records the measured finding. Verified live (us-east-1,
  2026-08-30): a configured build produced exactly `suite-build/<16 hex>` in the
  configured group, non-empty, with no verbatim-named stream; four permanent
  conformance checks cover the surface and the suite deletes the group it creates.

- **Lifecycle-hook observations in health and history (#80).** agentd records every
  platform hook invocation (ready/validate/run/suspend/resume/terminate) in memory —
  capped at 64, first-N-wins, drops counted — and reports them on `GET /v1/health`
  (`hooks`/`hooks_dropped`, `#[serde(default)]` for old daemons). The CLI appends
  unseen observations to the per-VM history JSONL as `hookObserved` events at three
  moments (`run` teardown, `resume`, `microvm health`), deduplicated on
  (hook, firedAt). No guest-printed byte reaches a history line, preserving the
  forgery property; the additive caveat — the unauthenticated loopback hook routes let
  a workload *add* observations, never remove real ones — is documented in
  PROTOCOL.md and the history docs. Verified live (us-east-1, 2026-08-30): the run
  hook appeared on health with a wall-clock-bracketed timestamp, suspend/resume
  observations surfaced after the thaw, history carried the cycle exactly once each,
  and a build-time `ready` observation survived from the snapshot VM's memory into
  the launched VM — the snapshot-survival design expectation, now measured.

### Changed

- **Sizing vocabulary matches the confirmed platform model (#99).** The service team
  confirmed (2026-08) there is no vertical scaling: a VM is provisioned at 4x the
  requested minimum from the start, the minimum is the bill floor (25%), above-minimum
  usage bills by consumption, and nothing resizes. The repo's "burst" vocabulary —
  which implies a scaling event that does not exist — is replaced throughout
  (`sizing.rs`, CLI help, both bindings, `docs/PLATFORM.md`, README) with
  always-provisioned language, and README's "What it costs" gains the one-paragraph
  rule: min = floor, 4x min = fixed ceiling, so peaky agent workloads should pick a
  low minimum and let peaks ride the always-present headroom. The size JSON gains a
  static `headroomMib` (peak − baseline, read from the table per TRAP-13, never
  computed). `SizeClass::DEFAULT` stays 2048, re-argued around the ceiling. The cost
  engine's formula is unchanged — baseline per second, a labelled lower bound, since
  above-minimum consumption is real but unobservable to this client. A new example
  `examples/coding-agents-on-bedrock/microvm.toml` ships the low-minimum sizing rule
  (`memory = 1024`), loader-tested.

- **Dependency rollup (2026-08-29).** 62 lockfile entries moved; two manifest bumps and one
  deliberate hold, plus the toolchain:
  - `tokio-tungstenite` 0.24 → 0.30 in `microvms-core` and agentd's dev-dependencies, which
    also collapses the tree to one tungstenite line (axum already carried 0.29+). The 0.30
    API takes `Bytes` in `Message::Binary`; call sites converted. Verified live: the layer-3
    identity handshake and verified relay ran against a real VM through the real endpoint
    proxy on the new client (1 served, 0 refused), and the account was left clean.
  - `astro` 7.2.7 → 7.2.9 and `@astrojs/starlight` 0.41.9 → 0.41.10 in the docs site.
  - **Held: `x25519-dalek` stays 2.x.** The 3.0 line moves to `curve25519-dalek` 5 while
    `snow` 0.10 still pins 4.x, so taking it puts two copies of the same curve arithmetic in
    the tree — the exact duplication the crate was chosen to avoid (one x25519
    implementation shared with the Noise resolver). The hold is recorded in both manifests;
    revisit when snow bumps. Tried, built green, and reverted on the tree shape rather than
    on a failure.
  - **Held: `typescript` stays 5.9.** Astro's language server (`@astrojs/check`) asserts a
    compatible TypeScript major at startup and refuses 7.x outright — `docs:check` fails at
    `AstroCheck.assertCompatibleTypeScript`. Tried and reverted on the measured refusal.
  - `rustup update stable`: the local toolchain moved 1.97 → 1.98, closing the gap that let
    two `result_large_err` lints reach CI before being visible locally.
  - Notable transitives: `h2` 0.4.16 → 0.4.19, `rustls-webpki` 0.103.13 → 0.103.15,
    `hyper` 1.11.0 → 1.11.1, the whole `icu` 2.2 → 2.3 family. `cargo deny check` green
    (advisories, bans, licenses, sources); full local gate green; conformance self-test
    41/41.

### Added

- **`microvm port-forward` (#70, layer 1).** `port-forward LOCAL[:GUEST]` binds a local
  listener and serves a guest port through the VM's endpoint: each connection is re-issued
  with the port-scoped proxy headers minted per hop through the session's existing
  `ProxyAuth` cache, which is what carries a tunnel across the platform's 60-minute token
  ceiling — `proxyTokenMints` in the envelope is the observable that says a refresh
  happened. HTTP is what this command carries today; the WebSocket upgrade path relays a 101
  and splices bytes correctly against a local upstream but **does not yet reach a guest
  server through the endpoint proxy** (see below). The proxy's
  403-vs-502 pair — scope mistake vs nothing listening — is answered to the local client as
  a readable response naming which one it was. The relay lives in
  `microvms-core::session::forward` because the CLI's thinness guard forbids an HTTP stack
  in the binary; the CLI reaches it through the `ForwardClient` newtype. Ctrl-C ends the
  tunnel and exits 0, `--max-connections` bounds a scripted check, and the caller's own
  `X-aws-proxy-*` headers are stripped rather than forwarded — the minted pair is the only
  pair. Raw TCP is deliberately not this command (issue #70 layer 2: it needs a guest-side
  relay agentd does not yet serve).

  Verified live (us-east-1, 2026-08-29): a guest `python3 -m http.server 8080` answered
  through `port-forward 18080:8080 --name pf-smoke` with the correct body, a guest 404
  passed through unreinterpreted, one token minted across three connections, and a forward
  to a dead port answered the local client with the 502 nothing-listening sentence.
  Teardown confirmed by `live:verify-clean`.

- **`microvm tunnel` — arbitrary TCP to a guest port (#70, layer 2).** Each local connection
  becomes a WebSocket carrying raw TCP to a new bearer-authed `GET /v1/tcp?port=<n>` route on
  the daemon, which dials `127.0.0.1:<port>` inside the guest. So `psql`, `ssh`, or any other
  wire protocol reaches a server in the VM. The endpoint proxy has no CONNECT method and
  refuses an upgrade replayed over its HTTPS path, so riding inside binary frames is the only
  way arbitrary TCP crosses it — and that binary frames survive a port-scoped token byte-exact
  is measured rather than assumed (see below).

  Three deliberate limits, each with its reason in the code. **No multiplexing:** one
  WebSocket carries one TCP connection, because a mux protocol would reimplement per-stream
  ids, flow control, and close handshakes that the platform already provides per connection.
  **Loopback only:** the relay never resolves a name, so a stolen agent token cannot turn the
  daemon into an open proxy inside the VM. **The dial happens after the upgrade**, because on
  the endpoint path every WebSocket failure a caller can observe is 1006 with no reason — an
  HTTP 502 for a dead port would be invisible, so a refusal arrives as close code 4502 naming
  the port instead. The codes live in `protocol::tunnel::close` (RFC 6455's private range, so
  they cannot be confused with the platform's 1006), and the marker subprotocol is one `const`
  aliased across crates rather than two that can drift — the client offers it and the daemon
  echoes it, and an offered-but-unechoed subprotocol makes an RFC 6455 client refuse the
  handshake outright.

  Verified live (us-east-1, 2026-08-29) against a length-prefixed binary protocol in the
  guest — deliberately not HTTP and not line-based, so framing, byte fidelity, and
  request/response interleaving on one connection are all exercised. Through
  `tunnel 15434:5432`: an ascii round trip, a `0x00`/`0xFF` payload byte-exact, 200 KiB across
  the chunk boundary, and a second independent connection all passed on one minted token.

  One bug the live run caught, which no local test would have: the client minted its token
  scoped to the **guest** port. `subprotocols(guest_port)` reads correct — every other
  port-scoped call in the crate names the port it wants to reach — but this request terminates
  at the daemon, and the daemon dials the guest port from inside the VM, so the proxy only ever
  sees a request for the daemon's port. A token scoped to 5432 authorized a port the request
  never addressed, and the refusal was close code 1006 with no reason: indistinguishable from a
  dead server. Fixed to `subprotocols(auth.port())`, with the reason recorded at the call site
  and a regression test that fails if it is reverted.

  Verified with 10 daemon-side tests over a real WebSocket against a real TCP server, and 8
  client-side end-to-end tests: bytes reach an upper-casing server and come back transformed
  (an echo could pass without leaving the process), a `0x00`/`0xFF` payload survives byte-exact
  in both directions, 200 KiB crosses the 64 KiB chunk boundary in order, an unauthenticated
  or wrong-token upgrade is refused 401, a dead port closes 4502, `?port=0` closes 4400, and
  two tunnels to one port get independent connections. Four guards were deliberately broken to
  confirm they fail: the route's `Auth::Bearer`, guest-to-client byte fidelity, framing
  re-derivation, and upgrade detection.

- **Tunnel identity: `run --identity` + `tunnel --verify-identity` (#70, layer 3).** The
  tunnel can now prove, cryptographically and without trusting the endpoint proxy, that the
  far end is the exact VM the caller launched — with every frame after the proof encrypted
  end to end. At launch the host generates two x25519 seeds and delivers the VM's seed plus
  the host's public key in the `runHookPayload` beside the agent token (137 bytes of the
  measured 4096-byte budget, asserted by test against the real composition). The daemon
  derives its key in memory, installs it under the same one-shot bootstrap rule as the token
  — only the winning bootstrap installs identity — and `?identity=true` on `/v1/tcp` runs a
  Noise KK handshake before the guest dial. What persists on the host is least-privilege by
  construction: the registry record and the `run` envelope carry the host's secret and the
  VM's **public** pin, and the VM's own secret is dropped the moment the payload is built,
  so nothing outside the VM can ever impersonate it.

  **The issue specified rustls with SPKI pinning; this ships Noise KK instead, on a measured
  constraint.** Both rustls crypto providers (`aws-lc-sys` and `ring`) compile C through
  `cc-rs`, which requires `aarch64-linux-musl-gcc` for the daemon's static
  `aarch64-unknown-linux-musl` shipping target — a tool absent on the devbox and in CI,
  whose workflow installs the *gnu* cross compiler (measured 2026-08-29: both providers fail
  the release build outright). snow's pure-Rust resolver cross-compiles with no C at all,
  and `KK` is the stronger fit anyway: both static keys are pre-known (the host *generated*
  them), a wrong key fails the handshake's own decryption rather than depending on verifier
  code that could forget a check, and there is no CA, hostname, or certificate machinery to
  hold wrong. `default-features = false` on snow is load-bearing — its `std` feature spells
  `ring/std`, not `ring?/std`, so enabling it force-enables the C dependency. The full
  argument lives in `protocol/src/identity.rs`; the honest ptrace limit ("this proves the
  right VM, not an uncompromised VM") is in `docs/TRUST.md`'s new tunnel-identity section.

  Fails closed on every path in #70's acceptance list, each pinned by a test: a VM launched
  without a seed refuses `identity=true` with close code 4401 rather than downgrading; a
  caller holding the agent token but not the host key is refused 4403 (the token is a bearer
  credential the proxy transports — it must not be enough); a pin from a different VM — the
  replayed-record case — fails the handshake with a diagnosis naming the pin; and a refused
  caller never causes a guest connection (the handshake runs before the dial, asserted by an
  accept-counting listener). Key material stays out of the image artifact by construction —
  the seed is delivered at launch, after the snapshot — and out of child environments via
  the existing `env_clear` guarantee; `Debug` renderings of every identity-bearing type are
  tested to print no key bytes.

  Verified with 5 daemon-side end-to-end tests over real WebSockets (encrypted round trip
  through an upper-casing server, both refusal codes, no-downgrade, no-dial-on-refusal), 2
  client-side tests against a wire-contract stand-in (verified round trip, wrong-pin
  fail-closed), 8 unit tests of the host-side material lifecycle, and a compile-time guard
  proven able to fail: raising the verified chunk to 64 KiB — which would make every
  encrypted send return `Error::Input` at runtime, since plaintext plus the 16-byte tag must
  fit one 65535-byte Noise message — is a build error, watched red before shipping. One
  RFC 6455 trap found by test: a close frame's reason is capped at 125 bytes, and the
  daemon's original refusal sentence exceeded it, so tungstenite reported
  `ControlFrameTooBig` and the caller saw a transport error instead of the 4403 code. The
  wire reason is now short; the full sentence lives in `close::explanation`.

  Verified live (us-east-1, 2026-08-29): `run --keep --identity` delivered the seed through
  the real run hook and reported the pair on the envelope and in the registry;
  `tunnel 18443:9000 --verify-identity` completed the Noise handshake through the real
  endpoint proxy and served the daemon's schema document decrypted end to end (1 served,
  0 refused, 1 mint); one flipped pin character mid-base64 failed closed with nothing
  served and the handshake named in the error; the restored record verified again; a
  seedless launch was refused locally with `ERR_PRECONDITION` when the record carried no
  material, and refused by the daemon (close 4401, "launched without an identity seed")
  when material was pasted at it anyway. Both VMs terminated with nothing leaked, the
  account verified empty, and the smoke image deleted. `drive_tunnel_identity` keeps six
  of these checks in the live suite permanently (104 checks total).

### Measured

- **The endpoint proxy refuses an upgrade replayed over the HTTPS path, and carries binary
  frames on a port-scoped `wss://` handshake** (us-east-1, 2026-08-29, guest RFC 6455 echo
  server on 8090). Re-issuing a client's `GET` with `Upgrade: websocket` as request headers
  is answered `400` by the proxy, with the guest logging no handshake, while the identical
  handshake from inside the guest to `127.0.0.1:8090` answers 101. On the endpoint the
  WebSocket credential travels as `Sec-WebSocket-Protocol` values rather than as the two
  proxy headers, so a working tunnel must open a real `wss://` handshake offering
  `connect_subprotocols(port)`'s three values. Doing that: the handshake answers **101**,
  the proxy consumes all three values (the guest saw no `sec-websocket-protocol` header),
  and **binary** frames survive **byte-exact** both ways on a **port-scoped** token —
  including a `0x00`/`0xFF` payload a silent utf-8 round trip would corrupt, and a 300-byte
  frame exercising the extended-length header (guest observed opcode `2`). This closes the
  open question `docs/PLATFORM.md` left between the SHELL_INGRESS binary-frame finding
  (portless shell token) and the 2026-08-15 text-frame run, and it is the transport premise
  the raw-TCP tunnel (#70 layer 2) rests on.

## [0.3.0] — 2026-08-29

### Added

- **Project config file (#73).** A per-project `microvm.toml` beside the invocation (or
  named via `--config <PATH>`; `--no-config` ignores any file): every key already exists
  as a `run` flag, so the file adds no capability, only persistence — `microvm run` in a
  configured project needs zero flags. Precedence is flag > file > built-in default,
  decided per knob, with "the flag was typed" read off the parse rather than the value;
  the success envelope's new `resolvedConfig` key reports each knob's winning value and
  source (`flag`/`config`/`env`/`default`). Unknown keys are refused by name, and every
  domain the matching flag enforces is validated in the loader — the memory size table,
  the region closed set, the eight-hour duration ceiling, env key shapes, artifact-glob
  compilation — so `doctor` (which validates through the same loader, as its new first
  check) and `run` cannot disagree about a file. A file that cannot be used is the
  **appended exit row 15 / `ERR_CONFIG`**, refused locally before any billable call. A
  typed `BINARY` positional suppresses the file's `image` (a file that silently won that
  pair would run the caller's tests against a stale pinned image), and a relative
  `binary` in the file resolves against the file's own directory.

- **`run <DIR>` sync mode (#72).** A positional that names a directory switches `run`
  into pack-run-collect: the tree is packed deterministically (`.git`, `target`,
  `node_modules`, `.venv` skipped whole; sockets/fifos/devices skipped individually;
  symlinks preserved as links), uploaded to `/workspace`, the exec runs with
  `/workspace` as its working directory, and the members matching the config file's
  `artifacts` globs come back afterwards — including when the exec failed, because a
  failing run's report is the artifact CI most wants. The pack is budgeted against the
  daemon's own caps (512 MiB, 100 000 members) during the walk, refusing by name before
  any archive bytes exist. Extraction writes only glob-matched regular-file members
  through `unpack_in`'s traversal refusal — and never under `.git`, because a
  workload-written hook would execute on the host. A download failure never discards the
  exec's result (it lands in `sync.error`); with no globs configured the workdir is not
  downloaded at all. Local pack/extract failures are the **appended exit row 16 /
  `ERR_SYNC`**. The envelope gains a `sync` key. `microvms-core` gains
  `Sandbox::with_session_backend`, the daemon-side sibling of `with_control_plane`'s
  transport seam (test-only; the default backend is unchanged).

  Both verified live (us-east-1, 2026-08-28) and under permanent conformance coverage:
  `drive_config_and_sync` launches its VM entirely through a microvm.toml and asserts
  the round trip in eight named checks (the suite is 98, no SKIP).

## [0.2.0] — 2026-08-28

### Added

- **Named VMs (#67).** `run --keep --vm-name <NAME>` registers a local name→VM record
  beside the run ledger; every identifier-taking command then accepts the name. The
  lifecycle positionals (`suspend`, `resume`, `terminate`, `history`) resolve it
  client-side following the `run --image <name>` pattern — prefix passthrough with zero
  extra calls, a local `ERR_PRECONDITION` on a miss. The attached commands (`exec`,
  `health`, `ack`, `stdin`, `cp`) take `--name` as a stand-in for the whole
  `--endpoint`/`--agent-token`/`--microvm-id` triple, launch region included, so one word
  replaces four pasted values.

  Reusing a live name is refused locally with the **appended exit row 14 /
  `ERR_NAME_TAKEN`** — its own row because the remedy differs from `ERR_INVALID_ARG`
  (terminate the holder, or pick another name, rather than edit the flag), and the first
  row with no core `ErrorKind` behind it, since the registry is the CLI's own file. The
  refusal costs zero billable calls, asserted by a behavioral guard that counts seam
  doors. An accepted terminate releases the name by VM id, whichever spelling addressed
  it. The registry lives at `<state-dir>/names/<NAME>.json`, one file per live name,
  owner-only on Unix because the record carries the agent token; a torn record reads as
  *taken*, because its VM may still be billing.

  Verified live (us-east-1, 2026-08-28): the full round trip — register, exec/health by
  name, collision, suspend/resume by name, terminate-by-name with the name released —
  and now covered permanently by `drive_named_vm` in `conformance/run_rs.py` (5 checks;
  the suite is 90).

  The first live run caught what every scripted test missed: the fixtures spell MicroVM
  ids `mvm-*`, the real service spells them `microvm-*`, and a resolution path keyed on
  the fixture prefix refused every real id. Both prefixes are now excluded from the name
  grammar, the grammar test pins the real prefix with the measurement date, and
  `CLAUDE.md` carries the policy this earned: the local gate is the definition of done
  for a change, a live run is the definition of done for a task.

- **Five `microvm` subcommands, and the live coverage they unlock.** `microvm health`,
  `microvm ack`, `microvm stdin`, `microvm cp` (with `--tar` and `--mode`), and five new
  shapes on `exec` — `--exec-id` for an idempotent retry, `--poll` for a read-only status
  read, `--detach` to start without waiting or acking, `--stream` for output as it arrives,
  `--stdin` for feeding a child. All five go through `microvms-core`'s existing session
  surface and through the one `attach_session` seam; no daemon, protocol, or core change was
  needed, which is what `docs/CLI-COVERAGE-PLAN.md` predicted and is the reason it was one
  task rather than four.

  `--detach` was added after the first live round rather than designed in, and it is worth
  its own note: every other `exec` shape ends in start-wait-**ack**, and that ack releases
  the output irreversibly — a second one is a 409 and a later poll reports `acked` with
  nothing. A caller who wants to own an exec's lifecycle (start now, poll later, ack when
  ready, possibly from another process, since the record lives in the VM) needs a start that
  stops after starting.

  `cp --tar` is asymmetric and the asymmetry is the design: the `vm:` side is a **directory**
  that the daemon packs or extracts through `/v1/fs/tar`, and the local side is a `.tar`
  **file**, because neither this binary nor `microvms-core` carries a tar library — which
  keeps the daemon's confined extractor the only extractor in the system. Nothing outside the
  daemon packs or unpacks, including the guest, whose base image may have no `tar` at all.

  `exec --stream` is the one documented exception to "exactly one envelope on stdout": it
  emits NDJSON — one event object per line, the envelope last — under a **different**
  discriminant, `microvm.exec.stream`. `microvm manifest` publishes the alternate shape as
  `exec`'s `alternateResponse` and states the exception in its `conventions`, so a consumer
  discovers it rather than encountering it. Stream chunks are the command's *output*, not
  progress, which is why they cannot go on stderr; buffering them to keep stdout one
  document would remove the only reason to stream.

  This added a direct dependency on `futures-util` for the `Stream` trait
  `ExecHandle::stream_with` returns, with a paragraph in `tests/thinness.rs` justifying it
  and a note that a callback driver in `microvms-core` was the preferred fix. That fix has
  since landed — see `ExecHandle::for_each_event` below — and the dependency is gone again,
  so the CLI is back to six direct dependencies.

- **A unit-test tier for both bindings.** 198 Python tests across five files plus a
  `conftest.py`, and 152 Node tests across four files plus a `support/` directory, organized
  to mirror `src/` module for module: cost, errors, exec, region/session. Where the two
  pre-existing smoke files assert what the surfaces *refuse* — no `valueOf`, no `__float__`,
  no client-token parameter — these assert what they **answer**, which is not the same
  coverage: a binding whose `EstimatedUsd` correctly coerces to `NaN` can still report the
  wrong dollar figure or omit a line item, and neither throws anything. Cost figures are
  compared as exact decimal strings (BigInt in Node, `Decimal` in Python) rather than parsed
  to a float, because parsing would perform the laundering step the types exist to prevent.

  The exec/stream surface gets real behavioural coverage rather than argument checks, through
  an offline SSE server on loopback in each suite: scripted frame lists, one list per attach,
  so a two-element script *is* a cut-and-reconnect and the offset a second attach asks for is
  assertable. Both helpers state their own boundary rather than leaving it to be discovered —
  the frame shapes are that suite's transcription of what `microvms-core/src/session/sse.rs`
  parses, so nothing there proves `agentd` emits them; if the daemon's framing changed these
  would stay green while the conformance suite went red. `microvms-js/package.json` gains
  `test:smoke` and `test:unit` so the two tiers run apart; CI's `bindings` job already globbed
  the directory, so no workflow change was needed.

  Two pre-existing JS defects were found by writing them, both now fixed with the measurement
  recorded at the site. `stream()` was spawning onto `napi::tokio::spawn` — tokio's own
  `spawn`, which needs an *ambient* runtime — from a synchronous `#[napi] fn` called on the JS
  main thread, producing `there is no reactor running` and then `fatal runtime error: failed
  to initiate panic`: a panic across the FFI boundary, which takes Node with it. It is now
  `napi::bindgen_prelude::spawn`, onto napi's managed runtime, which needs no ambient context.
  And a stream rejection was rebuilt as a bare `napi::Error` from the error's reason string,
  which dropped the cause chain and left `err.cause.message` `undefined` on the one rejection
  a caller is most likely to branch on — while `src/errors.rs` documents `cause.message` as
  the uniform rule. It goes through `js_async` now, like every other path. `__test__/exec.mjs`
  is the regression for both.

- **`ExecHandle::for_each_event`** in `microvms-core`: a callback driver over the same
  reconnecting stream state machine `stream_with` runs, taking a
  `FnMut(ExecEvent) -> ControlFlow<()>` and returning a `StreamEnd` that names *why* the
  stream ended — `Exited`, `Stopped` (the callback broke), or `Cut` (a body with no terminal
  event) — plus core's own cursor to resume at. Both types are `std`, so a consumer no longer
  has to name the crate that defines `Stream` in order to advance one.

  `microvm exec --stream` moved onto it and `microvm`'s direct dependency on `futures-util`
  came out with it; `microvms-cli/tests/thinness.rs` now asserts that edge stays out and
  names the replacement API in its failure message. The bindings could not make the same
  move, for a reason about backpressure rather than about the trait — see
  `ExecHandle::for_each_event_async` below, which is what let them.

- **`ExecHandle::for_each_event_async`** in `microvms-core`: `for_each_event` for a callback
  that **awaits**. Same loop, same `advance` state machine, same three endings; the only
  difference is that the per-event callback answers a future which is `.await`ed before the
  next attach read starts — so a slow consumer slows the stream rather than buffering behind
  it, which is what makes it usable as backpressure. `for_each_event` is now written in terms
  of it through `std::future::ready`, so the ordering, the cursor read, and the `Break` arm
  have one implementation rather than two that agree until one is edited.

  This is what the bindings were waiting for. Both consume a stream by pushing into a
  **capacity-1** channel a foreign-language iterator drains, and capacity 1 means the channel
  is full whenever the host consumer is even slightly behind — normally. With a synchronous
  callback the only available send is `blocking_send`, which would park the runtime worker the
  driver itself runs on; `send(..).await` inside the callback yields it instead. Both bindings
  moved onto it and `futures-util` came out of both manifests, with its absence documented
  where the dependency used to be. Four tests cover the new driver, the load-bearing one being
  a capacity-1 channel with a deliberately slow consumer that loses none of five events.

  The signature is `FnMut(ExecEvent) -> Fut` and **not** `AsyncFnMut`, which is measured rather
  than stylistic: a caller cannot `tokio::spawn` a drive that uses `AsyncFnMut` without the
  unstable `async_fn_traits` feature, because proving the returned future `Send` requires
  naming `F::CallRefFuture<'a>` under a `for<'a>` bound. Both bindings spawn this drive, so
  that is not a corner they can avoid. The cost is a per-event `Sender::clone` instead of a
  borrow — one atomic increment — and it is written down beside the signature.

- **`impl FromStr for CostPhase`** and **`CostPhase::ALL`** in `microvms-core`. Both
  bindings judged a bare phase string against their own hand-written seven-element table —
  two parallel lists over one closed enum. They now parse through core, and a phase added to
  the enum appears in the refusal message without an edit. A round-trip test covers every
  variant by exhaustive match, so adding one without adding it to `ALL` fails to compile.

- **`RateTable::minimum_retention_days`**, so the floored-storage note reads its day count
  off the rate row instead of dividing `as_secs()` by 86,400 beside the message.

### Fixed

- **A per-port credential was minted for the wrong port, so `connect_headers` and
  `connect_subprotocols` handed back credentials the proxy refuses.** Both accessors reused
  the session's cached proxy token, which the control plane scopes at mint time to the agent
  port alone — so they answered a correct-looking `X-aws-proxy-port: 8080` (or
  `lambda-microvms.port.8080`) behind a JWE authorizing only 9000. Found by the first live
  WebSocket run, 2026-08-15: the handshake failed with close code **1006** and the HTTPS form
  with **403 `Access to port denied`**.

  Invisible to every local test, and the reason is worth stating: the strings were right.
  Format assertions, cache-reuse assertions, and the mint-count assertions all passed,
  because the defect is in a fact only the service knows. Three of those tests had in fact
  written the bug down as a requirement — "resolving a port endpoint burned a second
  control-plane call" was recorded as a *failure* message, when a second mint is the fix.

  `ops::PortSpecification` is now the model's real tagged union (`port`, `range`,
  `allPorts`), `ControlPlane::mint_auth_token_for` takes a scope, `TokenMinter` grew
  `mint_for_ports`, and `ProxyAuth`'s cache records which ports its token covers so a cache
  hit means "fresh **and** in scope". A new port extends the scope rather than replacing it,
  so warming the cache for a workload port does not evict the session's own — one extra mint
  per new port, cached thereafter. Measured after the fix: the handshake opens, frames flow
  both ways, and a wrong port still fails as 1006. `docs/PLATFORM.md` carries the
  four-token table.

- **The live tier's three suites ran in parallel, and each of the three orderings was
  wrong.** `mise run live` had `depends = ["live:rates", "live:conformance-rs",
  "live:verify-clean"]`, which mise runs concurrently. So `live:verify-clean` finished at
  t=5s of a 228-second run and reported "account us-east-1: clean" about an account nothing
  had touched yet — a false assurance in the one line a caller reads to decide whether to go
  looking for a leaked MicroVM. `live:rates`, which is free and creates nothing, raced the
  billable suite it could abort, since mise kills the surviving siblings when one member
  fails. And nothing ordered the marker write last.

  The three are now sequenced in the task body: suite, then rates, then the leak check in a
  `trap` so it also runs when the suite **fails**, which is when resources survive. mise has
  no `if: always()` — `depends_post` runs only on success and a `wait_for` chain stops at the
  first failure, both measured — so a shell trap is the only always-run primitive available,
  and it is what `.github/workflows/live-conformance.yml` says with `if: always()`.

- **`mise run live` failed at the very end of a green run, in a worktree.** The last line
  wrote its live-verified marker to the literal `.git/agentd-last-live-run`, and in a
  worktree `.git` is a *file* — so the redirect failed with "Not a directory" after all 76
  checks had passed and the account was clean. The pre-push reader in `lefthook.yml` had the
  same literal and failed more quietly and worse: it took its "no live AWS run recorded in
  this clone" branch, which is indistinguishable from the truth. Both now resolve the path
  through `git rev-parse --git-path`, which answers both repo shapes.

- **The conformance suite created a CloudWatch log group it could not delete and its own
  leak check called a leak.** Naming it is the client's job — neither `microvms-core` nor the
  CLI carries a CloudWatch client, by design — but nothing picked up the other half, so five
  groups accumulated across five runs and `mise run live` could not be green on a clean
  account no matter what the code did. The suite now deletes the groups the teardown report
  named, through the boto3 client it already builds to read the daemon's logs. The client
  still refuses CloudWatch; the thing that created the group is the thing that removes it.

- **`scripts/check-live-wiring`**, a new offline gate in `mise run check` over all three of
  those tier defects: the marker path round-trips in a plain clone *and* a worktree, and the
  `live` body — read out of `mise.toml` and run against stubbed members — is exercised green
  and red to prove the leak check runs after the suite, runs when the suite fails, runs
  exactly once, and that the marker records successes only. Free and offline, because the
  alternative is finding the next one of these a billable run at a time.

### Changed

- **The security job's four scanner downloads are version-pinned and checksummed.** betterleaks
  1.7.3, syft 1.50.0, grype 0.116.1, and osv-scanner 2.5.0, each fetched at an exact release tag
  and verified with `sha256sum -c -` before it runs. What they were: two `curl … install.sh | sh`
  off a `main` branch, a `releases/latest` tarball piped straight into `tar xz`, and a
  `releases/latest` binary written to `/usr/local/bin` — four unverified executables in the two
  jobs whose entire output is a supply-chain assurance, and the one debt cluster in the repo with
  no acceptance written anywhere. Thirty lines of the same file reason carefully about which
  action major is on Node 24; that care now reaches the tools those jobs actually execute.

  The cost is stated where the pins are: refreshing one means updating the version *and* the hash
  from that release's `checksums.txt`, by hand, because this repo still has no Dependabot. That is
  the same gap `ci.yml`'s header paragraph names for `setup-uv`, and it applies to five pins now
  rather than one. The trade is deliberate — an unpinned fetch is a live hole, a stale pin is a
  delayed patch — but it is a trade.

- **`microvms-cli` drops its direct `protocol` dependency**, naming the wire types through
  `microvms_core::protocol::` instead. The edge existed while core lacked the re-export and was
  kept afterwards because resolution is identical either way; its own manifest comment called
  dropping it "a fine future cleanup", and this is that. The crate now has exactly one door to
  everything below it, `tests/thinness.rs`'s `ALLOWED` table is six entries, and the entry that
  went away is the one whose reason string still claimed "core does not re-export it" — false
  since `microvms-core/src/lib.rs` grew `pub use protocol;`. Worth noting what did *not* change:
  the only assertion that guard makes over a reason is `reason.len() > 25`, so the mechanism that
  let a reason go stale is intact. This instance closed; the class did not.

- **Every `#[allow]` in the tree carries a `reason =` string.** Two did not — `too_many_arguments`
  on `agentd`'s `super_wait` and `type_complexity` on the turmoil harness's response-head parse —
  in a codebase where the other twelve all did. Both now argue their specific case rather than
  restating the lint.

- **Four filesystem-failure swallows gained or were confirmed to have a local reason.** The debt
  register had counted five unreasoned `let _ = std::fs::…` sites; a per-site read found two of
  them already reasoned (`identity.rs`'s pre-create `remove_file`, whose failure mode *is* the
  expected case, and `fs.rs`'s replace-on-extract, which exists so a retried partial extraction
  converges). The two that genuinely lacked one — `Ledger::clear` and `doctor`'s `TempFile::drop`
  — now have it, the second because a panic inside `Drop` during unwind is an abort, which makes
  swallowing the only correct choice rather than the convenient one.

- **Every file citing the retired Python oracle by line number says how to reach it.** Sixteen
  files carry `cli.py:<line>` citations that resolve only at `c4d396e^`, and the recovery hash was
  written down once, in a document marked as history. Each now carries a one-line anchor naming
  the `git show 'c4d396e^:clients/python/src/microvms_agentd/cli.py'` that resolves it. The line
  numbers stay historical on purpose: they cite a file that no longer exists, and rewriting one to
  point at live code would be a claim about code that never carried the argument.

- **CI runs on Node 24 actions throughout.** `checkout@v5`, `setup-uv@v7`,
  `upload-artifact@v6`, `setup-node@v5`, `setup-terraform@v4` — the first major of each on
  the runtime that replaced the Node 20 the runner deprecated, so every green run is now
  warning-free instead of printing a deprecation notice per step. `ci.yml`'s header records
  why `checkout` stops at v5 and why `setup-uv` stays on a rolling major. `enable-cache:
  false` on every `setup-uv` step, because there is no lockfile in this repo to key a cache
  on — every Python entry point is a `uvx` invocation or a PEP 723 script — and a cache that
  can never be invalidated would pin the boto3 whose bundled service model the drift gate
  exists to read fresh. `configure-aws-credentials@v4` was the one step still on Node 20, and
  it was the last: the rolling v6 tag has since landed on node24 — checked against the tag's
  own `action.yml` — and `live-conformance.yml` is on `@v6`. No step in the repo is on a Node
  20 action.

- **Three accepted debts now carry their reasons in the code**, rather than in a session
  document a reader cannot open: why there is no `Sandbox::attach` for the three attached
  lifecycle commands (`microvms-cli/src/commands/lifecycle.rs` — adding one would
  manufacture a second initial state, and both the symspec and stateright models declare
  exactly one, so their proofs would stop covering it); why `microvm logs` refuses to read
  CloudWatch rather than growing a reader (`commands/local.rs` — a second signing name and
  host in a transport whose single-service-ness is four readable constants, for a read no
  role in `conformance/infra` is granted); and why the JSON envelope's dollar strings may
  differ in trailing zeros from the retired Python oracle's (`render.rs` — numerically equal,
  `rust_decimal` normalizes scale differently, and rescaling would round a figure whose
  exactness is why it is a string).

- **`conformance/run_rs.py` expresses every named check.** The `UNSUPPORTED` table and its
  `unsupported()` primitive are gone: all 34 entries became real live check bodies under
  the names `conformance/run.py` gave them, so this suite's report diffs line for line
  against the last recorded oracle run in git history — `SKIP` there, `PASS` here. The four
  hostile archives are hand-built with `tarfile` (GNU tar sanitizes several of them) and
  handed to `microvm cp --tar`; the expected failure is the **daemon's** refusal surfacing
  as `data.kind: ProtocolError`, because the CLI deliberately does not pre-validate an
  archive and a byte-scan guard proves it.

  75 checks rather than the plan's 72: two of the old 38 were weak readings off the launch
  envelope and are now asserted directly against `microvm health`, and three checks are
  new. `Results.skipped` and a `skip()` primitive remain with no live caller, exercised by
  `--self-test`, because a suite that removed its own ability to report a gap is a suite
  whose next gap is silent.

  The first live round found seven failures across two clusters, both in this driver rather
  than in the five subcommands: a tar chain that shelled out to a `tar` binary the base image
  does not have (deleted — it tested the image's tooling) and pointed `--tar` at a file where
  the route wants a directory, and a start/poll/ack sequence that could not be expressed
  because `exec` acked its own output. The second is what `--detach` exists for. Fixed and
  re-verified offline; the live tier is rerun by the orchestrator.

### Removed

- **`clients/python`** — the Python client, its 83 tests, and the two conformance
  scripts that imported it (`conformance/run.py`, the 56-check oracle;
  `conformance/probe_oom.py` and `conformance/probe_suspend_resume.py`). It was
  the discovery instrument: it found and closed fifteen client-side API traps and
  measured the platform's pricing and lifecycle semantics. All of that is pinned
  elsewhere now — in `docs/PLATFORM.md`, in `spec/core.symspec.json`, and in
  `microvms-core`'s own guards — and the Rust port has driven the live suite green
  against real AWS on the same commit the oracle last passed on. Git history keeps
  every line.

  What moved rather than went away: the rate-drift check is now
  `scripts/check-live-rates` (a PEP 723 uv script with its own pinned table, held
  equal to `microvms-core`'s `pinned_rates()`), and `scripts/check-model-drift`
  pins the region list and sizing table against its own literals, since those two
  values were verified by the Python-vs-Rust cross-comparison and by nothing else.

  What was genuinely lost, and has since been recovered: 34 of the oracle's 56 checks
  had no live coverage, because the `microvm` CLI had no `cp`, `ack`, `exec --stream`,
  `stdin`, or `health` subcommand, and `conformance/run_rs.py` reported each one as SKIP
  by name. Those five subcommands landed in the same Unreleased cycle (see Added above)
  and every SKIP became a real check — so the loss lasted one release and is recorded
  here rather than edited out, because "the CLI grew the subcommand" is the outcome the
  SKIP list existed to make actionable.

## [0.1.0] — 2026-08-06

First release. Source only: there are no published binaries, and the daemon is
built from this tree.

### Added

- **`agentd/`** — the daemon, a static binary intended to run as the container
  `CMD`. One-shot token bootstrap from the platform's `/run` hook, authorization
  decided before any request body byte is read and compared in constant time on
  bytes, idempotent exec with caller-minted ids and ack-then-collect output
  capture, streaming tar upload and download with CPython `data`-filter parity,
  SSE output streaming with a byte-offset cursor, and opt-in stdin as a separate
  request with explicit EOF.
- **Operational guards** — panic recovery so a panicking handler cannot take the
  only channel into the VM with it (`panic = "unwind"` is deliberate and
  documented in `Cargo.toml`), a disk-pressure guard that refuses a write before
  it starts rather than surfacing ENOSPC mid-stream, and identity repair for VMs
  restored from a shared image (`/etc/machine-id`, hostname, `boot_id`,
  `random-seed`).
- **`model/`** — stateright model over every reachable bootstrap and exec state:
  seven safety properties plus six coverage properties, and a second
  configuration that deliberately breaks the deployment invariant and asserts the
  attack path is found.
- **`spec/`** — symspec requirements document for bootstrap and authorization,
  reporting `verified: true` under `--strict` via Z3.
- **`docs/PROTOCOL.md`** — the wire contract, with every rule traced to the
  defect that bought it.
- **`docs/PLATFORM.md`** — measured AWS behavior, each entry carrying its date,
  region, and API version.
- **`docs/schema.json`** — generated protocol schema, with a CI staleness check
  (`cargo run -p agentd --bin schema -- --check`).
- **`clients/python`** — `Session` and `ExecHandle` speak the wire protocol with
  no AWS dependency; `Sandbox` wraps the AWS lifecycle. Handles proxy-token
  minting across the 60-minute JWE ceiling, stream reconnect at the last good
  offset, and a typed error taxonomy separating a retryable 503 from a fatal 401.
- **`conformance/`** — the live suite against real Lambda MicroVMs plus a
  standalone suspend/resume probe, and the Terraform stack they need.
- **CI** — fmt, clippy `-D warnings`, `cargo test --all`, the schema staleness
  check, an `aarch64-unknown-linux-musl` cross-compile, and symspec strict.

### Verified

- **56 conformance checks passed, none failed, teardown clean** — 2026-08-05,
  us-east-1, API version `2025-09-09`. A 1.41 MB static `aarch64-musl` binary
  baked into a MicroVM image as the container `CMD` and driven through every
  protocol rule via the platform's own endpoint, including SSE surviving the
  endpoint proxy, stdin round-tripping through a child, and a suspend/resume cycle.
- **155 Rust tests across six targets and 83 Python client tests**, green as of
  2026-08-06. Every guard was verified to fail against the code without its fix.
- Two rounds of live runs found five defects no local tier could have caught, all
  of them wrong assumptions about the service rather than bugs in the daemon's
  logic: lifecycle hooks live under a fixed `/aws/lambda-microvms/runtime/v1/`
  prefix, `ready` and `validate` are called at image-build time, `runHookPayload`
  arrives wrapped in an envelope rather than as the request body, network
  connectors are ARNs, and `CreateMicrovmAuthToken` returns a header map. Each is
  in `docs/PLATFORM.md` with its date, and the transport tier was corrected so it
  fails against the old behavior.
- Suspend/resume is a freeze and restore, not a stop and start: the in-memory
  agent token, the filesystem, exec records, and running background processes all
  survive, and the endpoint URL is unchanged. This inverted what the project had
  assumed, and the daemon's resume-hook docstring had claimed the opposite by
  reasoning from where state lives rather than measuring it.

### Not yet

- **One region.** Every live measurement is us-east-1. Nothing has been re-run
  elsewhere, so no `docs/PLATFORM.md` entry should be assumed regional-invariant.
- **`Sandbox` is verified only against fakes plus the conformance run.** The
  protocol layer (`Session`, `ExecHandle`) has unit coverage; the AWS lifecycle
  wrapper has one live path and no test suite of its own.
- **No published binaries.** No release artifacts, no crates.io publish, no PyPI
  publish. CI uploads an `aarch64-musl` build artifact per run; that is not a
  release.
- **CI had never executed against a remote** when this was written. It has since:
  every job in `.github/workflows/ci.yml` runs on push and is green, cross-compile
  included. The symspec job is the one that is still unproven, and for a different
  reason — it is not in the workflow at all, because the version this repo needs is
  not installable from a registry (the comment at the end of `ci.yml` says so).
- **No fork or process-tree snapshot**, and none planned — see
  `docs/STRATEGY.md` for why it is unavailable above the hypervisor.
- **No orchestrator, no PTY, no AgentCore parity.** Deliberately out of scope.
