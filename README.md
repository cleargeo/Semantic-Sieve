# Semantic Sieve Engine v1.1

> Three-tier monitoring and alerting: Resonance (silent), Harmonic Shift
> (awareness), Foundation (immediate engagement).

## Quick Start

```bash
pip install pyyaml flask
python api_sieve.py --port 5001
```

Then visit `http://localhost:5001/api/v1/health`.

## Architecture

Events are routed into three tiers:
- **Resonance**: Self-healing operations, routine handshakes. No notification.
- **Harmonic Shift**: Significant trends, new patterns. Logged to digest.
- **Foundation**: Critical anomalies requiring immediate action. Alerted.

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| /api/v1/health | GET | Service status |
| /api/v1/check | GET | Run all checks |
| /api/v1/check/foundation | GET | Foundation alerts only |
| /api/v1/recent/foundation | GET | Unresolved Foundation events (24h TTL) |
| /api/v1/event | POST | Inject event (JSON: tier, category, message) |
| /api/v1/resolve | POST | Mark event resolved (JSON: id) |
| /api/v1/audit | GET | Causation state audit |
| /api/v1/reset | POST | Reset all state |

## Contributing

Follow the Half-Shekel Protocol: each contributor gives their "half" by
testing, documenting, and reporting. Truth, when applied, is self-authenticating.
