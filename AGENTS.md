# Working on Code Mode

- Use Blood 0.0.30. Follow [CONTRIBUTING.md](CONTRIBUTING.md) and preserve the [standalone example](README.md#example).
- Keep `packages/codemode` and `vendor/psychoscript` in the same workspace. The consumer pins `codemode` by full commit and grants `ps` only `.Clock` by source and path. Do not add to Code Mode's `.Process`, `.Clock`, `.Scheduler` and `.Stdio` capabilities, add authority to first-party `regex`, or add a dependency or FFI without review.
- Keep the public API and the package and vendor tests. Use synthetic scripts and children. Code Mode runs the engine in a separate process, not an OS sandbox. The caller owns host functions, permissions and app policy.
- Review a pushed commit independently of the app. Package review does not release it or change the app's pin.
- The imported paths were `packages/codemode` and `vendor/psychoscript` in `magimetal/magi-code-blood` at `ebb6f186cf7ff0f80e9e42911f5c6db4228b3d3f`. See the [Magi Code package catalog](https://github.com/magimetal/magi-code-blood#reusable-blood-packages) and [vendor notes](vendor/psychoscript/VENDOR.md).
