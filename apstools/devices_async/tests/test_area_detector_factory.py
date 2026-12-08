"""Tests for the ophyd-async Area Detector factory."""

from contextlib import nullcontext as does_not_raise
import pytest

from ..area_detector_factory import ad_creator_async
from ..area_detector_factory import import_object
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


@pytest.mark.parametrize(
    "path, context",
    [
        pytest.param("ophyd_async.core:StaticPathProvider", does_not_raise(), id="colon import path"),
        pytest.param("ophyd_async.core.StaticPathProvider", does_not_raise(), id="dotted import path"),
        pytest.param(":Missing", pytest.raises(ValueError, match="Invalid import path"), id="missing module"),
        pytest.param(
            "ophyd_async.core:", pytest.raises(ValueError, match="Invalid import path"), id="missing object"
        ),
    ],
)
def test_import_object(path, context):
    with context:
        assert import_object(path)


@pytest.mark.parametrize(
    "specs, context",
    [
        pytest.param([{"image": "bad"}], pytest.raises(ValueError, match="Malformed"), id="non-dict override"),
        pytest.param(
            [{"image": {"type": None}}], pytest.raises(ValueError, match="Unsupported"), id="missing plugin type"
        ),
        pytest.param(
            [{"image": {"type": "not.real.Type"}}],
            pytest.raises(ValueError, match="Could not import"),
            id="bad plugin import",
        ),
        pytest.param([{"image": {"args": ["ad:image:"]}}], does_not_raise(), id="plugin args are passed through"),
    ],
)
def test_plugin_validation(specs, context):
    with context:
        plugins_factory("ad:", specs)


@pytest.mark.parametrize(
    "specs, context",
    [
        pytest.param({"unknown": "bad"}, pytest.raises(ValueError, match="Unrecognized"), id="unknown writer"),
        pytest.param({"hdf": "bad"}, pytest.raises(ValueError, match="Unrecognized"), id="malformed known writer"),
        pytest.param(
            {"hdf": {"type": None, "args": ["path"]}},
            pytest.raises(ValueError, match="Unsupported"),
            id="unsupported writer type",
        ),
        pytest.param(
            {"hdf": {"type": "not.real.Type", "args": ["path"]}},
            pytest.raises(ValueError, match="Unsupported"),
            id="bad writer import",
        ),
    ],
)
def test_writer_validation(specs, context):
    with context:
        writers_factory(**specs)
