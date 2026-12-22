"""Tests for upstream Pilatus detector construction."""

from pathlib import PurePath

from ..area_detector_writers import hdf
from ophyd_async.core import StaticFilenameProvider
from ophyd_async.core import StaticPathProvider
from ophyd_async.epics.adpilatus import PilatusDetector
from ophyd_async.epics.adpilatus import PilatusDriverIO
from ophyd_async.epics.adpilatus import PilatusReadoutTime
from ophyd_async.epics.adpilatus import PilatusTriggerLogic


def test_pilatus_detector_uses_upstream_driver_and_trigger_logic():
    """Construct Pilatus with upstream driver and trigger behavior."""
    path_provider = StaticPathProvider(
        StaticFilenameProvider("pilatus"),
        PurePath("/tmp/example_pilatus"),
        "file://localhost/local/ioc/iocad/tmp/example_pilatus",
        -5,
    )
    detector = PilatusDetector(
        "pilatus:",
        hdf(path_provider, file_template="%s%s_%3.3d.h5"),
        readout_time=PilatusReadoutTime.PILATUS3,
        name="pilatus",
    )

    assert isinstance(detector.driver, PilatusDriverIO)
    assert isinstance(detector._trigger_logic, PilatusTriggerLogic)
    assert detector.name == "pilatus"
    assert detector.driver.trigger_mode.name.endswith("trigger_mode")


# -----------------------------------------------------------------------------
# :author:    BCDA
# :copyright: (c) 2017-2026, UChicago Argonne, LLC
#
# Distributed under the terms of the Argonne National Laboratory Open Source License.
#
# The full license is in the file LICENSE.txt, distributed with this software.
# -----------------------------------------------------------------------------
