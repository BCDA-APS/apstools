"""Tests for the ophyd-async Area Detector factory."""

from contextlib import nullcontext as does_not_raise
import pytest

from ..area_detector_factory import ad_creator_async
from ..area_detector_factory import plugins_factory
from ..area_detector_factory import writers_factory


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"prefix": "ad:", "name": "det"},
            does_not_raise(),
            id="default ADSim detector",
        ),
        pytest.param(
            {"prefix": "", "name": "det"},
            pytest.raises(ValueError, match="prefix"),
            id="prefix is required",
        ),
    ],
)
def test_ad_creator_async(parms, context):
    with context:
        detector = ad_creator_async(**parms)
        assert detector.name == parms["name"]


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"plugins": ["image", "pva"]},
            does_not_raise(),
            id="standard plugins",
        ),
        pytest.param(
            {"plugins": [{"image": {"suffix": "Image2:"}}]},
            does_not_raise(),
            id="plugin suffix override",
        ),
        pytest.param(
            {"plugins": ["unknown"]},
            pytest.raises(ValueError, match="Unrecognized plugin"),
            id="unknown plugin",
        ),
    ],
)
def test_plugins_factory(parms, context):
    with context:
        plugins = plugins_factory("ad:", parms["plugins"])
        assert plugins


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"specs": {"hdf": {}}},
            pytest.raises(ValueError, match="Missing path provider"),
            id="writer path provider is required",
        ),
        pytest.param(
            {"specs": {"hdf": {"args": ["path"]}}},
            does_not_raise(),
            id="standard HDF5 writer specification",
        ),
    ],
)
def test_writers_factory(parms, context):
    with context:
        writers = writers_factory(**parms["specs"])
        assert len(writers) == 1
