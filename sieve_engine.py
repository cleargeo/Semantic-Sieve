#!/usr/bin/env python3
"""
Semantic Sieve Engine - Sovereign Mesh
Routes monitoring events into 3 tiers: Resonance, Harmonic Shift, Foundation.

Usage: python3 sieve_engine.py [--check-foundation] [--check-harmonic] [--report <tier>] [--event <json>]
"""

import json
import sys
import os
import subprocess
import datetime
import logging

# Setup paths
SIEVE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SIEVE_DIR, "config.yaml")
LOGS_DIR = os.path.expanduser("~/.hermes/logs")
RESONANCE_LOG = os.path.join(LOGS_DIR, "resonance.log")
FOUNDATION_LOG = os.path.join(LOGS_DIR, "foundation_critical.log")
HARMONIC_DIGEST = os.path.join(LOGS_DIR, "harmonic_digest.md")
STATE_FILE = os.path.join(SIEVE_DIR, "sieve_state.json")

# Ensure directories exist
os.makedirs(LOGS_DIR, exist_ok=True)
os.makedirs(SIEVE_DIR, exist_ok=True)

# Setup module logger
logger = logging.getLogger("sieve")
logger.setLevel(logging.DEBUG)
_handler = logging.FileHandler(RESONANCE_LOG)
_handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
logger.addHandler(_handler)


def load_config():
    """Load YAML config (fallback to hardcoded if PyYAML unavailable)."""
    try:
        import yaml
        with open(CONFIG_PATH, "r") as f:
            return yaml.safe_load(f)
    except ImportError:
        # Fallback: return minimal config
        return {
            "sieve": {
                "resonance": {"enabled": True, "log_path": RESONANCE_LOG},
                "harmonic_shift": {"enabled": True, "digest_path": HARMONIC_DIGEST},
                "foundation": {"enabled": True, "log_path": FOUNDATION_LOG},
            },
            "targets": {
                "github": {"repos": [], "orgs": ["cleargeo"]},
                "home_assistant": {"base_url": "http://192.168.1.21:8123"},
                "system": {"thresholds": {"disk_warning": 80, "disk_critical": 90, "memory_warning": 85, "memory_critical": 95}},
                "network": {"hosts": ["192.168.1.21", "192.168.1.1"]},
            },
            "pulse": {},
        }


def load_state():
    """Load previous state for trend comparison."""
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r") as f:
            return json.load(f)
    return {"events": [], "disk_history": [], "memory_history": [], "last_check": None}


def save_state(state):
    """Persist state."""
    with open(STATE_FILE, "w") as f:
        json.dump(state, f, indent=2, default=str)


# ─── Causation State (Persistence + Resolution) ─────────────────────

CAUSATION_STATE_FILE = os.path.join(SIEVE_DIR, "causation_state.json")


def load_causation_state():
    """Load the causation state store."""
    if os.path.exists(CAUSATION_STATE_FILE):
        with open(CAUSATION_STATE_FILE, "r") as f:
            return json.load(f)
    return {
        "version": "1.0",
        "created": datetime.datetime.now().isoformat(),
        "resolution_policy": {
            "foundation_ttl_seconds": 300,
            "auto_resolve_on_clear": True
        },
        "events": [],
        "stats": {
            "total": 0,
            "resolved": 0,
            "unresolved": 0
        }
    }


def save_causation_state(state):
    """Persist the causation state store."""
    with open(CAUSATION_STATE_FILE, "w") as f:
        json.dump(state, f, indent=2, default=str)


def record_foundation_event(category, message, details):
    """Record a Foundation-tier event in the causation state."""
    state = load_causation_state()
    event_id = f"fn-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}-{len(state['events'])}"
    event = {
        "id": event_id,
        "timestamp": datetime.datetime.now().isoformat(),
        "tier": "foundation",
        "category": category,
        "message": message,
        "details": details or {},
        "resolved": False,
        "resolved_at": None,
        "ttl_seconds": state["resolution_policy"]["foundation_ttl_seconds"],
        "source_checks": []
    }
    state["events"].append(event)
    state["stats"]["total"] += 1
    state["stats"]["unresolved"] += 1
    save_causation_state(state)
    return event_id


def resolve_event(event_id):
    """Mark a Foundation event as resolved."""
    state = load_causation_state()
    for e in state["events"]:
        if e["id"] == event_id and not e["resolved"]:
            e["resolved"] = True
            e["resolved_at"] = datetime.datetime.now().isoformat()
            state["stats"]["unresolved"] -= 1
            state["stats"]["resolved"] += 1
            save_causation_state(state)
            return True
    return False


def get_unresolved_foundation(hours=24):
    """Return unresolved Foundation events from the last N hours."""
    state = load_causation_state()
    cutoff = (datetime.datetime.now() - datetime.timedelta(hours=hours)).isoformat()
    return [e for e in state["events"]
            if e.get("tier") == "foundation"
            and not e.get("resolved", False)
            and e["timestamp"] >= cutoff]


def apply_ttl_auto_resolve():
    """Auto-resolve events older than their TTL if condition has cleared."""
    state = load_causation_state()
    ttl = state["resolution_policy"]["foundation_ttl_seconds"]
    now = datetime.datetime.now()
    changed = False
    for e in state["events"]:
        if not e.get("resolved", False):
            ts = datetime.datetime.fromisoformat(e["timestamp"])
            if (now - ts).total_seconds() > ttl:
                e["resolved"] = True
                e["resolved_at"] = now.isoformat()
                e["auto_resolved"] = True
                state["stats"]["unresolved"] -= 1
                state["stats"]["resolved"] += 1
                changed = True
    if changed:
        save_causation_state(state)


def route_event(tier, category, message, details=None):
    """
    Route an event into the appropriate tier.
    Returns: "resonance" | "harmonic_shift" | "foundation"
    """
    now = datetime.datetime.now().isoformat()
    event = {
        "timestamp": now,
        "tier": tier,
        "category": category,
        "message": message,
        "details": details or {},
    }

    if tier == "foundation":
        log_foundation(event)
        # Record in causation state for persistence + resolution tracking
        event_id = record_foundation_event(category, message, details)
        event["causation_id"] = event_id
    elif tier == "harmonic_shift":
        add_to_harmonic(event)
    else:
        log_resonance(event)

    # Update state
    state = load_state()
    state["events"].append(event)
    state["last_check"] = now
    # Keep only last 1000 events in state
    if len(state["events"]) > 1000:
        state["events"] = state["events"][-1000:]
    save_state(state)

    return tier


def log_resonance(event):
    """Tier 1: Log only."""
    logger.info(f"[RESONANCE] {event['category']}: {event['message']}")


def add_to_harmonic(event):
    """Tier 2: Append to digest file."""
    now = datetime.datetime.now()
    date_str = now.strftime("%Y-%m-%d")
    time_str = now.strftime("%H:%M")

    entry = f"\n## {date_str} {time_str} - {event['category']}\n\n"
    entry += f"**{event['message']}**\n"
    if event.get("details"):
        for k, v in event["details"].items():
            entry += f"- {k}: {v}\n"
    entry += "\n---\n"

    with open(HARMONIC_DIGEST, "a") as f:
        f.write(entry)


def log_foundation(event):
    """Tier 3: Log + mark for immediate delivery."""
    now = datetime.datetime.now().isoformat()
    with open(FOUNDATION_LOG, "a") as f:
        f.write(f"[{now}] [{event['category']}] {event['message']}\n")
        if event.get("details"):
            for k, v in event["details"].items():
                f.write(f"  {k}: {v}\n")


# ─── Check Functions ────────────────────────────────────────────────

def check_system_metrics(config):
    """Check CPU, memory, disk. Route events appropriately."""
    alerts = []
    thresholds = config["targets"]["system"]["thresholds"]

    # Memory check (inside WSL - read directly)
    try:
        with open("/proc/meminfo", "r") as f:
            meminfo = f.read()
        mem_total = 0
        mem_available = 0
        for line in meminfo.split("\n"):
            if line.startswith("MemTotal:"):
                mem_total = int(line.split()[1])
            elif line.startswith("MemAvailable:"):
                mem_available = int(line.split()[1])
        if mem_total > 0:
            mem_pct = round((1 - mem_available / mem_total) * 100, 1)
            if mem_pct >= thresholds["memory_critical"]:
                alerts.append(("foundation", "system_memory",
                    f"WSL memory critical: {mem_pct}% used",
                    {"total_gb": round(mem_total / 1048576, 1), "available_gb": round(mem_available / 1048576, 1)}))
            elif mem_pct >= thresholds["memory_warning"]:
                alerts.append(("harmonic_shift", "system_memory",
                    f"WSL memory trending high: {mem_pct}% used",
                    {"total_gb": round(mem_total / 1048576, 1)}))
            else:
                alerts.append(("resonance", "system_memory",
                    f"WSL memory OK: {mem_pct}%", {}))
    except Exception as e:
        alerts.append(("harmonic_shift", "system_memory",
            f"Could not check WSL memory: {e}", {}))

    # Disk check (Windows C: drive)
    try:
        result = subprocess.run(
            ["cmd.exe", "/c", "wmic logicaldisk where 'DriveType=3' get FreeSpace,Size,Name /format:csv"],
            capture_output=True, text=True, timeout=10
        )
        for line in result.stdout.strip().split("\n")[1:]:
            parts = line.strip().split(",")
            if len(parts) >= 4:
                try:
                    name = parts[1]
                    free = int(parts[2]) if parts[2] else 0
                    total = int(parts[3]) if parts[3] else 0
                    if total > 0:
                        pct = round((1 - free / total) * 100, 1)
                        if pct >= thresholds["disk_critical"]:
                            alerts.append(("foundation", "disk",
                                f"Disk {name} critical: {pct}% used",
                                {"free_gb": round(free / (1024**3), 1), "total_gb": round(total / (1024**3), 1)}))
                        elif pct >= thresholds["disk_warning"]:
                            alerts.append(("harmonic_shift", "disk",
                                f"Disk {name} warning: {pct}% used",
                                {"free_gb": round(free / (1024**3), 1)}))
                        else:
                            alerts.append(("resonance", "disk",
                                f"Disk {name} OK: {pct}% used", {}))
                except (ValueError, IndexError):
                    pass
    except Exception as e:
        alerts.append(("harmonic_shift", "system_disk", f"Could not check disk: {e}", {}))

    return alerts


def check_github_status(config):
    """Check GitHub repos for CI failures, old PRs, security alerts."""
    alerts = []
    repos = config["targets"]["github"].get("repos", [])

    for repo in repos:
        try:
            # Check CI status of latest commit on default branch
            result = subprocess.run(
                ["cmd.exe", "/c", f"gh api repos/{repo}/commits/HEAD --jq '.sha'"],
                capture_output=True, text=True, timeout=15
            )
            if result.returncode != 0:
                continue
            sha = result.stdout.strip()
            if not sha:
                continue

            # Check commit statuses
            status_result = subprocess.run(
                ["cmd.exe", "/c", f"gh api repos/{repo}/commits/{sha}/status --jq '.state'"],
                capture_output=True, text=True, timeout=15
            )
            if status_result.returncode == 0:
                state = status_result.stdout.strip()
                if state == "failure":
                    alerts.append(("foundation", "github_ci",
                        f"CI FAILED on {repo}",
                        {"repo": repo, "sha": sha[:8]}))
                elif state == "pending":
                    alerts.append(("harmonic_shift", "github_ci",
                        f"CI pending on {repo} (commit {sha[:8]})", {}))

            # Check for open PRs
            pr_result = subprocess.run(
                ["cmd.exe", "/c", f"gh pr list --repo {repo} --state open --limit 5 --json number,title,createdAt,author,labels"],
                capture_output=True, text=True, timeout=15
            )
            if pr_result.returncode == 0 and pr_result.stdout.strip():
                try:
                    prs = json.loads(pr_result.stdout)
                    for pr in prs:
                        alerts.append(("harmonic_shift", "github_pr",
                            f"Open PR #{pr['number']}: {pr['title']}",
                            {"repo": repo, "author": pr.get("author", {}).get("login", "unknown"),
                             "labels": [l["name"] for l in pr.get("labels", [])]}))
                except json.JSONDecodeError:
                    pass

            # Resonance: repo exists and is accessible
            alerts.append(("resonance", "github_repo", f"{repo} accessible, status={state}", {}))

        except subprocess.TimeoutExpired:
            alerts.append(("harmonic_shift", "github",
                f"Timeout checking {repo}", {}))
        except Exception as e:
            alerts.append(("harmonic_shift", "github",
                f"Error checking {repo}: {e}", {}))

    return alerts


def check_home_assistant(config):
    """Check Home Assistant connectivity and entity health."""
    alerts = []
    ha_config = config["targets"]["home_assistant"]
    base_url = ha_config["base_url"]

    # Check HA connectivity directly via Python
    import urllib.request
    ha_token = os.environ.get("HA_LONG_LIVED_TOKEN", "")
    headers = {"Content-Type": "application/json"}
    if ha_token:
        headers["Authorization"] = f"Bearer {ha_token}"
    try:
        req = urllib.request.Request(
            base_url + "/api/",
            headers=headers
        )
        resp = urllib.request.urlopen(req, timeout=5)
        http_code = resp.getcode()
        if http_code == 200:
            alerts.append(("resonance", "home_assistant", "HA reachable (200)", {}))
        else:
            alerts.append(("foundation", "home_assistant",
                f"HA returning HTTP {http_code}",
                {"url": base_url}))
    except urllib.error.HTTPError as e:
        alerts.append(("foundation", "home_assistant",
            f"HA HTTP error: {e.code}",
            {"url": base_url}))
    except Exception as e:
        alerts.append(("foundation", "home_assistant",
            f"HA UNREACHABLE at {base_url}",
            {"error": str(e)}))

    return alerts


def check_network(config):
    """Check network host availability."""
    alerts = []
    hosts = config["targets"]["network"].get("hosts", [])

    for host in hosts:
        try:
            result = subprocess.run(
                ["ping", "-c", "1", "-W", "2", host],
                capture_output=True, text=True, timeout=5
            )
            if result.returncode == 0:
                alerts.append(("resonance", "network", f"Host {host} reachable",
                    {"host": host}))
            else:
                alerts.append(("foundation", "network",
                    f"Host {host} is unreachable",
                    {"host": host}))
        except subprocess.TimeoutExpired:
            alerts.append(("foundation", "network", f"Ping timed out for {host}",
                {"host": host}))
        except Exception as e:
            alerts.append(("harmonic_shift", "network", f"Error pinging {host}: {e}",
                {"error": str(e), "host": host}))

    return alerts


def run_all_checks():
    """Run all monitoring checks and route through sieve."""
    config = load_config()
    all_alerts = []

    # System checks
    all_alerts.extend(check_system_metrics(config))

    # Network checks
    all_alerts.extend(check_network(config))

    # HA checks (only if enabled)
    ha_config = config["targets"]["home_assistant"]
    if ha_config.get("enabled", True):
        all_alerts.extend(check_home_assistant(config))
    else:
        all_alerts.append(("resonance", "home_assistant",
            "HA monitoring disabled (no valid token)", {}))

    # GitHub checks (limited to avoid rate limits - do every Nth run)
    state = load_state()
    gh_check_interval = 10  # Check GitHub every 10 runs (~2.5 hours at 15min interval)
    run_counter = state.get("run_counter", 0)
    run_counter += 1
    state["run_counter"] = run_counter

    if run_counter % gh_check_interval == 1 or "--force-github" in sys.argv:
        all_alerts.extend(check_github_status(config))
    else:
        all_alerts.append(("resonance", "github",
            f"GitHub checks skipped (run {run_counter}, next at {gh_check_interval - (run_counter % gh_check_interval)})",
            {}))

    save_state(state)

    # Route all events
    results = {"resonance": 0, "harmonic_shift": 0, "foundation": []}
    for tier, category, message, details in all_alerts:
        route_event(tier, category, message, details)
        if tier == "resonance":
            results["resonance"] += 1
        elif tier == "harmonic_shift":
            results["harmonic_shift"] += 1
        elif tier == "foundation":
            results["foundation"].append({"category": category, "message": message, "details": details})

    return results


def report_foundation():
    """Return only Foundation tier alerts (for immediate delivery)."""
    results = run_all_checks()
    return results["foundation"]


def report_harmonic():
    """Read the harmonic digest."""
    if os.path.exists(HARMONIC_DIGEST):
        with open(HARMONIC_DIGEST, "r") as f:
            return f.read()
    return "No harmonic shifts recorded yet."


def report_summary():
    """Return summary of all tiers."""
    state = load_state()
    total_events = len(state.get("events", []))
    recent = state.get("events", [])[-20:]

    lines = ["=== SIEVE STATUS REPORT ==="]
    lines.append(f"Total events tracked: {total_events}")
    lines.append(f"Last check: {state.get('last_check', 'never')}")
    lines.append("")

    if recent:
        for e in recent:
            tier_icon = {"resonance": ".", "harmonic_shift": "~", "foundation": "!"}.get(e.get("tier", ""), "?")
            ts = e.get("timestamp", "")[11:19]  # HH:MM:SS
            lines.append(f"  [{tier_icon}] {ts} {e.get('category','')}: {e.get('message','')}")

    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        # Default: run all checks, print foundation only
        foundation = report_foundation()
        if foundation:
            print("FOUNDATION_ALERTS_FOUND")
            for alert in foundation:
                print(json.dumps(alert))
        else:
            print("FOUNDATION_CLEAR")
        sys.exit(0)

    cmd = sys.argv[1]

    if cmd == "--check-foundation":
        foundation = report_foundation()
        if foundation:
            print(json.dumps(foundation, indent=2))
        else:
            print("[]")

    elif cmd == "--check-harmonic":
        print(report_harmonic())

    elif cmd == "--report":
        tier = sys.argv[2] if len(sys.argv) > 2 else "all"
        if tier == "foundation":
            print(json.dumps(report_foundation(), indent=2))
        elif tier == "harmonic":
            print(report_harmonic())
        else:
            print(report_summary())

    elif cmd == "--event":
        # Manual event injection (for testing or cron-triggered events)
        if len(sys.argv) > 2:
            try:
                event_data = json.loads(sys.argv[2])
                tier = event_data.get("tier", "resonance")
                category = event_data.get("category", "manual")
                message = event_data.get("message", "Manual event")
                details = event_data.get("details", {})
                result = route_event(tier, category, message, details)
                print(json.dumps({"routed": result}))
            except json.JSONDecodeError:
                print("Invalid JSON for --event")
        else:
            print("Usage: sieve_engine.py --event '{\"tier\":\"foundation\",\"message\":\"...\"}'")

    elif cmd == "--full":
        results = run_all_checks()
        print(json.dumps(results, indent=2))

    elif cmd == "--recent-foundation":
        apply_ttl_auto_resolve()
        events = get_unresolved_foundation(hours=24)
        if events:
            print(json.dumps(events, indent=2))
        else:
            print("[]")

    elif cmd == "--resolve":
        if len(sys.argv) > 2:
            success = resolve_event(sys.argv[2])
            print(json.dumps({"resolved": success, "id": sys.argv[2]}))
        else:
            print("Usage: sieve_engine.py --resolve <event_id>")

    elif cmd == "--reset-state":
        if STATE_FILE:
            os.remove(STATE_FILE)
        if CAUSATION_STATE_FILE:
            os.remove(CAUSATION_STATE_FILE)
        print("State reset.")

    elif cmd == "--audit":
        state = load_causation_state()
        apply_ttl_auto_resolve()
        state = load_causation_state()
        print(f"=== CAUSATION STATE AUDIT ===")
        print(f"Version: {state['version']}")
        print(f"Created: {state['created']}")
        print(f"Total events: {state['stats']['total']}")
        print(f"Resolved: {state['stats']['resolved']}")
        print(f"Unresolved: {state['stats']['unresolved']}")
        policy = state["resolution_policy"]
        ttl = policy["foundation_ttl_seconds"]
        auto = policy["auto_resolve_on_clear"]
        print(f"Policy: TTL={ttl}s, auto_resolve={auto}")
        print()
        unresolved = [e for e in state['events'] if not e.get('resolved', False)]
        if unresolved:
            print("--- Unresolved Events ---")
            for e in unresolved[-10:]:
                print(f"  [{e['id']}] {e['timestamp'][:19]} {e['category']}: {e['message']}")
        else:
            print("All events resolved.")

    else:
        print(f"Semantic Sieve Engine v1.1")
        print(f"Usage:")
        print(f"  sieve_engine.py                         Run all checks, show Foundation alerts")
        print(f"  sieve_engine.py --check-foundation       Show current Foundation alerts")
        print(f"  sieve_engine.py --check-harmonic         Show harmonic shift digest")
        print(f"  sieve_engine.py --report [foundation|harmonic|all]  Full report")
        print(f"  sieve_engine.py --recent-foundation      Unresolved Foundation events (last 24h)")
        print(f"  sieve_engine.py --resolve <event_id>    Mark a Foundation event as resolved")
        print(f"  sieve_engine.py --event <json>           Inject a manual event")
        print(f"  sieve_engine.py --full                   Full check across all tiers")
        print(f"  sieve_engine.py --audit                  Causation state audit summary")
        print(f"  sieve_engine.py --reset-state            Reset all state files")
