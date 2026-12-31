# Vendored: PsychoScript (Blood)

- Source: https://github.com/anomalyco/psychoscript, folder `blood/psychoscript`
- Commit: `430022e57b26604c9ea329e3c05abd0f8b3e83ba`
- License: MIT, see `LICENSE`

Local changes:

- `package.blood` uses `source: .Blood` for `regex`, names the package `ps` to match its public namespace, and declares `.Clock` for the VM.
- `ffi/`, `host/` and `deps.sh` are not copied. The unused CLI output helper in `src/abi_support.blood` is also omitted, so `ps` does not need `.Stdio`.
- The inline string test lives in `src/builtin/string_tests.blood` so Blood does not check its live clock setup when fetching the library.

## Updating the vendor copy

Start from the `blood/psychoscript` directory at the proposed upstream commit. Compare it with the current pinned revision before replacing sources, reapply the local changes above, and retain the upstream MIT license and attribution. Record the new full upstream commit and any changed patches here. Keep the `ps` name, the Clock-only grant and the first-party `regex` dependency; flag any new dependency, capability or FFI for review instead of adding it implicitly. From the repository root, regenerate and review `package.lock`, then run both test suites and the standalone consumer checks in [CONTRIBUTING.md](../../CONTRIBUTING.md).

The standalone import removes trailing blank lines from eight files so the full import passes whitespace checks. No vendor code or tests change.
