"""Tests for the synchronous Area Detector factory."""

from contextlib import nullcontext as does_not_raise
import re

import pytest
from ophyd import DetectorBase
from ophyd import EpicsSignal
from ophyd import SimDetectorCam

from ..area_detector_factory import ad_class_factory
from ..area_detector_factory import ad_creator


class MinimalDetector(DetectorBase):
    """Detector base that accepts the factory's generated components."""

    cam = None


class MinimalCam(SimDetectorCam):
    """Camera class for factory validation tests."""


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {},
            does_not_raise(),
            id="default camera plugin",
        ),
        pytest.param(
            {
                "plugins": [{"cam": {"class": MinimalCam, "suffix": "camera:"}}],
                "bases": (MinimalDetector,),
            },
            does_not_raise(),
            id="custom camera and base",
        ),
        pytest.param(
            {
                "plugins": [
                    {
                        "signal": {
                            "class": EpicsSignal,
                            "suffix": "Signal",
                            "string": True,
                        }
                    }
                ],
                "bases": (MinimalDetector,),
            },
            does_not_raise(),
            id="custom plugin component",
        ),
    ],
)
def test_ad_class_factory(parms, context):
    with context:
        detector_class = ad_class_factory("TestDetector", **parms)
        assert detector_class.__name__ == "TestDetector"
        assert detector_class.component_names


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"plugins": "cam"},
            pytest.raises(TypeError, match=re.escape("Must be a list")),
            id="plugins must be a list",
        ),
        pytest.param(
            {"plugin_defaults": []},
            pytest.raises(TypeError, match=re.escape("Must be a dict")),
            id="plugin defaults must be a dict",
        ),
        pytest.param(
            {"plugins": [1]},
            pytest.raises(ValueError, match="Unknown plugin configuration"),
            id="plugin entry must be a string or dictionary",
        ),
        pytest.param(
            {"plugins": [{"missing": {}}], "plugin_defaults": {}},
            pytest.raises(KeyError, match="Must define 'class'"),
            id="plugin class is required",
        ),
        pytest.param(
            {"plugins": [{"missing": {"class": MinimalCam}}], "plugin_defaults": {}},
            pytest.raises(KeyError, match="Must define 'suffix'"),
            id="plugin suffix is required",
        ),
    ],
)
def test_ad_class_factory_validation(parms, context):
    with context:
        ad_class_factory("TestDetector", **parms)


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"class_name": "CustomName", "validate_ports": False},
            does_not_raise(),
            id="explicit class name without validation",
        ),
        pytest.param(
            {"validate_ports": False, "ad_setup": True},
            does_not_raise(),
            id="setup callback",
        ),
    ],
)
def test_ad_creator(parms, context):
    with context:
        setup_calls = []

        def setup(detector):
            setup_calls.append(detector)

        if parms.get("ad_setup"):
            parms["ad_setup"] = setup
        detector = ad_creator(
            "Fake:AD",
            name="detector",
            bases=(MinimalDetector,),
            plugins=[{"cam": {"class": MinimalCam, "suffix": "camera:"}}],
            **parms,
        )
        assert detector.name == "detector"
        if parms.get("ad_setup"):
            assert setup_calls == [detector]


# -----------------------------------------------------------------------------
# :author:    BCDA
# :copyright: (c) 2017-2026, UChicago Argonne, LLC
#
# Distributed under the terms of the Argonne National Laboratory Open Source License.
#
# The full license is in the file LICENSE.txt, distributed with this software.
# -----------------------------------------------------------------------------
