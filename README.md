# FinShield AI — Everyday Money, Scam & EMI Safety Co-Pilot
*(Powered by a Resilient AI & Data Science MLOps Pipeline)*

FinShield AI translates high-stakes financial risk engineering into a simple, everyday safety tool for common people in India (`₹`), backed by real MLOps resilience (data-quality quarantine, MLflow Champion/Challenger registry, PSI/KS drift monitoring, and automatic Circuit-Breaker fallback to deterministic safety rules).

## Everyday Features
1. **Today's Money Check:** 30-second cashflow health score, liquid cash buffer days, monthly surplus, and plain-English advice.
2. **Scam & UPI Guard:** Checks suspicious SMS, WhatsApp forwards, and UPI collect requests using NLP + deterministic link/PIN-trap rules.
3. **Can I Afford This? (EMI Advisor):** Tests loan/EMI purchases with live **What-If Sliders** (wait months, extra savings, trim wants).
4. **Statement Scanner (CSV):** Parses bank/UPI CSV statements, spots recurring drains/subscriptions, and quarantines corrupt rows.
5. **AI & MLOps Health:** Inspect live drift (`PSI`, `KS`), test fault-injection (`Simulate Model Outage`, `Simulate Drift`), run MLflow Champion/Challenger retraining, or roll back in one click.

## Quick Start (Windows)

Run both backend (`http://localhost:8010`) and frontend (`http://localhost:3000`):

```powershell
.\start-dev.ps1
```

Or manually:
```powershell
# Backend
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8010

# Frontend (in another terminal)
npm.cmd --prefix frontend run dev
```

## Run Backend Tests
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests
```
