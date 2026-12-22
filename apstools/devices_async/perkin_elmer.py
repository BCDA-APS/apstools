"""ophyd-async support for the areaDetector Perkin-Elmer driver.

The PV names and trigger modes mirror areaDetector/ADPerkinElmer. Live
verification requires the Windows/XISL-backed Perkin-Elmer IOC.
"""

from dataclasses import dataclass
from typing import Annotated as A

from ophyd_async.core import DetectorTriggerLogic
from ophyd_async.core import SignalDict
from ophyd_async.core import SignalR
from ophyd_async.core import SignalRW
from ophyd_async.core import StrictEnum
from ophyd_async.epics.adcore import ADAcquireLogic
from ophyd_async.epics.adcore import ADBaseIO
from ophyd_async.epics.adcore import ADWriterFactory
from ophyd_async.epics.adcore import AreaDetector
from ophyd_async.epics.adcore import prepare_exposures
from ophyd_async.epics.adcore import trigger_info_from_driver
from ophyd_async.epics.core import PvSuffix


class PerkinElmerTriggerMode(StrictEnum):
    """TriggerMode values from the ADPerkinElmer IOC."""

    INTERNAL = "Internal"
    EXTERNAL = "External"
    FREE_RUNNING = "Free Running"
    SOFT_TRIGGER = "Soft Trigger"


class PerkinElmerSyncMode(StrictEnum):
    """PESyncMode values from the ADPerkinElmer IOC."""

    DDD_CLEAR = "DDD Clear"
    DDD_NO_CLEAR = "DDD No Clear"
    LINEWISE = "Linewise"
    FRAMEWISE = "Framewise"
    AUTO_TRIGGER = "AutoTrigger"


class PerkinElmerDriverIO(ADBaseIO):
    """Standard and Perkin-Elmer-specific driver PVs."""

    trigger_mode: A[SignalRW[PerkinElmerTriggerMode], PvSuffix.rbv("TriggerMode")]
    sync_mode: A[SignalRW[PerkinElmerSyncMode], PvSuffix.rbv("PESyncMode")]
    trigger_: A[SignalRW[bool], PvSuffix("PETrigger")]
    skip_frames: A[SignalRW[bool], PvSuffix.rbv("PESkipFrames")]
    num_frames_to_skip: A[SignalRW[int], PvSuffix.rbv("PENumFramesToSkip")]
    initialize: A[SignalRW[bool], PvSuffix("PEInitialize")]
    frame_buffer_index: A[SignalR[int], PvSuffix("PEFrameBuffIndex")]
    image_number: A[SignalR[int], PvSuffix("PEImageNumber")]


@dataclass
class PerkinElmerTriggerLogic(DetectorTriggerLogic):
    """Trigger behavior for the ADPerkinElmer driver."""

    driver: PerkinElmerDriverIO

    def config_sigs(self) -> set[SignalR]:
        """Return Perkin-Elmer trigger configuration signals."""
        return {self.driver.trigger_mode, self.driver.sync_mode}

    def get_deadtime(self, config_values: SignalDict) -> float:
        """Return the driver deadtime estimate."""
        return 0.0

    async def prepare_internal(self, num: int, livetime: float, deadtime: float):
        """Prepare internal triggering with DDD-no-clear synchronization."""
        await self.driver.trigger_mode.set(PerkinElmerTriggerMode.INTERNAL)
        await self.driver.sync_mode.set(PerkinElmerSyncMode.DDD_NO_CLEAR)
        await prepare_exposures(self.driver, num or 1, livetime, deadtime)

    async def prepare_edge(self, num: int, livetime: float):
        """Prepare external edge triggering with DDD-no-clear synchronization."""
        await self.driver.trigger_mode.set(PerkinElmerTriggerMode.EXTERNAL)
        await self.driver.sync_mode.set(PerkinElmerSyncMode.DDD_NO_CLEAR)
        await prepare_exposures(self.driver, num or 1, livetime)

    async def prepare_level(self, num: int):
        """Prepare external level triggering in framewise mode."""
        await self.driver.trigger_mode.set(PerkinElmerTriggerMode.EXTERNAL)
        await self.driver.sync_mode.set(PerkinElmerSyncMode.FRAMEWISE)
        await prepare_exposures(self.driver, num or 1)

    async def prepare_exposures_per_collection(self, exposures_per_collection: int):
        """Select Single or Multiple image mode for each collection."""
        image_mode = "Single" if exposures_per_collection == 1 else "Multiple"
        await self.driver.image_mode.set(image_mode)

    async def default_trigger_info(self):
        """Infer trigger information from the driver image count."""
        return await trigger_info_from_driver(self.driver.num_images)


class PerkinElmerDetector(AreaDetector[PerkinElmerDriverIO]):
    """AreaDetector using the ADPerkinElmer driver and trigger logic."""

    def __init__(
        self,
        prefix: str,
        *writer_factories: ADWriterFactory,
        driver_suffix: str = "cam1:",
        plugins=None,
        config_sigs=(),
        name: str = "",
    ) -> None:
        """Construct a Perkin-Elmer detector and its writer devices."""
        driver = PerkinElmerDriverIO(prefix + driver_suffix)
        trigger_logic = PerkinElmerTriggerLogic(driver)
        super().__init__(
            driver,
            prefix,
            *writer_factories,
            acquire_logic=ADAcquireLogic(driver),
            trigger_logic=trigger_logic,
            plugins=plugins,
            config_sigs=(*config_sigs, *trigger_logic.config_sigs()),
            name=name,
        )


# -----------------------------------------------------------------------------
# :author:    BCDA
# :copyright: (c) 2017-2026, UChicago Argonne, LLC
#
# Distributed under the terms of the Argonne National Laboratory Open Source License.
#
# The full license is in the file LICENSE.txt, distributed with this software.
# -----------------------------------------------------------------------------
