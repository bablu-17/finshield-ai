"""MLflow experiment tracking, Champion/Challenger registry, and instant rollback."""

from __future__ import annotations

import json
import pickle
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import mlflow

from app.config import ARTIFACTS_DIR, MLFLOW_TRACKING_DIR, REGISTRY_STATE_PATH
from app.mlops.models import (
    TrainedRiskBundle,
    train_household_risk_model,
    train_scam_nlp_model,
)
from app.schemas import ModelCandidateMetrics


class ModelRegistryManager:
    """Manages MLflow runs, saved model artifacts, and Champion/Challenger lifecycle."""

    def __init__(self) -> None:
        self.models_dir = ARTIFACTS_DIR / "models"
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.loaded_risk_models: dict[str, TrainedRiskBundle] = {}
        self.scam_model: Any = None
        self.scam_version: str = "scam-nlp-v1.0.0"
        self.state: dict[str, Any] = {"champion_version": None, "challenger_version": None, "models": []}
        self._mlflow_ready = False

    def _ensure_mlflow(self) -> None:
        if not self._mlflow_ready:
            mlflow.set_tracking_uri(MLFLOW_TRACKING_DIR.as_uri())
            mlflow.set_experiment("finshield-everyday-risk")
            self._mlflow_ready = True

    def _save_bundle(self, bundle: TrainedRiskBundle) -> Path:
        path = self.models_dir / f"{bundle.version}.pkl"
        with open(path, "wb") as f:
            pickle.dump(bundle, f)
        self.loaded_risk_models[bundle.version] = bundle
        return path

    def _load_bundle(self, version: str) -> TrainedRiskBundle:
        if version in self.loaded_risk_models:
            return self.loaded_risk_models[version]
        path = self.models_dir / f"{version}.pkl"
        with open(path, "rb") as f:
            bundle = pickle.load(f)
        self.loaded_risk_models[version] = bundle
        return bundle

    def _save_state(self) -> None:
        with open(REGISTRY_STATE_PATH, "w", encoding="utf-8") as f:
            json.dump(self.state, f, indent=2)

    def _log_to_mlflow(self, bundle: TrainedRiskBundle, role: str) -> str:
        self._ensure_mlflow()
        with mlflow.start_run(run_name=f"{bundle.version}-{bundle.algorithm}") as run:
            mlflow.log_params(
                {
                    "version": bundle.version,
                    "algorithm": bundle.algorithm,
                    "role": role,
                }
            )
            mlflow.log_metrics(
                {
                    "roc_auc": bundle.roc_auc,
                    "f1_score": bundle.f1_score,
                    "brier_score": bundle.brier_score,
                    "stress_test_pass_rate": bundle.stress_test_pass_rate,
                }
            )
            return run.info.run_id

    def initialize(self) -> None:
        """Load saved registry state or bootstrap baseline Champion + Challenger."""
        scam_path = self.models_dir / "scam_nlp.pkl"
        if scam_path.exists():
            with open(scam_path, "rb") as f:
                self.scam_model = pickle.load(f)
        else:
            self.scam_model = train_scam_nlp_model()
            with open(scam_path, "wb") as f:
                pickle.dump(self.scam_model, f)

        if REGISTRY_STATE_PATH.exists():
            with open(REGISTRY_STATE_PATH, "r", encoding="utf-8") as f:
                self.state = json.load(f)
            # Verify pickle artifacts exist
            champ = self.state.get("champion_version")
            if champ and (self.models_dir / f"{champ}.pkl").exists():
                self._load_bundle(champ)
                return

        # Bootstrap initial Champion and Challenger
        champ_bundle = train_household_risk_model(
            algorithm="HistGradientBoosting",
            version="v1.0.0",
            seed=42,
            include_drift_adaptation=False,
        )
        champ_run = self._log_to_mlflow(champ_bundle, "champion")
        self._save_bundle(champ_bundle)

        challenger_bundle = train_household_risk_model(
            algorithm="RandomForest",
            version="v1.1.0",
            seed=55,
            include_drift_adaptation=False,
        )
        challenger_run = self._log_to_mlflow(challenger_bundle, "challenger")
        self._save_bundle(challenger_bundle)

        now = datetime.now(timezone.utc).isoformat()
        self.state = {
            "champion_version": champ_bundle.version,
            "challenger_version": challenger_bundle.version,
            "models": [
                {
                    "version": champ_bundle.version,
                    "algorithm": champ_bundle.algorithm,
                    "role": "champion",
                    "roc_auc": champ_bundle.roc_auc,
                    "f1_score": champ_bundle.f1_score,
                    "brier_score": champ_bundle.brier_score,
                    "stress_test_pass_rate": champ_bundle.stress_test_pass_rate,
                    "trained_at": now,
                    "mlflow_run_id": champ_run,
                },
                {
                    "version": challenger_bundle.version,
                    "algorithm": challenger_bundle.algorithm,
                    "role": "challenger",
                    "roc_auc": challenger_bundle.roc_auc,
                    "f1_score": challenger_bundle.f1_score,
                    "brier_score": challenger_bundle.brier_score,
                    "stress_test_pass_rate": challenger_bundle.stress_test_pass_rate,
                    "trained_at": now,
                    "mlflow_run_id": challenger_run,
                },
            ],
        }
        self._save_state()

    def get_champion_bundle(self) -> TrainedRiskBundle:
        version = self.state["champion_version"]
        return self._load_bundle(version)

    def get_models_metadata(self) -> list[ModelCandidateMetrics]:
        return [ModelCandidateMetrics(**m) for m in self.state["models"]]

    def retrain_challenger(self, adapt_to_drift: bool = True) -> tuple[ModelCandidateMetrics, bool, str]:
        """Train a new Challenger model and auto-promote only if it passes safety & quality gates."""
        next_num = len(self.state["models"]) + 1
        version = f"v1.{next_num}.0"
        algo = "HistGradientBoosting" if next_num % 2 == 1 else "RandomForest"

        bundle = train_household_risk_model(
            algorithm=algo,
            version=version,
            seed=42 + next_num * 11,
            include_drift_adaptation=adapt_to_drift,
        )
        run_id = self._log_to_mlflow(bundle, "challenger")
        self._save_bundle(bundle)

        champion_meta = next(
            (m for m in self.state["models"] if m["version"] == self.state["champion_version"]),
            None,
        )
        promoted = False
        reason = "Registered as Challenger pending manual review."

        if champion_meta:
            passes_stress = bundle.stress_test_pass_rate >= max(0.80, champion_meta["stress_test_pass_rate"] - 0.02)
            beats_auc = bundle.roc_auc >= champion_meta["roc_auc"] - 0.005
            if passes_stress and beats_auc and adapt_to_drift:
                promoted = True
                reason = (
                    f"Auto-promoted {version}: passed stress gate ({bundle.stress_test_pass_rate:.2%}) "
                    f"and matched/beat Champion ROC-AUC ({bundle.roc_auc:.4f})."
                )
            elif not passes_stress:
                reason = (
                    f"Held as Challenger: stress-test pass rate ({bundle.stress_test_pass_rate:.2%}) "
                    f"did not clear Champion safety bar ({champion_meta['stress_test_pass_rate']:.2%})."
                )
            else:
                reason = (
                    f"Held as Challenger: ROC-AUC ({bundle.roc_auc:.4f}) vs Champion ({champion_meta['roc_auc']:.4f})."
                )

        # Demote old challenger to archived
        for m in self.state["models"]:
            if m["role"] == "challenger":
                m["role"] = "archived"
            if promoted and m["role"] == "champion":
                m["role"] = "archived"

        new_meta = {
            "version": bundle.version,
            "algorithm": bundle.algorithm,
            "role": "champion" if promoted else "challenger",
            "roc_auc": bundle.roc_auc,
            "f1_score": bundle.f1_score,
            "brier_score": bundle.brier_score,
            "stress_test_pass_rate": bundle.stress_test_pass_rate,
            "trained_at": datetime.now(timezone.utc).isoformat(),
            "mlflow_run_id": run_id,
        }
        self.state["models"].insert(0, new_meta)

        if promoted:
            self.state["champion_version"] = version
            self.state["challenger_version"] = None
        else:
            self.state["challenger_version"] = version

        self._save_state()
        return ModelCandidateMetrics(**new_meta), promoted, reason

    def promote_version(self, version: str) -> str:
        """Promote an existing Challenger or archived model to Champion."""
        target = next((m for m in self.state["models"] if m["version"] == version), None)
        if not target:
            raise ValueError(f"Model version '{version}' not found.")

        for m in self.state["models"]:
            if m["role"] == "champion":
                m["role"] = "archived"
        target["role"] = "champion"
        self.state["champion_version"] = version
        if self.state.get("challenger_version") == version:
            self.state["challenger_version"] = None
        self._save_state()
        return f"Promoted {version} ({target['algorithm']}) to production Champion."

    def rollback_to_previous(self) -> str:
        """Roll back Champion to the most recent archived safe model."""
        current = self.state["champion_version"]
        archived = [m for m in self.state["models"] if m["role"] == "archived"]
        if not archived:
            raise ValueError("No previous archived model available for rollback.")

        prev = archived[0]
        for m in self.state["models"]:
            if m["version"] == current:
                m["role"] = "archived"
        prev["role"] = "champion"
        self.state["champion_version"] = prev["version"]
        self._save_state()
        return f"Rolled back production Champion from {current} to {prev['version']}."
