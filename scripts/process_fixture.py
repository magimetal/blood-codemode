"""Exercise cancellation, deadline and child cleanup with a synthetic child."""

import os
import signal
import subprocess
import sys
import time


def in_fixture_session(pid, session):
    try:
        return os.getsid(pid) == session
    except ProcessLookupError:
        return False


def cleanup(runner):
    if runner.poll() is None:
        runner.kill()
        runner.wait(timeout=2)

    # The runner starts a private session. Its children can have their own process
    # groups but keep the session even after the runner exits. Do not trust child.pid
    # for signaling: it could be missing, empty or refer to a reused PID.
    deadline = time.monotonic() + 2
    signalled = set()
    while True:
        pids = subprocess.check_output(["/bin/ps", "-x", "-o", "pid="], timeout=2).split()
        remaining = False
        for value in pids:
            pid = int(value)
            if pid == runner.pid or not in_fixture_session(pid, runner.pid):
                continue
            remaining = True
            if pid not in signalled:
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    continue
                signalled.add(pid)
        if not remaining:
            return signalled
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Fixture session {runner.pid} still has processes after cleanup")
        time.sleep(0.02)


def check_processes(demo, git, pin, blood, env):
    (demo / "main.blood").write_text(git("show", f"{pin}:tests/process.blood"))
    child = demo / "stalling-child"
    child.write_text(git("show", f"{pin}:tests/stalling-child.sh"))
    child.chmod(0o700)
    runner = demo / "process-test"
    blood("build", "demo.main", "--release", "--frozen", "-o", str(runner))
    pid_file = demo / "child.pid"
    for mode in ("cancel", "timeout"):
        pid_file.unlink(missing_ok=True)
        process = subprocess.Popen([str(runner), mode, str(child)], cwd=demo, env=env,
                                   stdin=subprocess.DEVNULL, start_new_session=True)
        try:
            status = process.wait(timeout=10)
            print(f"Process fixture ({mode}): exit={status}", flush=True)
            if status != 0:
                raise subprocess.CalledProcessError(status, process.args)
            try:
                pid = int(pid_file.read_text())
                if pid <= 0:
                    raise ValueError("PID must be positive")
            except (FileNotFoundError, ValueError) as error:
                raise SystemExit("Missing or invalid fixture PID in child.pid") from error
            found = subprocess.run(["/bin/ps", "-p", str(pid), "-o", "pid="],
                                   capture_output=True, text=True, timeout=2)
            if found.returncode != 1 or found.stdout.strip() or found.stderr:
                raise SystemExit(f"Could not confirm child {pid} exited: {found}")
            print(f"Child PID {pid} absent before teardown", flush=True)
        finally:
            failed = sys.exc_info()[0] is not None
            try:
                stopped = cleanup(process)
                if stopped and not failed:
                    raise RuntimeError(f"Fixture children were still alive: {sorted(stopped)}")
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                if not failed:
                    raise
                print(f"Process fixture cleanup also failed: {error}", file=sys.stderr, flush=True)
