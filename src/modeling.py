"""Leakage-safe Random Forest RUL evaluation and reporting."""

import joblib

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline

from src.config import (
    ALLOWED_FEATURES, FORBIDDEN_FEATURES, FIGURES_DIR, MODELS_DIR,
    PROCESSED_DIR, RANDOM_SEED, REPORTS_DIR,
)


def select_features(frame, feature_columns=ALLOWED_FEATURES):
    """Select only configured model inputs and reject forbidden columns."""
    forbidden = set(FORBIDDEN_FEATURES) | {"reference_life_cycles", "reference_damage"}
    if forbidden.intersection(feature_columns):
        raise ValueError(f"Forbidden model inputs requested: {sorted(forbidden.intersection(feature_columns))}")
    missing = set(feature_columns).difference(frame.columns)
    if missing:
        raise ValueError(f"Allowed features missing from model-ready data: {sorted(missing)}")
    return frame.loc[:, list(feature_columns)].copy()


def make_pipeline(estimator="random_forest"):
    """Create a fresh train-fitted imputer and requested estimator."""
    if estimator == "random_forest":
        model = RandomForestRegressor(
            n_estimators=300, min_samples_leaf=3,
            random_state=RANDOM_SEED, n_jobs=-1,
        )
    elif estimator == "dummy":
        model = DummyRegressor(strategy="mean")
    else:
        raise ValueError(f"Unknown estimator: {estimator}")
    return Pipeline([("imputer", SimpleImputer(strategy="median")), ("model", model)])


def grouped_folds(unit_ids, n_splits=5):
    """Yield GroupKFold index pairs and assert unit isolation in every fold."""
    groups = np.asarray(unit_ids)
    splitter = GroupKFold(n_splits=n_splits)
    for train_idx, valid_idx in splitter.split(np.zeros(len(groups)), groups=groups):
        train_units, valid_units = set(groups[train_idx]), set(groups[valid_idx])
        if train_units.intersection(valid_units):
            raise AssertionError("A unit_id occurs in both sides of a GroupKFold fold")
        yield train_idx, valid_idx


def _scores(actual, predicted):
    return {
        "RMSE": float(np.sqrt(mean_squared_error(actual, predicted))),
        "MAE": float(mean_absolute_error(actual, predicted)),
    }


def run_modeling():
    """Evaluate fixed RF and mean yardstick, save test model, tables, and figures."""
    data = pd.read_csv(PROCESSED_DIR / "model_ready.csv")
    X = select_features(data)
    y = data["rul_cycles"].astype(float)
    train_mask = data["split"].eq("train")
    test_mask = data["split"].eq("test")
    train, test = data.loc[train_mask].copy(), data.loc[test_mask].copy()
    if set(train.unit_id).intersection(test.unit_id):
        raise AssertionError("Test units overlap training units")
    if train.unit_id.nunique() != 80 or test.unit_id.nunique() != 20:
        raise ValueError("Expected split to contain 80 train and 20 test machines")

    X_train, y_train = X.loc[train_mask].reset_index(drop=True), y.loc[train_mask].reset_index(drop=True)
    X_test, y_test = X.loc[test_mask].reset_index(drop=True), y.loc[test_mask].reset_index(drop=True)
    train_groups = train.unit_id.reset_index(drop=True)
    fold_records, fold_checks = [], []
    for fold_no, (fit_idx, valid_idx) in enumerate(grouped_folds(train_groups), start=1):
        overlap = set(train_groups.iloc[fit_idx]).intersection(train_groups.iloc[valid_idx])
        fold_checks.append({"fold": fold_no, "overlap_units": len(overlap), "status": "PASS" if not overlap else "FAIL"})
        for label, estimator in (("RandomForest", "random_forest"), ("Dummy", "dummy")):
            pipeline = make_pipeline(estimator)
            pipeline.fit(X_train.iloc[fit_idx], y_train.iloc[fit_idx])
            scores = _scores(y_train.iloc[valid_idx], pipeline.predict(X_train.iloc[valid_idx]))
            fold_records.append({"model": f"{label} CV fold {fold_no}", **scores})

    results = pd.DataFrame(fold_records)
    summary_records = []
    for label in ("RandomForest", "Dummy"):
        model_rows = results[results.model.str.startswith(label)]
        summary_records.append({"model": f"{label} CV mean", "RMSE": model_rows.RMSE.mean(), "MAE": model_rows.MAE.mean()})
        summary_records.append({"model": f"{label} CV std", "RMSE": model_rows.RMSE.std(ddof=1), "MAE": model_rows.MAE.std(ddof=1)})

    final_rf, final_dummy = make_pipeline(), make_pipeline("dummy")
    final_rf.fit(X_train, y_train)
    final_dummy.fit(X_train, y_train)
    rf_test = _scores(y_test, final_rf.predict(X_test))
    dummy_test = _scores(y_test, final_dummy.predict(X_test))
    test_records = [
        {"model": "RandomForest test", **rf_test},
        {"model": "Dummy test", **dummy_test},
    ]
    model_results = pd.concat([results, pd.DataFrame(summary_records), pd.DataFrame(test_records)], ignore_index=True)

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    model_results.to_csv(REPORTS_DIR / "model_results.csv", index=False)
    joblib.dump(final_rf, MODELS_DIR / "random_forest.pkl", compress=3)

    prediction = final_rf.predict(X_test)
    figure, axis = plt.subplots(figsize=(6, 5))
    axis.scatter(y_test, prediction, alpha=0.45, s=14)
    bound = max(float(y_test.max()), float(np.max(prediction)))
    axis.plot([0, bound], [0, bound], color="black", linestyle="--", linewidth=1)
    axis.set(xlabel="Actual RUL (cycles)", ylabel="Predicted RUL (cycles)", title="Test machines: predicted vs actual")
    figure.tight_layout()
    figure.savefig(FIGURES_DIR / "predicted_vs_actual.png", dpi=150)
    plt.close(figure)

    bands = pd.cut(y_test, bins=[0, 25, 50, 100, np.inf], right=False,
                   labels=["0-25", "25-50", "50-100", "100+"])
    band_rows = []
    for band in bands.cat.categories:
        mask = bands.eq(band).to_numpy()
        band_rows.append({"RUL band": band, "rows": int(mask.sum()),
                          "RMSE": _scores(y_test.to_numpy()[mask], prediction[mask])["RMSE"] if mask.any() else np.nan})
    band_results = pd.DataFrame(band_rows)
    figure, axis = plt.subplots(figsize=(6, 4))
    axis.bar(band_results["RUL band"].astype(str), band_results.RMSE)
    axis.set(xlabel="Actual RUL band (cycles)", ylabel="RMSE (cycles)", title="Test RMSE by RUL band")
    figure.tight_layout()
    figure.savefig(FIGURES_DIR / "rmse_by_rul_band.png", dpi=150)
    plt.close(figure)

    importances = final_rf.named_steps["model"].feature_importances_
    importance = pd.DataFrame({"feature": ALLOWED_FEATURES, "importance": importances}).nlargest(15, "importance").sort_values("importance")
    figure, axis = plt.subplots(figsize=(7, 5))
    axis.barh(importance.feature, importance.importance)
    axis.set(xlabel="Impurity importance", title="Top 15 Random Forest features")
    figure.tight_layout()
    figure.savefig(FIGURES_DIR / "feature_importance.png", dpi=150)
    plt.close(figure)

    return {
        "split_summary": pd.DataFrame([
            {"split": name, "rows": int(mask.sum()), "machines": int(data.loc[mask, "unit_id"].nunique())}
            for name, mask in (("train", train_mask), ("test", test_mask))
        ]),
        "fold_checks": pd.DataFrame(fold_checks),
        "results": model_results,
        "band_results": band_results,
        "importance": importance.sort_values("importance", ascending=False),
        "test_scores": {"RandomForest": rf_test, "Dummy": dummy_test},
        "improvement": {metric: dummy_test[metric] - rf_test[metric] for metric in ("RMSE", "MAE")},
        "test_unit_check": {"overlap_units": len(set(train.unit_id).intersection(test.unit_id)), "status": "PASS"},
        "feature_count": len(ALLOWED_FEATURES),
    }
