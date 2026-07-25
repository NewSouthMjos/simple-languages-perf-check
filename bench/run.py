#!/usr/bin/env python3
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPOSE_BASE = ROOT / "docker-compose.yml"
COMPOSE_LIMITED = ROOT / "bench" / "compose.limited.yml"
COMPOSE_PROJECT = "language-perf-check"
MIGRATION = ROOT / "migrations" / "001_create_goods.sql"
PAYLOAD = ROOT / "bench" / "payloads" / "create_good.json"
RESULTS_DIR = ROOT / "results"
RUN_STAMP_FMT = "%Y%m%d_%H%M%S"

LANGUAGES = ("python", "python_v2", "typescript", "csharp", "rust")
MODES = ("unlimited", "limited")
BASE_URL = "http://127.0.0.1:8000"
HEALTH_URL = f"{BASE_URL}/health"
GOODS_URL = f"{BASE_URL}/goods"

AB_CONCURRENCY = 100
WARMUP_SECS = 2
RUN_SECS = 10
RUNS = 3
HEALTH_WAIT_SECS = 120
HEALTH_POLL_SECS = 0.5
COMPOSE_DOWN_RETRIES = 3
NETWORK_START_RETRIES = 3

RPS_RE = re.compile(r"Requests per second:\s+([\d.]+)")
MISSING_RELATION_RE = re.compile(r'relation ["\']?goods["\']? does not exist', re.IGNORECASE)
TOO_MANY_CLIENTS_RE = re.compile(r"too many clients already", re.IGNORECASE)
NETWORK_NOT_FOUND_RE = re.compile(
    r"failed to set up container networking:.*network .* not found|"
    r"network [0-9a-f]+ not found|"
    r"network .* not found",
    re.IGNORECASE,
)
TRUNCATE_RETRIES = 8


@dataclass(frozen=True, slots=True)
class ResultRow:
    language: str
    mode: str
    endpoint: str
    runs: tuple[float, float, float]

    @property
    def avg(self) -> float:
        return sum(self.runs) / len(self.runs)


@dataclass(frozen=True, slots=True)
class AbContext:
    language: str
    mode: str
    endpoint: str
    kind: str


@dataclass(frozen=True, slots=True)
class RunArtifacts:
    stamp: str
    root: Path

    @property
    def results_md(self) -> Path:
        return self.root / "RESULTS.md"

    @property
    def results_csv(self) -> Path:
        return self.root / "RESULTS.csv"

    @property
    def runs_dir(self) -> Path:
        return self.root / "runs"

    @property
    def ab_log(self) -> Path:
        return self.root / "ab_log.txt"

    @property
    def ab_jsonl(self) -> Path:
        return self.root / "runs.jsonl"

    @classmethod
    def create(cls) -> RunArtifacts:
        stamp = datetime.now().astimezone().strftime(RUN_STAMP_FMT)
        root = RESULTS_DIR / stamp
        root.mkdir(parents=True, exist_ok=False)
        (root / "runs").mkdir()
        return cls(stamp=stamp, root=root)

    def link_latest(self) -> None:
        latest = RESULTS_DIR / "LATEST"
        if latest.is_symlink() or latest.exists():
            latest.unlink()
        latest.symlink_to(self.stamp, target_is_directory=True)


def die(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(1)


def require_tools() -> None:
    for tool in ("docker", "ab"):
        if shutil.which(tool) is None:
            die(f"`{tool}` not found on PATH")
    try:
        run_cmd(["docker", "compose", "version"], quiet=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        die(f"docker compose v2 required: {exc}")


def compose_args(
    mode: str,
    *args: str,
    profiles: tuple[str, ...] | None = None,
) -> list[str]:
    cmd = ["docker", "compose", "-p", COMPOSE_PROJECT, "-f", str(COMPOSE_BASE)]
    if mode == "limited":
        cmd.extend(["-f", str(COMPOSE_LIMITED)])
    for profile in profiles or ():
        cmd.extend(["--profile", profile])
    cmd.extend(args)
    return cmd


def compose_cleanup_args(mode: str, *args: str) -> list[str]:
    return compose_args(mode, *args, profiles=LANGUAGES)


def combined_output(proc: subprocess.CompletedProcess[str]) -> str:
    return f"{proc.stdout or ''}\n{proc.stderr or ''}"


def is_network_not_found(text: str) -> bool:
    return NETWORK_NOT_FOUND_RE.search(text) is not None


def print_network_not_found_diagnostic(*, what: str, cmd: list[str]) -> None:
    print(
        "docker networking failure detected:\n"
        f"  what: {what}\n"
        "  cause: compose project network was likely recreated or removed while a\n"
        "         container still referenced the old network ID (common after\n"
        "         stop/down/up cycles on Docker Desktop / WSL2)\n"
        "  recovery:\n"
        f"    docker compose -p {COMPOSE_PROJECT} -f {COMPOSE_BASE} "
        "--profile python --profile python_v2 --profile typescript "
        "--profile csharp --profile rust "
        "down --remove-orphans\n"
        "    docker container prune -f\n"
        f"    docker network prune -f  # or remove stale {COMPOSE_PROJECT}_default\n"
        f"  failed cmd: {' '.join(cmd)}",
        file=sys.stderr,
        flush=True,
    )


def print_cmd_failure(cmd: list[str], proc: subprocess.CompletedProcess[str]) -> None:
    print(f"command failed: exit={proc.returncode}", file=sys.stderr, flush=True)
    print(f"  cmd: {' '.join(cmd)}", file=sys.stderr, flush=True)
    stdout = proc.stdout or ""
    stderr = proc.stderr or ""
    print("--- stdout ---", file=sys.stderr, flush=True)
    print(stdout if stdout else "(empty)", file=sys.stderr, flush=True)
    print("--- stderr ---", file=sys.stderr, flush=True)
    print(stderr if stderr else "(empty)", file=sys.stderr, flush=True)
    if is_network_not_found(combined_output(proc)):
        print_network_not_found_diagnostic(what="compose/docker networking attach", cmd=cmd)


def emit_proc_output(proc: subprocess.CompletedProcess[str]) -> None:
    if proc.stdout:
        print(proc.stdout, end="" if proc.stdout.endswith("\n") else "\n", flush=True)
    if proc.stderr:
        print(
            proc.stderr,
            end="" if proc.stderr.endswith("\n") else "\n",
            file=sys.stderr,
            flush=True,
        )


def run_cmd(
    cmd: list[str],
    *,
    check: bool = True,
    stdin: str | None = None,
    quiet: bool = False,
) -> subprocess.CompletedProcess[str]:
    if not quiet:
        print("+", " ".join(cmd), flush=True)
    try:
        proc = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            input=stdin,
            cwd=ROOT,
        )
    except OSError as exc:
        print(f"command failed to start: {exc}", file=sys.stderr, flush=True)
        print(f"  cmd: {' '.join(cmd)}", file=sys.stderr, flush=True)
        raise

    if proc.returncode != 0:
        if not quiet or check:
            print_cmd_failure(cmd, proc)
        if check:
            raise subprocess.CalledProcessError(
                proc.returncode,
                cmd,
                output=proc.stdout,
                stderr=proc.stderr,
            )
        return proc
    if not quiet:
        emit_proc_output(proc)
    return proc


def compose_down(mode: str, *, volumes: bool = True) -> None:
    run_cmd(compose_cleanup_args(mode, "stop"), check=False)
    time.sleep(1)
    down_args = ["down", "--remove-orphans"]
    if volumes:
        down_args.insert(1, "-v")
    for attempt in range(1, COMPOSE_DOWN_RETRIES + 1):
        proc = run_cmd(
            compose_cleanup_args(mode, *down_args),
            check=False,
        )
        combined = combined_output(proc)
        if proc.returncode == 0:
            return
        network_busy = "resource is still in use" in combined.lower()
        if network_busy and attempt < COMPOSE_DOWN_RETRIES:
            print(
                f"compose down network still in use (attempt {attempt}/{COMPOSE_DOWN_RETRIES}); retrying",
                flush=True,
            )
            time.sleep(2 * attempt)
            continue
        if network_busy:
            print(
                "warning: compose down left a network in use; continuing",
                file=sys.stderr,
                flush=True,
            )
            return
        print(
            f"warning: compose down failed (exit={proc.returncode}); continuing cleanup",
            file=sys.stderr,
            flush=True,
        )
        return


def default_network_name() -> str:
    return f"{COMPOSE_PROJECT}_default"


def compose_network_exists() -> bool:
    proc = run_cmd(
        ["docker", "network", "inspect", default_network_name()],
        check=False,
        quiet=True,
    )
    return proc.returncode == 0


def ensure_compose_network(mode: str) -> None:
    if compose_network_exists():
        return
    print(
        f"compose network {default_network_name()} missing; recreating via postgres up",
        flush=True,
    )
    run_cmd(compose_args(mode, "up", "-d", "postgres"))
    wait_postgres(mode)


def remove_app_container(mode: str, language: str) -> None:
    run_cmd(
        compose_args(mode, "rm", "-f", "-s", language, profiles=(language,)),
        check=False,
    )


def recover_stale_network(mode: str, language: str) -> None:
    print(
        "recovering from stale compose network: down --remove-orphans (keeping volumes)",
        flush=True,
    )
    remove_app_container(mode, language)
    compose_down(mode, volumes=False)
    time.sleep(1)
    run_cmd(compose_args(mode, "up", "-d", "postgres"))
    wait_postgres(mode)
    ensure_compose_network(mode)
    apply_migration(mode)


def start_app(mode: str, language: str) -> None:
    last_exc: subprocess.CalledProcessError | None = None
    for attempt in range(1, NETWORK_START_RETRIES + 1):
        ensure_compose_network(mode)
        remove_app_container(mode, language)
        cmd = compose_args(
            mode,
            "up",
            "-d",
            "--build",
            "--force-recreate",
            language,
            profiles=(language,),
        )
        try:
            run_cmd(cmd)
            return
        except subprocess.CalledProcessError as exc:
            last_exc = exc
            combined = f"{exc.output or ''}{exc.stderr or ''}"
            if not is_network_not_found(combined):
                raise
            print_network_not_found_diagnostic(
                what=f"app start ({language}) / networking attach",
                cmd=cmd,
            )
            if attempt >= NETWORK_START_RETRIES:
                break
            print(
                f"network race on app start "
                f"(attempt {attempt}/{NETWORK_START_RETRIES}); recovering",
                flush=True,
            )
            recover_stale_network(mode, language)
            time.sleep(2 * attempt)
    assert last_exc is not None
    raise last_exc


def wait_postgres(mode: str) -> None:
    deadline = time.monotonic() + HEALTH_WAIT_SECS
    last_cmd: list[str] | None = None
    last_proc: subprocess.CompletedProcess[str] | None = None
    while time.monotonic() < deadline:
        cmd = compose_args(
            mode,
            "exec",
            "-T",
            "postgres",
            "pg_isready",
            "-U",
            "bench",
            "-d",
            "bench",
        )
        proc = run_cmd(cmd, check=False, quiet=True)
        if proc.returncode == 0:
            return
        last_cmd = cmd
        last_proc = proc
        time.sleep(HEALTH_POLL_SECS)
    if last_cmd is not None and last_proc is not None:
        print_cmd_failure(last_cmd, last_proc)
    die("postgres did not become ready in time")


def psql(mode: str, *psql_args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    cmd = compose_args(
        mode,
        "exec",
        "-T",
        "postgres",
        "psql",
        "-v",
        "ON_ERROR_STOP=1",
        "-U",
        "bench",
        "-d",
        "bench",
        *psql_args,
    )
    return run_cmd(cmd, stdin=stdin)


def apply_migration(mode: str) -> None:
    sql = MIGRATION.read_text(encoding="utf-8")
    psql(mode, stdin=sql)


def truncate_goods(mode: str) -> None:
    last_exc: subprocess.CalledProcessError | None = None
    for attempt in range(1, TRUNCATE_RETRIES + 1):
        try:
            psql(mode, "-c", "TRUNCATE goods;")
            return
        except subprocess.CalledProcessError as exc:
            last_exc = exc
            combined = f"{exc.output or ''}{exc.stderr or ''}"
            if MISSING_RELATION_RE.search(combined):
                die(
                    "TRUNCATE goods failed: table `goods` does not exist "
                    "(migration may not have applied; check postgres logs / compose project)"
                )
            if TOO_MANY_CLIENTS_RE.search(combined) and attempt < TRUNCATE_RETRIES:
                wait = min(2.0 * attempt, 10.0)
                print(
                    f"TRUNCATE blocked by too many clients "
                    f"(attempt {attempt}/{TRUNCATE_RETRIES}); sleeping {wait:.1f}s",
                    flush=True,
                )
                time.sleep(wait)
                continue
            raise
    if last_exc is not None:
        raise last_exc


def wait_health() -> None:
    deadline = time.monotonic() + HEALTH_WAIT_SECS
    last_err = ""
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(HEALTH_URL, timeout=2) as resp:
                body = resp.read().decode("utf-8")
                if resp.status == 200 and body == "OK":
                    return
                last_err = f"status={resp.status} body={body!r}"
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = str(exc)
        time.sleep(HEALTH_POLL_SECS)
    die(f"app /health not ready: {last_err}")


def parse_rps(output: str) -> float | None:
    match = RPS_RE.search(output)
    if match is None:
        return None
    return float(match.group(1))


def endpoint_slug(endpoint: str) -> str:
    return endpoint.lower().replace(" ", "_").replace("/", "")


def persist_ab_result(
    *,
    artifacts: RunArtifacts,
    ctx: AbContext,
    cmd: list[str],
    secs: int,
    proc: subprocess.CompletedProcess[str],
    rps: float | None,
) -> None:
    artifacts.runs_dir.mkdir(parents=True, exist_ok=True)

    ts = datetime.now(UTC)
    ts_label = ts.strftime("%Y%m%dT%H%M%SZ")
    stamp = ts.isoformat()
    stdout = proc.stdout or ""
    stderr = proc.stderr or ""
    rps_line = ""
    if match := RPS_RE.search(stdout + stderr):
        rps_line = match.group(0)

    record = {
        "timestamp": stamp,
        "language": ctx.language,
        "mode": ctx.mode,
        "endpoint": ctx.endpoint,
        "kind": ctx.kind,
        "ab_command": cmd,
        "ab_params": {"-t": secs, "-c": AB_CONCURRENCY, "-k": True},
        "rps": rps,
        "exit_code": proc.returncode,
        "stdout": stdout,
        "stderr": stderr,
        "rps_line": rps_line,
    }

    slug = endpoint_slug(ctx.endpoint)
    run_path = artifacts.runs_dir / f"{ctx.mode}_{ctx.language}_{slug}_{ctx.kind}_{ts_label}.txt"
    lines = [
        f"timestamp: {stamp}",
        f"language: {ctx.language}",
        f"mode: {ctx.mode}",
        f"endpoint: {ctx.endpoint}",
        f"kind: {ctx.kind}",
        f"ab_command: {' '.join(cmd)}",
        f"ab_params: -t {secs} -c {AB_CONCURRENCY} -k",
        f"rps: {rps if rps is not None else 'unparsed'}",
        f"exit_code: {proc.returncode}",
        f"rps_line: {rps_line or '(none)'}",
        "",
        "--- stdout ---",
        stdout if stdout else "(empty)",
        "",
        "--- stderr ---",
        stderr if stderr else "(empty)",
        "",
    ]
    run_path.write_text("\n".join(lines), encoding="utf-8")

    with artifacts.ab_log.open("a", encoding="utf-8") as fh:
        fh.write(f"\n===== {stamp} {ctx.mode}/{ctx.language} {ctx.endpoint} {ctx.kind} =====\n")
        fh.write(f"cmd: {' '.join(cmd)}\n")
        fh.write(f"rps: {rps if rps is not None else 'unparsed'}\n")
        fh.write(f"file: {run_path.relative_to(ROOT)}\n")
        if rps_line:
            fh.write(f"{rps_line}\n")
        fh.write(stdout)
        if stderr:
            fh.write("\n--- stderr ---\n")
            fh.write(stderr)
        fh.write("\n")

    with artifacts.ab_jsonl.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_ab(*, url: str, secs: int, post: bool, ctx: AbContext, artifacts: RunArtifacts) -> float:
    cmd = ["ab", "-t", str(secs), "-c", str(AB_CONCURRENCY), "-k"]
    if post:
        cmd.extend(["-p", str(PAYLOAD), "-T", "application/json"])
    cmd.append(url)
    print("+", " ".join(cmd), flush=True)
    proc = subprocess.run(cmd, check=False, capture_output=True, text=True, cwd=ROOT)
    combined = (proc.stdout or "") + (proc.stderr or "")
    print(combined, flush=True)
    rps = parse_rps(combined)
    persist_ab_result(
        artifacts=artifacts,
        ctx=ctx,
        cmd=cmd,
        secs=secs,
        proc=proc,
        rps=rps,
    )
    if proc.returncode != 0:
        print_cmd_failure(cmd, proc)
        raise subprocess.CalledProcessError(
            proc.returncode,
            cmd,
            output=proc.stdout,
            stderr=proc.stderr,
        )
    if rps is None:
        die(f"failed to parse RPS from ab output:\n{combined}")
    return rps


def measure_endpoint(
    *,
    url: str,
    post: bool,
    mode: str,
    language: str,
    endpoint: str,
    artifacts: RunArtifacts,
) -> tuple[float, float, float]:
    if post:
        truncate_goods(mode)
    run_ab(
        url=url,
        secs=WARMUP_SECS,
        post=post,
        ctx=AbContext(language, mode, endpoint, "warmup"),
        artifacts=artifacts,
    )
    values: list[float] = []
    for i in range(1, RUNS + 1):
        if post:
            truncate_goods(mode)
        values.append(
            run_ab(
                url=url,
                secs=RUN_SECS,
                post=post,
                ctx=AbContext(language, mode, endpoint, f"run{i}"),
                artifacts=artifacts,
            )
        )
    return (values[0], values[1], values[2])


def run_language(language: str, mode: str, artifacts: RunArtifacts) -> list[ResultRow]:
    print(f"\n=== {language} / {mode} ===", flush=True)
    compose_down(mode)
    run_cmd(compose_args(mode, "up", "-d", "postgres"))
    wait_postgres(mode)
    ensure_compose_network(mode)
    apply_migration(mode)
    start_app(mode, language)
    wait_health()

    health_runs = measure_endpoint(
        url=HEALTH_URL,
        post=False,
        mode=mode,
        language=language,
        endpoint="GET /health",
        artifacts=artifacts,
    )
    truncate_goods(mode)
    post_runs = measure_endpoint(
        url=GOODS_URL,
        post=True,
        mode=mode,
        language=language,
        endpoint="POST /goods",
        artifacts=artifacts,
    )

    remove_app_container(mode, language)
    compose_down(mode)

    return [
        ResultRow(language, mode, "GET /health", health_runs),
        ResultRow(language, mode, "POST /goods", post_runs),
    ]


def fmt_rps(value: float) -> str:
    return f"{value:.2f}"


def write_results(rows: list[ResultRow], artifacts: RunArtifacts) -> None:
    artifacts.root.mkdir(parents=True, exist_ok=True)

    lines = [
        "# Results",
        "",
        f"Run stamp (local time): `{artifacts.stamp}`",
        "",
        "Apache Bench: warmup 2s discarded, then 3 × 10s at `-c 100 -k`.",
        "",
        "Modes: **unlimited** (no app resource caps), **limited** (app `cpus: 1.0`, `mem_limit: 512m`; Postgres unlimited).",
        "",
        "| Language | Mode | Endpoint | Run1 | Run2 | Run3 | Avg |",
        "|----------|------|----------|------|------|------|-----|",
    ]
    for row in rows:
        lines.append(
            f"| {row.language} | {row.mode} | {row.endpoint} | {fmt_rps(row.runs[0])} | {fmt_rps(row.runs[1])} | {fmt_rps(row.runs[2])} | {fmt_rps(row.avg)} |"
        )
    lines.append("")
    artifacts.results_md.write_text("\n".join(lines), encoding="utf-8")

    with artifacts.results_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["language", "mode", "endpoint", "run1", "run2", "run3", "avg"])
        for row in rows:
            writer.writerow(
                [
                    row.language,
                    row.mode,
                    row.endpoint,
                    fmt_rps(row.runs[0]),
                    fmt_rps(row.runs[1]),
                    fmt_rps(row.runs[2]),
                    fmt_rps(row.avg),
                ]
            )

    artifacts.link_latest()
    print(f"\nwrote {artifacts.results_md}", flush=True)
    print(f"wrote {artifacts.results_csv}", flush=True)
    print(f"latest -> {RESULTS_DIR / 'LATEST'}", flush=True)


def parse_csv_set(raw: str, *, allowed: tuple[str, ...], label: str) -> list[str]:
    items = [part.strip().lower() for part in raw.split(",") if part.strip()]
    if not items:
        die(f"--{label} must list at least one value")
    unknown = sorted({item for item in items if item not in allowed})
    if unknown:
        die(f"unknown {label}: {', '.join(unknown)} (allowed: {', '.join(allowed)})")
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run language RPS benchmark matrix")
    parser.add_argument(
        "-l",
        "--languages",
        default=",".join(LANGUAGES),
        help=f"comma-separated languages (default: {','.join(LANGUAGES)})",
    )
    parser.add_argument(
        "-m",
        "--modes",
        default=",".join(MODES),
        help=f"comma-separated modes (default: {','.join(MODES)})",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    languages = parse_csv_set(args.languages, allowed=LANGUAGES, label="languages")
    modes = parse_csv_set(args.modes, allowed=MODES, label="modes")

    require_tools()
    if not MIGRATION.is_file():
        die(f"missing migration: {MIGRATION}")
    if not PAYLOAD.is_file():
        die(f"missing payload: {PAYLOAD}")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    artifacts = RunArtifacts.create()
    print(f"run artifacts: {artifacts.root}", flush=True)

    rows: list[ResultRow] = []
    try:
        for mode in modes:
            for language in languages:
                rows.extend(run_language(language, mode, artifacts))
                write_results(rows, artifacts)
    finally:
        compose_down("unlimited")
        compose_down("limited")

    write_results(rows, artifacts)


if __name__ == "__main__":
    main()
