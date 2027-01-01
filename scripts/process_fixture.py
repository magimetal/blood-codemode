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
    deadline = time.monotonic() + 2
    if runner.poll() is None:
        runner.kill()
        runner.wait(timeout=max(0, deadline - time.monotonic()))

    # The runner starts a private session. Its children can have their own process
    # groups but keep the session even after the runner exits. Do not trust child.pid
    # for signaling: it could be missing, empty or refer to a reused PID.
    # macOS has no PID handles for signaling: getsid() and kill() are separate calls,
    # and after reaping the runner its numeric session ID could also be recycled.
    signalled = set()
    try:
        while (remaining := deadline - time.monotonic()) > 0:
            # A terminal SIGINT must not interrupt ps while Python defers it.
            pids = subprocess.check_output(["/bin/ps", "-x", "-o", "pid="],
                                           timeout=remaining, start_new_session=True).split()
            live = False
            for value in pids:
                pid = int(value)
                if pid == runner.pid or not in_fixture_session(pid, runner.pid):
                    continue
                live = True
                if pid not in signalled:
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError:
                        continue
                    signalled.add(pid)
            if not live:
                if time.monotonic() < deadline:
                    return signalled
                break
            time.sleep(min(0.02, max(0, deadline - time.monotonic())))
        raise RuntimeError(f"Timed out cleaning up fixture session {runner.pid}")
    finally:
        if signalled:
            print(f"Process fixture cleanup stopped children: {sorted(signalled)}",
                  file=sys.stderr, flush=True)


def check_process(demo, runner, mode, child, env):
    pending = None

    def defer_signal(signum, _frame):
        nonlocal pending
        if pending is None:
            pending = signum

    handlers = {}
    process = None
    try:
        # Record signals without blocking them: the runner inherits no changed mask.
        # Respect ignored signals. Keep installed handlers through cleanup.
        for signum in (signal.SIGINT, signal.SIGTERM):
            if signal.getsignal(signum) != signal.SIG_IGN:
                handlers[signum] = signal.signal(signum, defer_signal)
        process = subprocess.Popen([str(runner), mode, str(child)], cwd=demo, env=env,
                                   stdin=subprocess.DEVNULL, start_new_session=True)
        deadline = time.monotonic() + 10
        status = None
        while pending is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(process.args, 10)
            try:
                status = process.wait(timeout=min(0.05, remaining))
                break
            except subprocess.TimeoutExpired:
                pass
        if pending is not None and status in (None, 0):
            return
        print(f"Process fixture ({mode}): exit={status}", flush=True)
        if status != 0:
            raise subprocess.CalledProcessError(status, process.args)
        try:
            pid = int((demo / "child.pid").read_text())
            if pid <= 0:
                raise ValueError("PID must be positive")
        except (FileNotFoundError, ValueError) as error:
            raise SystemExit("Missing or invalid fixture PID in child.pid") from error
        found = subprocess.run(["/bin/ps", "-p", str(pid), "-o", "pid="],
                               capture_output=True, text=True, timeout=2, start_new_session=True)
        if found.returncode != 1 or found.stdout.strip() or found.stderr:
            raise SystemExit(f"Could not confirm child {pid} exited: {found}")
        print(f"Child PID {pid} absent before teardown", flush=True)
    finally:
        failed = sys.exc_info()[0] is not None
        try:
            if process is not None:
                stopped = cleanup(process)
                if stopped and not failed and pending is None:
                    raise RuntimeError(f"Fixture children were still alive: {sorted(stopped)}")
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            if not failed and pending is None:
                raise
            print(f"Process fixture cleanup also failed: {error}", file=sys.stderr, flush=True)
        finally:
            for signum, handler in handlers.items():
                signal.signal(signum, handler)
            # Do not replace an error already unwinding; otherwise honor the first signal.
            if pending is not None and not failed:
                signal.raise_signal(pending)


def check_processes(demo, git, pin, blood, env):
    (demo / "main.blood").write_text(git("show", f"{pin}:tests/process.blood"))
    child = demo / "stalling-child"
    child.write_text(git("show", f"{pin}:tests/stalling-child.sh"))
    child.chmod(0o700)
    runner = demo / "process-test"
    blood("build", "demo.main", "--release", "--frozen", "-o", str(runner))
    for mode in ("cancel", "timeout"):
        (demo / "child.pid").unlink(missing_ok=True)
        check_process(demo, runner, mode, child, env)
