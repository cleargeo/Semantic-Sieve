#!/usr/bin/env python3
"""
Semantic Sieve API v1.1
Three-tier monitoring and alerting system.
"""

import sys
import os
import json
import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

try:
    from sieve_engine import (
        run_all_checks, report_foundation, report_harmonic,
        report_summary, get_unresolved_foundation, resolve_event,
        apply_ttl_auto_resolve, route_event, load_causation_state,
        save_causation_state, CAUSATION_STATE_FILE, STATE_FILE
    )
    ENGINE_AVAILABLE = True
except Exception as e:
    ENGINE_AVAILABLE = False
    print("WARNING: sieve_engine import failed:", str(e))

from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route("/api/v1/health")
def health():
    return jsonify({
        "status": "operational",
        "service": "Semantic Sieve Engine",
        "version": "1.1",
        "engine_available": ENGINE_AVAILABLE,
        "timestamp": datetime.datetime.now().isoformat(),
        "endpoints": [
            "/api/v1/health",
            "/api/v1/check",
            "/api/v1/check/foundation",
            "/api/v1/check/full",
            "/api/v1/recent/foundation",
            "/api/v1/resolve",
            "/api/v1/event",
            "/api/v1/audit",
            "/api/v1/reset"
        ]
    })

@app.route("/api/v1/check")
def check():
    if not ENGINE_AVAILABLE:
        return jsonify({"error": "Engine unavailable", "foundation_alerts": []})
    results = run_all_checks()
    return jsonify(results)

@app.route("/api/v1/check/foundation")
def check_foundation():
    if not ENGINE_AVAILABLE:
        return jsonify({"error": "Engine unavailable", "alerts": []})
    alerts = report_foundation()
    return jsonify({"alerts": alerts})

@app.route("/api/v1/check/full")
def check_full():
    if not ENGINE_AVAILABLE:
        return jsonify({"error": "Engine unavailable"})
    results = run_all_checks()
    return jsonify(results)

@app.route("/api/v1/audit")
def audit():
    if not ENGINE_AVAILABLE:
        return jsonify({"error": "Engine unavailable"})
    state = load_causation_state()
    return jsonify({
        "version": state.get("version"),
        "stats": state.get("stats"),
        "events": state.get("events", [])[-10:]
    })

@app.route("/api/v1/resolve", methods=["POST"])
def resolve():
    if not ENGINE_AVAILABLE:
        return jsonify({"error": "Engine unavailable"}), 503
    data = request.get_json()
    if not data or "id" not in data:
        return jsonify({"error": "Need {id: fn-...}"}), 400
    success = resolve_event(data["id"])
    return jsonify({"resolved": success, "id": data["id"]})

@app.route("/api/v1/event", methods=["POST"])
def inject_event():
    if not ENGINE_AVAILABLE:
        return jsonify({"error": "Engine unavailable"}), 503
    data = request.get_json()
    if not data:
        return jsonify({"error": "Need JSON"}), 400
    tier = data.get("tier", "resonance")
    category = data.get("category", "manual")
    message = data.get("message", "Manual")
    details = data.get("details", {})
    result = route_event(tier, category, message, details)
    return jsonify({"routed": result})

@app.route("/api/v1/reset", methods=["POST"])
def reset():
    for f in [STATE_FILE, CAUSATION_STATE_FILE]:
        if os.path.exists(f):
            os.remove(f)
    return jsonify({"status": "reset"})

if __name__ == "__main__":
    port = 5001
    if "--port" in sys.argv:
        idx = sys.argv.index("--port")
        if idx + 1 < len(sys.argv):
            port = int(sys.argv[idx + 1])
    print("=== Semantic Sieve API v1.1 ===")
    print("Port:", port)
    print("Engine:", "AVAILABLE" if ENGINE_AVAILABLE else "DEGRADED")
    app.run(host="0.0.0.0", port=port, debug=False)
