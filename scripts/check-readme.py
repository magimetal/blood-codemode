"""Verify the committed Code Mode example in an independent Blood project."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/magimetal/blood-codemode.git"
PACKAGE = "packages/codemode"
SIBLING = "vendor/psychoscript"
CAPS = "[.Clock, .Process, .Scheduler, .Stdio]"
PLACEHOLDER = "FULL_COMMIT_SHA"


def block(readme, heading):
    section = re.search(rf"(?ms)^## {heading}\n(.*?)(?=^## |\Z)", readme)
    blocks = re.findall(r"(?ms)^\x60{3}blood\n(.*?)^\x60{3}$", section[1]) if section else []
    if len(blocks) != 1:
        raise SystemExit(f"Expected one Blood block under ## {heading}")
    return blocks[0]


def tokens(text):
    # Match strings before comments, so https:// stays intact and trailing // comments don't count.
    lexemes = re.findall(r'"(?:\\.|[^"\\])*"|//[^\n]*|\w+|[^\s]', text)
    return [token for token in lexemes if not token.startswith("//")]


def validate_manifest(text):
    # This is a single demo, not a general Blood manifest parser. Require exactly these
    # declarations, with two separate source objects and the revision only on the Dep.
    expected = f'''Package {{
        name: "demo" entry: "demo.main" toolchain: "0.0.30"
        caps: [.Clock, .Env, .Process, .Scheduler, .Stdio]
        deps: [Dep {{ name: "codemode", source: .Git {{
            url: "{URL}" rev: "{PLACEHOLDER}" path: "{PACKAGE}"
        }}, caps: {CAPS} }}]
        grants: [Grant {{ via: ["codemode", "ps"], source: .Git {{
            url: "{URL}" path: "{SIBLING}"
        }}, caps: [.Clock] }}]
    }}'''
    if tokens(text) != tokens(expected):
        raise ValueError("Install must pin codemode and grant Clock only to its source-qualified ps sibling")


def validate_lock(text, url, pin):
    regex = {"url": '"https://github.com/anomalyco/blood.git"',
             "ref": '"refs/tags/v0.0.30"', "path": '"pkg/regex"',
             "commit": '"c28f09053cb2fdabfd3bd6ee6aa8222ad3614309"'}
    expected = {
        '"codemode"': {"url": f'"{url}"', "path": f'"{PACKAGE}"', "commit": f'"{pin}"',
                       "deps": '["ps"]', "caps": CAPS},
        '"ps"': {"url": f'"{url}"', "path": f'"{SIBLING}"', "commit": f'"{pin}"',
                 "deps": '["regex"]', "caps": "[.Clock]"},
        '"regex"': regex,
    }
    records = re.findall(r"LockedDep\s*\{([^{}]*)\}", text)
    actual = {}
    for record in records:
        entries = [re.fullmatch(r"\s*(\w+): (.+)", line) for line in record.strip().splitlines()]
        if not all(entries):
            break
        fields = dict(match.groups() for match in entries)
        if len(fields) != len(entries) or fields.get("name") in actual:
            break
        name = fields.pop("name", "")
        if name == '"codemode"' and fields.get("version") != '"0.1.1"':
            break
        actual[name] = {key: value for key, value in fields.items() if key not in {"version", "hash"}}
    else:
        if actual == expected:
            return
    raise ValueError(f"Unexpected package sources, sibling revision or grants in consumer lock:\n{text}")


def require_rejection(label, check):
    try:
        check()
    except ValueError as error:
        print(f"{label} rejected: {error}", flush=True)
    else:
        raise SystemExit(f"{label} was not rejected")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--local", action="store_true", help="test a disposable Git copy of HEAD")
    mode.add_argument("--public", action="store_true", help="fetch HEAD from the canonical HTTPS URL")
    args = parser.parse_args()

    # Keep the selected compiler, but ignore Git URL rewrites, credential helpers,
    # other Blood overrides and the caller's package cache.
    env = {k: v for k, v in os.environ.items()
           if k == "BLOOD_CC" or not k.startswith(("GIT_", "BLOOD_"))}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               GIT_ALLOW_PROTOCOL="https:file" if args.local else "https", BLOOD_TOOLCHAIN_AUTO="0")

    def git(*argv, cwd=ROOT):
        return subprocess.check_output(["git", *argv], cwd=cwd, env=env, text=True)

    pin = git("rev-parse", "HEAD").strip()
    readme = git("show", f"{pin}:README.md")
    manifest = block(readme, "Install")
    validate_manifest(manifest)
    if args.local:
        commented = manifest.replace(f"caps: {CAPS} }}]", f"caps: {CAPS} }}] // caps: [.Net]")
        if commented == manifest:
            raise SystemExit("Trailing-comment negative control did not change the Install manifest")
        validate_manifest(commented)
        print("Trailing comment ignored by manifest validation", flush=True)
        require_rejection("Mismatched source-qualified grant", lambda: validate_manifest(
            manifest.replace(f'path: "{SIBLING}"', 'path: "vendor/other"')))

    with tempfile.TemporaryDirectory(prefix="codemode-readme-") as scratch:
        folder = Path(scratch).resolve()
        if any((p / name).exists() for p in folder.parents
               for name in (".git", "package.blood", "workspace.blood")):
            raise SystemExit("Set TMPDIR outside any Git checkout or Blood workspace")
        env.update(BLOOD_PKG_CACHE=str(folder / "cache"), BLOOD_DB=str(folder / "store"))
        url = URL
        if args.local:
            bare = folder / "source.git"
            url = bare.as_uri()
            if "%" in url:
                raise SystemExit("Blood 0.0.30 needs a TMPDIR without spaces or special characters for local Git")
            git("clone", "--quiet", "--bare", "--no-local", str(ROOT), str(bare))
            env["BLOOD_PKG_ALLOW_LOCAL"] = "1"

        demo = folder / "demo"
        demo.mkdir()
        package = demo / "package.blood"
        # Rewrite string literals without touching comments or changing field separators.
        replacements = {f'"{URL}"': f'"{url}"', f'"{PLACEHOLDER}"': f'"{pin}"'}
        manifest = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*',
                          lambda match: replacements.get(match[0], match[0]), manifest)
        package.write_text(manifest, encoding="utf-8")
        (demo / "main.blood").write_text(block(readme, "Example"), encoding="utf-8")
        print(f"README consumer: {url} @ {pin}; project: {demo}; fresh package cache", flush=True)

        def blood(*argv, expected_error=None):
            cmd = ["blood", *argv]
            print("+", " ".join(cmd), flush=True)
            result = subprocess.run(cmd, cwd=demo, env=env, stdin=subprocess.DEVNULL, text=True,
                                    stdout=subprocess.PIPE if expected_error else None,
                                    stderr=subprocess.STDOUT if expected_error else None)
            if expected_error:
                print(result.stdout, end="", flush=True)
            print(f"exit={result.returncode}", flush=True)
            if expected_error:
                if result.returncode == 0 or expected_error not in result.stdout:
                    raise SystemExit(f"Expected a lock failure mentioning {expected_error!r}")
            else:
                result.check_returncode()

        blood("pkg", "lock")
        lock = demo / "package.lock"
        locked = lock.read_text(encoding="utf-8")
        validate_lock(locked, url, pin)
        print(locked, end="", flush=True)

        if args.local:
            mismatch = manifest.replace(f'path: "{SIBLING}"', 'path: "vendor/other"')
            package.write_text(mismatch, encoding="utf-8")
            lock.unlink()
            blood("pkg", "lock", expected_error="does not match its root Grant source")

            package.write_text(manifest.replace("deps: [", 'deps: [Dep { name: "codemode_readme_missing_dependency" }, ', 1), encoding="utf-8")
            blood("pkg", "lock", expected_error="codemode_readme_missing_dependency")

            # Remove ps from an otherwise identical Git snapshot. Use a new revision and URL
            # so neither the successful consumer lock nor the fetched sibling can hide its absence.
            incomplete = folder / "without-ps"
            git("clone", "--quiet", "--no-local", str(bare), str(incomplete))
            git("checkout", "--quiet", "--detach", pin, cwd=incomplete)
            git("rm", "-qr", SIBLING, cwd=incomplete)
            workspace = incomplete / "workspace.blood"
            workspace.write_text(workspace.read_text().replace(f', "{SIBLING}"', ""))
            git("add", "workspace.blood", cwd=incomplete)
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit",
                "--quiet", "--no-gpg-sign", "-m", "Remove ps sibling", cwd=incomplete)
            missing_pin = git("rev-parse", "HEAD", cwd=incomplete).strip()
            package.write_text(manifest.replace(url, incomplete.as_uri()).replace(pin, missing_pin), encoding="utf-8")
            lock.unlink(missing_ok=True)
            blood("pkg", "lock",
                  expected_error="workspace dependency 'ps' not found in workspace.blood of fetched repository")

            package.write_text(manifest, encoding="utf-8")
            blood("pkg", "lock")
            if lock.read_text(encoding="utf-8") != locked:
                raise SystemExit("Consumer lock changed after removing the negative controls")

        blood("check")
        blood("run", "--release", "--frozen")
        if args.local:
            from process_fixture import check_processes
            check_processes(demo, git, pin, blood, env)


if __name__ == "__main__":
    main()
