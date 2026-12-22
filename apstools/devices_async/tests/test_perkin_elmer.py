"""Tests for the generic Perkin-Elmer Area Detector substitute."""

import asyncio
from contextlib import nullcontext as does_not_raise
from pathlib import PurePath
from types import SimpleNamespace

import pytest

from .. import perkin_elmer
from ..area_detector_providers import ADFilenameProvider
from ..area_detector_providers import ADPathProvider
from ..area_detector_writers import hdf
from ..perkin_elmer import PerkinElmerDetector
from ..perkin_elmer import PerkinElmerDriverIO
from ..perkin_elmer import PerkinElmerSyncMode
from ..perkin_elmer import PerkinElmerTriggerLogic
from ..perkin_elmer import PerkinElmerTriggerMode


def test_perkin_elmer_driver_uses_documented_ioc_controls():
    """Construct Perkin-Elmer with its driver and trigger controls."""
    path_provider = ADPathProvider(
        filename_provider=ADFilenameProvider(filename="perkin_elmer"),
        directory_path=PurePath("/tmp/example_pe"),
        directory_uri="file://localhost/local/ioc/iocad/tmp/example_pe",
        create_dir_depth=-5,
    )
    det = PerkinElmerDetector(
        "pe:",
        hdf(path_provider, file_template="%s%s_%3.3d.h5"),
        name="perkin_elmer",
    )

    assert isinstance(det.driver, PerkinElmerDriverIO)
    assert isinstance(det._trigger_logic, PerkinElmerTriggerLogic)
    assert det.name == "perkin_elmer"
    assert det.driver.trigger_mode.name.endswith("trigger_mode")


class FakeSignal:
    """Minimal async signal for trigger-logic tests."""

    def __init__(self, value=None):
        self.value = value
        self.set_values = []

    async def set(self, value):
        self.set_values.append(value)
        self.value = value


@pytest.fixture
def trigger_logic():
    """Provide trigger logic with signals that record async writes."""
    driver = SimpleNamespace(
        trigger_mode=FakeSignal(),
        sync_mode=FakeSignal(),
        image_mode=FakeSignal(),
        num_images=FakeSignal(3),
    )
    return PerkinElmerTriggerLogic(driver)


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param(
            {"method": "prepare_internal", "args": (4, 0.5, 0.1), "expected": (4, 0.5, 0.1)},
            does_not_raise(),
            id="internal trigger preparation",
        ),
        pytest.param(
            {"method": "prepare_internal", "args": (0, 0.5, 0.1), "expected": (1, 0.5, 0.1)},
            does_not_raise(),
            id="internal trigger defaults count",
        ),
        pytest.param(
            {"method": "prepare_edge", "args": (4, 0.5), "expected": (4, 0.5)},
            does_not_raise(),
            id="edge trigger preparation",
        ),
        pytest.param(
            {"method": "prepare_level", "args": (4,), "expected": (4,)},
            does_not_raise(),
            id="level trigger preparation",
        ),
    ],
)
def test_trigger_preparation(monkeypatch, trigger_logic, parms, context):
    with context:
        calls = []

        async def fake_prepare_exposures(*args):
            calls.append(args[1:])

        monkeypatch.setattr(perkin_elmer, "prepare_exposures", fake_prepare_exposures)
        asyncio.run(getattr(trigger_logic, parms["method"])(*parms["args"]))

        assert calls == [parms["expected"]]

        if parms["method"] == "prepare_internal":
            assert trigger_logic.driver.trigger_mode.value == PerkinElmerTriggerMode.INTERNAL
            assert trigger_logic.driver.sync_mode.value == PerkinElmerSyncMode.DDD_NO_CLEAR
        elif parms["method"] == "prepare_edge":
            assert trigger_logic.driver.trigger_mode.value == PerkinElmerTriggerMode.EXTERNAL
            assert trigger_logic.driver.sync_mode.value == PerkinElmerSyncMode.DDD_NO_CLEAR
        else:
            assert trigger_logic.driver.trigger_mode.value == PerkinElmerTriggerMode.EXTERNAL
            assert trigger_logic.driver.sync_mode.value == PerkinElmerSyncMode.FRAMEWISE


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param({"count": 1, "expected": "Single"}, does_not_raise(), id="single image mode"),
        pytest.param({"count": 3, "expected": "Multiple"}, does_not_raise(), id="multiple image mode"),
    ],
)
def test_exposures_per_collection(trigger_logic, parms, context):
    with context:
        asyncio.run(trigger_logic.prepare_exposures_per_collection(parms["count"]))
        assert trigger_logic.driver.image_mode.value == parms["expected"]


@pytest.mark.parametrize(
    "parms, context",
    [
        pytest.param({"num_images": 1}, does_not_raise(), id="one image trigger info"),
        pytest.param({"num_images": 3}, does_not_raise(), id="multiple image trigger info"),
    ],
)
def test_trigger_logic_properties(trigger_logic, monkeypatch, parms, context):
    with context:
        assert trigger_logic.config_sigs() == {
            trigger_logic.driver.trigger_mode,
            trigger_logic.driver.sync_mode,
        }
        assert trigger_logic.get_deadtime({}) == 0.0

        async def fake_trigger_info(signal):
            return signal.value

        monkeypatch.setattr(perkin_elmer, "trigger_info_from_driver", fake_trigger_info)
        trigger_logic.driver.num_images.value = parms["num_images"]
        assert asyncio.run(trigger_logic.default_trigger_info()) == parms["num_images"]


# -----------------------------------------------------------------------------
# :author:    BCDA
# :copyright: (c) 2017-2026, UChicago Argonne, LLC
#
# Distributed under the terms of the Argonne National Laboratory Open Source License.
#
# The full license is in the file LICENSE.txt, distributed with this software.
# -----------------------------------------------------------------------------
