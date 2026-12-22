"""Tests for the ophyd-async Area Detector factory."""

from contextlib import nullcontext as does_not_raise
import re
from types import SimpleNamespace

import pytest
from ophyd_async.core import StaticPathProvider

from .. import area_detector_factory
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
            {"driver": object()},
            pytest.raises(ValueError, match=re.escape("both `acquire_logic` and `trigger_logic`")),
            id="custom driver requires logic",
        ),
        pytest.param(
            {"directory_path": "/ioc/data"},
            pytest.raises(ValueError, match="directory_uri"),
            id="directory path requires URI",
        ),
        pytest.param(
            {
                "directory_path": "/ioc/data",
                "directory_uri": "file://localhost/client/data/",
                "writer_specs": {"hdf": {"args": ["path"]}},
            },
            pytest.raises(ValueError, match="either direct path parameters"),
            id="path and writer specifications conflict",
        ),
    ],
)
def test_ad_creator_async_validation(parms, context):
    with context:
        ad_creator_async("ad:", **parms)


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"driver": "custom.module:CustomDriver"},
            does_not_raise(),
            id="construct custom driver from import path",
        ),
    ],
)
def test_ad_creator_async_custom_driver_import(monkeypatch, parms, context):
    with context:
        calls = []

        class CustomDriver:
            def __init__(self, prefix):
                calls.append(prefix)

        class FakeDetector:
            def __init__(self, driver, prefix, *writers, **kwargs):
                self.driver = driver
                self.prefix = prefix
                self.name = kwargs["name"]
                self.trigger_logic = kwargs["trigger_logic"]
                self.acquire_logic = kwargs["acquire_logic"]

        acquire_logic = object()
        trigger_logic = object()
        monkeypatch.setattr(area_detector_factory, "import_object", lambda path: CustomDriver)
        monkeypatch.setattr(area_detector_factory, "plugins_factory", lambda prefix, specs: {})
        monkeypatch.setattr(area_detector_factory, "writers_factory", lambda **specs: [])
        monkeypatch.setattr(area_detector_factory.adcore, "AreaDetector", FakeDetector)

        detector = ad_creator_async(
            "custom:",
            name="custom",
            driver=parms["driver"],
            acquire_logic=acquire_logic,
            trigger_logic=trigger_logic,
        )

        assert calls == ["custom:cam1:"]
        assert detector.name == "custom"
        assert detector.trigger_logic is trigger_logic
        assert detector.acquire_logic is acquire_logic


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"labels": {"detector", "area_detector"}},
            does_not_raise(),
            id="apply labels",
        ),
        pytest.param(
            {
                "directory_path": "/ioc/data",
                "directory_uri": "file://localhost/client/data/",
                "create_dir_depth": -5,
                "file_template": "%s%s_%3.3d.h5",
            },
            does_not_raise(),
            id="construct direct path writer",
        ),
    ],
)
def test_ad_creator_async_options(monkeypatch, parms, context):
    with context:
        captured = {}

        monkeypatch.setattr(area_detector_factory, "plugins_factory", lambda prefix, specs: {})
        monkeypatch.setattr(
            area_detector_factory,
            "writers_factory",
            lambda **specs: captured.setdefault("writer_specs", specs) or [],
        )
        monkeypatch.setattr(
            area_detector_factory.adcore,
            "AreaDetector",
            lambda driver, prefix, *writers, **kwargs: SimpleNamespace(
                name=kwargs["name"],
                _ophyd_labels_=set(),
            ),
        )
        detector = ad_creator_async("ad:", name="det", **parms)

        if "labels" in parms:
            assert detector._ophyd_labels_ == parms["labels"]
        else:
            path_provider = captured["writer_specs"]["hdf"]["args"][0]
            assert isinstance(path_provider, StaticPathProvider)
            assert path_provider("image").create_dir_depth == -5
            assert captured["writer_specs"]["hdf"]["kwargs"]["file_template"] == "%s%s_%3.3d.h5"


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
    "parms, context",
    [
        pytest.param(
            {"path": "ophyd_async.core:StaticPathProvider"},
            does_not_raise(),
            id="colon import path",
        ),
        pytest.param(
            {"path": "ophyd_async.core.StaticPathProvider"},
            does_not_raise(),
            id="dotted import path",
        ),
        pytest.param(
            {"path": ":Missing"},
            pytest.raises(ValueError, match="Invalid import path"),
            id="missing module",
        ),
        pytest.param(
            {"path": "ophyd_async.core:"},
            pytest.raises(ValueError, match="Invalid import path"),
            id="missing object",
        ),
        pytest.param(
            {"path": "ophyd_async.core:Missing"},
            pytest.raises(AttributeError),
            id="missing attribute",
        ),
    ],
)
def test_import_object(parms, context):
    with context:
        assert import_object(parms["path"])


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"specs": [{"image": "bad"}]},
            pytest.raises(ValueError, match="Malformed"),
            id="non-dict override",
        ),
        pytest.param(
            {"specs": [{"image": {"type": None}}]},
            pytest.raises(ValueError, match="Unsupported"),
            id="missing plugin type",
        ),
        pytest.param(
            {"specs": [{"image": {"type": "not.real.Type"}}]},
            pytest.raises(ValueError, match="Could not import"),
            id="bad plugin import",
        ),
        pytest.param(
            {"specs": [{"image": {"args": ["ad:image:"]}}]},
            does_not_raise(),
            id="plugin args are passed through",
        ),
        pytest.param(
            {"specs": [{"image": {"kwargs": {"name": "image"}}}]},
            does_not_raise(),
            id="plugin kwargs are passed through",
        ),
    ],
)
def test_plugin_validation(parms, context):
    with context:
        plugins = plugins_factory("ad:", parms["specs"])
        if parms["specs"][-1]["image"].get("kwargs"):
            assert plugins["image"].name == "image"


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"specs": {"unknown": "bad"}},
            pytest.raises(ValueError, match="Unrecognized"),
            id="unknown writer",
        ),
        pytest.param(
            {"specs": {"hdf": "bad"}},
            pytest.raises(ValueError, match="Unrecognized"),
            id="malformed known writer",
        ),
        pytest.param(
            {"specs": {"hdf": {"type": None, "args": ["path"]}}},
            pytest.raises(ValueError, match="Unsupported"),
            id="unsupported writer type",
        ),
        pytest.param(
            {"specs": {"hdf": {"type": "not.real.Type", "args": ["path"]}}},
            pytest.raises(ValueError, match="Unsupported"),
            id="bad writer import",
        ),
        pytest.param(
            {
                "specs": {
                    "hdf": {
                        "args": [
                            {
                                "type": "ophyd_async.core.StaticPathProvider",
                                "args": ["image", "/ioc/data", "file://localhost/data/"],
                            }
                        ]
                    }
                }
            },
            does_not_raise(),
            id="nested path provider",
        ),
    ],
)
def test_writer_validation(parms, context):
    with context:
        writers = writers_factory(**parms["specs"])
        if context is not None and parms["specs"].get("hdf", {}).get("args"):
            assert len(writers) == 1


# -----------------------------------------------------------------------------
# :author:    BCDA
# :copyright: (c) 2017-2026, UChicago Argonne, LLC
#
# Distributed under the terms of the Argonne National Laboratory Open Source License.
#
# The full license is in the file LICENSE.txt, distributed with this software.
# -----------------------------------------------------------------------------
