# microvms-js

napi-rs bindings over `microvms-core`, published to npm. Like the Python binding, it
converts types and maps errors; behavior belongs in the Rust layers below.

- A change to the exposed surface means `mise run dts` to regenerate `index.d.ts`;
  `dts:check` in `mise run check` fails on stale declarations, and the docs site's TypeScript
  reference is generated from that file. A new public function, or a new method of a class
  `verify/parity/capabilities.toml` names, needs its row there, or `parity:check` fails.
- `__test__/types/*.ts` are type probes: `tools/check-dts-consumer.py` (in `dts:check`)
  compiles them with `tsc --strict` against `index.d.ts`, because the diff against the generator
  can't see a declaration the generator leaves out (#262). A surface change a caller types
  against gets a probe there. Each probe imports `microvms`, never a relative
  path, since the script maps that name to the file under test, and each carries a
  `@ts-expect-error` directive as its control, so a declaration that types a value as `any`
  fails. The script refuses a probe that mentions `@ts-nocheck` and any other file in the
  directory (a `.mts`, a subdirectory), since `tsc` would skip or silence it.
- `mise run check` doesn't run the addon's Node tests. Build and run the whole suite
  the way CI's `python and node bindings` job does:

  ```bash
  mise run bindings:js
  ```

  `npm test` in this directory runs the same task. It builds with `parity-fixtures`,
  which the whole suite needs, then restores the ordinary addon and declarations after
  the tests pass. `npm run build` remains an ordinary build without those test helpers.
  The task's pinned builder in `.config/mise/tasks/test.toml` runs from the repository root:

  ```bash
  npx -y -p @napi-rs/cli@3.10.12 napi build --manifest-path Cargo.toml \
    --package microvms-js --platform --output-dir . --cwd bindings/microvms-js \
    --features parity-fixtures --dts parity-fixtures.d.ts
  ```

  `mise run ci:bindings` also checks the declarations, typed consumers, and npm package.

- Tests stay offline. To make the daemon fetch fail in a test, point `HTTPS_PROXY` at a closed
  local port and clear `NO_PROXY` (see `__test__/provision.mjs`).
- `package.json`'s `main`, `types`, `exports` and `files` are held to the tarball they ship in:
  `tools/check-npm-package.py` (`npm:package`, in CI's bindings job) runs publint and
  @arethetypeswrong/cli over what `npm pack` makes, at the exact versions `devDependencies`
  pins. It needs a built addon, like the loader check.
- `package.json`'s `napi.targets` is the source of truth for the platforms that get an npm
  package; `tools/check-publishable.py` fails a workflow matrix that doesn't match it.
- This is the one crate where `unsafe_code` is `deny` rather than `forbid`, because
  napi-derive's expansion carries its own `allow`. Hand-written `unsafe` needs a scoped
  `#[allow(unsafe_code)]` and a SAFETY note.
