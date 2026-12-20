import numpy as np
import pandas as pd
import pytest
from sklearn.impute import SimpleImputer

from src.config import FORBIDDEN_FEATURES
from src.modeling import grouped_folds, make_pipeline, select_features


def test_forbidden_columns_are_rejected_from_feature_matrix():
    frame = pd.DataFrame({"cycle": [1], "rul_cycles": [3], "reference_damage": [0.2]})
    with pytest.raises(ValueError, match="Forbidden model inputs"):
        select_features(frame, ["cycle", "rul_cycles"])
    assert set(FORBIDDEN_FEATURES).isdisjoint(["cycle"])


def test_group_kfold_never_splits_a_unit_between_train_and_validation():
    groups = np.repeat(["U1", "U2", "U3", "U4", "U5"], 2)
    for train_idx, valid_idx in grouped_folds(groups, n_splits=5):
        assert set(groups[train_idx]).isdisjoint(groups[valid_idx])


def test_imputer_is_fit_on_training_rows_only():
    train = np.array([[1.0], [3.0], [np.nan]])
    test = np.array([[np.nan], [10000.0]])
    pipeline = make_pipeline("dummy")
    pipeline.fit(train, [1.0, 2.0, 3.0])
    expected = SimpleImputer(strategy="median").fit(train).statistics_[0]
    assert pipeline.named_steps["imputer"].statistics_[0] == expected == 2.0
    assert np.isnan(test[0, 0])
    assert pipeline.named_steps["imputer"].statistics_[0] != np.nanmedian(np.vstack([train, test]), axis=0)[0]


def test_pipeline_fits_and_predicts_with_missing_values():
    X = pd.DataFrame({"cycle": [1, 2, 3, 4, 5, 6], "sensor": [1.0, np.nan, 3.0, 4.0, 5.0, 6.0]})
    y = np.array([6, 5, 4, 3, 2, 1])
    pipeline = make_pipeline("dummy")
    pipeline.fit(X, y)
    predicted = pipeline.predict(X.iloc[:2])
    assert predicted.shape == (2,)
    assert np.isfinite(predicted).all()
