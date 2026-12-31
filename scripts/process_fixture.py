"""Exercise cancellation, deadline and child cleanup with a synthetic child."""

import subprocess


def check_processes(demo, git, pin, blood, env):
    (demo / "main.blood").write_text(git("show", f"{pin}:tests/process.blood"))
    child = demo / "stalling-child"
    child.write_text(git("show", f"{pin}:tests/stalling-child.sh"))
    child.chmod(0o700)
    runner = demo / "process-test"
    blood("build", "demo.main", "--release", "--frozen", "-o", str(runner))
    pid_file = demo / "child.pid"
    for mode in ("cancel", "timeout"):
        result = subprocess.run([str(runner), mode, str(child)], cwd=demo, env=env,
                                stdin=subprocess.DEVNULL, timeout=10)
        print(f"Process fixture ({mode}): exit={result.returncode}", flush=True)
        pid = int(pid_file.read_text())
        pid_file.unlink()
        status = subprocess.run(["/bin/ps", "-p", str(pid), "-o", "pid="],
                                capture_output=True, text=True)
        if status.returncode != 1 or status.stdout.strip() or status.stderr:
            raise SystemExit(f"Could not confirm child {pid} exited: {status}")
        print(f"Child PID {pid} absent before teardown", flush=True)
        result.check_returncode()
