"""Tests for the ophyd-async Area Detector factory."""

import re
from contextlib import nullcontext as does_not_raise
from pathlib import PurePath

import pytest
from ophyd_async.epics import adcore

from ..area_detector_factory import ad_creator_async
from ..area_detector_providers import ADPathProvider
from ..area_detector_providers import ADStaticFilenameProvider
from ..area_detector_providers import reroot_path_uri
from ..area_detector_writers import writer_factory


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"prefix": "ad:", "name": "det"},
            does_not_raise(),
            id="default ADSim detector",
        ),
        pytest.param(
            {
                "prefix": "ad:",
                "name": "det",
                "directory_path": PurePath("/tmp"),
                "directory_uri": "file://localhost/tmp",
            },
            does_not_raise(),
            id="default HDF5 writer",
        ),
        pytest.param(
            {"prefix": "", "name": "det"},
            pytest.raises(ValueError, match=re.escape("MUST provide a `prefix` kwarg.")),
            id="prefix is required",
        ),
        pytest.param(
            {"prefix": "ad:", "name": ""},
            pytest.raises(ValueError, match=re.escape("MUST provide a `name` kwarg.")),
            id="name is required",
        ),
        pytest.param(
            {
                "prefix": "ad:",
                "name": "det",
                "directory_path": PurePath("/tmp"),
                "directory_uri": "file://localhost/tmp",
                "writer_specs": {"bad": {}},
            },
            pytest.raises(ValueError, match=re.escape("Unknown writer name: 'bad'")),
            id="unknown writer",
        ),
    ],
)
def test_ad_creator(parms, context):
    with context:
        detector = ad_creator_async(**parms)
        assert detector.name == parms["name"]


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"writer_name": "hdf"},
            does_not_raise(),
            id="HDF5 writer",
        ),
        pytest.param(
            {"writer_name": "jpeg"},
            does_not_raise(),
            id="JPEG writer",
        ),
        pytest.param(
            {"writer_name": "tiff"},
            does_not_raise(),
            id="TIFF writer",
        ),
        pytest.param(
            {"writer_name": "unknown"},
            pytest.raises(ValueError, match=re.escape("Unknown writer name")),
            id="unknown writer factory",
        ),
    ],
)
def test_writer_factory(parms, context):
    with context:
        path_provider = ADPathProvider(
            ADStaticFilenameProvider("image"),
            PurePath("/tmp"),
            "file://localhost/tmp",
        )
        result = writer_factory(parms["writer_name"], path_provider)
        assert isinstance(result, adcore.ADWriterFactory)


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"path": "/tmp/data/run", "root": "/tmp/data", "uri": "file://localhost/client"},
            does_not_raise(),
            id="map IOC path to client URI",
        ),
        pytest.param(
            {"path": "/other/run", "root": "/tmp/data", "uri": "file://localhost/client"},
            pytest.raises(ValueError),
            id="reject path outside IOC root",
        ),
        pytest.param(
            {"path": "/tmp/data/run", "root": "/tmp/data", "uri": "/client"},
            pytest.raises(ValueError, match=re.escape("Client URI must have a scheme and host")),
            id="reject invalid client URI",
        ),
    ],
)
def test_reroot_path_uri(parms, context):
    with context:
        result = reroot_path_uri(parms["path"], parms["root"], parms["uri"])
        assert result == "file://localhost/client/run/"
