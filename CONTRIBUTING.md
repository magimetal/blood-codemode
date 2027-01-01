# Contributing

Use [Blood 0.0.30](https://github.com/anomalyco/blood/releases/tag/v0.0.30) on macOS arm64 with Git, Python 3 and the Xcode Command Line Tools. This workspace builds without the Magi checkout or any unpublished dependency. Work on a branch from `origin/main`, not on `main`: comparing `main` with itself checks nothing.

On macOS arm64, use Apple Clang 17+ or upstream Clang 18+. On Linux arm64, use Clang 18+ and set `BLOOD_CC` if it is not the default compiler. On Debian 12 arm64, use `clang-19` and `lld-19`. Targets other than non-Windows arm64 retain the Clang 16+ floor.

Run these commands from the repository root after committing your changes:

```sh
export BLOOD_TOOLCHAIN_AUTO=0
test -f package.lock
git ls-files --error-unmatch package.lock
blood pkg fetch
blood check --frozen
blood pkg lock
blood lint
blood test packages/codemode
blood test vendor/psychoscript
BLOOD_NO_VERDICT_CACHE=1 blood test packages/codemode --release --guard
BLOOD_NO_VERDICT_CACHE=1 blood test vendor/psychoscript --release --guard
git diff --exit-code HEAD -- package.lock
git diff --check
git diff --cached --check
git diff --check origin/main...HEAD
python3 -B scripts/check-readme.py --local
```

The lock tracks first-party `regex`. Regenerate it with `blood pkg lock` if dependencies change and review the result before committing. Code Mode uses `.Process`, `.Clock`, `.Scheduler` and `.Stdio`; PsychoScript uses only `.Clock` and `regex` uses none. The workspace has no FFI. Keep host functions, permissions and presentation in the caller.

The checker runs the standalone example from a disposable Git copy of the committed tree and tries invalid dependency declarations. It also runs a native process fixture for cancellation, timeout and child cleanup. Both Blood test suites run under `--guard`; the standalone executable and process fixture use the release build path, which does not take the Blood test runner's `--guard` flag. Report any refused or skipped tests separately.

After pushing, run `python3 -B scripts/check-readme.py --public` from a clean copy of that commit. This checks the public HTTPS install with an empty cache, not whether there is a release. See the [standalone example](README.md#example). Test any app integration in a disposable checkout and report it separately from the library checks.

The initial sources are `packages/codemode` and `vendor/psychoscript` from `magimetal/magi-code-blood` at `ebb6f186cf7ff0f80e9e42911f5c6db4228b3d3f`. See the [Magi Code package catalog](https://github.com/magimetal/magi-code-blood#reusable-blood-packages) and [PsychoScript vendor notes](vendor/psychoscript/VENDOR.md).
