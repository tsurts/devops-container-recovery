"""Run against local Docker Compose. Writes actual observations to evidence/."""
import json
import pathlib
import subprocess
import time
import urllib.request
import urllib.error
import uuid

out = pathlib.Path("evidence")
out.mkdir(exist_ok=True)
metrics = {}
events = []
def record(msg):
    events.append(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}")
    print(events[-1], flush=True)
def cmd(*args):
    p = subprocess.run(["docker", "compose", *args], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr)
    return p.stdout.strip()
def snapshot(label):
    (out / f"{label}-ps.txt").write_text(cmd("ps", "-a"), encoding="utf-8")
    (out / f"{label}-logs.txt").write_text(cmd("logs", "--no-color"), encoding="utf-8")
def request(path, data=None):
    req = urllib.request.Request("http://127.0.0.1:8000" + path,
        data=None if data is None else json.dumps(data).encode(),
        headers={"Content-Type":"application/json"}, method="GET" if data is None else "PUT")
    try:
        with urllib.request.urlopen(req, timeout=35) as res:
            return res.status, json.loads(res.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())
    except (OSError, urllib.error.URLError):
        return 0, {}
def wait_for(check, timeout=90):
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        if check():
            return time.monotonic()
        time.sleep(0.5)
    raise TimeoutError("Expected status not reached")
def inspect(service, fmt):
    cid = cmd("ps", "-a", "-q", service)
    return subprocess.check_output(["docker", "inspect", "-f", fmt, cid], text=True).strip()

note = "/notes/" + uuid.uuid4().hex
payload = {"body":"recovery-test"}
try:
    wait_for(lambda: inspect("api", "{{.State.Health.Status}}") == "healthy")
    wait_for(lambda: request("/health")[0] == 200)
    assert request(note, payload)[0] == 200
    start = time.monotonic()
    before = request(note)
    metrics["normal_request_seconds"] = round(time.monotonic()-start, 3)
    assert before[0] == 200
    record(f"Before outage: {before}")
    snapshot("01-normal")
    api_id = cmd("ps", "-q", "api")
    initial_restarts = inspect("api", "{{.RestartCount}}")
    cmd("stop", "db")
    stopped = time.monotonic()
    assert request("/health")[0] == 503
    metrics["detection_seconds_after_stop"] = round(time.monotonic()-stopped, 3)
    failed = request(note)
    assert failed[0] == 503
    metrics["observed_failed_requests"] = 2
    record(f"Outage: {failed}")
    unhealthy = wait_for(lambda: inspect("api", "{{.State.Health.Status}}") == "unhealthy")
    metrics["api_unhealthy_seconds_after_stop"] = round(unhealthy-stopped, 3)
    record("API Docker health: unhealthy")
    snapshot("02-outage")
    started = time.monotonic()
    cmd("start", "db")
    healthy = wait_for(lambda: inspect("db", "{{.State.Health.Status}}") == "healthy")
    metrics["db_start_to_healthy_seconds"] = round(healthy-started, 3)
    restored = wait_for(lambda: request(note) == before)
    metrics["healthy_to_first_successful_probe_seconds"] = round(restored-healthy, 3)
    assert cmd("ps", "-q", "api") == api_id
    assert inspect("api", "{{.RestartCount}}") == initial_restarts
    metrics["manual_api_restart"] = False
    metrics["same_note_after_recovery"] = True
    record(f"After recovery: {request(note)}")
    wait_for(lambda: inspect("api", "{{.State.Health.Status}}") == "healthy")
    record("API Docker health: healthy")
    snapshot("03-recovery")
    # Simulate failure of the API process after it has been running.
    try:
        cmd("exec", "-T", "api", "python", "-c", "import os, signal; os.kill(1, signal.SIGUSR1)")
    except RuntimeError:
        pass
    wait_for(lambda: int(inspect("api", "{{.RestartCount}}")) > int(initial_restarts))
    wait_for(lambda: request("/health")[0] == 200)
    wait_for(lambda: inspect("api", "{{.State.Health.Status}}") == "healthy")
    metrics["restart_policy_verified"] = True
    snapshot("04-restart")
finally:
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (out / "events.txt").write_text("\n".join(events), encoding="utf-8")
    # Restore DB even if the experiment fails.
    cmd("start", "db")
